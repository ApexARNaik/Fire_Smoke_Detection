import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Literal, Optional

from app.database.db import Database

DetectionState = Literal["NORMAL", "SUSPECT", "ALARM", "FAULT"]
DeviceHealth = Literal["OK", "DEGRADED", "FAULT"]
AlarmStatus = Literal["NONE", "SUSPECT", "ALARM"]


@dataclass
class FusionEvaluation:
    detection_state: DetectionState
    state_reason: str
    device_health: DeviceHealth
    health_reason: str
    alarm_status: AlarmStatus
    alarm_reason: str
    last_transition_at: Optional[str]


class FusionService:
    """
    Configurable rule-based sensor fusion decision engine.
    Maintains separate alarm_status and device_health so a device fault
    never silently hides an active alarm.
    """

    def __init__(
        self,
        db: Database,
        fire_alarm_confidence: float = 0.65,
        persistence_seconds: float = 2.0,
    ) -> None:
        self._db = db
        self._lock = threading.Lock()
        self._fire_alarm_confidence = fire_alarm_confidence
        self._persistence_seconds = persistence_seconds

        self._current_state: DetectionState = "FAULT"
        self._state_reason: str = "System initializing; waiting for hardware or simulation stream."
        self._device_health: DeviceHealth = "FAULT"
        self._health_reason: str = "Camera and sensor disconnected."
        self._alarm_status: AlarmStatus = "NONE"
        self._alarm_reason: str = "No fire or smoke alarm active."
        self._last_transition_at: Optional[str] = None

        self._fire_persist_start: Optional[float] = None
        self._smoke_persist_start: Optional[float] = None

    def update_config(
        self,
        *,
        fire_alarm_confidence: Optional[float] = None,
        persistence_seconds: Optional[float] = None,
    ) -> None:
        with self._lock:
            if fire_alarm_confidence is not None:
                self._fire_alarm_confidence = fire_alarm_confidence
            if persistence_seconds is not None:
                self._persistence_seconds = persistence_seconds

    def evaluate(
        self,
        *,
        camera_available: bool,
        serial_connected: bool,
        simulation_active: bool,
        sensor_stale: bool,
        sensor_calibrated: bool,
        model_available: bool,
        fire_confidence: float,
        smoke_confidence: float,
        mq2_anomaly: bool,
        mq2_raw: Optional[int],
        frame_id: Optional[int],
        latest_jpeg: Optional[bytes],
    ) -> FusionEvaluation:
        now_mono = time.monotonic()
        with self._lock:
            # 1. Evaluate device health independently
            link_ok = simulation_active or serial_connected
            if not link_ok or not camera_available or sensor_stale:
                device_health: DeviceHealth = "FAULT"
                if not link_ok:
                    health_reason = "ESP32 serial connection lost or disconnected."
                elif not camera_available:
                    health_reason = "Camera frame stream unavailable."
                else:
                    health_reason = "MQ-2 telemetry is stale (>5s without update)."
            elif not model_available or not sensor_calibrated:
                device_health = "DEGRADED"
                parts = []
                if not model_available:
                    parts.append("YOLO model not loaded (limited operating mode)")
                if not sensor_calibrated:
                    parts.append("MQ-2 uncalibrated (cannot confirm normal gas conditions)")
                health_reason = "; ".join(parts)
            else:
                device_health = "OK"
                health_reason = "Camera, MQ-2 sensor, and YOLO model operational."

            # 2. Evaluate alarm status independently (fault does not hide alarm)
            has_fire = fire_confidence > 0.0
            has_smoke = smoke_confidence > 0.0
            high_conf_fire = fire_confidence >= self._fire_alarm_confidence

            if high_conf_fire:
                if self._fire_persist_start is None:
                    self._fire_persist_start = now_mono
                fire_elapsed = now_mono - self._fire_persist_start
            else:
                self._fire_persist_start = None
                fire_elapsed = 0.0

            if has_smoke:
                if self._smoke_persist_start is None:
                    self._smoke_persist_start = now_mono
                smoke_elapsed = now_mono - self._smoke_persist_start
            else:
                self._smoke_persist_start = None
                smoke_elapsed = 0.0

            if high_conf_fire and fire_elapsed >= self._persistence_seconds:
                alarm_status: AlarmStatus = "ALARM"
                alarm_reason = (
                    f"Persistent high-confidence fire detection ({fire_confidence:.2f} >= "
                    f"{self._fire_alarm_confidence:.2f} for {fire_elapsed:.1f}s)."
                )
            elif has_smoke and smoke_elapsed >= self._persistence_seconds and mq2_anomaly:
                alarm_status = "ALARM"
                alarm_reason = (
                    f"Persistent smoke detection ({smoke_confidence:.2f} for {smoke_elapsed:.1f}s) "
                    f"corroborated by MQ-2 anomaly (ADC={mq2_raw})."
                )
            elif has_fire or has_smoke or mq2_anomaly:
                alarm_status = "SUSPECT"
                reasons = []
                if has_fire:
                    reasons.append(f"visual fire ({fire_confidence:.2f})")
                if has_smoke:
                    reasons.append(f"visual smoke ({smoke_confidence:.2f})")
                if mq2_anomaly:
                    reasons.append(f"MQ-2 gas anomaly (ADC={mq2_raw})")
                alarm_reason = "Unconfirmed indicator(s): " + ", ".join(reasons) + "."
            else:
                alarm_status = "NONE"
                alarm_reason = "No fire, smoke, or gas anomaly detected."

            # 3. Combine into overall demonstration detection_state
            if alarm_status == "ALARM":
                new_state: DetectionState = "ALARM"
                state_reason = alarm_reason
                if device_health == "FAULT":
                    state_reason = f"{alarm_reason} [Note: {health_reason}]"
            elif device_health == "FAULT":
                new_state = "FAULT"
                state_reason = health_reason
            elif alarm_status == "SUSPECT":
                new_state = "SUSPECT"
                state_reason = alarm_reason
            elif not sensor_calibrated:
                # Uncalibrated sensors must not be described as confirming normal conditions
                new_state = "FAULT"
                state_reason = (
                    "MQ-2 sensor uncalibrated — establish baseline before confirming NORMAL state."
                )
            elif not model_available:
                new_state = "NORMAL"
                state_reason = (
                    "MQ-2 within baseline; limited operating mode (YOLO model not loaded)."
                )
            else:
                new_state = "NORMAL"
                state_reason = "Camera and calibrated MQ-2 nominal; no fire or smoke detected."

            # 4. Record state transitions in SQLite
            if new_state != self._current_state:
                prev_state = self._current_state
                self._current_state = new_state
                ts = datetime.now(timezone.utc).isoformat()
                self._last_transition_at = ts

                snapshot_path = None
                if new_state == "ALARM":
                    snapshot_path = self._db.save_snapshot(latest_jpeg, frame_id)

                severity = {
                    "ALARM": "CRITICAL",
                    "SUSPECT": "WARNING",
                    "FAULT": "ERROR",
                    "NORMAL": "INFO",
                }[new_state]

                source_mode = "simulation" if simulation_active else "hardware"
                self._db.insert_event(
                    event_type="STATE_TRANSITION" if new_state != "ALARM" else "ALARM_TRIGGERED",
                    severity=severity,
                    previous_state=prev_state,
                    new_state=new_state,
                    reason=state_reason,
                    mq2_raw=mq2_raw,
                    fire_confidence=fire_confidence,
                    smoke_confidence=smoke_confidence,
                    frame_id=frame_id,
                    snapshot_path=snapshot_path,
                    source_mode=source_mode,
                    timestamp=ts,
                )

            self._state_reason = state_reason
            self._device_health = device_health
            self._health_reason = health_reason
            self._alarm_status = alarm_status
            self._alarm_reason = alarm_reason

            return FusionEvaluation(
                detection_state=self._current_state,
                state_reason=self._state_reason,
                device_health=self._device_health,
                health_reason=self._health_reason,
                alarm_status=self._alarm_status,
                alarm_reason=self._alarm_reason,
                last_transition_at=self._last_transition_at,
            )
