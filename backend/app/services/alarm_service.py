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
    Operates independently of the frontend and never blocks acquisition, inference, or HTTP.
    """

    def __init__(
        self,
        *,
        enabled: bool = True,
        allow_in_simulation: bool = False,
        repeat_interval_s: float = 1.5,
        sound_alias: str = "SystemExclamation",
    ) -> None:
        self._lock = threading.Lock()
        self._enabled = enabled
        self._allow_in_simulation = allow_in_simulation
        self._muted = False
        self._alarm_active = False
        self._simulation_active = False
        self._repeat_interval_s = repeat_interval_s
        self._sound_alias = sound_alias

        self._last_play_monotonic = 0.0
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
        self._stop_playback()

    def set_enabled(self, enabled: bool) -> None:
        with self._lock:
            self._enabled = enabled
            should_stop = not enabled
        if should_stop:
            self._stop_playback()

    def set_muted(self, muted: bool) -> None:
        with self._lock:
            self._muted = muted
            should_stop = muted
        if should_stop:
            self._stop_playback()

    def set_allow_in_simulation(self, allow: bool) -> None:
        with self._lock:
            self._allow_in_simulation = allow
            should_stop = self._simulation_active and not allow
        if should_stop:
            self._stop_playback()

    def update_alarm_state(self, *, alarm_active: bool, simulation_active: bool) -> None:
        with self._lock:
            prev_active = self._alarm_active
            self._alarm_active = alarm_active
            self._simulation_active = simulation_active
            should_stop = not alarm_active or (simulation_active and not self._allow_in_simulation)
            if alarm_active and not prev_active:
                # Trigger immediate playback on next loop tick
                self._last_play_monotonic = 0.0

        if should_stop:
            self._stop_playback()

    def trigger_test_alarm(self) -> Tuple[bool, str]:
        """Play one non-blocking test alert sound through the laptop speakers."""
        with self._lock:
            if not self._enabled:
                return False, "Audible alarm is disabled in configuration."
            if self._muted:
                return False, "Audible alarm is currently muted."

        ok, err = self._play_once_async()
        if not ok:
            return False, f"Audio playback unavailable: {err}"
        return True, "Laptop test alarm sound triggered."

    def get_status(self) -> dict:
        with self._lock:
            sim_suppressed = self._simulation_active and not self._allow_in_simulation
            audible_now = (
                self._alarm_active
                and self._enabled
                and not self._muted
                and not sim_suppressed
                and self._is_sounding
            )
            return {
                "enabled": self._enabled,
                "muted": self._muted,
                "alarm_active": self._alarm_active,
                "audible_active": audible_now,
                "simulation_suppressed": sim_suppressed,
                "audio_available": winsound is not None,
                "play_count": self._play_count,
                "last_error": self._last_error,
            }

    def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            now_mono = time.monotonic()
            with self._lock:
                should_sound = (
                    self._alarm_active
                    and self._enabled
                    and not self._muted
                    and (not self._simulation_active or self._allow_in_simulation)
                )
                due = should_sound and (
                    self._last_play_monotonic == 0.0
                    or (now_mono - self._last_play_monotonic) >= self._repeat_interval_s
                )

            if due:
                self._play_once_async()
            elif not should_sound:
                with self._lock:
                    was_sounding = self._is_sounding
                if was_sounding:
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
                self._is_sounding = False
                self._last_error = str(exc)
            return False, str(exc)

    def _stop_playback(self) -> None:
        with self._lock:
            self._is_sounding = False
        if winsound is not None:
            try:
                winsound.PlaySound(None, winsound.SND_PURGE)
            except Exception as exc:
                with self._lock:
                    self._last_error = str(exc)
