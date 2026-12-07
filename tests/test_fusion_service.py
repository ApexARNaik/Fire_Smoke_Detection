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
        smoke_confidence=0.0,
        mq2_anomaly=False,
        mq2_raw=450,
        frame_id=1,
        latest_jpeg=None,
    )
    assert res.detection_state == "FAULT"
    assert res.device_health == "DEGRADED"
    assert "uncalibrated" in res.state_reason.lower()


def test_normal_suspect_alarm_transitions_and_fault_preserves_alarm(tmp_path: Path):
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
        smoke_confidence=0.0,
        mq2_anomaly=False,
        mq2_raw=420,
        frame_id=1,
        latest_jpeg=None,
    )
    assert r1.detection_state == "NORMAL"
    assert r1.alarm_status == "NONE"

    # 2. SUSPECT on MQ-2 anomaly without visual evidence
    r2 = fusion.evaluate(
        camera_available=True,
        serial_connected=True,
        simulation_active=False,
        sensor_stale=False,
        sensor_calibrated=True,
        model_available=True,
        fire_confidence=0.0,
        smoke_confidence=0.0,
        mq2_anomaly=True,
        mq2_raw=820,
        frame_id=2,
        latest_jpeg=None,
    )
    assert r2.detection_state == "SUSPECT"
    assert r2.alarm_status == "SUSPECT"

    # 3. Persistent high-confidence fire -> ALARM (with snapshot)
    fusion.evaluate(
        camera_available=True,
        serial_connected=True,
        simulation_active=False,
        sensor_stale=False,
        sensor_calibrated=True,
        model_available=True,
        fire_confidence=0.82,
        smoke_confidence=0.0,
        mq2_anomaly=True,
        mq2_raw=830,
        frame_id=3,
        latest_jpeg=b"fakejpeg",
    )
    time.sleep(0.06)
    r3 = fusion.evaluate(
        camera_available=True,
        serial_connected=True,
        simulation_active=False,
        sensor_stale=False,
        sensor_calibrated=True,
        model_available=True,
        fire_confidence=0.85,
        smoke_confidence=0.0,
        mq2_anomaly=True,
        mq2_raw=840,
        frame_id=4,
        latest_jpeg=b"fakejpeg",
    )
    assert r3.detection_state == "ALARM"
    assert r3.alarm_status == "ALARM"

    # 4. Device fault does NOT silently hide an active alarm
    r4 = fusion.evaluate(
        camera_available=False,
        serial_connected=False,
        simulation_active=False,
        sensor_stale=True,
        sensor_calibrated=True,
        model_available=True,
        fire_confidence=0.85,
        smoke_confidence=0.0,
        mq2_anomaly=True,
        mq2_raw=840,
        frame_id=4,
        latest_jpeg=b"fakejpeg",
    )
    assert r4.device_health == "FAULT"
    assert r4.alarm_status == "ALARM"
    assert r4.detection_state == "ALARM"

    events, total = db.get_events()
    assert total >= 3
    assert any(e["new_state"] == "ALARM" and e["snapshot_path"] is not None for e in events)
