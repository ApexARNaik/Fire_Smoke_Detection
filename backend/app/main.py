from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any, Dict

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.config import settings
from app.database.db import Database
from app.services.fusion_service import FusionService
from app.services.inference_service import InferenceService
from app.services.sensor_service import SensorService
from app.services.serial_service import FramePacket, SerialAcquisitionService


@dataclass
class AppContext:
    db: Database
    serial_service: SerialAcquisitionService
    sensor_service: SensorService
    inference_service: InferenceService
    fusion_service: FusionService
    runtime_config: Dict[str, Any]


def create_app(simulation_override: bool | None = None) -> FastAPI:
    sim_mode = settings.simulation_mode if simulation_override is None else simulation_override

    db = Database(
        db_path=settings.resolve_path(settings.database_path),
        snapshots_dir=settings.resolve_path(settings.snapshots_dir),
    )

    sensor_service = SensorService(
        rolling_window=settings.mq2_rolling_window,
        anomaly_threshold=settings.mq2_anomaly_threshold,
        history_seconds=settings.mq2_history_seconds,
    )

    serial_service = SerialAcquisitionService(
        port=settings.serial_port,
        baudrate=settings.serial_baudrate,
        timeout_s=settings.serial_timeout_s,
        simulation_mode=sim_mode,
    )

    def on_frame(packet: FramePacket) -> None:
        sensor_service.record_reading(
            mq2_raw=packet.mq2_raw,
            timestamp_iso=packet.host_timestamp,
            frame_id=packet.frame_id,
            uptime_ms=packet.uptime_ms,
        )

    serial_service.set_on_frame_callback(on_frame)

    inference_service = InferenceService(
        serial_service=serial_service,
        model_path=settings.resolve_path(settings.yolo_model_path),
        confidence_threshold=settings.yolo_confidence_threshold,
    )

    fusion_service = FusionService(
        db=db,
        fire_alarm_confidence=settings.fusion_fire_alarm_confidence,
        persistence_seconds=settings.fusion_persistence_seconds,
    )

    runtime_config = {
        "yolo_confidence_threshold": settings.yolo_confidence_threshold,
        "fusion_persistence_seconds": settings.fusion_persistence_seconds,
        "fusion_fire_alarm_confidence": settings.fusion_fire_alarm_confidence,
        "mq2_anomaly_threshold": settings.mq2_anomaly_threshold,
        "mq2_rolling_window": settings.mq2_rolling_window,
        "serial_port": settings.serial_port,
        "serial_baudrate": settings.serial_baudrate,
        "simulation_mode": sim_mode,
    }

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        inference_service.load_model()
        if not sim_mode:
            ok, msg = serial_service.connect(
                port=runtime_config["serial_port"],
                baudrate=runtime_config["serial_baudrate"],
            )
            print(f"[Serial Startup] {msg}")
        serial_service.start()
        inference_service.start()
        try:
            yield
        finally:
            inference_service.stop()
            serial_service.stop()

    app = FastAPI(
        title="Hybrid ESP32-CAM Fire & Smoke Detection API",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.state.ctx = AppContext(
        db=db,
        serial_service=serial_service,
        sensor_service=sensor_service,
        inference_service=inference_service,
        fusion_service=fusion_service,
        runtime_config=runtime_config,
    )

    app.include_router(router)
    return app


app = create_app()
