# Hybrid ESP32-CAM Fire & Smoke Detection System

Academic prototype for real-time fire and smoke detection combining computer vision (Ultralytics YOLO on a Windows laptop) and physical gas sensing (MQ-2 analog sensor on an AI-Thinker ESP32-CAM over USB/UART serial).

> **Prototype Disclaimer:** This is an academic prototype, **not** certified fire detection equipment. All default thresholds are unvalidated demonstration values.

## Architecture

- **Hardware:** AI-Thinker ESP32-CAM (`GC2145` sensor, `160×120` `FRAMESIZE_QQVGA`, `10 MHz` XCLK, `RGB565` capture with `frame2jpg` software JPEG encoding) + MQ-2 gas/smoke sensor on `GPIO14` (`ADC2_CH6`, 12-bit, `ADC_11db` attenuation via voltage divider) + 3 active-HIGH status LEDs + FTDI YP-05 USB-to-TTL programmer. Wi-Fi is never initialized so `ADC2` remains available. No physical buzzer is used (`GPIO13` is reserved for upcoming DHT11 integration).
- **Serial Protocol (`921600 8N1`):**
  - Capture & Diagnostics: `C` → `FRAME,<frame_id>,<jpeg_size>,<mq2_raw>,<uptime_ms>\n` + `<jpeg_size>` raw JPEG bytes (default `CAPTURE_INTERVAL_S=1.0`, one still image per second); `P` → `PONG\n` (protocol resynchronization); `T` (diagnostics); `D` (capture self-test).
  - LED State Commands (single-byte, silent): `G` (`NORMAL`, Green ON), `Y` (`SUSPECT`, Yellow ON), `R` (`ALARM`, Red ON), `F` (`FAULT/DEGRADED`, Yellow blinking).
  - Watchdog: ESP32-CAM defaults to `FAULT` on startup and enters `FAULT` blinking if no LED state command arrives within 5 seconds (preserving an active `ALARM` Red LED if one was active).
- **Laptop Audible Alarm:** Uses Python's built-in Windows `winsound` module to play a repeating asynchronous system alert through the laptop speakers when `alarm_status == "ALARM"` (suppressed in simulation mode by default, with mute and test controls in the dashboard).
- **Firmware:** [Fire_Smoke_CAM/Fire_Smoke_CAM.ino](Fire_Smoke_CAM/Fire_Smoke_CAM.ino) (synchronized with [firmware/esp32_cam_serial/esp32_cam_serial.ino](firmware/esp32_cam_serial/esp32_cam_serial.ino)).

### ESP32-CAM Status LED Wiring

| LED Color | ESP32-CAM GPIO | Logic | State Indication |
| --- | --- | --- | --- |
| Red | `GPIO12` | Active HIGH + series resistor to GND | `ALARM` (`R`) |
| Yellow | `GPIO15` | Active HIGH + series resistor to GND | `SUSPECT` (`Y`) / Blinking `FAULT` (`F`) |
| Green | `GPIO2` | Active HIGH + series resistor to GND | `NORMAL` (`G`) |
| *(Reserved)* | `GPIO13` | Reserved for DHT11 | Not allocated to LED or buzzer |
- **Backend:** Python, FastAPI, Uvicorn, PySerial, OpenCV, NumPy, Ultralytics YOLO, SQLite, Pydantic Settings.
- **Frontend:** React, Vite, TypeScript, Tailwind CSS, Recharts, Lucide React.

---

## Windows PowerShell Setup & Run Instructions

### 1. Create a Python Virtual Environment

From the project root (`FireSmokeDetection`):

```powershell
py -3.12 -m venv backend\.venv
.\backend\.venv\Scripts\Activate.ps1
```

*(If PowerShell blocks script execution, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once.)*

### 2. Install Backend Dependencies

```powershell
pip install --upgrade pip
pip install -r backend\requirements.txt
```

### 3. Add the YOLO Model (Optional for Initial Testing)

Place your trained Ultralytics YOLO weights at:

```text
models\fire_smoke.pt
```

If the file is absent, the backend **will not crash** — it runs in a clearly labelled **Model Not Loaded** limited operating mode and streams raw camera frames + MQ-2 telemetry.

### 4. Start the FastAPI Backend

**In Simulation Mode (no ESP32 required):**

```powershell
$env:SIMULATION_MODE = "true"
uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

**With Actual Hardware (default `COM9`, `921600` baud):**

```powershell
$env:SIMULATION_MODE = "false"
uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

### 5. Install Frontend Dependencies & Start Vite Dev Server

Open a second PowerShell terminal in `FireSmokeDetection`:

```powershell
cd frontend
npm install
npm run dev
```

Open the dashboard at: `http://localhost:5173`

### 6. Connect Actual Hardware

1. Flash `Fire_Smoke_CAM\Fire_Smoke_CAM.ino` (synchronized copy in `firmware\esp32_cam_serial\esp32_cam_serial.ino`) to the AI-Thinker ESP32-CAM via the FTDI YP-05 programmer.
2. Verify the serial link (10 images and extended 60-image run at 1.0 s intervals) and physical status LEDs directly before starting the dashboard:
   ```powershell
   .\backend\.venv\Scripts\python.exe scripts\live_serial_test.py --port COM9 --baud 921600 --frames 10 --interval 1.0
   .\backend\.venv\Scripts\python.exe scripts\live_serial_test.py --port COM9 --baud 921600 --frames 60 --interval 1.0
   .\backend\.venv\Scripts\python.exe scripts\test_leds.py --port COM9 --baud 921600
   .\backend\.venv\Scripts\python.exe scripts\test_leds.py --port COM9 --watchdog
   ```
3. Ensure `SIMULATION_MODE` is `false` (or uncheck **Simulation Mode** in the dashboard Settings panel and click **Save Settings**).
4. In the dashboard **Device & Sensor Controls** panel, click **Refresh**, select your COM port (e.g. `COM9`), choose `921600` baud, and click **Connect ESP32**.
5. Once clean-air readings stabilize, click **Establish Baseline** to calibrate the MQ-2 reference.

### 7. Run Automated Tests

```powershell
.\backend\.venv\Scripts\pytest.exe tests -v
```
