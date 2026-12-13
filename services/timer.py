"""Timer state and duration helpers for Stopwatch and Pomodoro modes.

Keeping timer math in pure Python functions (using a plain dict / st.session_state)
makes the logic easy to understand and unit-test without running a browser.
"""

from __future__ import annotations

from datetime import datetime
import time
from typing import MutableMapping, Any

DEFAULT_FOCUS_MINUTES = 25
DEFAULT_BREAK_MINUTES = 5


def init_timer_state(state: MutableMapping[str, Any], default_topic: str = "Python Fundamentals") -> None:
    """Initialize timer keys in Streamlit session_state if missing."""
    defaults: dict[str, Any] = {
        "timer_mode": "Pomodoro",
        "timer_status": "idle",  # idle | running | paused | completed
        "timer_phase": "focus",  # focus | break (Pomodoro only)
        "timer_focus_minutes": DEFAULT_FOCUS_MINUTES,
        "timer_break_minutes": DEFAULT_BREAK_MINUTES,
        "timer_started_at": None,
        "timer_elapsed_before_pause": 0.0,
        "timer_target_topic": default_topic,
        "timer_focus_note": "",
        "timer_subtopic_id": None,
        "timer_session_started_dt": None,
        "timer_auto_saved": False,
        "timer_completed_pomodoros": 0,
        "timer_last_saved_message": "",
    }
    for key, value in defaults.items():
        if key not in state:
            state[key] = value


def get_phase_duration_seconds(state: MutableMapping[str, Any]) -> int:
    """Return total target seconds for the active Pomodoro phase."""
    if state.get("timer_phase") == "break":
        return int(state.get("timer_break_minutes", DEFAULT_BREAK_MINUTES)) * 60
    return int(state.get("timer_focus_minutes", DEFAULT_FOCUS_MINUTES)) * 60


def get_elapsed_seconds(state: MutableMapping[str, Any], now: float | None = None) -> float:
    """Calculate total elapsed seconds, including active running time."""
    elapsed = float(state.get("timer_elapsed_before_pause", 0.0))
    if state.get("timer_status") == "running" and state.get("timer_started_at") is not None:
        current_ts = time.time() if now is None else now
        elapsed += max(0.0, current_ts - float(state["timer_started_at"]))
    return elapsed


def get_remaining_seconds(state: MutableMapping[str, Any], now: float | None = None) -> float:
    """Calculate remaining seconds for Pomodoro mode (clamped at 0)."""
    target = float(get_phase_duration_seconds(state))
    elapsed = get_elapsed_seconds(state, now=now)
    return max(0.0, target - elapsed)


def format_seconds(total_seconds: float, show_hours: bool = False) -> str:
    """Format seconds as MM:SS or HH:MM:SS for the digital timer display."""
    whole_seconds = max(0, int(round(total_seconds)))
    hours, remainder = divmod(whole_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    if show_hours or hours > 0:
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    return f"{minutes:02d}:{seconds:02d}"


def start_timer(
    state: MutableMapping[str, Any],
    now: float | None = None,
    started_dt: datetime | None = None,
) -> None:
    """Start a fresh timer run from 0."""
    current_ts = time.time() if now is None else now
    state["timer_status"] = "running"
    state["timer_started_at"] = current_ts
    state["timer_elapsed_before_pause"] = 0.0
    state["timer_auto_saved"] = False
    state["timer_last_saved_message"] = ""
    state["timer_session_started_dt"] = (started_dt or datetime.now()).replace(second=0, microsecond=0)


def pause_timer(state: MutableMapping[str, Any], now: float | None = None) -> None:
    """Pause the running timer while preserving elapsed seconds."""
    if state.get("timer_status") != "running":
        return
    state["timer_elapsed_before_pause"] = get_elapsed_seconds(state, now=now)
    state["timer_started_at"] = None
    state["timer_status"] = "paused"


def resume_timer(state: MutableMapping[str, Any], now: float | None = None) -> None:
    """Resume a paused timer from its accumulated elapsed seconds."""
    if state.get("timer_status") != "paused":
        return
    current_ts = time.time() if now is None else now
    state["timer_started_at"] = current_ts
    state["timer_status"] = "running"


def reset_timer(state: MutableMapping[str, Any]) -> None:
    """Stop and reset the timer back to idle."""
    state["timer_status"] = "idle"
    state["timer_started_at"] = None
    state["timer_elapsed_before_pause"] = 0.0
    state["timer_auto_saved"] = False
    state["timer_session_started_dt"] = None


def switch_pomodoro_phase(
    state: MutableMapping[str, Any],
    phase: str,
    auto_start: bool = False,
    now: float | None = None,
) -> None:
    """Switch Pomodoro between 'focus' and 'break' phases cleanly."""
    if phase not in ("focus", "break"):
        raise ValueError("Phase must be 'focus' or 'break'.")
    state["timer_phase"] = phase
    reset_timer(state)
    if auto_start:
        start_timer(state, now=now)


def is_pomodoro_finished(state: MutableMapping[str, Any], now: float | None = None) -> bool:
    """Return True when an active Pomodoro countdown has reached zero."""
    return (
        state.get("timer_mode") == "Pomodoro"
        and state.get("timer_status") == "running"
        and get_remaining_seconds(state, now=now) <= 0.0
    )


def calculate_logged_minutes(elapsed_seconds: float, minimum_minutes: int = 1) -> int:
    """Convert elapsed timer seconds to whole study minutes (minimum 1)."""
    return max(minimum_minutes, int(round(elapsed_seconds / 60.0)))
