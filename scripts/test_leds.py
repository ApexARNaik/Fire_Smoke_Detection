r"""
Standalone diagnostic script to test the three physical ESP32-CAM status LEDs
and the 5-second laptop communication watchdog over UART.

Usage:
    .\backend\.venv\Scripts\python.exe scripts\test_leds.py --port COM9 --baud 921600
    .\backend\.venv\Scripts\python.exe scripts\test_leds.py --port COM9 --state R --hold 3
    .\backend\.venv\Scripts\python.exe scripts\test_leds.py --port COM9 --watchdog
"""

import argparse
import time
import serial


SEQUENCE = [
    ("G", "NORMAL -> Green LED (GPIO2) ON", 2.0),
    ("Y", "SUSPECT -> Yellow LED (GPIO15) ON", 2.0),
    ("R", "ALARM -> Red LED (GPIO12) ON", 2.0),
    ("F", "FAULT -> Yellow LED (GPIO15) Blinking", 3.5),
]


def main() -> int:
    parser = argparse.ArgumentParser(description="Test ESP32-CAM physical status LEDs")
    parser.add_argument("--port", default="COM9", help="COM port (default: COM9)")
    parser.add_argument("--baud", type=int, default=921600, help="Baud rate (default: 921600)")
    parser.add_argument("--state", choices=["G", "Y", "R", "F"], help="Send a single LED state command")
    parser.add_argument("--hold", type=float, default=3.0, help="Seconds to hold single state")
    parser.add_argument("--watchdog", action="store_true", help="Send G then wait 6s to verify 5s watchdog fault")
    args = parser.parse_args()

    print(f"Opening {args.port} @ {args.baud} baud...")
    ser = serial.Serial(
        port=args.port,
        baudrate=args.baud,
        bytesize=serial.EIGHTBITS,
        parity=serial.PARITY_NONE,
        stopbits=serial.STOPBITS_ONE,
        timeout=1.0,
        xonxoff=False,
        rtscts=False,
        dsrdtr=False,
    )
    ser.setDTR(False)
    ser.setRTS(False)
    time.sleep(0.5)
    ser.reset_input_buffer()

    try:
        if args.state:
            print(f"Sending '{args.state}' for {args.hold:.1f}s...")
            ser.write(args.state.encode("ascii"))
            ser.flush()
            time.sleep(args.hold)
        elif args.watchdog:
            print("Sending 'G' (Green ON), then pausing 6s to observe 5s watchdog -> Yellow blink...")
            ser.write(b"G")
            ser.flush()
            for sec in range(1, 7):
                time.sleep(1.0)
                print(f"  elapsed: {sec}s")
        else:
            for cmd, desc, duration in SEQUENCE:
                print(f"Sending '{cmd}': {desc} ({duration:.1f}s)")
                end_t = time.monotonic() + duration
                while time.monotonic() < end_t:
                    ser.write(cmd.encode("ascii"))
                    ser.flush()
                    time.sleep(0.8)
    finally:
        ser.close()

    print("LED test sequence finished.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
