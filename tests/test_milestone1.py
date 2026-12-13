"""Unit tests for Milestone 1 database, roadmap checklists, and analytics logic."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
import tempfile
import unittest

from database import db
from services.analytics import (
    compute_dashboard_metrics,
    compute_topic_progress,
    get_starter_recommendation,
)


class Milestone1Tests(unittest.TestCase):
    """Verify SQLite persistence, sub-topic checklists, metrics, and recommendations."""

    def setUp(self) -> None:
        self._temp_dir = tempfile.TemporaryDirectory()
        temp_path = Path(self._temp_dir.name)
        self._orig_data_dir = db.DATA_DIR
        self._orig_db_path = db.DB_PATH
        db.DATA_DIR = temp_path
        db.DB_PATH = temp_path / "test_learning_os.db"
        db.init_db()

    def tearDown(self) -> None:
        db.DATA_DIR = self._orig_data_dir
        db.DB_PATH = self._orig_db_path
        self._temp_dir.cleanup()

    def test_roadmap_and_subtopics_seeded_for_all_stages(self) -> None:
        roadmap = db.get_roadmap_topics()
        subtopics = db.get_roadmap_subtopics()
        self.assertEqual(len(roadmap), 13)
        self.assertEqual(roadmap.iloc[0]["topic_name"], "Python Fundamentals")
        self.assertEqual(roadmap.iloc[-1]["topic_name"], "Projects and Portfolio")

        # Every single one of the 13 stages should have detailed checklist items.
        for topic_name in roadmap["topic_name"]:
            stage_subs = subtopics[subtopics["topic_name"] == topic_name]
            self.assertGreaterEqual(len(stage_subs), 8, f"Missing subtopics for {topic_name}")

    def test_subtopic_checkmarks_update_progress_and_parent_status(self) -> None:
        py_subs = db.get_roadmap_subtopics("Python Fundamentals")
        first_id = int(py_subs.iloc[0]["id"])
        db.set_subtopic_completed(first_id, True)

        roadmap = db.get_roadmap_topics()
        py_status = roadmap.loc[roadmap["topic_name"] == "Python Fundamentals", "status"].iloc[0]
        self.assertEqual(py_status, "In Progress")

        # Completing all remaining subtopics should mark the stage Completed.
        for sub_id in py_subs["id"].iloc[1:]:
            db.set_subtopic_completed(int(sub_id), True)

        roadmap_after = db.get_roadmap_topics()
        py_status_after = roadmap_after.loc[
            roadmap_after["topic_name"] == "Python Fundamentals", "status"
        ].iloc[0]
        self.assertEqual(py_status_after, "Completed")

        # Next recommendation should now point to Stage 2 (Python Advanced Concepts).
        rec = get_starter_recommendation(
            db.get_all_sessions(),
            roadmap_after,
            subtopics_df=db.get_roadmap_subtopics(),
        )
        self.assertEqual(rec["primary_topic"], "Python Advanced Concepts")

    def test_add_session_with_completed_subtopics_updates_metrics(self) -> None:
        today = date.today()
        yesterday = today - timedelta(days=1)
        py_subs = db.get_roadmap_subtopics("Python Fundamentals")
        loops_row = py_subs[py_subs["subtopic_name"].str.contains("Loops", case=False)].iloc[0]

        db.add_study_session(
            session_date=yesterday.isoformat(),
            session_time="09:00",
            topic_name="Python Fundamentals",
            duration_minutes=60,
            concepts_learned="Loops and conditionals",
            questions_attempted=10,
            questions_correct=8,
            needs_revision=False,
            completed_subtopic_ids=[int(loops_row["id"])],
        )
        db.add_study_session(
            session_date=today.isoformat(),
            session_time="10:30",
            topic_name="Python Fundamentals",
            duration_minutes=30,
            concepts_learned="Functions",
            questions_attempted=10,
            questions_correct=9,
            needs_revision=False,
        )

        sessions = db.get_all_sessions()
        roadmap = db.get_roadmap_topics()
        subtopics = db.get_roadmap_subtopics()
        metrics = compute_dashboard_metrics(sessions, roadmap, subtopics_df=subtopics, today=today)

        self.assertEqual(len(sessions), 2)
        self.assertEqual(metrics["total_hours"], 1.5)
        self.assertEqual(metrics["today_hours"], 0.5)
        self.assertEqual(metrics["accuracy_pct"], 85.0)
        self.assertEqual(metrics["streak_days"], 2)
        self.assertEqual(metrics["completed_subtopics"], 1)

    def test_weak_accuracy_triggers_revision_recommendation(self) -> None:
        db.add_study_session(
            session_date=date.today().isoformat(),
            session_time="11:00",
            topic_name="Python Fundamentals",
            duration_minutes=45,
            questions_attempted=10,
            questions_correct=4,
            needs_revision=True,
        )
        sessions = db.get_all_sessions()
        roadmap = db.get_roadmap_topics()
        subtopics = db.get_roadmap_subtopics()

        progress = compute_topic_progress(sessions, roadmap, subtopics_df=subtopics)
        self.assertEqual(float(progress.iloc[0]["accuracy_pct"]), 40.0)

        rec = get_starter_recommendation(sessions, roadmap, subtopics_df=subtopics)
        self.assertEqual(rec["primary_topic"], "Python Fundamentals")
        self.assertEqual(rec["action_type"], "Targeted Revision & Practice")


if __name__ == "__main__":
    unittest.main()
