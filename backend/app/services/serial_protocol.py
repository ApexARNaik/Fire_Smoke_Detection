from dataclasses import dataclass
from typing import Callable, Optional, Tuple
import cv2
import numpy as np

MAX_JPEG_SIZE_BYTES = 512 * 1024  # 512 KB
MIN_ADC_VALUE = 0
MAX_ADC_VALUE = 4095
MAX_HEADER_LINE_BYTES = 512


class SerialProtocolError(Exception):
    """Raised when a serial packet violates the ESP32-CAM protocol."""


@dataclass(frozen=True)
class FrameHeader:
    frame_id: int
    jpeg_size: int
    mq2_raw: int
    uptime_ms: int


@dataclass(frozen=True)
class ParsedFrame:
    header: FrameHeader
    jpeg_bytes: bytes
    image_bgr: np.ndarray


def parse_header_line(raw_line: bytes) -> Tuple[str, Optional[FrameHeader]]:
    """
    Parse a single newline-terminated ASCII header line.

    Returns:
        ("READY", None) for READY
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
        raise SerialProtocolError("Blank header line")

    if text == "READY":
        return "READY", None

    if text.startswith("ERR,"):
        return "ERR", None

    if not text.startswith("FRAME,"):
        raise SerialProtocolError(f"Unexpected header prefix: {text[:64]}")

    parts = text.split(",")
    if len(parts) != 5:
        raise SerialProtocolError(f"Malformed FRAME header field count ({len(parts)}): {text}")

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
            f"Invalid mq2_raw {mq2_raw} (must be {MIN_ADC_VALUE}..{MAX_ADC_VALUE})"
        )

    if uptime_ms < 0:
        raise SerialProtocolError(f"Negative uptime_ms: {uptime_ms}")

    return "FRAME", FrameHeader(
        frame_id=frame_id,
        jpeg_size=jpeg_size,
        mq2_raw=mq2_raw,
        uptime_ms=uptime_ms,
    )


def decode_and_validate_jpeg(jpeg_bytes: bytes, expected_size: int) -> np.ndarray:
    """Validate exact byte length and decode JPEG using OpenCV imdecode."""
    if len(jpeg_bytes) != expected_size:
        raise SerialProtocolError(
            f"Incomplete JPEG payload: expected {expected_size} bytes, got {len(jpeg_bytes)}"
        )

    buf = np.frombuffer(jpeg_bytes, dtype=np.uint8)
    img = cv2.imdecode(buf, cv2.IMREAD_COLOR)
    if img is None or img.size == 0:
        raise SerialProtocolError("OpenCV failed to decode JPEG payload")
    return img


def read_line_raw(read_byte_fn: Callable[[int], bytes], max_bytes: int = MAX_HEADER_LINE_BYTES) -> bytes:
    """
    Read bytes one by one (or from buffered reader) until '\\n' without
    consuming any bytes past the newline (preserving binary JPEG payload).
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
    max_startup_messages: int = 5,
) -> Tuple[str, Optional[ParsedFrame]]:
    """
    Read one complete protocol response after sending 'C'.
    Skips up to `max_startup_messages` READY lines if the ESP32 just booted.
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

    raise SerialProtocolError("Exceeded maximum READY messages without FRAME")
