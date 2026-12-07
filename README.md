# Hybrid ESP32-CAM Fire & Smoke Detection System

Academic prototype for real-time fire and smoke detection combining computer vision (Ultralytics YOLO on a Windows laptop) and physical gas sensing (MQ-2 analog sensor on an AI-Thinker ESP32-CAM over USB/UART serial).

> **Prototype Disclaimer:** This is an academic prototype, **not** certified fire detection equipment. All default thresholds are unvalidated demonstration values.

## Architecture

- **Hardware:** AI-Thinker ESP32-CAM (`GC2145` sensor, `160×120` `FRAMESIZE_QQVGA`, `10 MHz` XCLK, `RGB565` capture with `frame2jpg` software JPEG encoding) + MQ-2 gas/smoke sensor on `GPIO14` (`ADC2_CH6`, 12-bit, `ADC_11db` attenuation via voltage divider) + FTDI YP-05 USB-to-TTL programmer. Wi-Fi is never initialized so `ADC2` remains available.
- **Serial Protocol (`921600 8N1`):** Request-response (`C` → `FRAME,<frame_id>,<jpeg_size>,<mq2_raw>,<uptime_ms>\n` + `<jpeg_size>` raw JPEG bytes).
- **Firmware:** [Fire_Smoke_CAM/Fire_Smoke_CAM.ino](Fire_Smoke_CAM/Fire_Smoke_CAM.ino) (synchronized with [firmware/esp32_cam_serial/esp32_cam_serial.ino](firmware/esp32_cam_serial/esp32_cam_serial.ino)).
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
2. Verify the serial link directly with the diagnostic script before starting the dashboard:
   ```powershell
   .\backend\.venv\Scripts\python.exe scripts\live_serial_test.py --port COM9 --baud 921600 --frames 10
   ```
3. Ensure `SIMULATION_MODE` is `false` (or uncheck **Simulation Mode** in the dashboard Settings panel and click **Save Settings**).
4. In the dashboard **Device & Sensor Controls** panel, click **Refresh**, select your COM port (e.g. `COM9`), choose `921600` baud, and click **Connect ESP32**.
5. Once clean-air readings stabilize, click **Establish Baseline** to calibrate the MQ-2 reference.

### 7. Run Automated Tests

```powershell
.\backend\.venv\Scripts\pytest.exe tests -v
```
