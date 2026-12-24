r"""
Standalone serial protocol diagnostic script for testing the ESP32-CAM
UART connection at a configurable periodic capture interval (default 1.0s).

Usage:
    .\backend\.venv\Scripts\python.exe scripts\live_serial_test.py --port COM9 --baud 921600 --frames 10 --interval 1.0
"""

import argparse
import sys
import time
from pathlib import Path

import serial

# Allow importing backend serial_protocol directly
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.services.serial_protocol import (  # noqa: E402
    SerialProtocolError,
    read_frame_packet,
    resync_serial_stream,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Test ESP32-CAM serial protocol")
    parser.add_argument("--port", default="COM9", help="COM port (default: COM9)")
    parser.add_argument("--baud", type=int, default=921600, help="Baud rate (default: 921600)")
    parser.add_argument("--frames", type=int, default=10, help="Number of frames to capture")
    parser.add_argument("--interval", type=float, default=1.0, help="Capture interval in seconds (default: 1.0)")
    args = parser.parse_args()

    print(f"Opening {args.port} @ {args.baud} baud (interval={args.interval:.2f}s)...")
    ser = serial.Serial(
        port=args.port,
        baudrate=args.baud,
        bytesize=serial.EIGHTBITS,
        parity=serial.PARITY_NONE,
        stopbits=serial.STOPBITS_ONE,
        timeout=2.0,
        xonxoff=False,
        rtscts=False,
        dsrdtr=False,
    )
    ser.setDTR(False)
    ser.setRTS(False)
    time.sleep(0.5)
    ser.reset_input_buffer()

    # Initial ping sync in case ESP32 just booted or had residual bytes
    resync_serial_stream(
        write_fn=lambda b: ser.write(b),
        read_fn=lambda n: ser.read(n),
        drain_fn=ser.reset_input_buffer,
        settle_s=0.1,
    )

    ok_count = 0
    fail_count = 0
    sync_errors = 0
    dropped_frames = 0
    last_frame_id = None
    t_start = time.perf_counter()

    try:
        for i in range(args.frames):
            cycle_start = time.monotonic()
            ser.write(b"C")
            ser.flush()
            try:
                kind, parsed = read_frame_packet(
                    read_byte_fn=lambda n: ser.read(n),
                    read_fn=lambda n: ser.read(n),
                )
                if kind == "ERR" or parsed is None:
                    fail_count += 1
                    print(f"[{i+1}/{args.frames}] FAIL: ESP32 returned ERR,CAMERA_CAPTURE")
                else:
                    ok_count += 1
                    h = parsed.header
                    if last_frame_id is not None and h.frame_id > last_frame_id + 1:
                        dropped_frames += (h.frame_id - last_frame_id - 1)
                    last_frame_id = h.frame_id
                    shape = parsed.image_bgr.shape
                    dht_info = (
                        f"temp={h.temperature_c:.1f}C hum={h.humidity_pct:.1f}% age={h.dht_age_ms}ms"
                        if h.dht_valid and h.temperature_c is not None and h.humidity_pct is not None
                        else "dht=INVALID"
                    )
                    print(
                        f"[{i+1}/{args.frames}] OK: frame_id={h.frame_id} bytes={len(parsed.jpeg_bytes)} "
                        f"shape={shape} mq135_raw={h.mq2_raw} {dht_info} uptime={h.uptime_ms}ms"
                    )
            except SerialProtocolError as exc:
                fail_count += 1
                sync_errors += 1
                print(f"[{i+1}/{args.frames}] SYNC/PROTOCOL ERROR: {exc}")
                resync_serial_stream(
                    write_fn=lambda b: ser.write(b),
                    read_fn=lambda n: ser.read(n),
                    drain_fn=ser.reset_input_buffer,
                    settle_s=0.2,
                )

            if i < args.frames - 1:
                elapsed_cycle = time.monotonic() - cycle_start
                remaining = args.interval - elapsed_cycle
                if remaining > 0:
                    time.sleep(remaining)
    finally:
        ser.close()

    elapsed = time.perf_counter() - t_start
    rate = ok_count / elapsed if elapsed > 0 else 0.0
    print(
        f"Summary: valid={ok_count}/{args.frames}, failed={fail_count}, "
        f"sync_errors={sync_errors}, dropped={dropped_frames}, "
        f"elapsed={elapsed:.2f}s, rate={rate:.2f} FPS"
    )
    return 0 if ok_count == args.frames else 1


if __name__ == "__main__":
    raise SystemExit(main())
