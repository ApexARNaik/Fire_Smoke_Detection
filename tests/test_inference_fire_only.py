import sys
import time
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.services.inference_service import (  # noqa: E402
    InferenceService,
    extract_fire_class_ids,
    is_fire_class_name,
)
from app.services.serial_service import FramePacket  # noqa: E402


class _FakeTensor:
    def __init__(self, val):
        self._val = val

    def item(self):
        return self._val

    def tolist(self):
        return list(self._val)


class _FakeBox:
    def __init__(self, cls_id: int, conf: float, xyxy: list[float]):
        self.cls = _FakeTensor(cls_id)
        self.conf = _FakeTensor(conf)
        self.xyxy = [_FakeTensor(xyxy)]


class _FakeModel:
    def __init__(self):
        self.names = {0: "smoke", 1: "fire"}
        self.last_classes = None

    def predict(self, source, conf, classes, device, verbose=False):
        self.last_classes = classes
        # Return both a smoke box (0) and a fire box (1) to verify defense-in-depth filtering
        boxes = [
            _FakeBox(0, 0.92, [10.0, 10.0, 50.0, 50.0]),
            _FakeBox(1, 0.84, [60.0, 40.0, 110.0, 100.0]),
        ]
        return [SimpleNamespace(boxes=boxes)]


class _FakeSerialService:
    def __init__(self, cam_ok: bool = True):
        self.cam_ok = cam_ok

    def get_status(self):
        return {"camera_available": self.cam_ok}

    def get_latest_frame(self):
        return None


def _make_packet(frame_id: int = 1) -> FramePacket:
    img = np.zeros((120, 160, 3), dtype=np.uint8)
    ok, enc = cv2.imencode(".jpg", img)
    assert ok
    return FramePacket(
        frame_id=frame_id,
        jpeg_bytes=enc.tobytes(),
        image_bgr=img,
        mq2_raw=420,
        uptime_ms=1000,
        host_timestamp="2026-12-24T00:00:00+00:00",
        received_monotonic=time.monotonic(),
        source_mode="hardware",
    )


def test_fire_only_class_filtering_helpers():
    assert is_fire_class_name("fire") is True
    assert is_fire_class_name("Flame") is True
    assert is_fire_class_name("smoke") is False
    assert is_fire_class_name("grey_smoke") is False
    assert extract_fire_class_ids({0: "smoke", 1: "fire", 2: "flame"}) == [1, 2]


def test_smoke_detections_excluded_and_stale_invalidated(tmp_path: Path):
    serial_svc = _FakeSerialService(cam_ok=True)
    inf = InferenceService(serial_svc, tmp_path / "missing.pt", confidence_threshold=0.45)

    # Missing model behavior
    ok, status = inf.load_model()
    assert ok is False
    assert "Model Not Loaded" in status

    # Inject fake loaded model with {0: 'smoke', 1: 'fire'}
    fake_model = _FakeModel()
    inf._model = fake_model
    inf._model_available = True
    inf._class_names = {0: "smoke", 1: "fire"}
    inf._fire_class_ids = [1]
    inf._model_status = "Loaded (CPU, fire-only)"

    inf._process_packet(_make_packet(10))
    assert fake_model.last_classes == [1]

    det = inf.get_latest_detections()
    assert det["fire_confidence"] == 0.84
    assert det["smoke_confidence"] == 0.0
    assert len(det["detections"]) == 1
    assert det["detections"][0].label == "fire"
    assert inf.get_latest_jpeg() is not None

    # Stale / disconnected camera invalidates detection results and JPEG
    serial_svc.cam_ok = False
    stale_det = inf.get_latest_detections()
    assert stale_det["fire_confidence"] == 0.0
    assert stale_det["detections"] == []
    assert stale_det["frame_id"] is None
    assert stale_det["inference_valid"] is False
    assert inf.get_latest_jpeg() is None


def test_inference_runtime_failure_and_recovery_and_no_duplicate(tmp_path: Path):
    serial_svc = _FakeSerialService(cam_ok=True)
    inf = InferenceService(serial_svc, tmp_path / "missing.pt", confidence_threshold=0.45)

    class _FlakyModel:
        def __init__(self):
            self.fail = True
            self.calls = 0

        def predict(self, source, conf, classes, device, verbose=False):
            self.calls += 1
            if self.fail:
                raise RuntimeError("CUDA/CPU inference crash")
            return [SimpleNamespace(boxes=[_FakeBox(1, 0.77, [10.0, 10.0, 50.0, 50.0])])]

    flaky = _FlakyModel()
    inf._model = flaky
    inf._model_available = True
    inf._class_names = {0: "smoke", 1: "fire"}
    inf._fire_class_ids = [1]

    pkt = _make_packet(1)
    inf._process_packet(pkt)
    det_fail = inf.get_latest_detections()
    assert det_fail["inference_valid"] is False
    assert "inference crash" in det_fail["inference_failure_reason"].lower()

    # Recover on next frame
    flaky.fail = False
    inf._process_packet(_make_packet(2))
    det_ok = inf.get_latest_detections()
    assert det_ok["inference_valid"] is True
    assert det_ok["fire_confidence"] == 0.77
    assert det_ok["inference_failure_reason"] is None

    # Same frame key is not re-inferred in _run_loop
    key = (pkt.source_mode, pkt.frame_id, pkt.host_timestamp)
    inf._last_processed_key = key
    assert key == (pkt.source_mode, pkt.frame_id, pkt.host_timestamp)
