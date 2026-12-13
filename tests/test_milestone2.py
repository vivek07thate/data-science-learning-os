"""Unit tests for Milestone 2 Focus Room timer, DB source tracking, and Timeline."""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
import tempfile
import unittest

from database import db
from services.analytics import (
    build_study_mentor_report,
    build_timeline_entries,
    format_time_12h,
)
from services.timer import (
    calculate_logged_minutes,
    format_seconds,
    get_elapsed_seconds,
    get_remaining_seconds,
    init_timer_state,
    is_pomodoro_finished,
    pause_timer,
    reset_timer,
    resume_timer,
    start_timer,
    switch_pomodoro_phase,
)


class Milestone2Tests(unittest.TestCase):
    """Verify timer state transitions, Pomodoro completion, DB source, and Timeline."""

    def setUp(self) -> None:
        self._temp_dir = tempfile.TemporaryDirectory()
        temp_path = Path(self._temp_dir.name)
        self._orig_data_dir = db.DATA_DIR
        self._orig_db_path = db.DB_PATH
        db.DATA_DIR = temp_path
        db.DB_PATH = temp_path / "test_milestone2.db"
        db.init_db()

    def tearDown(self) -> None:
        db.DATA_DIR = self._orig_data_dir
        db.DB_PATH = self._orig_db_path
        self._temp_dir.cleanup()

    def test_timer_start_pause_resume_reset(self) -> None:
        state: dict = {}
        init_timer_state(state)
        state["timer_mode"] = "Stopwatch"

        start_timer(state, now=1000.0, started_dt=datetime(2026, 12, 10, 9, 0))
        self.assertEqual(state["timer_status"], "running")
        self.assertEqual(get_elapsed_seconds(state, now=1045.0), 45.0)
        self.assertEqual(format_seconds(45.0), "00:45")

        pause_timer(state, now=1045.0)
        self.assertEqual(state["timer_status"], "paused")
        # Elapsed stays frozen while paused even as wall time moves.
        self.assertEqual(get_elapsed_seconds(state, now=1200.0), 45.0)

        resume_timer(state, now=1200.0)
        self.assertEqual(state["timer_status"], "running")
        self.assertEqual(get_elapsed_seconds(state, now=1275.0), 120.0)
        self.assertEqual(calculate_logged_minutes(120.0), 2)

        reset_timer(state)
        self.assertEqual(state["timer_status"], "idle")
        self.assertEqual(get_elapsed_seconds(state, now=1300.0), 0.0)

    def test_pomodoro_countdown_and_phase_switch(self) -> None:
        state: dict = {}
        init_timer_state(state)
        state["timer_mode"] = "Pomodoro"
        state["timer_focus_minutes"] = 25
        state["timer_break_minutes"] = 5

        start_timer(state, now=2000.0)
        self.assertEqual(get_remaining_seconds(state, now=2600.0), 900.0)
        self.assertEqual(format_seconds(900.0), "15:00")
        self.assertFalse(is_pomodoro_finished(state, now=2600.0))

        self.assertTrue(is_pomodoro_finished(state, now=3500.0))
        self.assertEqual(get_remaining_seconds(state, now=3500.0), 0.0)

        switch_pomodoro_phase(state, "break", auto_start=True, now=3500.0)
        self.assertEqual(state["timer_phase"], "break")
        self.assertEqual(get_remaining_seconds(state, now=3560.0), 240.0)

    def test_session_source_and_timeline_formatting(self) -> None:
        today_str = date.today().isoformat()
        db.add_study_session(
            session_date=today_str,
            session_time="14:30",
            topic_name="Python Fundamentals",
            duration_minutes=25,
            concepts_learned="Pomodoro deep focus on loops",
            source="Pomodoro",
        )
        db.add_study_session(
            session_date=today_str,
            session_time="09:00",
            topic_name="Python Fundamentals",
            duration_minutes=40,
            concepts_learned="Variables and conditionals",
            questions_attempted=10,
            questions_correct=9,
            source="Manual",
        )

        sessions = db.get_all_sessions()
        self.assertIn("source", sessions.columns)
        self.assertEqual(format_time_12h("09:00"), "9:00 AM")
        self.assertEqual(format_time_12h("14:30"), "2:30 PM")

        timeline = build_timeline_entries(sessions)
        # Within the same day, 9:00 AM comes chronologically before 2:30 PM.
        self.assertEqual(timeline.iloc[0]["time_label"], "9:00 AM")
        self.assertEqual(timeline.iloc[1]["time_label"], "2:30 PM")
        self.assertIn("Solved 9/10 questions", timeline.iloc[0]["summary"])
        self.assertEqual(timeline.iloc[1]["source"], "Pomodoro")

    def test_study_mentor_report_readiness_and_daily_plan(self) -> None:
        today_obj = date.today()
        py_subs = db.get_roadmap_subtopics("Python Fundamentals")
        # Check off 8 of 10 sub-topics (>= 80%).
        for sub_id in py_subs["id"].iloc[:8]:
            db.set_subtopic_completed(int(sub_id), True)

        db.add_study_session(
            session_date=today_obj.isoformat(),
            session_time="10:00",
            topic_name="Python Fundamentals",
            duration_minutes=60,
            concepts_learned="Loops and functions",
            difficult_concepts="Nested loop index bounds",
            questions_attempted=12,
            questions_correct=10,
            needs_revision=False,
        )

        report = build_study_mentor_report(
            db.get_all_sessions(),
            db.get_roadmap_topics(),
            subtopics_df=db.get_roadmap_subtopics(),
            daily_budget_minutes=90,
            today=today_obj,
        )

        self.assertTrue(report["readiness"]["is_ready"])
        self.assertEqual(report["readiness"]["verdict"], "Ready to Advance ✅")
        self.assertEqual(report["pace"]["today_minutes"], 60)
        self.assertEqual(report["pace"]["avg_daily_7d"], 60)
        self.assertIn("Nested loop index bounds", report["recent_difficult"])
        total_plan_minutes = sum(block["minutes"] for block in report["daily_plan"])
        self.assertEqual(total_plan_minutes, 90)
        self.assertEqual(len(report["daily_plan"]), 4)


if __name__ == "__main__":
    unittest.main()
