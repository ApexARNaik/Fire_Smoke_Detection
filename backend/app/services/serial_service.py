import math
import threading
import time
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable, Deque, List, Optional

import cv2
import numpy as np
import serial
import serial.tools.list_ports

from app.schemas.models import SerialPortInfo
from app.services.serial_protocol import (
    SerialProtocolError,
    read_frame_packet,
)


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


class SerialAcquisitionService:
    """
    Dedicated serial acquisition service owning the single COM port.
    Runs its own acquisition thread independent of AI inference and HTTP handlers.
    """

    def __init__(
        self,
        port: str = "COM9",
        baudrate: int = 921600,
        timeout_s: float = 2.0,
        simulation_mode: bool = False,
        on_frame_callback: Optional[Callable[[FramePacket], None]] = None,
    ) -> None:
        self._port = port
        self._baudrate = baudrate
        self._timeout_s = timeout_s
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
        self._frame_timestamps: Deque[float] = deque(maxlen=30)

        # Simulation state
        self._sim_start_time = time.monotonic()
        self._sim_frame_id = 0

    def set_on_frame_callback(self, cb: Callable[[FramePacket], None]) -> None:
        self._on_frame_callback = cb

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
        else:
            with self._data_lock:
                self._camera_available = False
                self._latest_frame = None
                self._frame_timestamps.clear()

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
                # Handle ESP32 reset when serial port opens
                ser.setDTR(False)
                ser.setRTS(False)
                time.sleep(0.5)
                ser.reset_input_buffer()
                ser.reset_output_buffer()
                self._serial = ser
                with self._data_lock:
                    self._connected = True
                    self._last_error = None
                return True, f"Connected to {self._port} @ {self._baudrate} baud"
            except Exception as exc:
                with self._data_lock:
                    self._connected = False
                    self._camera_available = False
                    self._last_error = str(exc)
                return False, f"Failed to connect to {self._port}: {exc}"

    def disconnect(self) -> None:
        with self._port_lock:
            self._close_serial_unlocked()
        with self._data_lock:
            self._connected = False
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
            fps = 0.0
            if len(self._frame_timestamps) >= 2:
                span = self._frame_timestamps[-1] - self._frame_timestamps[0]
                if span > 0:
                    fps = (len(self._frame_timestamps) - 1) / span
            # Consider camera stale if no frame in last 5 seconds
            latest_ts = self._latest_frame.host_timestamp if self._latest_frame else None
            if self._latest_frame and (time.monotonic() - self._latest_frame.received_monotonic) > 5.0:
                cam_ok = False
            else:
                cam_ok = self._camera_available

            return {
                "serial_connected": self._connected,
                "camera_available": cam_ok,
                "simulation_active": self._simulation_mode,
                "port": self._port,
                "baudrate": self._baudrate,
                "camera_fps": round(fps, 2),
                "received_frames": self._received_frames,
                "dropped_frames": self._dropped_frames,
                "invalid_frames": self._invalid_frames,
                "last_error": self._last_error,
                "latest_data_timestamp": latest_ts,
            }

    def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            if self._simulation_mode:
                self._step_simulation()
                time.sleep(0.1)  # ~10 FPS simulation
                continue

            if not self._connected or self._serial is None:
                time.sleep(0.25)
                continue

            self._step_hardware()

    def _step_hardware(self) -> None:
        should_reconnect = False
        with self._port_lock:
            ser = self._serial
            if ser is None or not ser.is_open:
                with self._data_lock:
                    self._connected = False
                    self._camera_available = False
                return

            try:
                # Request one frame
                ser.write(b"C")
                ser.flush()

                kind, parsed = read_frame_packet(
                    read_byte_fn=lambda n: ser.read(n),
                    read_fn=lambda n: ser.read(n),
                )

                if kind == "ERR" or parsed is None:
                    with self._data_lock:
                        self._dropped_frames += 1
                        self._camera_available = False
                        self._last_error = "ESP32 reported ERR,CAMERA_CAPTURE"
                    time.sleep(0.1)
                    return

                now_mono = time.monotonic()
                now_iso = datetime.now(timezone.utc).isoformat()
                packet = FramePacket(
                    frame_id=parsed.header.frame_id,
                    jpeg_bytes=parsed.jpeg_bytes,
                    image_bgr=parsed.image_bgr,
                    mq2_raw=parsed.header.mq2_raw,
                    uptime_ms=parsed.header.uptime_ms,
                    host_timestamp=now_iso,
                    received_monotonic=now_mono,
                    source_mode="hardware",
                )
                with self._data_lock:
                    self._latest_frame = packet
                    self._received_frames += 1
                    self._camera_available = True
                    self._last_error = None
                    self._frame_timestamps.append(now_mono)

                if self._on_frame_callback:
                    self._on_frame_callback(packet)

            except SerialProtocolError as exc:
                with self._data_lock:
                    self._invalid_frames += 1
                    self._last_error = str(exc)
                # Recover by flushing any partial/corrupt bytes before next 'C'
                try:
                    time.sleep(0.05)
                    ser.reset_input_buffer()
                except Exception:
                    pass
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

        # Generate a 320x240 synthetic scene with clear SIMULATION watermark
        img = np.zeros((240, 320, 3), dtype=np.uint8)
        img[:] = (28, 32, 38)

        # Draw subtle grid
        for x in range(0, 320, 40):
            cv2.line(img, (x, 0), (x, 240), (42, 48, 56), 1)
        for y in range(0, 240, 40):
            cv2.line(img, (0, y), (320, y), (42, 48, 56), 1)

        # Simulate periodic gas/flame test pattern every 25s (for 6s) so dashboard can be demonstrated
        cycle = elapsed % 25.0
        base_adc = 420 + int(18 * math.sin(elapsed * 0.7)) + int((self._sim_frame_id % 7) - 3)
        if 15.0 <= cycle <= 21.0:
            # Simulated elevated MQ-2 reading + visual warm glow
            mq2_raw = min(4095, base_adc + 380 + int(40 * math.sin(elapsed * 3.0)))
            cv2.circle(img, (160, 145), 34, (0, 110, 255), -1)
            cv2.circle(img, (160, 138), 20, (0, 200, 255), -1)
            cv2.putText(img, "SIMULATED EVENT", (82, 95), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 210, 255), 1)
        else:
            mq2_raw = max(0, min(4095, base_adc))

        cv2.putText(img, "SIMULATION MODE", (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 200, 255), 2)
        cv2.putText(img, f"F:{self._sim_frame_id} ADC:{mq2_raw}", (8, 228), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (180, 195, 210), 1)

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
        )

        with self._data_lock:
            self._latest_frame = packet
            self._received_frames += 1
            self._camera_available = True
            self._last_error = None
            self._frame_timestamps.append(now_mono)

        if self._on_frame_callback:
            self._on_frame_callback(packet)
