from typing import List, Literal, Optional
from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    serial_connected: bool
    camera_available: bool
    model_available: bool
    model_status: str
    latest_data_timestamp: Optional[str] = None
    simulation_active: bool


class SerialPortInfo(BaseModel):
    device: str
    description: str
    hwid: str


class ConnectRequest(BaseModel):
    port: str = Field(default="COM9", min_length=1)
    baudrate: int = Field(default=921600, ge=9600, le=4000000)


class ActionResponse(BaseModel):
    success: bool
    message: str


class TelemetryLatest(BaseModel):
    mq2_raw: Optional[int] = None
    gas_sensor_type: str = "MQ-135"
    gas_saturated: bool = False
    rolling_avg: Optional[float] = None
    baseline: Optional[float] = None
    threshold: int
    calibrated: bool
    anomaly: bool
    frame_id: Optional[int] = None
    device_uptime_ms: Optional[int] = None
    host_timestamp: Optional[str] = None
    stale: bool
    simulation_active: bool
    temperature_c: Optional[float] = None
    humidity_pct: Optional[float] = None
    dht_valid: bool = False
    dht_age_ms: Optional[int] = None
    dht_stale: bool = True
    temp_rate_of_rise: Optional[float] = None
    temp_anomaly: bool = False
    temp_threshold_c: float = 45.0
    temp_rate_of_rise_threshold_c_per_min: float = 4.0


class TelemetryHistoryPoint(BaseModel):
    timestamp: str
    mq2_raw: int
    rolling_avg: float
    baseline: Optional[float] = None
    threshold_line: Optional[float] = None
    anomaly: bool
    temperature_c: Optional[float] = None
    humidity_pct: Optional[float] = None
    dht_valid: bool = False


class TelemetryHistoryResponse(BaseModel):
    points: List[TelemetryHistoryPoint]
    baseline: Optional[float] = None
    threshold: int
    calibrated: bool
    simulation_active: bool


class DetectionBox(BaseModel):
    label: str
    category: Literal["fire", "smoke", "other"]
    confidence: float
    bbox: List[float]  # [x1, y1, x2, y2]


class DetectionsLatestResponse(BaseModel):
    model_available: bool
    model_status: str
    detections: List[DetectionBox]
    fire_confidence: float
    smoke_confidence: float
    frame_id: Optional[int] = None
    inference_latency_ms: Optional[float] = None
    timestamp: Optional[str] = None
    simulation_active: bool
    inference_valid: bool = False
    inference_fresh: bool = False
    last_successful_inference_at: Optional[str] = None
    inference_failure_reason: Optional[str] = None


class SystemStatusResponse(BaseModel):
    detection_state: Literal["NORMAL", "SUSPECT", "ALARM", "FAULT"]
    state_reason: str
    device_health: Literal["OK", "DEGRADED", "FAULT"]
    health_reason: str
    alarm_status: Literal["NONE", "SUSPECT", "ALARM"]
    alarm_reason: str
    camera_fps: float
    inference_fps: float
    capture_interval_s: float = 1.0
    frame_age_s: Optional[float] = None
    image_stale: bool = True
    sync_errors: int = 0
    duplicate_frames: int = 0
    model_available: bool
    inference_valid: bool = False
    inference_fresh: bool = False
    inference_failure_reason: Optional[str] = None
    sensor_calibrated: bool
    simulation_active: bool
    last_transition_at: Optional[str] = None
    commanded_led_state: str = "NONE"
    commanded_led_char: Optional[str] = None
    last_led_command_at: Optional[str] = None
    led_hardware_verified: bool = False
    alarm_audible_active: bool = False
    alarm_muted: bool = False
    alarm_enabled: bool = True
    alarm_simulation_suppressed: bool = False
    alarm_last_error: Optional[str] = None


class AlarmMuteRequest(BaseModel):
    muted: bool


class EventItem(BaseModel):
    id: int
    timestamp: str
    event_type: str
    severity: str
    previous_state: Optional[str] = None
    new_state: str
    reason: str
    mq2_raw: Optional[int] = None
    fire_confidence: Optional[float] = None
    smoke_confidence: Optional[float] = None
    frame_id: Optional[int] = None
    snapshot_path: Optional[str] = None
    source_mode: str
    temperature_c: Optional[float] = None
    humidity_pct: Optional[float] = None


class EventsResponse(BaseModel):
    items: List[EventItem]
    total: int
    limit: int
    offset: int


class CalibrationResponse(BaseModel):
    success: bool
    calibrated: bool
    baseline: Optional[float] = None
    sample_count: int
    message: str


class ConfigSchema(BaseModel):
    yolo_confidence_threshold: float
    fusion_persistence_seconds: float
    fusion_fire_alarm_confidence: float
    mq2_anomaly_threshold: int
    mq2_rolling_window: int
    serial_port: str
    serial_baudrate: int
    capture_interval_s: float = 1.0
    simulation_mode: bool
    alarm_enabled: bool = True
    alarm_auto_clear_seconds: float = 0.0
    temp_threshold_c: float = 45.0
    temp_rate_of_rise_threshold_c_per_min: float = 4.0
    corroborated_gas_temp_alarm_enabled: bool = True
    unvalidated_defaults_notice: str = (
        "Thresholds are unvalidated academic prototype defaults; calibrate before use."
    )


class ConfigUpdateRequest(BaseModel):
    yolo_confidence_threshold: Optional[float] = Field(default=None, ge=0.05, le=0.99)
    fusion_persistence_seconds: Optional[float] = Field(default=None, ge=0.0, le=30.0)
    fusion_fire_alarm_confidence: Optional[float] = Field(default=None, ge=0.1, le=0.99)
    mq2_anomaly_threshold: Optional[int] = Field(default=None, ge=10, le=4095)
    mq2_rolling_window: Optional[int] = Field(default=None, ge=1, le=100)
    serial_port: Optional[str] = Field(default=None, min_length=1)
    serial_baudrate: Optional[int] = Field(default=None, ge=9600, le=4000000)
    capture_interval_s: Optional[float] = Field(default=None, ge=0.2, le=60.0)
    simulation_mode: Optional[bool] = None
    alarm_enabled: Optional[bool] = None
    alarm_auto_clear_seconds: Optional[float] = Field(default=None, ge=0.0, le=300.0)
    temp_threshold_c: Optional[float] = Field(default=None, ge=20.0, le=120.0)
    temp_rate_of_rise_threshold_c_per_min: Optional[float] = Field(default=None, ge=0.5, le=60.0)
    corroborated_gas_temp_alarm_enabled: Optional[bool] = None
