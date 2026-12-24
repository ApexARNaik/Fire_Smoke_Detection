export type DetectionState = "NORMAL" | "SUSPECT" | "ALARM" | "FAULT";
export type DeviceHealth = "OK" | "DEGRADED" | "FAULT";
export type AlarmStatus = "NONE" | "SUSPECT" | "ALARM";

export interface HealthResponse {
  status: "ok" | "degraded";
  serial_connected: boolean;
  camera_available: boolean;
  model_available: boolean;
  model_status: string;
  latest_data_timestamp: string | null;
  simulation_active: boolean;
}

export interface SerialPortInfo {
  device: string;
  description: string;
  hwid: string;
}

export interface TelemetryLatest {
  mq2_raw: number | null;
  gas_sensor_type?: string;
  gas_saturated?: boolean;
  rolling_avg: number | null;
  baseline: number | null;
  threshold: number;
  calibrated: boolean;
  anomaly: boolean;
  frame_id: number | null;
  device_uptime_ms: number | null;
  host_timestamp: string | null;
  stale: boolean;
  simulation_active: boolean;
  temperature_c?: number | null;
  humidity_pct?: number | null;
  dht_valid?: boolean;
  dht_age_ms?: number | null;
  dht_stale?: boolean;
  temp_rate_of_rise?: number | null;
  temp_anomaly?: boolean;
  temp_threshold_c?: number;
  temp_rate_of_rise_threshold_c_per_min?: number;
}

export interface TelemetryHistoryPoint {
  timestamp: string;
  mq2_raw: number;
  rolling_avg: number;
  baseline: number | null;
  threshold_line: number | null;
  anomaly: boolean;
  temperature_c?: number | null;
  humidity_pct?: number | null;
  dht_valid?: boolean;
}

export interface TelemetryHistoryResponse {
  points: TelemetryHistoryPoint[];
  baseline: number | null;
  threshold: number;
  calibrated: boolean;
  simulation_active: boolean;
}

export interface DetectionBox {
  label: string;
  category: "fire" | "smoke" | "other";
  confidence: number;
  bbox: number[];
}

export interface DetectionsLatestResponse {
  model_available: boolean;
  model_status: string;
  detections: DetectionBox[];
  fire_confidence: number;
  smoke_confidence: number;
  frame_id: number | null;
  inference_latency_ms: number | null;
  timestamp: string | null;
  simulation_active: boolean;
  inference_valid?: boolean;
  inference_fresh?: boolean;
  last_successful_inference_at?: string | null;
  inference_failure_reason?: string | null;
}

export interface SystemStatusResponse {
  detection_state: DetectionState;
  state_reason: string;
  device_health: DeviceHealth;
  health_reason: string;
  alarm_status: AlarmStatus;
  alarm_reason: string;
  camera_fps: number;
  inference_fps: number;
  capture_interval_s?: number;
  frame_age_s?: number | null;
  image_stale?: boolean;
  sync_errors?: number;
  duplicate_frames?: number;
  model_available: boolean;
  inference_valid?: boolean;
  inference_fresh?: boolean;
  inference_failure_reason?: string | null;
  sensor_calibrated: boolean;
  simulation_active: boolean;
  last_transition_at: string | null;
  commanded_led_state: string;
  commanded_led_char: string | null;
  last_led_command_at: string | null;
  led_hardware_verified: boolean;
  alarm_audible_active: boolean;
  alarm_muted: boolean;
  alarm_enabled: boolean;
  alarm_simulation_suppressed: boolean;
  alarm_last_error: string | null;
}

export interface EventItem {
  id: number;
  timestamp: string;
  event_type: string;
  severity: string;
  previous_state: string | null;
  new_state: string;
  reason: string;
  mq2_raw: number | null;
  fire_confidence: number | null;
  smoke_confidence: number | null;
  frame_id: number | null;
  snapshot_path: string | null;
  source_mode: string;
  temperature_c?: number | null;
  humidity_pct?: number | null;
}

export interface EventsResponse {
  items: EventItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface ConfigSchema {
  yolo_confidence_threshold: number;
  fusion_persistence_seconds: number;
  fusion_fire_alarm_confidence: number;
  mq2_anomaly_threshold: number;
  mq2_rolling_window: number;
  serial_port: string;
  serial_baudrate: number;
  simulation_mode: boolean;
  unvalidated_defaults_notice: string;
}

export interface ActionResponse {
  success: boolean;
  message: string;
}

export interface CalibrationResponse {
  success: boolean;
  calibrated: boolean;
  baseline: number | null;
  sample_count: number;
  message: string;
}
