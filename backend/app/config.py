from pathlib import Path
from typing import Literal
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Project root: FireSmokeDetection/
PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).resolve().parents[1] / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Serial settings
    serial_port: str = Field(default="COM9", description="ESP32-CAM COM port")
    serial_baudrate: int = Field(default=921600, description="UART baud rate")
    serial_timeout_s: float = Field(default=2.0, description="Serial read timeout in seconds")
    capture_interval_s: float = Field(
        default=1.0,
        ge=0.2,
        le=60.0,
        description="Periodic still-image capture interval in seconds",
    )

    # Simulation mode
    simulation_mode: bool = Field(
        default=False,
        description="Enable simulated ESP32-CAM & MQ-2 data for development without hardware",
    )

    # YOLO model settings
    yolo_model_path: str = Field(
        default=str(PROJECT_ROOT / "models" / "fire_smoke.pt"),
        description="Path to Ultralytics YOLO weights",
    )
    yolo_confidence_threshold: float = Field(
        default=0.45,
        ge=0.05,
        le=0.99,
        description="Detection confidence threshold (unvalidated default)",
    )

    # Gas sensor settings (MQ-135 on GPIO14; unvalidated demonstration defaults)
    mq2_rolling_window: int = Field(default=10, ge=1, le=100)
    mq2_anomaly_threshold: int = Field(
        default=250,
        ge=10,
        le=4095,
        description="Baseline-relative ADC delta threshold (unvalidated default)",
    )
    mq2_history_seconds: int = Field(default=60, ge=10, le=600)
    gas_saturation_threshold: int = Field(
        default=3950,
        ge=3000,
        le=4095,
        description="ADC level above which baseline calibration is rejected as saturated",
    )

    # DHT11 temperature & humidity settings (GPIO13; unvalidated demonstration defaults)
    temp_threshold_c: float = Field(default=45.0, ge=20.0, le=120.0)
    temp_rate_of_rise_threshold_c_per_min: float = Field(default=4.0, ge=0.5, le=60.0)
    dht_stale_seconds: float = Field(default=10.0, ge=3.0, le=120.0)

    # Sensor fusion settings (unvalidated demonstration defaults)
    fusion_fire_alarm_confidence: float = Field(
        default=0.65,
        ge=0.1,
        le=0.99,
        description="Minimum confidence for persistent fire ALARM (unvalidated default)",
    )
    fusion_persistence_seconds: float = Field(
        default=2.0,
        ge=0.0,
        le=30.0,
        description="Persistence duration before escalating to ALARM (unvalidated default)",
    )
    corroborated_gas_temp_alarm_enabled: bool = Field(
        default=True,
        description="Allow persistent MQ-135 gas + DHT11 temperature anomalies to trigger ALARM",
    )

    # Laptop audible alarm settings
    alarm_enabled: bool = Field(default=True, description="Enable Windows speaker audible alarm")
    alarm_allow_in_simulation: bool = Field(
        default=False,
        description="Suppress audible alarm during simulation mode by default",
    )
    alarm_auto_clear_seconds: float = Field(
        default=0.0,
        ge=0.0,
        le=300.0,
        description="0 = require explicit acknowledgement; >0 = auto-clear after sustained valid negative evidence",
    )

    # Storage
    database_path: str = Field(default=str(PROJECT_ROOT / "data" / "events.db"))
    snapshots_dir: str = Field(default=str(PROJECT_ROOT / "data" / "snapshots"))

    def resolve_path(self, raw_path: str) -> Path:
        p = Path(raw_path)
        if p.is_absolute():
            return p
        return (Path(__file__).resolve().parents[1] / p).resolve()


settings = Settings()
