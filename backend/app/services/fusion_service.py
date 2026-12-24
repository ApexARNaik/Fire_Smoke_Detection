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
    Configurable rule-based sensor fusion decision engine (fire-only vision + MQ-2 gas).
    Runs continuously in an independent background worker thread so alarms and SQLite
    events are recorded even when the dashboard is closed.
    """

    def __init__(
        self,
        db: Database,
        fire_alarm_confidence: float = 0.65,
        persistence_seconds: float = 2.0,
        poll_interval_s: float = 0.2,
    ) -> None:
        self._db = db
        self._lock = threading.Lock()
        self._fire_alarm_confidence = fire_alarm_confidence
        self._persistence_seconds = persistence_seconds
        self._poll_interval_s = poll_interval_s

        self._current_state: DetectionState = "FAULT"
        self._state_reason: str = "System initializing; waiting for hardware or simulation stream."
        self._device_health: DeviceHealth = "FAULT"
        self._health_reason: str = "Camera and sensor disconnected."
        self._alarm_status: AlarmStatus = "NONE"
        self._alarm_reason: str = "No fire or gas anomaly active."
        self._last_transition_at: Optional[str] = None

        self._fire_persist_start: Optional[float] = None
        self._fire_persist_elapsed: float = 0.0
        self._last_inference_seq: Optional[int] = None
        self._last_eval_fire_active: bool = False

        self._serial_service = None
        self._sensor_service = None
        self._inference_service = None
        self._alarm_service = None
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def attach_services(
        self,
        *,
        serial_service,
        sensor_service,
        inference_service,
        alarm_service=None,
    ) -> None:
        self._serial_service = serial_service
        self._sensor_service = sensor_service
        self._inference_service = inference_service
        self._alarm_service = alarm_service

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run_loop, name="fusion-worker", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=3.0)

    def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            if self._serial_service and self._sensor_service and self._inference_service:
                self.evaluate_from_services()
            time.sleep(self._poll_interval_s)

    def evaluate_from_services(self) -> FusionEvaluation:
        serial_status = self._serial_service.get_status()
        sensor_snap = self._sensor_service.get_latest_snapshot()
        det = self._inference_service.get_latest_detections()
        latest_jpeg = self._inference_service.get_latest_jpeg()

        eval_res = self.evaluate(
            camera_available=serial_status["camera_available"],
            serial_connected=serial_status["serial_connected"],
            simulation_active=serial_status["simulation_active"],
            sensor_stale=sensor_snap["stale"],
            sensor_calibrated=sensor_snap["calibrated"],
            model_available=det["model_available"],
            model_status=det["model_status"],
            fire_confidence=det["fire_confidence"],
            mq2_anomaly=sensor_snap["anomaly"],
            mq2_raw=sensor_snap["mq2_raw"],
            frame_id=sensor_snap["frame_id"],
            latest_jpeg=latest_jpeg,
            inference_seq=det.get("inference_seq"),
        )

        # Synchronize physical LED command and laptop audible alarm
        self._serial_service.set_desired_led_state(eval_res.detection_state)
        if self._alarm_service is not None:
            self._alarm_service.update_alarm_state(
                alarm_active=(eval_res.alarm_status == "ALARM"),
                simulation_active=serial_status["simulation_active"],
            )
        return eval_res

    def get_latest_evaluation(self) -> FusionEvaluation:
        with self._lock:
            return FusionEvaluation(
                detection_state=self._current_state,
                state_reason=self._state_reason,
                device_health=self._device_health,
                health_reason=self._health_reason,
                alarm_status=self._alarm_status,
                alarm_reason=self._alarm_reason,
                last_transition_at=self._last_transition_at,
            )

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
        mq2_anomaly: bool,
        mq2_raw: Optional[int],
        frame_id: Optional[int],
        latest_jpeg: Optional[bytes],
        model_status: str = "Model Not Loaded",
        inference_seq: Optional[int] = None,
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
                    parts.append(model_status)
                if not sensor_calibrated:
                    parts.append("MQ-2 uncalibrated (cannot confirm normal gas conditions)")
                health_reason = "; ".join(parts)
            else:
                device_health = "OK"
                health_reason = "Camera, MQ-2 sensor, and fire-only YOLO model operational."

            # 2. Evaluate alarm status independently using fresh inference results only
            if not camera_available or not model_available:
                self._fire_persist_start = None
                self._fire_persist_elapsed = 0.0
                self._last_inference_seq = None
                self._last_eval_fire_active = False
                effective_fire_conf = 0.0
            else:
                effective_fire_conf = fire_confidence

            has_fire = effective_fire_conf > 0.0
            high_conf_fire = effective_fire_conf >= self._fire_alarm_confidence

            # Advance temporal persistence only on fresh inference sequences
            is_fresh_inference = (
                inference_seq is None or inference_seq != self._last_inference_seq
            )
            if is_fresh_inference:
                self._last_inference_seq = inference_seq
                if high_conf_fire:
                    if self._fire_persist_start is None:
                        self._fire_persist_start = now_mono
                        self._fire_persist_elapsed = 0.0
                    else:
                        self._fire_persist_elapsed = now_mono - self._fire_persist_start
                    self._last_eval_fire_active = True
                else:
                    self._fire_persist_start = None
                    self._fire_persist_elapsed = 0.0
                    self._last_eval_fire_active = False

            fire_elapsed = self._fire_persist_elapsed if self._last_eval_fire_active else 0.0

            valid_mq2_anomaly = mq2_anomaly and not sensor_stale

            if high_conf_fire and fire_elapsed >= self._persistence_seconds:
                alarm_status: AlarmStatus = "ALARM"
                alarm_reason = (
                    f"Persistent high-confidence fire detection ({effective_fire_conf:.2f} >= "
                    f"{self._fire_alarm_confidence:.2f} for {fire_elapsed:.1f}s)"
                )
                if valid_mq2_anomaly:
                    alarm_reason += f", corroborated by elevated MQ-2 gas reading (ADC={mq2_raw})."
                else:
                    alarm_reason += "."
            elif has_fire or valid_mq2_anomaly:
                alarm_status = "SUSPECT"
                reasons = []
                if has_fire:
                    reasons.append(f"unconfirmed visual fire ({effective_fire_conf:.2f})")
                if valid_mq2_anomaly:
                    reasons.append(f"MQ-2 gas anomaly (ADC={mq2_raw})")
                alarm_reason = "Suspicious indicator(s): " + ", ".join(reasons) + "."
            else:
                alarm_status = "NONE"
                alarm_reason = "No fire or gas anomaly detected."

            # 3. Combine into overall detection_state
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
            elif not model_available:
                new_state = "FAULT"
                state_reason = f"{model_status}; visual fire detection unavailable."
            elif not sensor_calibrated:
                new_state = "FAULT"
                state_reason = (
                    "MQ-2 sensor uncalibrated — establish baseline before confirming NORMAL state."
                )
            else:
                new_state = "NORMAL"
                state_reason = "Camera, fire-only YOLO model, and calibrated MQ-2 nominal."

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
                    fire_confidence=effective_fire_conf,
                    smoke_confidence=None,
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
