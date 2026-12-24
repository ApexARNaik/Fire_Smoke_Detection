from dataclasses import dataclass
import math
import time
from typing import Callable, Optional, Tuple
import cv2
import numpy as np

MAX_JPEG_SIZE_BYTES = 512 * 1024  # 512 KB
MIN_ADC_VALUE = 0
MAX_ADC_VALUE = 4095
MAX_HEADER_LINE_BYTES = 512

# Known ASCII startup / diagnostic prefixes emitted by ESP32-CAM setup()
STARTUP_PREFIXES = (
    "READY",
    "====",
    "FIRE AND SMOKE",
    "GC2145",
    "PSRAM:",
    "Initializing",
    "SENSOR_PID:",
    "CAMERA_CLOCK:",
    "RESOLUTION:",
    "PIXEL_FORMAT:",
    "JPEG_MODE:",
    "PONG",
)


class SerialProtocolError(Exception):
    """Raised when a serial packet violates the ESP32-CAM protocol."""


@dataclass(frozen=True)
class FrameHeader:
    frame_id: int
    jpeg_size: int
    mq2_raw: int  # Generic 12-bit gas ADC reading (MQ-135 on GPIO14; field name kept for compatibility)
    uptime_ms: int
    protocol_version: int = 1
    temperature_c: Optional[float] = None
    humidity_pct: Optional[float] = None
    dht_valid: bool = False
    dht_age_ms: Optional[int] = None


@dataclass(frozen=True)
class ParsedFrame:
    header: FrameHeader
    jpeg_bytes: bytes
    image_bgr: np.ndarray


def is_startup_or_diag_line(text: str) -> bool:
    return any(text.startswith(prefix) for prefix in STARTUP_PREFIXES)


def parse_header_line(raw_line: bytes) -> Tuple[str, Optional[FrameHeader]]:
    """
    Parse a single newline-terminated ASCII header line.

    Returns:
        ("READY", None) for READY / startup diagnostic lines
        ("ERR", None) for ERR,...
        ("FRAME", FrameHeader) for valid FRAME,<id>,<size>,<mq2>,<uptime>
    Raises:
        SerialProtocolError for malformed or out-of-range headers.
    """
    if not raw_line:
        raise SerialProtocolError("Empty header line (timeout)")

    try:
        text = raw_line.decode("ascii", errors="strict").strip()
    except UnicodeDecodeError as exc:
        raise SerialProtocolError(f"Non-ASCII header bytes: {exc}") from exc

    if not text:
        return "READY", None

    if is_startup_or_diag_line(text):
        return "READY", None

    if text.startswith("ERR,"):
        return "ERR", None

    is_v2 = text.startswith("FRAME2,")
    is_v1 = text.startswith("FRAME,")
    if not is_v1 and not is_v2:
        raise SerialProtocolError(f"Unexpected header prefix: {text[:64]}")

    parts = text.split(",")
    expected_fields = 9 if is_v2 else 5
    if len(parts) != expected_fields:
        raise SerialProtocolError(
            f"Malformed {'FRAME2' if is_v2 else 'FRAME'} header field count ({len(parts)}): {text}"
        )

    try:
        frame_id = int(parts[1])
        jpeg_size = int(parts[2])
        mq2_raw = int(parts[3])
        uptime_ms = int(parts[4])
    except ValueError as exc:
        raise SerialProtocolError(f"Non-integer FRAME header field: {text}") from exc

    if frame_id < 0:
        raise SerialProtocolError(f"Negative frame_id: {frame_id}")

    if jpeg_size <= 0 or jpeg_size > MAX_JPEG_SIZE_BYTES:
        raise SerialProtocolError(
            f"Invalid jpeg_size {jpeg_size} (must be 1..{MAX_JPEG_SIZE_BYTES})"
        )

    if mq2_raw < MIN_ADC_VALUE or mq2_raw > MAX_ADC_VALUE:
        raise SerialProtocolError(
            f"Invalid gas ADC reading {mq2_raw} (must be {MIN_ADC_VALUE}..{MAX_ADC_VALUE})"
        )

    if uptime_ms < 0:
        raise SerialProtocolError(f"Negative uptime_ms: {uptime_ms}")

    if not is_v2:
        return "FRAME", FrameHeader(
            frame_id=frame_id,
            jpeg_size=jpeg_size,
            mq2_raw=mq2_raw,
            uptime_ms=uptime_ms,
            protocol_version=1,
        )

    try:
        raw_temp = float(parts[5])
        raw_hum = float(parts[6])
        dht_valid_int = int(parts[7])
        dht_age_ms = int(parts[8])
    except ValueError as exc:
        raise SerialProtocolError(f"Invalid FRAME2 DHT11 field: {text}") from exc

    if dht_valid_int not in (0, 1):
        raise SerialProtocolError(f"Invalid dht_valid flag {dht_valid_int} (must be 0 or 1)")
    if dht_age_ms < 0:
        raise SerialProtocolError(f"Negative dht_age_ms: {dht_age_ms}")

    dht_valid = dht_valid_int == 1
    if dht_valid:
        if not math.isfinite(raw_temp) or raw_temp < -40.0 or raw_temp > 125.0:
            raise SerialProtocolError(f"Invalid DHT11 temperature_c: {raw_temp}")
        if not math.isfinite(raw_hum) or raw_hum < 0.0 or raw_hum > 100.0:
            raise SerialProtocolError(f"Invalid DHT11 humidity_pct: {raw_hum}")
        temp_c: Optional[float] = round(raw_temp, 2)
        hum_pct: Optional[float] = round(raw_hum, 2)
    else:
        temp_c = None
        hum_pct = None

    return "FRAME", FrameHeader(
        frame_id=frame_id,
        jpeg_size=jpeg_size,
        mq2_raw=mq2_raw,
        uptime_ms=uptime_ms,
        protocol_version=2,
        temperature_c=temp_c,
        humidity_pct=hum_pct,
        dht_valid=dht_valid,
        dht_age_ms=dht_age_ms,
    )


def validate_jpeg_markers(jpeg_bytes: bytes) -> None:
    """Verify JPEG SOI (FFD8) and EOI (FFD9) markers."""
    if len(jpeg_bytes) < 4:
        raise SerialProtocolError(f"JPEG payload too short ({len(jpeg_bytes)} bytes)")
    if jpeg_bytes[0:2] != b"\xff\xd8":
        raise SerialProtocolError("Missing JPEG SOI marker (0xFFD8)")
    if jpeg_bytes[-2:] != b"\xff\xd9":
        raise SerialProtocolError("Missing JPEG EOI marker (0xFFD9)")


def decode_and_validate_jpeg(jpeg_bytes: bytes, expected_size: int) -> np.ndarray:
    """Validate exact byte length, JPEG SOI/EOI markers, and decode using OpenCV imdecode."""
    if len(jpeg_bytes) != expected_size:
        raise SerialProtocolError(
            f"Incomplete JPEG payload: expected {expected_size} bytes, got {len(jpeg_bytes)}"
        )

    validate_jpeg_markers(jpeg_bytes)

    buf = np.frombuffer(jpeg_bytes, dtype=np.uint8)
    img = cv2.imdecode(buf, cv2.IMREAD_COLOR)
    if img is None or img.size == 0:
        raise SerialProtocolError("OpenCV failed to decode JPEG payload")
    return img


def read_line_raw(read_byte_fn: Callable[[int], bytes], max_bytes: int = MAX_HEADER_LINE_BYTES) -> bytes:
    """
    Read bytes one by one until '\\n' without consuming any bytes past the newline
    (preserving binary JPEG payload).
    """
    buf = bytearray()
    while len(buf) < max_bytes:
        chunk = read_byte_fn(1)
        if not chunk:
            raise SerialProtocolError("Serial timeout while reading header line")
        buf.extend(chunk)
        if chunk == b"\n":
            return bytes(buf)
    raise SerialProtocolError(f"Header line exceeded {max_bytes} bytes without newline")


def read_exact_bytes(read_fn: Callable[[int], bytes], size: int) -> bytes:
    """
    Read exactly `size` bytes, handling partial/fragmented serial reads.
    """
    buf = bytearray()
    while len(buf) < size:
        remaining = size - len(buf)
        chunk = read_fn(remaining)
        if not chunk:
            raise SerialProtocolError(
                f"Serial timeout during binary read ({len(buf)}/{size} bytes received)"
            )
        buf.extend(chunk)
    return bytes(buf)


def read_frame_packet(
    read_byte_fn: Callable[[int], bytes],
    read_fn: Callable[[int], bytes],
    max_startup_messages: int = 20,
) -> Tuple[str, Optional[ParsedFrame]]:
    """
    Read one complete protocol response after sending 'C'.
    Skips up to `max_startup_messages` READY/startup lines if the ESP32 just booted.
    Returns ("FRAME", ParsedFrame) or ("ERR", None).
    """
    for _ in range(max_startup_messages):
        line = read_line_raw(read_byte_fn)
        kind, header = parse_header_line(line)
        if kind == "READY":
            continue
        if kind == "ERR":
            return "ERR", None
        assert header is not None
        jpeg_bytes = read_exact_bytes(read_fn, header.jpeg_size)
        image_bgr = decode_and_validate_jpeg(jpeg_bytes, header.jpeg_size)
        return "FRAME", ParsedFrame(header=header, jpeg_bytes=jpeg_bytes, image_bgr=image_bgr)

    raise SerialProtocolError("Exceeded maximum startup/READY messages without FRAME")


def resync_serial_stream(
    write_fn: Callable[[bytes], int],
    read_fn: Callable[[int], bytes],
    drain_fn: Callable[[], None],
    settle_s: float = 0.2,
    max_scan_bytes: int = 4096,
) -> bool:
    """
    Bounded recovery procedure after a protocol error:
    1. Wait briefly for any in-flight ESP32 JPEG bytes to finish arriving.
    2. Drain the input buffer.
    3. Send 'P' and scan up to `max_scan_bytes` for 'PONG\\n'.
    """
    if settle_s > 0:
        time.sleep(settle_s)
    drain_fn()
    write_fn(b"P")

    buf = bytearray()
    while len(buf) < max_scan_bytes:
        chunk = read_fn(1)
        if not chunk:
            return False
        buf.extend(chunk)
        if buf.endswith(b"PONG\n") or buf.endswith(b"PONG\r\n"):
            return True
    return False
