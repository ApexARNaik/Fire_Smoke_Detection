import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.services.serial_protocol import (  # noqa: E402
    MAX_JPEG_SIZE_BYTES,
    SerialProtocolError,
    parse_header_line,
    read_frame_packet,
)


def _make_valid_jpeg() -> bytes:
    img = np.zeros((240, 320, 3), dtype=np.uint8)
    img[:, :] = (10, 80, 200)
    ok, enc = cv2.imencode(".jpg", img)
    assert ok
    return enc.tobytes()


class FragmentedStream:
    """Simulates a UART stream returning small arbitrary chunks (fragmented reads)."""

    def __init__(self, data: bytes, max_chunk: int = 7) -> None:
        self._data = data
        self._pos = 0
        self._max_chunk = max_chunk

    def read_byte(self, n: int) -> bytes:
        assert n == 1
        if self._pos >= len(self._data):
            return b""
        b = self._data[self._pos : self._pos + 1]
        self._pos += 1
        return b

    def read(self, n: int) -> bytes:
        if self._pos >= len(self._data):
            return b""
        take = min(n, self._max_chunk, len(self._data) - self._pos)
        chunk = self._data[self._pos : self._pos + take]
        self._pos += take
        return chunk


def test_fragmented_serial_read_with_startup_ready():
    jpeg = _make_valid_jpeg()
    header = f"FRAME,42,{len(jpeg)},1835,15420\n".encode("ascii")
    stream = FragmentedStream(b"READY\n" + header + jpeg, max_chunk=11)

    kind, parsed = read_frame_packet(stream.read_byte, stream.read)
    assert kind == "FRAME"
    assert parsed is not None
    assert parsed.header.frame_id == 42
    assert parsed.header.jpeg_size == len(jpeg)
    assert parsed.header.mq2_raw == 1835
    assert parsed.header.uptime_ms == 15420
    assert parsed.image_bgr.shape == (240, 320, 3)


def test_err_camera_capture_header():
    stream = FragmentedStream(b"ERR,CAMERA_CAPTURE\n")
    kind, parsed = read_frame_packet(stream.read_byte, stream.read)
    assert kind == "ERR"
    assert parsed is None


def test_reject_oversized_and_zero_frame_length():
    with pytest.raises(SerialProtocolError):
        parse_header_line(f"FRAME,1,{MAX_JPEG_SIZE_BYTES + 1},500,100\n".encode("ascii"))

    with pytest.raises(SerialProtocolError):
        parse_header_line(b"FRAME,1,0,500,100\n")

    with pytest.raises(SerialProtocolError):
        parse_header_line(b"FRAME,1,-10,500,100\n")


def test_reject_invalid_adc_values():
    with pytest.raises(SerialProtocolError):
        parse_header_line(b"FRAME,1,1024,-1,100\n")

    with pytest.raises(SerialProtocolError):
        parse_header_line(b"FRAME,1,1024,4096,100\n")


def test_reject_corrupt_jpeg_payload():
    corrupt = b"\x00\x01\x02\x03not_a_jpeg"
    header = f"FRAME,7,{len(corrupt)},400,900\n".encode("ascii")
    stream = FragmentedStream(header + corrupt, max_chunk=5)

    with pytest.raises(SerialProtocolError):
        read_frame_packet(stream.read_byte, stream.read)
