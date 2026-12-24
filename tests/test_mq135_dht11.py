import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.database.db import Database  # noqa: E402
from app.services.fusion_service import FusionService  # noqa: E402
from app.services.sensor_service import SensorService  # noqa: E402


def test_mq135_saturation_rejects_baseline_calibration():
    svc = SensorService(gas_saturation_threshold=3950)
    for i in range(5):
        svc.record_reading(mq2_raw=4010, timestamp_iso="2026-12-24T00:00:00+00:00", frame_id=i)
    res = svc.establish_baseline()
    assert res.success is False
    assert res.calibrated is False
    assert "saturated" in res.message.lower()

    # Clean-air ~1500 ADC succeeds
    svc.clear_readings()
    for i in range(5):
        svc.record_reading(mq2_raw=1500, timestamp_iso="2026-12-24T00:00:01+00:00", frame_id=i + 10)
    ok_res = svc.establish_baseline()
    assert ok_res.success is True
    assert ok_res.calibrated is True
    assert ok_res.baseline == 1500.0


def test_dht11_staleness_temperature_anomaly_and_rate_of_rise():
    svc = SensorService(
        temp_threshold_c=45.0,
        temp_rate_of_rise_threshold_c_per_min=4.0,
        dht_stale_seconds=10.0,
    )
    t0 = time.monotonic() - 10.0
    svc.record_reading(
        mq2_raw=1500,
        timestamp_iso="2026-12-24T00:00:00+00:00",
        temperature_c=28.0,
        humidity_pct=50.0,
        dht_valid=True,
        dht_age_ms=500,
        monotonic_ts=t0,
    )
    # +2.0C over 10s = +12.0C/min (> 4.0C/min threshold)
    svc.record_reading(
        mq2_raw=1505,
        timestamp_iso="2026-12-24T00:00:10+00:00",
        temperature_c=30.0,
        humidity_pct=92.0,
        dht_valid=True,
        dht_age_ms=500,
        monotonic_ts=time.monotonic(),
    )
    snap = svc.get_latest_snapshot()
    assert snap["dht_valid"] is True
    assert snap["dht_stale"] is False
    assert snap["temp_rate_of_rise"] is not None
    assert snap["temp_rate_of_rise"] >= 4.0
    assert snap["temp_anomaly"] is True

    # Stale DHT11 reading (>10s age) invalidates temperature anomaly
    svc.record_reading(
        mq2_raw=1500,
        timestamp_iso="2026-12-24T00:00:25+00:00",
        temperature_c=50.0,
        humidity_pct=40.0,
        dht_valid=True,
        dht_age_ms=15000,
    )
    stale_snap = svc.get_latest_snapshot()
    assert stale_snap["dht_stale"] is True
    assert stale_snap["temperature_c"] is None
    assert stale_snap["temp_anomaly"] is False


def test_humidity_alone_never_triggers_fire_and_gas_temp_corroboration(tmp_path: Path):
    db = Database(tmp_path / "fusion3.db", tmp_path / "snapshots")
    fusion = FusionService(
        db=db,
        fire_alarm_confidence=0.65,
        persistence_seconds=0.04,
        corroborated_gas_temp_alarm_enabled=True,
    )

    # High humidity alone with no gas/temp/fire anomaly -> NORMAL
    r_hum = fusion.evaluate(
        camera_available=True,
        serial_connected=True,
        simulation_active=False,
        sensor_stale=False,
        sensor_calibrated=True,
        model_available=True,
        fire_confidence=0.0,
        mq2_anomaly=False,
        mq2_raw=1500,
        dht_valid=True,
        dht_stale=False,
        temperature_c=27.0,
        humidity_pct=96.0,
        temp_anomaly=False,
        frame_id=1,
        latest_jpeg=None,
        inference_seq=1,
    )
    assert r_hum.detection_state == "NORMAL"

    # Gas + Temperature anomalies together -> SUSPECT first, then ALARM after persistence_seconds
    r_susp = fusion.evaluate(
        camera_available=True,
        serial_connected=True,
        simulation_active=False,
        sensor_stale=False,
        sensor_calibrated=True,
        model_available=True,
        fire_confidence=0.0,
        mq2_anomaly=True,
        mq2_raw=3980,
        dht_valid=True,
        dht_stale=False,
        temperature_c=47.5,
        humidity_pct=35.0,
        temp_rate_of_rise=6.0,
        temp_anomaly=True,
        frame_id=2,
        latest_jpeg=b"jpg",
        inference_seq=2,
    )
    assert r_susp.detection_state == "SUSPECT"

    time.sleep(0.06)
    r_alarm = fusion.evaluate(
        camera_available=True,
        serial_connected=True,
        simulation_active=False,
        sensor_stale=False,
        sensor_calibrated=True,
        model_available=True,
        fire_confidence=0.0,
        mq2_anomaly=True,
        mq2_raw=4000,
        dht_valid=True,
        dht_stale=False,
        temperature_c=48.0,
        humidity_pct=34.0,
        temp_rate_of_rise=6.5,
        temp_anomaly=True,
        frame_id=3,
        latest_jpeg=b"jpg",
        inference_seq=3,
    )
    assert r_alarm.detection_state == "ALARM"
    assert r_alarm.alarm_status == "ALARM"

    events, _ = db.get_events()
    assert any(
        e["new_state"] == "ALARM" and e["temperature_c"] == 48.0 and e["humidity_pct"] == 34.0
        for e in events
    )


def test_missing_dht11_reports_degraded_without_blocking_visual_fire_alarm(tmp_path: Path):
    db = Database(tmp_path / "missing_dht.db", tmp_path / "snapshots")
    fusion = FusionService(db=db, fire_alarm_confidence=0.65, persistence_seconds=0.04)

    r1 = fusion.evaluate(
        camera_available=True,
        serial_connected=True,
        simulation_active=False,
        sensor_stale=False,
        sensor_calibrated=True,
        model_available=True,
        fire_confidence=0.85,
        mq2_anomaly=False,
        mq2_raw=1500,
        dht_valid=False,
        dht_stale=True,
        temperature_c=None,
        humidity_pct=None,
        temp_anomaly=False,
        frame_id=1,
        latest_jpeg=b"jpg",
        inference_seq=1,
    )
    assert r1.device_health == "DEGRADED"
    assert r1.detection_state == "SUSPECT"

    time.sleep(0.06)
    r2 = fusion.evaluate(
        camera_available=True,
        serial_connected=True,
        simulation_active=False,
        sensor_stale=False,
        sensor_calibrated=True,
        model_available=True,
        fire_confidence=0.88,
        mq2_anomaly=False,
        mq2_raw=1500,
        dht_valid=False,
        dht_stale=True,
        temperature_c=None,
        humidity_pct=None,
        temp_anomaly=False,
        frame_id=2,
        latest_jpeg=b"jpg",
        inference_seq=2,
    )
    assert r2.detection_state == "ALARM"
    assert r2.alarm_status == "ALARM"
