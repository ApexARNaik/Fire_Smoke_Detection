import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.database.db import Database  # noqa: E402
from app.services.fusion_service import FusionService  # noqa: E402


def _make_fusion(tmp_path: Path, persistence_s: float = 0.05) -> tuple[FusionService, Database]:
    db = Database(tmp_path / "events.db", tmp_path / "snapshots")
    fusion = FusionService(db=db, fire_alarm_confidence=0.65, persistence_seconds=persistence_s)
    return fusion, db


def test_uncalibrated_sensor_cannot_confirm_normal(tmp_path: Path):
    fusion, _ = _make_fusion(tmp_path)
    res = fusion.evaluate(
        camera_available=True,
        serial_connected=True,
        simulation_active=False,
        sensor_stale=False,
        sensor_calibrated=False,
        model_available=True,
        fire_confidence=0.0,
        mq2_anomaly=False,
        mq2_raw=450,
        frame_id=1,
        latest_jpeg=None,
        inference_seq=1,
    )
    assert res.detection_state == "FAULT"
    assert res.device_health == "DEGRADED"
    assert "uncalibrated" in res.state_reason.lower()


def test_missing_model_behaviour(tmp_path: Path):
    fusion, _ = _make_fusion(tmp_path)
    res = fusion.evaluate(
        camera_available=True,
        serial_connected=True,
        simulation_active=False,
        sensor_stale=False,
        sensor_calibrated=True,
        model_available=False,
        model_status="Model Not Loaded (fire_smoke.pt missing)",
        fire_confidence=0.9,  # ignored when model_available is False
        mq2_anomaly=False,
        mq2_raw=420,
        frame_id=1,
        latest_jpeg=None,
    )
    assert res.device_health == "DEGRADED"
    assert res.detection_state == "FAULT"
    assert res.alarm_status == "NONE"

    # Gas-only anomaly still triggers SUSPECT even when model is missing
    res_gas = fusion.evaluate(
        camera_available=True,
        serial_connected=True,
        simulation_active=False,
        sensor_stale=False,
        sensor_calibrated=True,
        model_available=False,
        model_status="Model Not Loaded (fire_smoke.pt missing)",
        fire_confidence=0.0,
        mq2_anomaly=True,
        mq2_raw=820,
        frame_id=2,
        latest_jpeg=None,
    )
    assert res_gas.detection_state == "SUSPECT"
    assert res_gas.alarm_status == "SUSPECT"


def test_persistence_requires_fresh_inference_and_alarm_logging(tmp_path: Path):
    fusion, db = _make_fusion(tmp_path, persistence_s=0.05)

    # 1. NORMAL
    r1 = fusion.evaluate(
        camera_available=True,
        serial_connected=True,
        simulation_active=False,
        sensor_stale=False,
        sensor_calibrated=True,
        model_available=True,
        fire_confidence=0.0,
        mq2_anomaly=False,
        mq2_raw=420,
        frame_id=1,
        latest_jpeg=None,
        inference_seq=1,
    )
    assert r1.detection_state == "NORMAL"

    # 2. Gas-only SUSPECT
    r2 = fusion.evaluate(
        camera_available=True,
        serial_connected=True,
        simulation_active=False,
        sensor_stale=False,
        sensor_calibrated=True,
        model_available=True,
        fire_confidence=0.0,
        mq2_anomaly=True,
        mq2_raw=820,
        frame_id=2,
        latest_jpeg=None,
        inference_seq=2,
    )
    assert r2.detection_state == "SUSPECT"
    assert r2.alarm_status == "SUSPECT"

    # 3. Single frame high-confidence fire -> SUSPECT (not ALARM yet)
    r_single = fusion.evaluate(
        camera_available=True,
        serial_connected=True,
        simulation_active=False,
        sensor_stale=False,
        sensor_calibrated=True,
        model_available=True,
        fire_confidence=0.82,
        mq2_anomaly=True,
        mq2_raw=830,
        frame_id=3,
        latest_jpeg=b"fakejpeg",
        inference_seq=3,
    )
    assert r_single.detection_state == "SUSPECT"

    # Repeating the SAME inference_seq after persistence_s must NOT escalate to ALARM
    time.sleep(0.08)
    r_frozen = fusion.evaluate(
        camera_available=True,
        serial_connected=True,
        simulation_active=False,
        sensor_stale=False,
        sensor_calibrated=True,
        model_available=True,
        fire_confidence=0.82,
        mq2_anomaly=True,
        mq2_raw=830,
        frame_id=3,
        latest_jpeg=b"fakejpeg",
        inference_seq=3,
    )
    assert r_frozen.detection_state == "SUSPECT"

    # Fresh inference_seq after persistence_s escalates to ALARM with MQ-2 corroboration
    r3 = fusion.evaluate(
        camera_available=True,
        serial_connected=True,
        simulation_active=False,
        sensor_stale=False,
        sensor_calibrated=True,
        model_available=True,
        fire_confidence=0.85,
        mq2_anomaly=True,
        mq2_raw=840,
        frame_id=4,
        latest_jpeg=b"fakejpeg",
        inference_seq=4,
    )
    assert r3.detection_state == "ALARM"
    assert r3.alarm_status == "ALARM"
    assert "corroborated" in r3.alarm_reason.lower()

    # 4. Sensor fault does NOT silently hide an active visual fire alarm
    r4 = fusion.evaluate(
        camera_available=True,
        serial_connected=True,
        simulation_active=False,
        sensor_stale=True,
        sensor_calibrated=True,
        model_available=True,
        fire_confidence=0.85,
        mq2_anomaly=True,
        mq2_raw=840,
        frame_id=5,
        latest_jpeg=b"fakejpeg",
        inference_seq=5,
    )
    assert r4.device_health == "FAULT"
    assert r4.alarm_status == "ALARM"
    assert r4.detection_state == "ALARM"

    # 5. Camera & serial disconnect STILL preserves confirmed active alarm until acknowledged
    r5 = fusion.evaluate(
        camera_available=False,
        serial_connected=False,
        simulation_active=False,
        sensor_stale=True,
        sensor_calibrated=True,
        model_available=True,
        fire_confidence=0.0,
        mq2_anomaly=False,
        mq2_raw=None,
        frame_id=None,
        latest_jpeg=None,
        inference_seq=5,
    )
    assert r5.device_health == "FAULT"
    assert r5.alarm_status == "ALARM"
    assert r5.detection_state == "ALARM"

    # 6. Explicit acknowledgement clears the confirmed alarm
    ok_ack, _ = fusion.acknowledge_alarm()
    assert ok_ack is True
    assert fusion.get_latest_evaluation().alarm_status == "NONE"

    # 7. Inference runtime failure reports DEGRADED/FAULT, never NORMAL
    r_inf_fail = fusion.evaluate(
        camera_available=True,
        serial_connected=True,
        simulation_active=False,
        sensor_stale=False,
        sensor_calibrated=True,
        model_available=True,
        inference_valid=False,
        inference_failure_reason="Inference runtime error: boom",
        fire_confidence=0.0,
        mq2_anomaly=False,
        mq2_raw=420,
        frame_id=6,
        latest_jpeg=None,
        inference_seq=5,
    )
    assert r_inf_fail.device_health == "DEGRADED"
    assert r_inf_fail.detection_state == "FAULT"

    events, total = db.get_events()
    assert total >= 3
    assert any(e["new_state"] == "ALARM" and e["snapshot_path"] is not None for e in events)


def test_independent_fusion_worker_without_polling(tmp_path: Path):
    db = Database(tmp_path / "worker.db", tmp_path / "snapshots")
    fusion = FusionService(db=db, fire_alarm_confidence=0.65, persistence_seconds=0.02, poll_interval_s=0.02)

    class _StubSerial:
        def get_status(self):
            return {
                "camera_available": True,
                "serial_connected": True,
                "simulation_active": False,
            }

        def set_desired_led_state(self, state):
            pass

    class _StubSensor:
        def get_latest_snapshot(self):
            return {
                "stale": False,
                "calibrated": True,
                "anomaly": True,
                "mq2_raw": 850,
                "frame_id": 9,
            }

    class _StubInference:
        def __init__(self):
            self.seq = 0

        def get_latest_detections(self):
            self.seq += 1
            return {
                "model_available": True,
                "model_status": "Loaded",
                "fire_confidence": 0.88,
                "inference_seq": self.seq,
            }

        def get_latest_jpeg(self):
            return b"jpegdata"

    fusion.attach_services(
        serial_service=_StubSerial(),
        sensor_service=_StubSensor(),
        inference_service=_StubInference(),
    )
    fusion.start()
    try:
        time.sleep(0.15)
    finally:
        fusion.stop()

    latest = fusion.get_latest_evaluation()
    assert latest.detection_state == "ALARM"
    events, total = db.get_events()
    assert total >= 1
    assert any(e["event_type"] == "ALARM_TRIGGERED" for e in events)
