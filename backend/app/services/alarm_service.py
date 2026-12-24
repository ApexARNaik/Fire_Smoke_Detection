import threading
import time
from typing import Optional, Tuple

try:
    import winsound  # type: ignore
except ImportError:
    winsound = None  # type: ignore


class AlarmService:
    """
    Non-blocking laptop speaker alarm service using Python's built-in Windows `winsound`.
    Operates independently of the frontend and supports an independent time-limited
    manual test state that is not prematurely cancelled by the fusion worker.
    """

    def __init__(
        self,
        *,
        enabled: bool = True,
        allow_in_simulation: bool = False,
        repeat_interval_s: float = 1.5,
        test_duration_s: float = 1.5,
        sound_alias: str = "SystemExclamation",
    ) -> None:
        self._lock = threading.Lock()
        self._enabled = enabled
        self._allow_in_simulation = allow_in_simulation
        self._muted = False
        self._alarm_active = False
        self._simulation_active = False
        self._repeat_interval_s = repeat_interval_s
        self._test_duration_s = test_duration_s
        self._sound_alias = sound_alias

        self._last_play_monotonic = 0.0
        self._test_alarm_until = 0.0
        self._is_sounding = False
        self._last_error: Optional[str] = None
        self._play_count = 0

        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run_loop, name="alarm-audio", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        with self._lock:
            self._test_alarm_until = 0.0
        self._stop_playback()

    def set_enabled(self, enabled: bool) -> None:
        with self._lock:
            self._enabled = enabled
            should_stop = not enabled
            if not enabled:
                self._test_alarm_until = 0.0
        if should_stop:
            self._stop_playback()

    def set_muted(self, muted: bool) -> None:
        with self._lock:
            self._muted = muted
            should_stop = muted
            if muted:
                self._test_alarm_until = 0.0
        if should_stop:
            self._stop_playback()

    def set_allow_in_simulation(self, allow: bool) -> None:
        with self._lock:
            self._allow_in_simulation = allow
            should_stop = self._simulation_active and not allow and time.monotonic() >= self._test_alarm_until
        if should_stop:
            self._stop_playback()

    def update_alarm_state(self, *, alarm_active: bool, simulation_active: bool) -> None:
        now_mono = time.monotonic()
        with self._lock:
            prev_active = self._alarm_active
            self._alarm_active = alarm_active
            self._simulation_active = simulation_active
            test_active = now_mono < self._test_alarm_until
            should_stop = (
                not test_active
                and (not alarm_active or (simulation_active and not self._allow_in_simulation))
            )
            if alarm_active and not prev_active:
                self._last_play_monotonic = 0.0

        if should_stop:
            self._stop_playback()

    def trigger_test_alarm(self) -> Tuple[bool, str]:
        """Trigger a time-limited non-blocking test alert sound through laptop speakers."""
        with self._lock:
            if not self._enabled:
                return False, "Audible alarm is disabled in configuration."
            if self._muted:
                return False, "Audible alarm is currently muted."
            self._test_alarm_until = time.monotonic() + self._test_duration_s

        ok, err = self._play_once_async()
        if not ok:
            with self._lock:
                self._test_alarm_until = 0.0
            return False, f"Audio playback unavailable: {err}"
        return True, "Laptop test alarm sound triggered."

    def get_status(self) -> dict:
        now_mono = time.monotonic()
        with self._lock:
            test_active = now_mono < self._test_alarm_until
            sim_suppressed = self._simulation_active and not self._allow_in_simulation and not test_active
            audible_now = (
                (self._alarm_active or test_active)
                and self._enabled
                and not self._muted
                and not sim_suppressed
                and self._is_sounding
            )
            return {
                "enabled": self._enabled,
                "muted": self._muted,
                "alarm_active": self._alarm_active,
                "test_active": test_active,
                "audible_active": audible_now,
                "simulation_suppressed": self._simulation_active and not self._allow_in_simulation,
                "audio_available": winsound is not None,
                "play_count": self._play_count,
                "last_error": self._last_error,
            }

    def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            now_mono = time.monotonic()
            with self._lock:
                test_active = now_mono < self._test_alarm_until
                auto_allowed = (
                    self._alarm_active
                    and (not self._simulation_active or self._allow_in_simulation)
                )
                should_sound = self._enabled and not self._muted and (auto_allowed or test_active)
                due = (
                    auto_allowed
                    and should_sound
                    and (
                        self._last_play_monotonic == 0.0
                        or (now_mono - self._last_play_monotonic) >= self._repeat_interval_s
                    )
                )
                was_sounding = self._is_sounding

            if due:
                self._play_once_async()
            elif not should_sound and was_sounding:
                self._stop_playback()

            time.sleep(0.15)

    def _play_once_async(self) -> Tuple[bool, Optional[str]]:
        if winsound is None:
            with self._lock:
                self._is_sounding = False
                self._last_error = "winsound module unavailable on this OS."
            return False, "winsound module unavailable on this OS."

        try:
            flags = winsound.SND_ALIAS | winsound.SND_ASYNC
            winsound.PlaySound(self._sound_alias, flags)
            with self._lock:
                self._last_play_monotonic = time.monotonic()
                self._is_sounding = True
                self._last_error = None
                self._play_count += 1
            return True, None
        except Exception as exc:
            with self._lock:
                self._last_play_monotonic = time.monotonic()
                self._is_sounding = False
                self._last_error = str(exc)
            return False, str(exc)

    def _stop_playback(self) -> None:
        with self._lock:
            self._is_sounding = False
        if winsound is not None:
            try:
                winsound.PlaySound(None, getattr(winsound, "SND_PURGE", 0))
            except Exception:
                try:
                    winsound.PlaySound(None, 0)
                except Exception as exc:
                    with self._lock:
                        self._last_error = str(exc)
