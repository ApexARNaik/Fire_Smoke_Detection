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
    3-modality rule-based sensor fusion decision engine:
      1. Fire-only YOLO visual detection
      2. MQ-135 gas anomaly (baseline-relative ADC)
      3. DHT11 temperature & temperature rate-of-rise (humidity alone never triggers fire)
    """

    def __init__(
        self,
        db: Database,
        fire_alarm_confidence: float = 0.65,
        persistence_seconds: float = 2.0,
        alarm_auto_clear_seconds: float = 0.0,
        corroborated_gas_temp_alarm_enabled: bool = True,
        poll_interval_s: float = 0.2,
    ) -> None:
        self._db = db
        self._lock = threading.Lock()
        self._fire_alarm_confidence = fire_alarm_confidence
        self._persistence_seconds = persistence_seconds
        self._alarm_auto_clear_seconds = alarm_auto_clear_seconds
        self._corroborated_gas_temp_alarm_enabled = corroborated_gas_temp_alarm_enabled
        self._poll_interval_s = poll_interval_s

        self._current_state: DetectionState = "FAULT"
        self._state_reason: str = "System initializing; waiting for hardware or simulation stream."
        self._device_health: DeviceHealth = "FAULT"
        self._health_reason: str = "Camera and sensors disconnected."
        self._alarm_status: AlarmStatus = "NONE"
        self._alarm_reason: str = "No fire, gas, or temperature anomaly active."
        self._last_transition_at: Optional[str] = None

        self._fire_persist_start: Optional[float] = None
        self._fire_persist_elapsed: float = 0.0
        self._last_inference_seq: Optional[int] = None
        self._last_eval_fire_active: bool = False

        # Separate persistence for corroborated MQ-135 + DHT11 temperature alarm
        self._gas_temp_persist_start: Optional[float] = None
        self._gas_temp_persist_elapsed: float = 0.0

        # Confirmed alarm latching & sustained-negative auto-clear tracking
        self._confirmed_alarm_active: bool = False
        self._confirmed_alarm_reason: str = ""
        self._negative_clear_start: Optional[float] = None
        self._negative_clear_elapsed: float = 0.0
        self._last_clear_seq: Optional[int] = None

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
            inference_valid=det.get("inference_valid", True),
            inference_failure_reason=det.get("inference_failure_reason"),
            fire_confidence=det["fire_confidence"],
            mq2_anomaly=sensor_snap["anomaly"],
            mq2_raw=sensor_snap["mq2_raw"],
            dht_valid=sensor_snap.get("dht_valid", False),
            dht_stale=sensor_snap.get("dht_stale", True),
            temperature_c=sensor_snap.get("temperature_c"),
            humidity_pct=sensor_snap.get("humidity_pct"),
            temp_rate_of_rise=sensor_snap.get("temp_rate_of_rise"),
            temp_anomaly=sensor_snap.get("temp_anomaly", False),
            frame_id=sensor_snap["frame_id"],
            latest_jpeg=latest_jpeg,
            inference_seq=det.get("inference_seq"),
        )

        self._serial_service.set_desired_led_state(eval_res.detection_state)
        if self._alarm_service is not None:
            self._alarm_service.update_alarm_state(
                alarm_active=(eval_res.alarm_status == "ALARM"),
                simulation_active=serial_status["simulation_active"],
            )
        return eval_res

    def acknowledge_alarm(self) -> tuple[bool, str]:
        """Explicitly clear a confirmed active alarm."""
        with self._lock:
            if not self._confirmed_alarm_active:
                return False, "No active confirmed alarm to clear."
            self._confirmed_alarm_active = False
            self._confirmed_alarm_reason = ""
            self._fire_persist_start = None
            self._fire_persist_elapsed = 0.0
            self._last_eval_fire_active = False
            self._gas_temp_persist_start = None
            self._gas_temp_persist_elapsed = 0.0
            self._negative_clear_start = None
            self._negative_clear_elapsed = 0.0
            self._alarm_status = "NONE"
            self._alarm_reason = "Confirmed alarm acknowledged and cleared by operator."
            ts = datetime.now(timezone.utc).isoformat()
            self._last_transition_at = ts
            self._db.insert_event(
                event_type="ALARM_ACKNOWLEDGED",
                severity="INFO",
                previous_state=self._current_state,
                new_state="FAULT" if self._device_health != "OK" else "NORMAL",
                reason="Confirmed alarm explicitly acknowledged and cleared by operator.",
                mq2_raw=None,
                fire_confidence=None,
                smoke_confidence=None,
                frame_id=None,
                snapshot_path=None,
                source_mode="operator",
                timestamp=ts,
            )
            self._current_state = "FAULT" if self._device_health != "OK" else "NORMAL"
            self._state_reason = self._alarm_reason
        if self._alarm_service is not None:
            self._alarm_service.update_alarm_state(
                alarm_active=False,
                simulation_active=self._serial_service.is_simulation_active() if self._serial_service else False,
            )
        return True, "Confirmed alarm acknowledged and cleared."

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
        alarm_auto_clear_seconds: Optional[float] = None,
        corroborated_gas_temp_alarm_enabled: Optional[bool] = None,
    ) -> None:
        with self._lock:
            if fire_alarm_confidence is not None:
                self._fire_alarm_confidence = fire_alarm_confidence
            if persistence_seconds is not None:
                self._persistence_seconds = persistence_seconds
            if alarm_auto_clear_seconds is not None:
                self._alarm_auto_clear_seconds = alarm_auto_clear_seconds
            if corroborated_gas_temp_alarm_enabled is not None:
                self._corroborated_gas_temp_alarm_enabled = corroborated_gas_temp_alarm_enabled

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
        inference_valid: bool = True,
        inference_failure_reason: Optional[str] = None,
        inference_seq: Optional[int] = None,
        dht_valid: bool = True,
        dht_stale: bool = False,
        temperature_c: Optional[float] = None,
        humidity_pct: Optional[float] = None,
        temp_rate_of_rise: Optional[float] = None,
        temp_anomaly: bool = False,
    ) -> FusionEvaluation:
        now_mono = time.monotonic()
        with self._lock:
            dht_ok = dht_valid and not dht_stale

            # 1. Evaluate device health independently
            link_ok = simulation_active or serial_connected
            if not link_ok or not camera_available or sensor_stale:
                device_health: DeviceHealth = "FAULT"
                if not link_ok:
                    health_reason = "ESP32 serial connection lost or disconnected."
                elif not camera_available:
                    health_reason = "Camera frame stream unavailable."
                else:
                    health_reason = "Sensor telemetry is stale (>5s without update)."
            elif not model_available or not inference_valid or not sensor_calibrated or not dht_ok:
                device_health = "DEGRADED"
                parts = []
                if not model_available:
                    parts.append(model_status)
                elif not inference_valid:
                    parts.append(inference_failure_reason or "Inference result invalid/unavailable")
                if not sensor_calibrated:
                    parts.append("MQ-135 uncalibrated (cannot confirm normal gas conditions)")
                if not dht_ok:
                    parts.append("DHT11 reading invalid or stale")
                health_reason = "; ".join(parts)
            else:
                device_health = "OK"
                health_reason = "Camera, MQ-135, DHT11, and fire-only YOLO model operational."

            # 2. Evaluate fresh inference evidence
            vision_usable = camera_available and model_available and inference_valid
            if not vision_usable:
                self._fire_persist_start = None
                self._fire_persist_elapsed = 0.0
                self._last_inference_seq = None
                self._last_eval_fire_active = False
                effective_fire_conf = 0.0
            else:
                effective_fire_conf = fire_confidence

            has_fire = effective_fire_conf > 0.0
            high_conf_fire = effective_fire_conf >= self._fire_alarm_confidence

            is_fresh_inference = (
                inference_seq is None or inference_seq != self._last_inference_seq
            )
            if vision_usable and is_fresh_inference:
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
            valid_mq135_anomaly = mq2_anomaly and not sensor_stale
            valid_temp_anomaly = temp_anomaly and dht_ok and not sensor_stale

            # Separate persistence for corroborated MQ-135 + DHT11 temperature alarm
            if self._corroborated_gas_temp_alarm_enabled and valid_mq135_anomaly and valid_temp_anomaly:
                if self._gas_temp_persist_start is None:
                    self._gas_temp_persist_start = now_mono
                    self._gas_temp_persist_elapsed = 0.0
                else:
                    self._gas_temp_persist_elapsed = now_mono - self._gas_temp_persist_start
            else:
                self._gas_temp_persist_start = None
                self._gas_temp_persist_elapsed = 0.0

            corroborated_gas_temp_alarm = (
                self._corroborated_gas_temp_alarm_enabled
                and valid_mq135_anomaly
                and valid_temp_anomaly
                and self._gas_temp_persist_elapsed >= self._persistence_seconds
            )

            # 3. Alarm confirmation & preservation across faults
            if high_conf_fire and fire_elapsed >= self._persistence_seconds:
                self._confirmed_alarm_active = True
                reason = (
                    f"Persistent high-confidence fire detection ({effective_fire_conf:.2f} >= "
                    f"{self._fire_alarm_confidence:.2f} for {fire_elapsed:.1f}s)"
                )
                extra = []
                if valid_mq135_anomaly:
                    extra.append(f"MQ-135 gas anomaly (ADC={mq2_raw})")
                if valid_temp_anomaly and temperature_c is not None:
                    extra.append(f"DHT11 temp={temperature_c:.1f}°C")
                if extra:
                    reason += ", corroborated by " + " & ".join(extra) + "."
                else:
                    reason += "."
                self._confirmed_alarm_reason = reason
                self._negative_clear_start = None
                self._negative_clear_elapsed = 0.0
            elif corroborated_gas_temp_alarm:
                self._confirmed_alarm_active = True
                ror_str = f", RoR={temp_rate_of_rise:.1f}°C/min" if temp_rate_of_rise is not None else ""
                self._confirmed_alarm_reason = (
                    f"Persistent corroborated MQ-135 gas anomaly (ADC={mq2_raw}) and "
                    f"DHT11 temperature anomaly ({temperature_c:.1f}°C{ror_str}) "
                    f"for {self._gas_temp_persist_elapsed:.1f}s."
                )
                self._negative_clear_start = None
                self._negative_clear_elapsed = 0.0
            elif self._confirmed_alarm_active:
                all_valid_negative = (
                    self._alarm_auto_clear_seconds > 0.0
                    and link_ok
                    and vision_usable
                    and not sensor_stale
                    and dht_ok
                    and effective_fire_conf == 0.0
                    and not valid_mq135_anomaly
                    and not valid_temp_anomaly
                )
                if all_valid_negative and (inference_seq is None or inference_seq != self._last_clear_seq):
                    self._last_clear_seq = inference_seq
                    if self._negative_clear_start is None:
                        self._negative_clear_start = now_mono
                        self._negative_clear_elapsed = 0.0
                    else:
                        self._negative_clear_elapsed = now_mono - self._negative_clear_start
                    if self._negative_clear_elapsed >= self._alarm_auto_clear_seconds:
                        self._confirmed_alarm_active = False
                        self._confirmed_alarm_reason = ""
                        self._negative_clear_start = None
                        self._negative_clear_elapsed = 0.0
                elif not all_valid_negative:
                    self._negative_clear_start = None
                    self._negative_clear_elapsed = 0.0

            if self._confirmed_alarm_active:
                alarm_status: AlarmStatus = "ALARM"
                alarm_reason = self._confirmed_alarm_reason
            elif has_fire or valid_mq135_anomaly or valid_temp_anomaly:
                alarm_status = "SUSPECT"
                reasons = []
                if has_fire:
                    reasons.append(f"unconfirmed visual fire ({effective_fire_conf:.2f})")
                if valid_mq135_anomaly:
                    reasons.append(f"MQ-135 gas anomaly (ADC={mq2_raw})")
                if valid_temp_anomaly:
                    t_desc = f"{temperature_c:.1f}°C" if temperature_c is not None else "elevated"
                    if temp_rate_of_rise is not None:
                        t_desc += f", RoR={temp_rate_of_rise:.1f}°C/min"
                    reasons.append(f"DHT11 temperature anomaly ({t_desc})")
                alarm_reason = "Suspicious indicator(s): " + ", ".join(reasons) + "."
            else:
                alarm_status = "NONE"
                alarm_reason = "No fire, gas, or temperature anomaly detected."

            # 4. Combine into overall detection_state
            if alarm_status == "ALARM":
                new_state: DetectionState = "ALARM"
                state_reason = alarm_reason
                if device_health != "OK":
                    state_reason = f"{alarm_reason} [Device {device_health}: {health_reason}]"
            elif device_health == "FAULT":
                new_state = "FAULT"
                state_reason = health_reason
            elif alarm_status == "SUSPECT":
                new_state = "SUSPECT"
                state_reason = alarm_reason
            elif not model_available or not inference_valid:
                new_state = "FAULT"
                state_reason = (
                    f"{model_status}; visual fire detection unavailable."
                    if not model_available
                    else f"{inference_failure_reason or 'Inference invalid'}; cannot confirm NORMAL."
                )
            elif not sensor_calibrated:
                new_state = "FAULT"
                state_reason = (
                    "MQ-135 sensor uncalibrated — establish baseline before confirming NORMAL state."
                )
            elif not dht_ok:
                new_state = "FAULT"
                state_reason = "DHT11 temperature/humidity invalid or stale — cannot confirm NORMAL state."
            else:
                new_state = "NORMAL"
                state_reason = "Camera, fire-only YOLO, MQ-135, and DHT11 nominal."

            # 5. Record state transitions in SQLite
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
                    temperature_c=temperature_c,
                    humidity_pct=humidity_pct,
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
