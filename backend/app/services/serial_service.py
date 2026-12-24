import math
import threading
import time
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable, Deque, Optional, List

import cv2
import numpy as np
import serial
import serial.tools.list_ports

from app.schemas.models import SerialPortInfo
from app.services.serial_protocol import (
    SerialProtocolError,
    read_frame_packet,
    resync_serial_stream,
)


LED_COMMAND_MAP: dict[str, bytes] = {
    "NORMAL": b"G",
    "SUSPECT": b"Y",
    "ALARM": b"R",
    "FAULT": b"F",
}

LED_LABEL_MAP: dict[str, str] = {
    "NORMAL": "GREEN (G)",
    "SUSPECT": "YELLOW (Y)",
    "ALARM": "RED (R)",
    "FAULT": "YELLOW BLINK (F)",
}


def state_to_led_command(state: str) -> bytes:
    """Map a detection state to its single-byte ESP32 LED command."""
    return LED_COMMAND_MAP.get(state.upper(), b"F")


def state_to_led_label(state: str) -> str:
    """Return a human-readable commanded LED label for a detection state."""
    return LED_LABEL_MAP.get(state.upper(), "YELLOW BLINK (F)")


@dataclass
class FramePacket:
    frame_id: int
    jpeg_bytes: bytes
    image_bgr: np.ndarray
    mq2_raw: int
    uptime_ms: int
    host_timestamp: str
    received_monotonic: float
    source_mode: str  # "hardware" | "simulation"
    temperature_c: Optional[float] = None
    humidity_pct: Optional[float] = None
    dht_valid: bool = False
    dht_age_ms: Optional[int] = None


class SerialAcquisitionService:
    """
    Dedicated serial acquisition service owning the single COM port.
    Acquires one still image per `capture_interval_s` (default 1.0s) using
    monotonic scheduling without burst catch-up, while maintaining an
    independent ~1.0s LED heartbeat between camera transactions.
    """

    def __init__(
        self,
        port: str = "COM9",
        baudrate: int = 921600,
        timeout_s: float = 2.0,
        capture_interval_s: float = 1.0,
        simulation_mode: bool = False,
        on_frame_callback: Optional[Callable[[FramePacket], None]] = None,
    ) -> None:
        self._port = port
        self._baudrate = baudrate
        self._timeout_s = timeout_s
        self._capture_interval_s = max(0.2, float(capture_interval_s))
        self._simulation_mode = simulation_mode
        self._on_frame_callback = on_frame_callback

        self._serial: Optional[serial.Serial] = None
        self._port_lock = threading.Lock()
        self._data_lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None

        self._connected = False
        self._camera_available = False
        self._last_error: Optional[str] = None

        self._latest_frame: Optional[FramePacket] = None
        self._received_frames = 0
        self._dropped_frames = 0
        self._invalid_frames = 0
        self._duplicate_frames = 0
        self._device_resets = 0
        self._sync_errors = 0
        self._last_hw_frame_id: Optional[int] = None
        self._frame_timestamps: Deque[float] = deque(maxlen=30)

        # Monotonic scheduling for periodic still-image capture
        self._next_capture_monotonic: float = 0.0

        # LED command & heartbeat state (sole COM port owner serializes writes)
        self._led_heartbeat_interval_s = 1.0
        self._desired_led_state: str = "FAULT"
        self._desired_led_cmd: bytes = b"F"
        self._last_sent_led_cmd: Optional[bytes] = None
        self._last_sent_led_state: str = "NONE"
        self._last_led_sent_monotonic: float = 0.0
        self._last_led_command_at: Optional[str] = None

        # Simulation state
        self._sim_start_time = time.monotonic()
        self._sim_frame_id = 0

    def set_on_frame_callback(self, cb: Callable[[FramePacket], None]) -> None:
        self._on_frame_callback = cb

    def set_capture_interval(self, interval_s: float) -> None:
        with self._data_lock:
            self._capture_interval_s = max(0.2, float(interval_s))

    @staticmethod
    def list_ports() -> List[SerialPortInfo]:
        ports = []
        for p in serial.tools.list_ports.comports():
            ports.append(
                SerialPortInfo(
                    device=p.device,
                    description=p.description or "Unknown",
                    hwid=p.hwid or "",
                )
            )
        return ports

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run_loop, name="serial-acq", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=3.0)
        self.disconnect()

    def set_simulation_mode(self, enabled: bool) -> None:
        if enabled == self._simulation_mode:
            return
        self._simulation_mode = enabled
        if enabled:
            self.disconnect()
            with self._data_lock:
                self._last_error = None
                self._next_capture_monotonic = 0.0
        else:
            with self._data_lock:
                self._camera_available = False
                self._latest_frame = None
                self._frame_timestamps.clear()
                self._next_capture_monotonic = 0.0

    def is_simulation_active(self) -> bool:
        return self._simulation_mode

    def connect(self, port: Optional[str] = None, baudrate: Optional[int] = None) -> tuple[bool, str]:
        if port:
            self._port = port
        if baudrate:
            self._baudrate = baudrate

        if self._simulation_mode:
            return True, f"Simulation mode active (configured port {self._port} @ {self._baudrate})"

        with self._port_lock:
            self._close_serial_unlocked()
            try:
                ser = serial.Serial(
                    port=self._port,
                    baudrate=self._baudrate,
                    bytesize=serial.EIGHTBITS,
                    parity=serial.PARITY_NONE,
                    stopbits=serial.STOPBITS_ONE,
                    timeout=self._timeout_s,
                    xonxoff=False,
                    rtscts=False,
                    dsrdtr=False,
                )
                # Keep EN/IO0 stable and allow ESP32-CAM boot banner to settle
                ser.setDTR(False)
                ser.setRTS(False)
                time.sleep(0.5)
                ser.reset_input_buffer()
                ser.reset_output_buffer()
                self._serial = ser
                with self._data_lock:
                    self._connected = True
                    self._last_error = None
                    self._last_hw_frame_id = None
                    self._next_capture_monotonic = 0.0
                return True, f"Connected to {self._port} @ {self._baudrate} baud"
            except Exception as exc:
                with self._data_lock:
                    self._connected = False
                    self._camera_available = False
                    self._last_error = str(exc)
                return False, f"Failed to connect to {self._port}: {exc}"

    def set_desired_led_state(self, state: str) -> None:
        """Thread-safely queue the desired LED state for transmission between camera frames."""
        cmd = state_to_led_command(state)
        norm = state.upper() if state.upper() in LED_COMMAND_MAP else "FAULT"
        with self._data_lock:
            self._desired_led_state = norm
            self._desired_led_cmd = cmd

    def _flush_pending_led_command_unlocked(self, ser: serial.Serial) -> None:
        """
        Send LED state byte on change or once per heartbeat interval.
        Must be called ONLY while holding self._port_lock between camera transactions.
        """
        now_mono = time.monotonic()
        with self._data_lock:
            desired_cmd = self._desired_led_cmd
            desired_state = self._desired_led_state
            last_cmd = self._last_sent_led_cmd
            last_mono = self._last_led_sent_monotonic

        needs_send = (desired_cmd != last_cmd) or (
            (now_mono - last_mono) >= self._led_heartbeat_interval_s
        )
        if not needs_send:
            return

        ser.write(desired_cmd)
        ser.flush()
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._data_lock:
            self._last_sent_led_cmd = desired_cmd
            self._last_sent_led_state = state_to_led_label(desired_state)
            self._last_led_sent_monotonic = now_mono
            self._last_led_command_at = now_iso

    def disconnect(self) -> None:
        with self._port_lock:
            self._close_serial_unlocked()
        with self._data_lock:
            self._connected = False
            self._last_sent_led_cmd = None
            self._last_sent_led_state = "NONE"
            self._last_led_sent_monotonic = 0.0
            self._last_hw_frame_id = None
            if not self._simulation_mode:
                self._camera_available = False
                self._latest_frame = None
                self._frame_timestamps.clear()

    def _close_serial_unlocked(self) -> None:
        if self._serial is not None:
            try:
                if self._serial.is_open:
                    self._serial.close()
            except Exception:
                pass
            self._serial = None

    def get_latest_frame(self) -> Optional[FramePacket]:
        with self._data_lock:
            return self._latest_frame

    def get_status(self) -> dict:
        with self._data_lock:
            now_mono = time.monotonic()
            fps = 0.0
            if len(self._frame_timestamps) >= 2:
                span = self._frame_timestamps[-1] - self._frame_timestamps[0]
                if span > 0:
                    fps = (len(self._frame_timestamps) - 1) / span
            latest_ts = self._latest_frame.host_timestamp if self._latest_frame else None
            frame_age_s = (
                round(now_mono - self._latest_frame.received_monotonic, 2)
                if self._latest_frame
                else None
            )
            stale_limit = max(5.0, self._capture_interval_s * 3.0)
            if self._latest_frame and (now_mono - self._latest_frame.received_monotonic) > stale_limit:
                cam_ok = False
                image_stale = True
            else:
                cam_ok = self._camera_available
                image_stale = self._latest_frame is None

            return {
                "serial_connected": self._connected,
                "camera_available": cam_ok,
                "image_stale": image_stale,
                "frame_age_s": frame_age_s,
                "capture_interval_s": self._capture_interval_s,
                "simulation_active": self._simulation_mode,
                "port": self._port,
                "baudrate": self._baudrate,
                "camera_fps": round(fps, 2),
                "received_frames": self._received_frames,
                "dropped_frames": self._dropped_frames,
                "invalid_frames": self._invalid_frames,
                "duplicate_frames": self._duplicate_frames,
                "device_resets": self._device_resets,
                "sync_errors": self._sync_errors,
                "last_error": self._last_error,
                "latest_data_timestamp": latest_ts,
                "commanded_led_state": (
                    "NONE (Simulation Mode)"
                    if self._simulation_mode
                    else self._last_sent_led_state
                ),
                "commanded_led_char": (
                    None
                    if (self._simulation_mode or self._last_sent_led_cmd is None)
                    else self._last_sent_led_cmd.decode("ascii")
                ),
                "last_led_command_at": self._last_led_command_at,
                "led_hardware_verified": False,
            }

    def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            now_mono = time.monotonic()
            if self._simulation_mode:
                if now_mono >= self._next_capture_monotonic:
                    self._step_simulation()
                    self._next_capture_monotonic = time.monotonic() + self._capture_interval_s
                time.sleep(0.05)
                continue

            if not self._connected or self._serial is None:
                time.sleep(0.1)
                continue

            self._step_hardware()
            time.sleep(0.05)

    def _step_hardware(self) -> None:
        should_reconnect = False
        now_mono = time.monotonic()
        capture_due = now_mono >= self._next_capture_monotonic

        with self._port_lock:
            ser = self._serial
            if ser is None or not ser.is_open:
                with self._data_lock:
                    self._connected = False
                    self._camera_available = False
                return

            try:
                # Independent LED heartbeat & state command between camera transactions
                self._flush_pending_led_command_unlocked(ser)

                if not capture_due:
                    return

                # Request exactly one new image
                ser.write(b"C")
                ser.flush()

                kind, parsed = read_frame_packet(
                    read_byte_fn=lambda n: ser.read(n),
                    read_fn=lambda n: ser.read(n),
                )

                # Schedule next capture from completion time (no burst catch-up)
                self._next_capture_monotonic = time.monotonic() + self._capture_interval_s

                if kind == "ERR" or parsed is None:
                    with self._data_lock:
                        self._dropped_frames += 1
                        self._camera_available = False
                        self._last_error = "ESP32 reported ERR,CAMERA_CAPTURE"
                    return

                rx_mono = time.monotonic()
                now_iso = datetime.now(timezone.utc).isoformat()
                fid = parsed.header.frame_id

                with self._data_lock:
                    if self._last_hw_frame_id is not None:
                        if fid == self._last_hw_frame_id:
                            self._duplicate_frames += 1
                        elif fid < self._last_hw_frame_id:
                            self._device_resets += 1
                        elif fid > self._last_hw_frame_id + 1:
                            self._dropped_frames += (fid - self._last_hw_frame_id - 1)
                    self._last_hw_frame_id = fid

                packet = FramePacket(
                    frame_id=fid,
                    jpeg_bytes=parsed.jpeg_bytes,
                    image_bgr=parsed.image_bgr,
                    mq2_raw=parsed.header.mq2_raw,
                    uptime_ms=parsed.header.uptime_ms,
                    host_timestamp=now_iso,
                    received_monotonic=rx_mono,
                    source_mode="hardware",
                    temperature_c=parsed.header.temperature_c,
                    humidity_pct=parsed.header.humidity_pct,
                    dht_valid=parsed.header.dht_valid,
                    dht_age_ms=parsed.header.dht_age_ms,
                )
                with self._data_lock:
                    self._latest_frame = packet
                    self._received_frames += 1
                    self._camera_available = True
                    self._last_error = None
                    self._frame_timestamps.append(rx_mono)

                if self._on_frame_callback:
                    self._on_frame_callback(packet)

            except SerialProtocolError as exc:
                with self._data_lock:
                    self._invalid_frames += 1
                    self._sync_errors += 1
                    self._last_error = str(exc)
                # Bounded recovery: drain & ping-sync, do NOT flood 'C'
                try:
                    resync_serial_stream(
                        write_fn=lambda b: ser.write(b),
                        read_fn=lambda n: ser.read(n),
                        drain_fn=ser.reset_input_buffer,
                    )
                except Exception:
                    pass
                self._next_capture_monotonic = time.monotonic() + self._capture_interval_s
            except (serial.SerialException, OSError) as exc:
                with self._data_lock:
                    self._connected = False
                    self._camera_available = False
                    self._last_error = f"Serial connection lost: {exc}"
                self._close_serial_unlocked()
                should_reconnect = True

        # Reconnect outside _port_lock to avoid self-deadlock
        if should_reconnect:
            time.sleep(1.0)
            if not self._stop_event.is_set() and not self._simulation_mode:
                self.connect(self._port, self._baudrate)

    def _step_simulation(self) -> None:
        self._sim_frame_id += 1
        elapsed = time.monotonic() - self._sim_start_time
        uptime_ms = int(elapsed * 1000)

        img = np.zeros((120, 160, 3), dtype=np.uint8)
        img[:] = (28, 32, 38)

        cycle = elapsed % 25.0
        base_adc = 420 + int(18 * math.sin(elapsed * 0.7)) + int((self._sim_frame_id % 7) - 3)
        if 15.0 <= cycle <= 21.0:
            mq2_raw = min(4095, base_adc + 380 + int(40 * math.sin(elapsed * 3.0)))
            cv2.circle(img, (80, 72), 18, (0, 110, 255), -1)
            cv2.circle(img, (80, 68), 10, (0, 200, 255), -1)
        else:
            mq2_raw = max(0, min(4095, base_adc))

        cv2.putText(img, "SIMULATION", (6, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 200, 255), 1)
        cv2.putText(img, f"F:{self._sim_frame_id} ADC:{mq2_raw}", (6, 112), cv2.FONT_HERSHEY_SIMPLEX, 0.35, (180, 195, 210), 1)

        ok, enc = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
        if not ok:
            return

        now_mono = time.monotonic()
        now_iso = datetime.now(timezone.utc).isoformat()
        packet = FramePacket(
            frame_id=self._sim_frame_id,
            jpeg_bytes=enc.tobytes(),
            image_bgr=img,
            mq2_raw=mq2_raw,
            uptime_ms=uptime_ms,
            host_timestamp=now_iso,
            received_monotonic=now_mono,
            source_mode="simulation",
            temperature_c=round(28.5 + (8.0 if 15.0 <= cycle <= 21.0 else 0.0), 2),
            humidity_pct=48.0,
            dht_valid=True,
            dht_age_ms=500,
        )

        with self._data_lock:
            self._latest_frame = packet
            self._received_frames += 1
            self._camera_available = True
            self._last_error = None
            self._frame_timestamps.append(now_mono)

        if self._on_frame_callback:
            self._on_frame_callback(packet)
