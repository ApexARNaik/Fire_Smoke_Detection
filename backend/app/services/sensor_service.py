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


class SensorService:
    """Processes raw 12-bit MQ-2 ADC readings without fabricating ppm calibration."""

    def __init__(
        self,
        rolling_window: int = 10,
        anomaly_threshold: int = 250,
        history_seconds: int = 60,
    ) -> None:
        self._lock = threading.Lock()
        self._rolling_window = rolling_window
        self._anomaly_threshold = anomaly_threshold
        self._history_seconds = history_seconds

        self._recent_raw: Deque[int] = deque(maxlen=rolling_window)
        self._history: Deque[SensorSample] = deque()
        self._baseline: Optional[float] = None
        self._latest: Optional[SensorSample] = None

    def update_config(
        self,
        *,
        rolling_window: Optional[int] = None,
        anomaly_threshold: Optional[int] = None,
    ) -> None:
        with self._lock:
            if rolling_window is not None and rolling_window != self._rolling_window:
                self._rolling_window = rolling_window
                self._recent_raw = deque(self._recent_raw, maxlen=rolling_window)
            if anomaly_threshold is not None:
                self._anomaly_threshold = anomaly_threshold

    def record_reading(
        self,
        *,
        mq2_raw: int,
        timestamp_iso: str,
        frame_id: Optional[int] = None,
        uptime_ms: Optional[int] = None,
    ) -> SensorSample:
        now_mono = time.monotonic()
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
            )
            self._latest = sample
            self._history.append(sample)
            self._prune_history_unlocked(now_mono)
            return sample

    def _prune_history_unlocked(self, now_mono: float) -> None:
        cutoff = now_mono - self._history_seconds
        while self._history and self._history[0].monotonic_ts < cutoff:
            self._history.popleft()

    def establish_baseline(self) -> CalibrationResponse:
        with self._lock:
            if not self._recent_raw:
                return CalibrationResponse(
                    success=False,
                    calibrated=self._baseline is not None,
                    baseline=round(self._baseline, 2) if self._baseline is not None else None,
                    sample_count=0,
                    message="No valid MQ-2 readings available yet to establish baseline.",
                )
            if self._latest is not None and (time.monotonic() - self._latest.monotonic_ts) > 5.0:
                return CalibrationResponse(
                    success=False,
                    calibrated=self._baseline is not None,
                    baseline=round(self._baseline, 2) if self._baseline is not None else None,
                    sample_count=0,
                    message="Latest MQ-2 reading is stale; connect device before calibrating.",
                )

            samples = list(self._recent_raw)
            self._baseline = sum(samples) / len(samples)
            return CalibrationResponse(
                success=True,
                calibrated=True,
                baseline=round(self._baseline, 2),
                sample_count=len(samples),
                message=f"Baseline established at {self._baseline:.1f} ADC from {len(samples)} readings.",
            )

    def reset_baseline(self) -> CalibrationResponse:
        with self._lock:
            self._baseline = None
            return CalibrationResponse(
                success=True,
                calibrated=False,
                baseline=None,
                sample_count=0,
                message="Baseline cleared. Sensor is now Uncalibrated.",
            )

    def clear_readings(self) -> None:
        with self._lock:
            self._recent_raw.clear()
            self._latest = None

    def get_latest_snapshot(self) -> dict:
        with self._lock:
            now_mono = time.monotonic()
            stale = self._latest is None or (now_mono - self._latest.monotonic_ts) > 5.0
            return {
                "mq2_raw": self._latest.mq2_raw if self._latest else None,
                "rolling_avg": self._latest.rolling_avg if self._latest else None,
                "baseline": round(self._baseline, 2) if self._baseline is not None else None,
                "threshold": self._anomaly_threshold,
                "calibrated": self._baseline is not None,
                "anomaly": (self._latest.anomaly if (self._latest and not stale) else False),
                "frame_id": self._latest.frame_id if self._latest else None,
                "device_uptime_ms": self._latest.uptime_ms if self._latest else None,
                "host_timestamp": self._latest.timestamp_iso if self._latest else None,
                "stale": stale,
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
                )
                for s in self._history
            ]
