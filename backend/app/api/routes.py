import asyncio
import time
from pathlib import Path
from typing import Optional

import cv2
import numpy as np
from fastapi import APIRouter, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, StreamingResponse

from app.config import settings
from app.schemas.models import (
    ActionResponse,
    AlarmMuteRequest,
    CalibrationResponse,
    ConfigSchema,
    ConfigUpdateRequest,
    ConnectRequest,
    DetectionsLatestResponse,
    EventsResponse,
    HealthResponse,
    SerialPortInfo,
    SystemStatusResponse,
    TelemetryHistoryResponse,
    TelemetryLatest,
)

router = APIRouter(prefix="/api")


def _get_state(request: Request):
    return request.app.state.ctx


def _evaluate_fusion(ctx):
    serial_status = ctx.serial_service.get_status()
    sensor_snap = ctx.sensor_service.get_latest_snapshot()
    det = ctx.inference_service.get_latest_detections()
    fusion = ctx.fusion_service.get_latest_evaluation()
    return fusion, serial_status, sensor_snap, det


@router.get("/health", response_model=HealthResponse)
def get_health(request: Request):
    ctx = _get_state(request)
    serial_status = ctx.serial_service.get_status()
    det = ctx.inference_service.get_latest_detections()
    ok = (
        (serial_status["serial_connected"] or serial_status["simulation_active"])
        and serial_status["camera_available"]
        and det["model_available"]
    )
    return HealthResponse(
        status="ok" if ok else "degraded",
        serial_connected=serial_status["serial_connected"],
        camera_available=serial_status["camera_available"],
        model_available=det["model_available"],
        model_status=det["model_status"],
        latest_data_timestamp=serial_status["latest_data_timestamp"],
        simulation_active=serial_status["simulation_active"],
    )


@router.get("/serial/ports", response_model=list[SerialPortInfo])
def list_serial_ports(request: Request):
    ctx = _get_state(request)
    return ctx.serial_service.list_ports()


@router.post("/device/connect", response_model=ActionResponse)
def connect_device(payload: ConnectRequest, request: Request):
    ctx = _get_state(request)
    ctx.runtime_config["serial_port"] = payload.port
    ctx.runtime_config["serial_baudrate"] = payload.baudrate
    ok, msg = ctx.serial_service.connect(port=payload.port, baudrate=payload.baudrate)
    return ActionResponse(success=ok, message=msg)


@router.post("/device/disconnect", response_model=ActionResponse)
def disconnect_device(request: Request):
    ctx = _get_state(request)
    ctx.serial_service.disconnect()
    ctx.sensor_service.clear_readings()
    ctx.inference_service.invalidate()
    return ActionResponse(success=True, message="Serial device disconnected.")


@router.get("/telemetry/latest", response_model=TelemetryLatest)
def get_telemetry_latest(request: Request):
    ctx = _get_state(request)
    snap = ctx.sensor_service.get_latest_snapshot()
    return TelemetryLatest(
        **snap,
        simulation_active=ctx.serial_service.is_simulation_active(),
    )


@router.get("/telemetry/history", response_model=TelemetryHistoryResponse)
def get_telemetry_history(request: Request):
    ctx = _get_state(request)
    snap = ctx.sensor_service.get_latest_snapshot()
    points = ctx.sensor_service.get_history()
    return TelemetryHistoryResponse(
        points=points,
        baseline=snap["baseline"],
        threshold=snap["threshold"],
        calibrated=snap["calibrated"],
        simulation_active=ctx.serial_service.is_simulation_active(),
    )


@router.get("/detections/latest", response_model=DetectionsLatestResponse)
def get_detections_latest(request: Request):
    ctx = _get_state(request)
    det = ctx.inference_service.get_latest_detections()
    return DetectionsLatestResponse(
        model_available=det["model_available"],
        model_status=det["model_status"],
        detections=det["detections"],
        fire_confidence=det["fire_confidence"],
        smoke_confidence=det["smoke_confidence"],
        frame_id=det["frame_id"],
        inference_latency_ms=det["inference_latency_ms"],
        timestamp=det["timestamp"],
        simulation_active=ctx.serial_service.is_simulation_active(),
        inference_valid=det.get("inference_valid", False),
        inference_fresh=det.get("inference_fresh", False),
        last_successful_inference_at=det.get("last_successful_inference_at"),
        inference_failure_reason=det.get("inference_failure_reason"),
    )


@router.get("/system/status", response_model=SystemStatusResponse)
def get_system_status(request: Request):
    ctx = _get_state(request)
    fusion, serial_status, sensor_snap, det = _evaluate_fusion(ctx)
    alarm_status = ctx.alarm_service.get_status()
    return SystemStatusResponse(
        detection_state=fusion.detection_state,
        state_reason=fusion.state_reason,
        device_health=fusion.device_health,
        health_reason=fusion.health_reason,
        alarm_status=fusion.alarm_status,
        alarm_reason=fusion.alarm_reason,
        camera_fps=serial_status["camera_fps"],
        inference_fps=det["inference_fps"],
        capture_interval_s=serial_status["capture_interval_s"],
        frame_age_s=serial_status["frame_age_s"],
        image_stale=serial_status["image_stale"],
        sync_errors=serial_status["sync_errors"],
        duplicate_frames=serial_status["duplicate_frames"],
        model_available=det["model_available"],
        inference_valid=det.get("inference_valid", False),
        inference_fresh=det.get("inference_fresh", False),
        inference_failure_reason=det.get("inference_failure_reason"),
        sensor_calibrated=sensor_snap["calibrated"],
        simulation_active=serial_status["simulation_active"],
        last_transition_at=fusion.last_transition_at,
        commanded_led_state=serial_status["commanded_led_state"],
        commanded_led_char=serial_status["commanded_led_char"],
        last_led_command_at=serial_status["last_led_command_at"],
        led_hardware_verified=serial_status["led_hardware_verified"],
        alarm_audible_active=alarm_status["audible_active"],
        alarm_muted=alarm_status["muted"],
        alarm_enabled=alarm_status["enabled"],
        alarm_simulation_suppressed=alarm_status["simulation_suppressed"],
        alarm_last_error=alarm_status["last_error"],
    )


@router.post("/alarm/acknowledge", response_model=ActionResponse)
def acknowledge_alarm(request: Request):
    ctx = _get_state(request)
    ok, msg = ctx.fusion_service.acknowledge_alarm()
    return ActionResponse(success=ok, message=msg)


@router.post("/alarm/mute", response_model=ActionResponse)
def set_alarm_mute(payload: AlarmMuteRequest, request: Request):
    ctx = _get_state(request)
    ctx.alarm_service.set_muted(payload.muted)
    return ActionResponse(
        success=True,
        message="Laptop audible alarm muted." if payload.muted else "Laptop audible alarm unmuted.",
    )


@router.post("/alarm/test", response_model=ActionResponse)
def test_alarm(request: Request):
    ctx = _get_state(request)
    ok, msg = ctx.alarm_service.trigger_test_alarm()
    return ActionResponse(success=ok, message=msg)


def _make_placeholder_jpeg(message: str = "NO CAMERA SIGNAL") -> bytes:
    img = np.zeros((240, 320, 3), dtype=np.uint8)
    img[:] = (20, 24, 30)
    cv2.putText(img, message, (48, 125), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (120, 130, 145), 2)
    _, enc = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
    return enc.tobytes()


@router.get("/video/latest")
def get_latest_image(request: Request):
    """Return the most recent valid JPEG image without triggering a new capture."""
    ctx = _get_state(request)
    jpeg = ctx.inference_service.get_latest_jpeg()
    if not jpeg:
        raise HTTPException(status_code=404, detail="No valid camera image available")
    return Response(
        content=jpeg,
        media_type="image/jpeg",
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
            "Pragma": "no-cache",
        },
    )


@router.get("/video/stream")
async def stream_video(request: Request):
    ctx = _get_state(request)
    placeholder = _make_placeholder_jpeg()

    async def mjpeg_generator():
        while True:
            if await request.is_disconnected():
                break
            jpeg = ctx.inference_service.get_latest_jpeg()
            frame_bytes = jpeg if jpeg else placeholder
            yield (
                b"--frame\r\n"
                b"Content-Type: image/jpeg\r\n\r\n" + frame_bytes + b"\r\n"
            )
            await asyncio.sleep(0.08)

    return StreamingResponse(
        mjpeg_generator(),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )


@router.get("/events", response_model=EventsResponse)
def get_events(
    request: Request,
    limit: int = Query(default=25, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    ctx = _get_state(request)
    items, total = ctx.db.get_events(limit=limit, offset=offset)
    return EventsResponse(items=items, total=total, limit=limit, offset=offset)


@router.get("/snapshots/{filename}")
def get_snapshot(filename: str, request: Request):
    ctx = _get_state(request)
    safe_name = Path(filename).name
    target = ctx.db.snapshots_dir / safe_name
    if not target.exists():
        raise HTTPException(status_code=404, detail="Snapshot not found")
    return FileResponse(path=str(target), media_type="image/jpeg")


@router.post("/calibration/baseline", response_model=CalibrationResponse)
def calibrate_baseline(request: Request):
    ctx = _get_state(request)
    return ctx.sensor_service.establish_baseline()


@router.post("/calibration/reset", response_model=CalibrationResponse)
def reset_baseline(request: Request):
    ctx = _get_state(request)
    return ctx.sensor_service.reset_baseline()


@router.get("/config", response_model=ConfigSchema)
def get_config(request: Request):
    ctx = _get_state(request)
    return ConfigSchema(**ctx.runtime_config)


@router.put("/config", response_model=ConfigSchema)
def update_config(payload: ConfigUpdateRequest, request: Request):
    ctx = _get_state(request)
    data = payload.model_dump(exclude_none=True)
    for k, v in data.items():
        ctx.runtime_config[k] = v

    if "yolo_confidence_threshold" in data:
        ctx.inference_service.set_confidence_threshold(data["yolo_confidence_threshold"])

    if (
        "mq2_anomaly_threshold" in data
        or "mq2_rolling_window" in data
        or "temp_threshold_c" in data
        or "temp_rate_of_rise_threshold_c_per_min" in data
    ):
        ctx.sensor_service.update_config(
            rolling_window=data.get("mq2_rolling_window"),
            anomaly_threshold=data.get("mq2_anomaly_threshold"),
            temp_threshold_c=data.get("temp_threshold_c"),
            temp_rate_of_rise_threshold_c_per_min=data.get("temp_rate_of_rise_threshold_c_per_min"),
        )

    if (
        "fusion_fire_alarm_confidence" in data
        or "fusion_persistence_seconds" in data
        or "alarm_auto_clear_seconds" in data
        or "corroborated_gas_temp_alarm_enabled" in data
    ):
        ctx.fusion_service.update_config(
            fire_alarm_confidence=data.get("fusion_fire_alarm_confidence"),
            persistence_seconds=data.get("fusion_persistence_seconds"),
            alarm_auto_clear_seconds=data.get("alarm_auto_clear_seconds"),
            corroborated_gas_temp_alarm_enabled=data.get("corroborated_gas_temp_alarm_enabled"),
        )

    if "simulation_mode" in data:
        ctx.serial_service.set_simulation_mode(bool(data["simulation_mode"]))
        if not data["simulation_mode"]:
            ctx.sensor_service.clear_readings()

    if "alarm_enabled" in data:
        ctx.alarm_service.set_enabled(bool(data["alarm_enabled"]))

    if "capture_interval_s" in data:
        ctx.serial_service.set_capture_interval(float(data["capture_interval_s"]))

    return ConfigSchema(**ctx.runtime_config)
