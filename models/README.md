# YOLO Model Weights

Place your trained fire and smoke detection Ultralytics YOLO model at:

`models/fire_smoke.pt`

## Requirements & Behavior

- The backend loads `models/fire_smoke.pt` once at startup (or when explicitly requested/reloaded via config).
- Class names are inspected dynamically from `model.names` (e.g., `fire`, `flame`, `smoke`) rather than assuming fixed numeric class IDs.
- If `models/fire_smoke.pt` is not present, the backend **does not crash**. It continues camera and MQ-2 sensor monitoring in a clearly labelled **Model Not Loaded** limited operating mode.
