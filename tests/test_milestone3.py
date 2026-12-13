"""Unit tests for Milestone 3 Question Practice Tracker and Analytics."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
import tempfile
import unittest

from database import db
from services.analytics import (
    compute_analytics_report,
    compute_dashboard_metrics,
    compute_question_summary,
)


class Milestone3Tests(unittest.TestCase):
    """Verify practice_logs CRUD, settings persistence, question stats, and analytics."""

    def setUp(self) -> None:
        self._temp_dir = tempfile.TemporaryDirectory()
        temp_path = Path(self._temp_dir.name)
        self._orig_data_dir = db.DATA_DIR
        self._orig_db_path = db.DB_PATH
        db.DATA_DIR = temp_path
        db.DB_PATH = temp_path / "test_milestone3.db"
        db.init_db()

    def tearDown(self) -> None:
        db.DATA_DIR = self._orig_data_dir
        db.DB_PATH = self._orig_db_path
        self._temp_dir.cleanup()

    def test_practice_logs_and_settings_persistence(self) -> None:
        self.assertEqual(db.get_setting("daily_question_target"), "10")
        db.set_setting("daily_question_target", "15")
        self.assertEqual(db.get_setting("daily_question_target"), "15")

        today_str = date.today().isoformat()
        log_id = db.add_practice_log(
            practice_date=today_str,
            topic_name="Python Fundamentals",
            difficulty="Intermediate",
            questions_attempted=10,
            questions_correct=8,
            subtopic_name="Loops (for, while, range(), break, continue)",
            notes="2 off-by-one errors",
        )
        self.assertGreater(log_id, 0)

        # Legacy 'Medium' should normalize cleanly to 'Intermediate'.
        db.add_practice_log(
            practice_date=today_str,
            topic_name="Python Fundamentals",
            difficulty="Medium",
            questions_attempted=2,
            questions_correct=2,
        )

        practice_df = db.get_practice_logs()
        self.assertEqual(len(practice_df), 2)
        self.assertTrue((practice_df["difficulty"] == "Intermediate").all())
        self.assertEqual(int(practice_df.iloc[1]["questions_incorrect"]), 2)

        # Adding practice on an unstarted topic moves it to In Progress.
        roadmap = db.get_roadmap_topics()
        status = roadmap.loc[roadmap["topic_name"] == "Python Fundamentals", "status"].iloc[0]
        self.assertEqual(status, "In Progress")

        with self.assertRaises(ValueError):
            db.add_practice_log(
                practice_date=today_str,
                topic_name="Python Fundamentals",
                difficulty="Hard",
                questions_attempted=5,
                questions_correct=6,
            )

    def test_question_summary_combines_sessions_and_practice(self) -> None:
        today = date.today()
        yesterday = today - timedelta(days=1)

        db.add_study_session(
            session_date=yesterday.isoformat(),
            session_time="09:00",
            topic_name="Python Fundamentals",
            duration_minutes=60,
            questions_attempted=10,
            questions_correct=8,
        )
        db.add_practice_log(
            practice_date=today.isoformat(),
            topic_name="Python Fundamentals",
            difficulty="Easy",
            questions_attempted=10,
            questions_correct=9,
        )
        db.add_practice_log(
            practice_date=today.isoformat(),
            topic_name="NumPy",
            difficulty="Hard",
            questions_attempted=5,
            questions_correct=2,
        )

        sessions = db.get_all_sessions()
        practice = db.get_practice_logs()
        roadmap = db.get_roadmap_topics()

        dash = compute_dashboard_metrics(sessions, roadmap, practice_df=practice, today=today)
        self.assertEqual(dash["total_questions"], 25)
        self.assertEqual(dash["total_correct"], 19)
        self.assertEqual(dash["accuracy_pct"], 76.0)

        summary = compute_question_summary(
            sessions,
            practice,
            roadmap,
            daily_target=15,
            today=today,
        )
        self.assertEqual(summary["today_attempted"], 15)
        self.assertEqual(summary["today_correct"], 11)
        self.assertEqual(summary["target_progress_pct"], 100.0)
        self.assertEqual(summary["total_incorrect"], 6)
        self.assertEqual(summary["difficulty_df"]["difficulty"].tolist(), ["Easy", "Hard"])

    def test_analytics_report_consistency_trends_and_weak_topics(self) -> None:
        today = date.today()
        d1 = today - timedelta(days=2)
        d2 = today - timedelta(days=1)

        db.add_study_session(
            session_date=d1.isoformat(),
            session_time="10:00",
            topic_name="Python Fundamentals",
            duration_minutes=60,
            questions_attempted=10,
            questions_correct=9,
        )
        db.add_study_session(
            session_date=d2.isoformat(),
            session_time="11:00",
            topic_name="NumPy",
            duration_minutes=30,
            questions_attempted=10,
            questions_correct=4,
            needs_revision=True,
        )
        db.add_practice_log(
            practice_date=today.isoformat(),
            topic_name="Python Fundamentals",
            difficulty="Intermediate",
            questions_attempted=10,
            questions_correct=8,
        )

        report = compute_analytics_report(
            sessions_df=db.get_all_sessions(),
            practice_df=db.get_practice_logs(),
            roadmap_df=db.get_roadmap_topics(),
            subtopics_df=db.get_roadmap_subtopics(),
            today=today,
        )

        self.assertEqual(len(report["daily_30d_df"]), 30)
        self.assertEqual(report["active_days_30d"], 2)
        self.assertEqual(report["avg_session_minutes"], 45.0)
        self.assertEqual(len(report["accuracy_trend_df"]), 3)
        # Weakest topic should appear first (NumPy 40% vs Python Fundamentals 85%).
        self.assertEqual(report["weak_topics_df"].iloc[0]["topic_name"], "NumPy")

    def test_question_bank_seeded_and_solving_logs_practice(self) -> None:
        roadmap = db.get_roadmap_topics()
        bank = db.get_question_bank()
        self.assertGreaterEqual(len(bank), 100)

        # Every single one of the 13 stages should have Easy, Intermediate, and Hard questions.
        for topic in roadmap["topic_name"]:
            stage_bank = bank[bank["topic_name"] == topic]
            diffs = set(stage_bank["difficulty"].unique())
            self.assertEqual(
                diffs,
                {"Easy", "Intermediate", "Hard"},
                f"Expected Easy, Intermediate, Hard for {topic}, got {diffs}",
            )

        sample_q = bank[bank["topic_name"] == "Python Fundamentals"].iloc[0]
        qid = int(sample_q["id"])
        db.update_bank_question(
            qid,
            "Solved",
            user_notes="Used O(N^2) nested loops cleanly.",
            log_practice=True,
        )

        updated_bank = db.get_question_bank("Python Fundamentals")
        row = updated_bank[updated_bank["id"] == qid].iloc[0]
        self.assertEqual(row["status"], "Solved")
        self.assertEqual(row["user_notes"], "Used O(N^2) nested loops cleanly.")

        practice_logs = db.get_practice_logs()
        self.assertEqual(len(practice_logs), 1)
        self.assertEqual(int(practice_logs.iloc[0]["questions_correct"]), 1)

        custom_id = db.add_custom_bank_question(
            topic_name="SQL",
            coding_path="SQL Custom",
            difficulty="Hard",
            question_title="Median Salary per Department",
            problem_prompt="Write a SQL query to find median salary per department.",
        )
        self.assertGreater(custom_id, 0)


if __name__ == "__main__":
    unittest.main()
