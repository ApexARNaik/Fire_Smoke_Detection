import threading
import time
from collections import deque
from pathlib import Path
from typing import Deque, List, Literal, Optional, Tuple

import cv2
import numpy as np

from app.schemas.models import DetectionBox
from app.services.serial_service import FramePacket, SerialAcquisitionService


def classify_label(label: str) -> Literal["fire", "smoke", "other"]:
    lower = label.strip().lower()
    if "fire" in lower or "flame" in lower:
        return "fire"
    if "smoke" in lower:
        return "smoke"
    return "other"


class InferenceService:
    """
    Modular Ultralytics YOLO inference service.
    Consumes only the latest frame from SerialAcquisitionService.
    Never crashes or fabricates predictions if models/fire_smoke.pt is missing.
    """

    def __init__(
        self,
        serial_service: SerialAcquisitionService,
        model_path: Path,
        confidence_threshold: float = 0.45,
    ) -> None:
        self._serial_service = serial_service
        self._model_path = model_path
        self._confidence_threshold = confidence_threshold

        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None

        self._model = None
        self._device = "cpu"
        self._model_available = False
        self._model_status = "Model Not Loaded"
        self._class_names: dict[int, str] = {}

        self._latest_detections: List[DetectionBox] = []
        self._fire_confidence = 0.0
        self._smoke_confidence = 0.0
        self._latest_frame_id: Optional[int] = None
        self._latest_latency_ms: Optional[float] = None
        self._latest_timestamp: Optional[str] = None
        self._latest_annotated_jpeg: Optional[bytes] = None
        self._inference_timestamps: Deque[float] = deque(maxlen=30)

        self._last_processed_key: Optional[Tuple[str, int]] = None

    def load_model(self) -> Tuple[bool, str]:
        if not self._model_path.exists():
            with self._lock:
                self._model = None
                self._model_available = False
                self._model_status = f"Model Not Loaded ({self._model_path.name} missing)"
            return False, self._model_status

        try:
            import torch
            from ultralytics import YOLO

            device = "cuda" if torch.cuda.is_available() else "cpu"
            model = YOLO(str(self._model_path))
            names = model.names if isinstance(model.names, dict) else {
                i: str(n) for i, n in enumerate(model.names)
            }
            with self._lock:
                self._model = model
                self._device = device
                self._class_names = {int(k): str(v) for k, v in names.items()}
                self._model_available = True
                self._model_status = f"Loaded ({device.upper()}, classes: {list(self._class_names.values())})"
            return True, self._model_status
        except Exception as exc:
            with self._lock:
                self._model = None
                self._model_available = False
                self._model_status = f"Model Load Failed: {exc}"
            return False, self._model_status

    def set_confidence_threshold(self, threshold: float) -> None:
        with self._lock:
            self._confidence_threshold = threshold

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run_loop, name="yolo-inference", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=3.0)

    def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            packet = self._serial_service.get_latest_frame()
            if packet is None:
                time.sleep(0.05)
                continue

            key = (packet.source_mode, packet.frame_id)
            if key == self._last_processed_key:
                time.sleep(0.02)
                continue

            self._last_processed_key = key
            self._process_packet(packet)

    def _process_packet(self, packet: FramePacket) -> None:
        with self._lock:
            model = self._model
            model_available = self._model_available
            conf_thresh = self._confidence_threshold
            device = self._device
            class_names = dict(self._class_names)

        if not model_available or model is None:
            # Pass through original camera frame without fabricating detections
            with self._lock:
                self._latest_detections = []
                self._fire_confidence = 0.0
                self._smoke_confidence = 0.0
                self._latest_frame_id = packet.frame_id
                self._latest_latency_ms = None
                self._latest_timestamp = packet.host_timestamp
                self._latest_annotated_jpeg = packet.jpeg_bytes
            return

        t0 = time.perf_counter()
        results = model.predict(
            source=packet.image_bgr,
            conf=conf_thresh,
            device=device,
            verbose=False,
        )
        latency_ms = (time.perf_counter() - t0) * 1000.0

        detections: List[DetectionBox] = []
        fire_conf = 0.0
        smoke_conf = 0.0
        annotated = packet.image_bgr.copy()

        if results:
            boxes = results[0].boxes
            if boxes is not None:
                for box in boxes:
                    cls_id = int(box.cls.item())
                    conf = float(box.conf.item())
                    x1, y1, x2, y2 = [float(v) for v in box.xyxy[0].tolist()]
                    label = class_names.get(cls_id, f"class_{cls_id}")
                    category = classify_label(label)

                    if category == "fire":
                        fire_conf = max(fire_conf, conf)
                        color = (0, 60, 255)
                    elif category == "smoke":
                        smoke_conf = max(smoke_conf, conf)
                        color = (0, 200, 255)
                    else:
                        color = (200, 200, 200)

                    detections.append(
                        DetectionBox(
                            label=label,
                            category=category,
                            confidence=round(conf, 4),
                            bbox=[round(x1, 1), round(y1, 1), round(x2, 1), round(y2, 1)],
                        )
                    )

                    p1 = (int(x1), int(y1))
                    p2 = (int(x2), int(y2))
                    cv2.rectangle(annotated, p1, p2, color, 2)
                    text = f"{label} {conf:.2f}"
                    cv2.putText(
                        annotated,
                        text,
                        (p1[0], max(14, p1[1] - 6)),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.45,
                        color,
                        1,
                    )

        ok, enc = cv2.imencode(".jpg", annotated, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
        jpeg_out = enc.tobytes() if ok else packet.jpeg_bytes

        now_mono = time.monotonic()
        with self._lock:
            self._latest_detections = detections
            self._fire_confidence = round(fire_conf, 4)
            self._smoke_confidence = round(smoke_conf, 4)
            self._latest_frame_id = packet.frame_id
            self._latest_latency_ms = round(latency_ms, 2)
            self._latest_timestamp = packet.host_timestamp
            self._latest_annotated_jpeg = jpeg_out
            self._inference_timestamps.append(now_mono)

    def get_latest_detections(self) -> dict:
        cam_ok = self._serial_service.get_status()["camera_available"]
        with self._lock:
            if not cam_ok:
                return {
                    "model_available": self._model_available,
                    "model_status": self._model_status,
                    "detections": [],
                    "fire_confidence": 0.0,
                    "smoke_confidence": 0.0,
                    "frame_id": None,
                    "inference_latency_ms": None,
                    "inference_fps": 0.0,
                    "timestamp": None,
                }
            fps = 0.0
            if len(self._inference_timestamps) >= 2:
                span = self._inference_timestamps[-1] - self._inference_timestamps[0]
                if span > 0:
                    fps = (len(self._inference_timestamps) - 1) / span
            return {
                "model_available": self._model_available,
                "model_status": self._model_status,
                "detections": list(self._latest_detections),
                "fire_confidence": self._fire_confidence,
                "smoke_confidence": self._smoke_confidence,
                "frame_id": self._latest_frame_id,
                "inference_latency_ms": self._latest_latency_ms,
                "inference_fps": round(fps, 2),
                "timestamp": self._latest_timestamp,
            }

    def get_latest_jpeg(self) -> Optional[bytes]:
        if not self._serial_service.get_status()["camera_available"]:
            return None
        with self._lock:
            if self._latest_annotated_jpeg is not None:
                return self._latest_annotated_jpeg
        pkt = self._serial_service.get_latest_frame()
        return pkt.jpeg_bytes if pkt else None
