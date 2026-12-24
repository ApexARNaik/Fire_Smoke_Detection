import sys
import time
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.database.db import Database  # noqa: E402
from app.services import alarm_service as alarm_mod  # noqa: E402
from app.services.alarm_service import AlarmService  # noqa: E402
from app.services.fusion_service import FusionService  # noqa: E402
from app.services.serial_service import (  # noqa: E402
    SerialAcquisitionService,
    state_to_led_command,
    state_to_led_label,
)


def _make_frame_response(frame_id: int = 1, mq2_raw: int = 420) -> bytes:
    img = np.zeros((120, 160, 3), dtype=np.uint8)
    ok, enc = cv2.imencode(".jpg", img)
    assert ok
    jpeg = enc.tobytes()
    header = f"FRAME,{frame_id},{len(jpeg)},{mq2_raw},1000\n".encode("ascii")
    return header + jpeg


class _FakeSerialPort:
    def __init__(self, responses: list[bytes]):
        self.is_open = True
        self.writes: list[bytes] = []
        self._rx = bytearray()
        self._responses = list(responses)

    def write(self, data: bytes) -> int:
        self.writes.append(data)
        if data == b"C" and self._responses:
            self._rx.extend(self._responses.pop(0))
        return len(data)

    def flush(self) -> None:
        pass

    def read(self, n: int) -> bytes:
        if not self._rx:
            return b""
        take = min(n, len(self._rx))
        chunk = bytes(self._rx[:take])
        del self._rx[:take]
        return chunk

    def reset_input_buffer(self) -> None:
        self._rx.clear()

    def close(self) -> None:
        self.is_open = False


def test_state_to_led_command_mapping():
    assert state_to_led_command("NORMAL") == b"G"
    assert state_to_led_command("SUSPECT") == b"Y"
    assert state_to_led_command("ALARM") == b"R"
    assert state_to_led_command("FAULT") == b"F"
    assert state_to_led_label("NORMAL") == "GREEN (G)"
    assert state_to_led_label("ALARM") == "RED (R)"


def test_serial_command_ordering_isolation_and_heartbeat():
    svc = SerialAcquisitionService(simulation_mode=False)
    svc._capture_interval_s = 0.0
    svc._led_heartbeat_interval_s = 0.05
    fake_ser = _FakeSerialPort([
        _make_frame_response(1, 410),
        _make_frame_response(2, 415),
        _make_frame_response(3, 420),
    ])
    svc._serial = fake_ser
    svc._connected = True

    svc.set_desired_led_state("NORMAL")
    svc._step_hardware()
    # First transaction: 'G' sent strictly before 'C', never mid-JPEG
    assert fake_ser.writes == [b"G", b"C"]

    # Immediate second step without state change or heartbeat elapsed -> only 'C'
    svc._step_hardware()
    assert fake_ser.writes == [b"G", b"C", b"C"]

    # Wait past heartbeat interval -> 'G' heartbeat resent before 'C'
    time.sleep(0.06)
    svc._step_hardware()
    assert fake_ser.writes == [b"G", b"C", b"C", b"G", b"C"]

    status = svc.get_status()
    assert status["commanded_led_state"] == "GREEN (G)"
    assert status["commanded_led_char"] == "G"
    assert status["led_hardware_verified"] is False


def test_simulation_mode_isolates_led_and_alarm():
    svc = SerialAcquisitionService(simulation_mode=True)
    svc.set_desired_led_state("ALARM")
    status = svc.get_status()
    assert status["commanded_led_state"] == "NONE (Simulation Mode)"
    assert status["commanded_led_char"] is None

    alarm = AlarmService(enabled=True, allow_in_simulation=False, repeat_interval_s=0.05)
    alarm.update_alarm_state(alarm_active=True, simulation_active=True)
    st = alarm.get_status()
    assert st["simulation_suppressed"] is True
    assert st["audible_active"] is False


def test_alarm_activation_repetition_stopping_and_error_handling(monkeypatch):
    calls: list[tuple] = []

    class _MockWinsound:
        SND_ALIAS = 1
        SND_ASYNC = 2
        SND_PURGE = 4

        @staticmethod
        def PlaySound(sound, flags):
            calls.append((sound, flags))

    monkeypatch.setattr(alarm_mod, "winsound", _MockWinsound)

    alarm = AlarmService(enabled=True, allow_in_simulation=False, repeat_interval_s=0.05)
    alarm.start()
    try:
        alarm.update_alarm_state(alarm_active=True, simulation_active=False)
        time.sleep(0.38)
        play_calls = [c for c in calls if c[0] is not None]
        assert len(play_calls) >= 2
        assert alarm.get_status()["audible_active"] is True

        # Clear alarm -> stops playback via SND_PURGE (sound=None)
        alarm.update_alarm_state(alarm_active=False, simulation_active=False)
        assert any(c[0] is None and (c[1] & _MockWinsound.SND_PURGE) for c in calls)
        assert alarm.get_status()["audible_active"] is False
    finally:
        alarm.stop()

    # Audio error handling
    class _FailingWinsound:
        SND_ALIAS = 1
        SND_ASYNC = 2
        SND_PURGE = 4

        @staticmethod
        def PlaySound(sound, flags):
            raise RuntimeError("No audio device")

    monkeypatch.setattr(alarm_mod, "winsound", _FailingWinsound)
    err_alarm = AlarmService(enabled=True)
    ok, msg = err_alarm.trigger_test_alarm()
    assert ok is False
    assert "No audio device" in msg
    assert err_alarm.get_status()["last_error"] == "No audio device"


def test_manual_test_alarm_not_cancelled_during_normal_operation(monkeypatch):
    calls: list[tuple] = []

    class _MockWinsound:
        SND_ALIAS = 1
        SND_ASYNC = 2
        SND_PURGE = 4

        @staticmethod
        def PlaySound(sound, flags):
            calls.append((sound, flags))

    monkeypatch.setattr(alarm_mod, "winsound", _MockWinsound)
    alarm = AlarmService(enabled=True, test_duration_s=0.4)
    ok, _ = alarm.trigger_test_alarm()
    assert ok is True
    # Continuous fusion worker calling update_alarm_state(False) must NOT purge active test sound
    alarm.update_alarm_state(alarm_active=False, simulation_active=False)
    assert not any(c[0] is None for c in calls)
    assert alarm.get_status()["audible_active"] is True


def test_periodic_capture_interval_and_independent_led_heartbeat():
    svc = SerialAcquisitionService(capture_interval_s=10.0, simulation_mode=False)
    svc._led_heartbeat_interval_s = 0.04
    fake_ser = _FakeSerialPort([_make_frame_response(1, 410)])
    svc._serial = fake_ser
    svc._connected = True

    svc.set_desired_led_state("NORMAL")
    svc._step_hardware()
    assert fake_ser.writes == [b"G", b"C"]

    # Next step within 10s interval must NOT issue another 'C', but MUST send LED heartbeat after 0.04s
    time.sleep(0.05)
    svc._step_hardware()
    assert fake_ser.writes == [b"G", b"C", b"G"]


def test_alarm_preserved_through_fault_transition(tmp_path: Path, monkeypatch):
    class _MockWinsound:
        SND_ALIAS = 1
        SND_ASYNC = 2
        SND_PURGE = 4

        @staticmethod
        def PlaySound(sound, flags):
            pass

    monkeypatch.setattr(alarm_mod, "winsound", _MockWinsound)

    db = Database(tmp_path / "alarm_fault.db", tmp_path / "snapshots")
    serial_svc = SerialAcquisitionService(simulation_mode=False)
    alarm_svc = AlarmService(enabled=True, allow_in_simulation=False, repeat_interval_s=0.05)
    fusion = FusionService(db=db, fire_alarm_confidence=0.65, persistence_seconds=0.02)

    class _StubSensor:
        def __init__(self, stale=False):
            self.stale = stale

        def get_latest_snapshot(self):
            return {
                "stale": self.stale,
                "calibrated": True,
                "anomaly": True,
                "mq2_raw": 840,
                "frame_id": 10,
            }

    class _StubInf:
        def __init__(self):
            self.seq = 0

        def get_latest_detections(self):
            self.seq += 1
            return {
                "model_available": True,
                "model_status": "Loaded",
                "fire_confidence": 0.9,
                "inference_seq": self.seq,
            }

        def get_latest_jpeg(self):
            return b"jpg"

    sensor_stub = _StubSensor(stale=False)
    inf_stub = _StubInf()
    serial_svc._connected = True
    serial_svc._camera_available = True
    serial_svc._latest_frame = type("F", (), {"received_monotonic": time.monotonic(), "host_timestamp": "t"})()

    fusion.attach_services(
        serial_service=serial_svc,
        sensor_service=sensor_stub,
        inference_service=inf_stub,
        alarm_service=alarm_svc,
    )

    fusion.evaluate_from_services()
    time.sleep(0.03)
    res_alarm = fusion.evaluate_from_services()
    assert res_alarm.alarm_status == "ALARM"

    # Introduce sensor fault while camera still sees fire -> ALARM preserved and LED stays RED
    sensor_stub.stale = True
    res_fault = fusion.evaluate_from_services()
    assert res_fault.device_health == "FAULT"
    assert res_fault.alarm_status == "ALARM"
    assert serial_svc._desired_led_cmd == b"R"
