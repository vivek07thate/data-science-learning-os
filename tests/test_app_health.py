"""Comprehensive end-to-end health checks across all 8 pages and quotes."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import date, timedelta
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import app
from database import db
from services.quotes import MOTIVATIONAL_QUOTES, get_daily_quote
from services.timer import init_timer_state
from views import analytics_page, question_tracker


class _StrictCtx:
    """Reusable context manager supporting `with st.columns()[0]:` and `st.expander`."""

    def __init__(self, st_double: "_StrictStreamlitDouble", is_expander: bool = False) -> None:
        self._st = st_double
        self._is_expander = is_expander

    def __enter__(self) -> "_StrictCtx":
        if self._is_expander:
            self._st._expander_depth += 1
            if self._st._expander_depth > 1:
                raise AssertionError("Nested st.expander detected (not allowed in Streamlit)!")
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> bool:
        if self._is_expander:
            self._st._expander_depth -= 1
        return False

    def __getattr__(self, name: str):
        return getattr(self._st, name)


class _StrictStreamlitDouble:
    """Lightweight Streamlit double that validates widget invariants across all pages."""

    def __init__(self) -> None:
        self.session_state: dict = {}
        self._expander_depth = 0
        self.expander_labels: list[str] = []
        self.sidebar = _StrictCtx(self, is_expander=False)

    def set_page_config(self, **kwargs) -> None:
        return None

    def markdown(self, body, **kwargs) -> None:
        return None

    def title(self, body, **kwargs) -> None:
        return None

    def header(self, body, **kwargs) -> None:
        return None

    def subheader(self, body, **kwargs) -> None:
        return None

    def caption(self, body, **kwargs) -> None:
        return None

    def write(self, *args, **kwargs) -> None:
        return None

    def info(self, body, **kwargs) -> None:
        return None

    def success(self, body, **kwargs) -> None:
        return None

    def warning(self, body, **kwargs) -> None:
        return None

    def error(self, body, **kwargs) -> None:
        return None

    def toast(self, body, **kwargs) -> None:
        return None

    def divider(self) -> None:
        return None

    def metric(self, label, value, delta=None, **kwargs) -> None:
        return None

    def plotly_chart(self, fig, **kwargs) -> None:
        return None

    def dataframe(self, data=None, **kwargs) -> None:
        return None

    def progress(self, value: float, text: str | None = None) -> None:
        if not (0.0 <= float(value) <= 1.0):
            raise AssertionError(f"st.progress value {value} out of [0.0, 1.0] bounds")

    def columns(self, spec, **kwargs):
        count = spec if isinstance(spec, int) else len(spec)
        return tuple(_StrictCtx(self) for _ in range(count))

    def tabs(self, labels):
        return tuple(_StrictCtx(self) for _ in labels)

    def container(self, **kwargs):
        return _StrictCtx(self)

    def expander(self, label, **kwargs):
        self.expander_labels.append(str(label))
        return _StrictCtx(self, is_expander=True)

    def form(self, key, **kwargs):
        return _StrictCtx(self)

    def form_submit_button(self, label="Submit", **kwargs) -> bool:
        return False

    def button(self, label, **kwargs) -> bool:
        return False

    def download_button(self, label, data, **kwargs) -> bool:
        return False

    def checkbox(self, label, value=False, **kwargs) -> bool:
        return bool(value)

    def toggle(self, label, value=False, **kwargs) -> bool:
        return bool(value)

    def image(self, image, **kwargs) -> None:
        return None

    def file_uploader(self, label, **kwargs):
        return None

    def radio(self, label, options, index=0, **kwargs):
        return options[index]

    def selectbox(self, label, options, index=0, **kwargs):
        opts = list(options)
        if not opts:
            return None
        if not (0 <= index < len(opts)):
            raise AssertionError(f"selectbox '{label}' index {index} invalid for {len(opts)} options")
        return opts[index]

    def multiselect(self, label, options, default=None, **kwargs):
        return list(default or [])

    def slider(self, label, min_value=0, max_value=100, value=50, **kwargs):
        return value

    def number_input(self, label, min_value=None, max_value=None, value=0, **kwargs):
        return value

    def text_input(self, label, value="", **kwargs) -> str:
        return str(value)

    def text_area(self, label, value="", **kwargs) -> str:
        return str(value)

    def date_input(self, label, value=None, **kwargs):
        return value or date.today()

    def time_input(self, label, value=None, **kwargs):
        return value

    def fragment(self, func=None, **kwargs):
        if func is not None:
            return func
        return lambda f: f

    def rerun(self) -> None:
        return None


class AppHealthTests(unittest.TestCase):
    """Verify motivational quotes and every app page renders error-free on empty & populated DBs."""

    def setUp(self) -> None:
        self._temp_dir = tempfile.TemporaryDirectory()
        temp_path = Path(self._temp_dir.name)
        self._orig_data_dir = db.DATA_DIR
        self._orig_db_path = db.DB_PATH
        self._orig_root = db.PROJECT_ROOT
        self._orig_assets_dir = db.ASSETS_DIR
        self._orig_default_hero = db.DEFAULT_HERO_IMAGE
        db.DATA_DIR = temp_path
        db.DB_PATH = temp_path / "test_health.db"
        db.PROJECT_ROOT = temp_path
        db.ASSETS_DIR = temp_path / "assets"
        db.DEFAULT_HERO_IMAGE = db.ASSETS_DIR / "spider_hero.png"
        db.init_db()

    def tearDown(self) -> None:
        db.DATA_DIR = self._orig_data_dir
        db.DB_PATH = self._orig_db_path
        db.PROJECT_ROOT = self._orig_root
        db.ASSETS_DIR = self._orig_assets_dir
        db.DEFAULT_HERO_IMAGE = self._orig_default_hero
        self._temp_dir.cleanup()

    def test_hero_image_persistence(self) -> None:
        self.assertIsNone(db.get_hero_image_source())
        saved = db.save_custom_hero_image(b"fake-png-bytes", "andrew.png")
        self.assertTrue(Path(saved).exists())
        self.assertEqual(db.get_hero_image_source(), saved)
        bg_uri = app._resolve_background_url(saved)
        self.assertTrue(bg_uri.startswith("data:image/png;base64,"))
        db.clear_custom_hero_image()
        self.assertIsNone(db.get_hero_image_source())

    def test_cloud_config_and_password_gate(self) -> None:
        with patch.dict(os.environ, {"DATABASE_URL": "postgres://u:p@host:5432/db"}, clear=False):
            self.assertEqual(db.get_database_url(), "postgresql://u:p@host:5432/db")
            self.assertEqual(db.get_storage_label(), "PostgreSQL (Cloud)")

        # Password gate stays open when APP_PASSWORD is not configured.
        st_double = _StrictStreamlitDouble()
        with (
            patch.object(app, "st", st_double),
            patch.dict(os.environ, {"APP_PASSWORD": ""}, clear=False),
        ):
            self.assertTrue(app.check_password_gate())

        # Password gate blocks when APP_PASSWORD is set and user is not authenticated.
        with (
            patch.object(app, "st", st_double),
            patch.dict(os.environ, {"APP_PASSWORD": "spidey-secret"}, clear=False),
        ):
            self.assertFalse(app.check_password_gate())
            st_double.session_state["is_authenticated"] = True
            self.assertTrue(app.check_password_gate())

    def test_daily_quotes_rotation(self) -> None:
        today_obj = date(2026, 12, 10)
        q0 = get_daily_quote(today=today_obj, offset=0)
        q1 = get_daily_quote(today=today_obj, offset=1)
        q_wrap = get_daily_quote(today=today_obj, offset=len(MOTIVATIONAL_QUOTES))
        self.assertTrue(q0["quote"] and q0["author"])
        self.assertNotEqual(q0, q1)
        self.assertEqual(q0, q_wrap)

    def _run_all_pages(self, st_double: _StrictStreamlitDouble) -> None:
        sessions_df = db.get_all_sessions()
        practice_df = db.get_practice_logs()
        roadmap_df = db.get_roadmap_topics()
        subtopics_df = db.get_roadmap_subtopics()
        init_timer_state(st_double.session_state, default_topic="Python Fundamentals")

        with (
            patch.object(app, "st", st_double),
            patch.object(question_tracker, "st", st_double),
            patch.object(analytics_page, "st", st_double),
        ):
            app.render_sidebar(sessions_df, practice_df, roadmap_df, subtopics_df)
            app.apply_background_theme(hero_src=db.get_hero_image_source(), animations_enabled=True)
            app.render_floating_clock_widget()
            app.render_dashboard(sessions_df, practice_df, roadmap_df, subtopics_df)
            app.render_focus_room(sessions_df, roadmap_df, subtopics_df)
            app.render_daily_logbook(roadmap_df, subtopics_df)
            app.render_timeline_and_history(sessions_df, roadmap_df)
            app.render_roadmap(sessions_df, practice_df, roadmap_df, subtopics_df)
            question_tracker.render_question_tracker(sessions_df, practice_df, roadmap_df, subtopics_df)
            analytics_page.render_analytics_page(sessions_df, practice_df, roadmap_df, subtopics_df)
            app.render_study_mentor(sessions_df, practice_df, roadmap_df, subtopics_df)

    def test_all_pages_render_cleanly_on_empty_and_populated_db(self) -> None:
        # 1. Empty database state
        self._run_all_pages(_StrictStreamlitDouble())

        # 2. Populated database state (sessions, practice logs, bank progress, subtopics)
        today = date.today()
        yesterday = today - timedelta(days=1)
        py_subs = db.get_roadmap_subtopics("Python Fundamentals")
        db.add_study_session(
            session_date=yesterday.isoformat(),
            session_time="09:00",
            topic_name="Python Fundamentals",
            duration_minutes=60,
            concepts_learned="Loops & patterns",
            difficult_concepts="Nested loop bounds",
            questions_attempted=10,
            questions_correct=8,
            needs_revision=True,
            completed_subtopic_ids=[int(py_subs.iloc[0]["id"])],
            source="Pomodoro",
        )
        db.add_study_session(
            session_date=today.isoformat(),
            session_time="14:15",
            topic_name="SQL",
            duration_minutes=45,
            concepts_learned="Window functions",
            questions_attempted=8,
            questions_correct=7,
            source="Manual",
        )
        db.add_practice_log(
            practice_date=today.isoformat(),
            topic_name="Python Fundamentals",
            difficulty="Intermediate",
            questions_attempted=5,
            questions_correct=4,
            notes="Kadane's edge case",
        )
        bank_df = db.get_question_bank("Python Fundamentals")
        db.update_bank_question(int(bank_df.iloc[0]["id"]), "Solved", user_notes="Done!", log_practice=True)

        self._run_all_pages(_StrictStreamlitDouble())

    def test_data_revision_and_all_settings(self) -> None:
        rev0 = db.get_data_revision()
        db.set_setting("daily_question_target", "12")
        rev1 = db.get_data_revision()
        self.assertGreater(rev1, rev0)

        all_settings = db.get_all_settings()
        self.assertEqual(all_settings.get("daily_question_target"), "12")

        db.add_study_session(
            session_date=date.today().isoformat(),
            session_time="10:00",
            topic_name="Python Fundamentals",
            duration_minutes=25,
            concepts_learned="Generators",
        )
        rev2 = db.get_data_revision()
        self.assertGreater(rev2, rev1)

    def test_large_hero_image_webp_compression(self) -> None:
        import base64
        import io
        from PIL import Image

        # Build a > 600 KB synthetic PNG (gradient + noise) so compression triggers.
        noise = Image.effect_noise((1800, 1000), 48).convert("RGB")
        buf = io.BytesIO()
        noise.save(buf, format="PNG")
        png_bytes = buf.getvalue()
        self.assertGreater(len(png_bytes), 600_000)

        hero_path = db.ASSETS_DIR / "large_test_hero.png"
        hero_path.parent.mkdir(parents=True, exist_ok=True)
        hero_path.write_bytes(png_bytes)

        uri = app._encode_image_data_uri(str(hero_path), hero_path.stat().st_mtime)
        self.assertTrue(uri.startswith("data:image/webp;base64,"))
        encoded_bytes = base64.b64decode(uri.split(",", 1)[1])
        self.assertLess(len(encoded_bytes), len(png_bytes))

    def test_question_bank_pagination(self) -> None:
        roadmap_df = db.get_roadmap_topics()
        bank_df = db.get_question_bank()
        self.assertGreater(len(bank_df), 15)
        expected_pages = (len(bank_df) + 14) // 15

        # Page 1 renders at most 15 question expanders + 1 "Add Your Own" expander.
        st1 = _StrictStreamlitDouble()
        with patch.object(question_tracker, "st", st1):
            question_tracker._render_question_bank_tab(roadmap_df, bank_df=bank_df)
        self.assertEqual(st1.session_state["bank_page_num"], 1)
        self.assertEqual(len(st1.expander_labels), 16)

        # Page 2 renders the next slice cleanly and clamps out-of-bounds page numbers.
        st2 = _StrictStreamlitDouble()
        st2.session_state["bank_page_num"] = 2
        with patch.object(question_tracker, "st", st2):
            question_tracker._render_question_bank_tab(roadmap_df, bank_df=bank_df)
        self.assertEqual(st2.session_state["bank_page_num"], 2)
        self.assertEqual(len(st2.expander_labels), 16)
        self.assertNotEqual(st1.expander_labels[0], st2.expander_labels[0])

        st_clamp = _StrictStreamlitDouble()
        st_clamp.session_state["bank_page_num"] = 999
        with patch.object(question_tracker, "st", st_clamp):
            question_tracker._render_question_bank_tab(roadmap_df, bank_df=bank_df)
        self.assertEqual(st_clamp.session_state["bank_page_num"], expected_pages)

    def test_layout_css_preserves_full_scrolling(self) -> None:
        css_src = (Path(__file__).resolve().parent.parent / "app.py").read_text(encoding="utf-8")
        # Never override position: relative on stAppViewContainer / stHeader / stMain (clips scroll & half-views narrow screens).
        self.assertNotIn('[data-testid="stAppViewContainer"] {\n            background-color: #070B14;\n            position: relative;', css_src)
        self.assertNotIn('[data-testid="stHeader"],\n        [data-testid="stMain"] {\n            position: relative;', css_src)
        self.assertIn('[data-testid="stMain"] {', css_src)
        self.assertIn('overflow-y: auto !important;', css_src)
        self.assertIn('max-height: 100dvh;', css_src)

    def test_postgres_stale_pool_reconnects_transparently(self) -> None:
        from psycopg2 import OperationalError

        class _FakeCursor:
            def __init__(self, fail_first: bool) -> None:
                self._fail_first = fail_first

            def execute(self, sql: str, params: tuple = ()) -> None:
                if self._fail_first:
                    raise OperationalError("SSL SYSCALL error: EOF detected")

            def fetchone(self) -> dict[str, str]:
                return {"value": "https://example.com/spider.jpg"}

        class _FakeRawConn:
            def __init__(self, fail_execute: bool) -> None:
                self.closed = 0
                self._fail_execute = fail_execute

            def cursor(self) -> _FakeCursor:
                return _FakeCursor(self._fail_execute)

            def rollback(self) -> None:
                if self._fail_execute:
                    raise OperationalError("connection already closed")

            def close(self) -> None:
                self.closed = 1

        class _FakePool:
            def __init__(self, conns: list[_FakeRawConn]) -> None:
                self._conns = list(conns)
                self.closed = False
                self.returned: list[tuple[_FakeRawConn, bool]] = []

            def getconn(self) -> _FakeRawConn:
                return self._conns.pop(0)

            def putconn(self, conn: _FakeRawConn, close: bool = False) -> None:
                self.returned.append((conn, close))
                if close:
                    conn.close()

            def closeall(self) -> None:
                self.closed = True

        stale_conn = _FakeRawConn(fail_execute=True)
        fresh_conn = _FakeRawConn(fail_execute=False)
        stale_pool = _FakePool([stale_conn])
        fresh_pool = _FakePool([fresh_conn])
        pools_queue = [stale_pool, fresh_pool]

        with (
            patch.object(db, "get_database_url", return_value="postgresql://u:p@host/db"),
            patch.dict(db._PG_POOLS, {"postgresql://u:p@host/db": stale_pool}, clear=False),
            patch.object(db, "_get_pg_pool", side_effect=lambda _u: pools_queue.pop(0)),
            patch.object(db.time, "sleep", return_value=None),
        ):
            val = db.get_setting("custom_hero_image", "")

        self.assertEqual(val, "https://example.com/spider.jpg")
        self.assertTrue(stale_pool.closed)
        self.assertEqual(fresh_pool.returned, [(fresh_conn, False)])


if __name__ == "__main__":
    unittest.main()
