import threading
import time
from collections import deque
from dataclasses import dataclass
from typing import Deque, List, Optional

from app.schemas.models import CalibrationResponse, TelemetryHistoryPoint


@dataclass
class SensorSample:
    timestamp_iso: str
    monotonic_ts: float
    mq2_raw: int
    rolling_avg: float
    baseline: Optional[float]
    threshold_line: Optional[float]
    anomaly: bool
    frame_id: Optional[int]
    uptime_ms: Optional[int]
    temperature_c: Optional[float] = None
    humidity_pct: Optional[float] = None
    dht_valid: bool = False
    dht_age_ms: Optional[int] = None


class SensorService:
    """
    Processes raw 12-bit MQ-135 gas ADC readings and DHT11 temperature/humidity.
    Never fabricates ppm, AQI, or missing DHT11 values.
    """

    def __init__(
        self,
        rolling_window: int = 10,
        anomaly_threshold: int = 250,
        history_seconds: int = 60,
        gas_saturation_threshold: int = 3950,
        temp_threshold_c: float = 45.0,
        temp_rate_of_rise_threshold_c_per_min: float = 4.0,
        dht_stale_seconds: float = 10.0,
    ) -> None:
        self._lock = threading.Lock()
        self._rolling_window = rolling_window
        self._anomaly_threshold = anomaly_threshold
        self._history_seconds = history_seconds
        self._gas_saturation_threshold = gas_saturation_threshold
        self._temp_threshold_c = temp_threshold_c
        self._temp_ror_threshold = temp_rate_of_rise_threshold_c_per_min
        self._dht_stale_seconds = dht_stale_seconds

        self._recent_raw: Deque[int] = deque(maxlen=rolling_window)
        self._history: Deque[SensorSample] = deque()
        self._baseline: Optional[float] = None
        self._latest: Optional[SensorSample] = None

    def update_config(
        self,
        *,
        rolling_window: Optional[int] = None,
        anomaly_threshold: Optional[int] = None,
        temp_threshold_c: Optional[float] = None,
        temp_rate_of_rise_threshold_c_per_min: Optional[float] = None,
    ) -> None:
        with self._lock:
            if rolling_window is not None and rolling_window != self._rolling_window:
                self._rolling_window = rolling_window
                self._recent_raw = deque(self._recent_raw, maxlen=rolling_window)
            if anomaly_threshold is not None:
                self._anomaly_threshold = anomaly_threshold
            if temp_threshold_c is not None:
                self._temp_threshold_c = temp_threshold_c
            if temp_rate_of_rise_threshold_c_per_min is not None:
                self._temp_ror_threshold = temp_rate_of_rise_threshold_c_per_min

    def record_reading(
        self,
        *,
        mq2_raw: int,
        timestamp_iso: str,
        frame_id: Optional[int] = None,
        uptime_ms: Optional[int] = None,
        temperature_c: Optional[float] = None,
        humidity_pct: Optional[float] = None,
        dht_valid: bool = False,
        dht_age_ms: Optional[int] = None,
        monotonic_ts: Optional[float] = None,
    ) -> SensorSample:
        now_mono = time.monotonic() if monotonic_ts is None else monotonic_ts
        with self._lock:
            self._recent_raw.append(mq2_raw)
            rolling_avg = sum(self._recent_raw) / len(self._recent_raw)

            if self._baseline is not None:
                threshold_line = self._baseline + self._anomaly_threshold
                anomaly = rolling_avg >= threshold_line
            else:
                threshold_line = None
                anomaly = False

            sample = SensorSample(
                timestamp_iso=timestamp_iso,
                monotonic_ts=now_mono,
                mq2_raw=mq2_raw,
                rolling_avg=round(rolling_avg, 2),
                baseline=round(self._baseline, 2) if self._baseline is not None else None,
                threshold_line=round(threshold_line, 2) if threshold_line is not None else None,
                anomaly=anomaly,
                frame_id=frame_id,
                uptime_ms=uptime_ms,
                temperature_c=temperature_c if dht_valid else None,
                humidity_pct=humidity_pct if dht_valid else None,
                dht_valid=dht_valid,
                dht_age_ms=dht_age_ms,
            )
            self._latest = sample
            self._history.append(sample)
            self._prune_history_unlocked(now_mono)
            return sample

    def _prune_history_unlocked(self, now_mono: float) -> None:
        cutoff = now_mono - self._history_seconds
        while self._history and self._history[0].monotonic_ts < cutoff:
            self._history.popleft()

    def _compute_temp_rate_of_rise_unlocked(self, now_mono: float) -> Optional[float]:
        """Compute temperature rate-of-rise (°C/min) over valid DHT11 samples in last 30s."""
        cutoff = now_mono - 30.0
        valid_pts = [
            s
            for s in self._history
            if s.monotonic_ts >= cutoff
            and s.dht_valid
            and s.temperature_c is not None
            and (s.dht_age_ms is None or s.dht_age_ms <= self._dht_stale_seconds * 1000.0)
        ]
        if len(valid_pts) < 2:
            return None
        dt_s = valid_pts[-1].monotonic_ts - valid_pts[0].monotonic_ts
        if dt_s < 4.0:
            return None
        d_temp = valid_pts[-1].temperature_c - valid_pts[0].temperature_c  # type: ignore[operator]
        return round((d_temp / dt_s) * 60.0, 2)

    def establish_baseline(self) -> CalibrationResponse:
        with self._lock:
            if not self._recent_raw:
                return CalibrationResponse(
                    success=False,
                    calibrated=self._baseline is not None,
                    baseline=round(self._baseline, 2) if self._baseline is not None else None,
                    sample_count=0,
                    message="No valid MQ-135 readings available yet to establish baseline.",
                )
            if self._latest is not None and (time.monotonic() - self._latest.monotonic_ts) > 5.0:
                return CalibrationResponse(
                    success=False,
                    calibrated=self._baseline is not None,
                    baseline=round(self._baseline, 2) if self._baseline is not None else None,
                    sample_count=0,
                    message="Latest MQ-135 reading is stale; connect device before calibrating.",
                )

            samples = list(self._recent_raw)
            mean_val = sum(samples) / len(samples)
            if mean_val >= self._gas_saturation_threshold:
                return CalibrationResponse(
                    success=False,
                    calibrated=self._baseline is not None,
                    baseline=round(self._baseline, 2) if self._baseline is not None else None,
                    sample_count=len(samples),
                    message=(
                        f"Calibration rejected: MQ-135 ADC is saturated "
                        f"({mean_val:.0f} >= {self._gas_saturation_threshold} ADC). Wait for clean air."
                    ),
                )

            self._baseline = mean_val
            return CalibrationResponse(
                success=True,
                calibrated=True,
                baseline=round(self._baseline, 2),
                sample_count=len(samples),
                message=f"MQ-135 baseline established at {self._baseline:.1f} ADC from {len(samples)} readings.",
            )

    def reset_baseline(self) -> CalibrationResponse:
        with self._lock:
            self._baseline = None
            return CalibrationResponse(
                success=True,
                calibrated=False,
                baseline=None,
                sample_count=0,
                message="MQ-135 baseline cleared. Sensor is now Uncalibrated.",
            )

    def clear_readings(self) -> None:
        with self._lock:
            self._recent_raw.clear()
            self._latest = None

    def get_latest_snapshot(self) -> dict:
        with self._lock:
            now_mono = time.monotonic()
            stale = self._latest is None or (now_mono - self._latest.monotonic_ts) > 5.0
            saturated = (
                self._latest is not None
                and not stale
                and self._latest.mq2_raw >= self._gas_saturation_threshold
            )

            dht_age_ms = self._latest.dht_age_ms if (self._latest and not stale) else None
            dht_valid = bool(self._latest and not stale and self._latest.dht_valid)
            dht_stale = (
                not dht_valid
                or (dht_age_ms is not None and dht_age_ms > self._dht_stale_seconds * 1000.0)
            )
            temp_c = self._latest.temperature_c if (dht_valid and not dht_stale) else None
            hum_pct = self._latest.humidity_pct if (dht_valid and not dht_stale) else None
            temp_ror = (
                self._compute_temp_rate_of_rise_unlocked(now_mono)
                if (dht_valid and not dht_stale)
                else None
            )
            temp_anomaly = bool(
                dht_valid
                and not dht_stale
                and temp_c is not None
                and (
                    temp_c >= self._temp_threshold_c
                    or (temp_ror is not None and temp_ror >= self._temp_ror_threshold)
                )
            )

            return {
                "mq2_raw": self._latest.mq2_raw if self._latest else None,
                "gas_sensor_type": "MQ-135",
                "gas_saturated": saturated,
                "rolling_avg": self._latest.rolling_avg if self._latest else None,
                "baseline": round(self._baseline, 2) if self._baseline is not None else None,
                "threshold": self._anomaly_threshold,
                "calibrated": self._baseline is not None,
                "anomaly": (self._latest.anomaly if (self._latest and not stale) else False),
                "frame_id": self._latest.frame_id if self._latest else None,
                "device_uptime_ms": self._latest.uptime_ms if self._latest else None,
                "host_timestamp": self._latest.timestamp_iso if self._latest else None,
                "stale": stale,
                "temperature_c": temp_c,
                "humidity_pct": hum_pct,
                "dht_valid": dht_valid,
                "dht_age_ms": dht_age_ms,
                "dht_stale": dht_stale,
                "temp_rate_of_rise": temp_ror,
                "temp_anomaly": temp_anomaly,
                "temp_threshold_c": self._temp_threshold_c,
                "temp_rate_of_rise_threshold_c_per_min": self._temp_ror_threshold,
            }

    def get_history(self) -> List[TelemetryHistoryPoint]:
        with self._lock:
            now_mono = time.monotonic()
            self._prune_history_unlocked(now_mono)
            return [
                TelemetryHistoryPoint(
                    timestamp=s.timestamp_iso,
                    mq2_raw=s.mq2_raw,
                    rolling_avg=s.rolling_avg,
                    baseline=s.baseline,
                    threshold_line=s.threshold_line,
                    anomaly=s.anomaly,
                    temperature_c=s.temperature_c,
                    humidity_pct=s.humidity_pct,
                    dht_valid=s.dht_valid,
                )
                for s in self._history
            ]
