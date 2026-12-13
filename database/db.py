"""SQLite database helpers for Data Science Learning OS.

This module manages:
1. Creating the SQLite database file and tables.
2. Seeding the 13-stage Data Science learning roadmap and detailed sub-topics.
3. Saving, reading, updating, and deleting study records and topic checkmarks.
"""

from __future__ import annotations

from contextlib import contextmanager
from datetime import date, datetime
import io
import os
from pathlib import Path
import sqlite3
import sys
import time
from typing import Any, Iterator

import pandas as pd

from database.question_bank_seed import QUESTION_BANK_SEED

# Build paths relative to the project root so the app works from any folder.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
ASSETS_DIR = PROJECT_ROOT / "assets"
DEFAULT_HERO_IMAGE = ASSETS_DIR / "spider_hero.png"
DB_PATH = DATA_DIR / "learning_os.db"

_INITIALIZED_BACKENDS: set[str] = set()
_PG_POOLS: dict[str, Any] = {}
_DATA_REVISION: int = 0


def get_data_revision() -> int:
    """Return monotonic write counter used to invalidate cached UI reads."""
    return _DATA_REVISION


def _bump_revision() -> None:
    """Advance the revision counter after any database write."""
    global _DATA_REVISION
    _DATA_REVISION += 1


def get_backend_cache_key() -> str:
    """Return a stable identifier for the active SQLite path or PostgreSQL URL."""
    return get_database_url() or str(DB_PATH)

# Default 13-stage Data Science roadmap (stage_number, topic_name, description, target_hours).
DEFAULT_ROADMAP: list[tuple[int, str, str, float]] = [
    (1, "Python Fundamentals", "Variables, data types, loops, conditionals, functions, lists, and dicts.", 20.0),
    (2, "Python Advanced Concepts", "OOP, comprehensions, modules, file handling, and error handling.", 20.0),
    (3, "NumPy", "Arrays, vectorization, broadcasting, indexing, and numerical operations.", 12.0),
    (4, "Pandas", "Series, DataFrames, filtering, grouping, merging, and summary statistics.", 18.0),
    (5, "Data Cleaning", "Missing values, duplicates, outliers, data types, and feature formatting.", 12.0),
    (6, "Data Visualization", "Matplotlib, Seaborn, and Plotly charts for exploratory data analysis.", 12.0),
    (7, "SQL", "SELECT, WHERE, JOINs, GROUP BY, subqueries, CTEs, and window functions.", 18.0),
    (8, "Statistics", "Descriptive stats, distributions, hypothesis testing, and correlation.", 18.0),
    (9, "Probability", "Conditional probability, Bayes theorem, random variables, and distributions.", 15.0),
    (10, "Mathematics for Data Science", "Linear algebra, vectors, matrices, derivatives, and gradient descent.", 18.0),
    (11, "Machine Learning", "Regression, classification, evaluation metrics, cross-validation, and ensembles.", 30.0),
    (12, "Deep Learning", "Neural networks, backpropagation, CNNs, and modern deep learning frameworks.", 25.0),
    (13, "Projects and Portfolio", "End-to-end projects, GitHub portfolio, storytelling, and interview prep.", 30.0),
]

# Detailed checklist items for every roadmap stage: topic_name -> list of (subtopic_name, priority).
DEFAULT_SUBTOPICS: dict[str, list[tuple[str, str]]] = {
    "Python Fundamentals": [
        ("Variables, Naming Rules & Data Types (int, float, str, bool)", "Core"),
        ("Input/Output (input(), print(), f-strings) & Type Casting", "Core"),
        ("Arithmetic, Comparison & Logical Operators", "Core"),
        ("Conditional Statements (if, elif, else, nested conditions)", "Core"),
        ("Loops (for, while, range(), break, continue)", "Core"),
        ("Nested Loops & Pattern / Logic Problems", "Important"),
        ("Strings & String Methods (slicing, split, join, strip)", "Core"),
        ("Lists & Tuples (indexing, slicing, list methods, mutability)", "Core"),
        ("Dictionaries & Sets (key-value lookups, set operations)", "Core"),
        ("Functions (def, parameters, return values, default args, scope)", "Core"),
    ],
    "Python Advanced Concepts": [
        ("List, Dictionary & Set Comprehensions", "Core"),
        ("Lambda Functions, map(), filter(), zip() & enumerate()", "Core"),
        ("*args, **kwargs & Sequence Unpacking", "Important"),
        ("Error & Exception Handling (try, except, else, finally, raise)", "Core"),
        ("File Handling (with open(), reading/writing text, CSV & JSON)", "Core"),
        ("Modules, Packages & Virtual Environments (import, pip, venv)", "Core"),
        ("Object-Oriented Programming (Classes, Objects, __init__, Methods)", "Core"),
        ("Inheritance, Encapsulation & Dunder Methods (__str__, __repr__)", "Important"),
        ("Iterators, Generators (yield) & Decorators Basics", "Important"),
    ],
    "NumPy": [
        ("Creating Arrays (np.array, zeros, ones, arange, linspace)", "Core"),
        ("Array Attributes (shape, ndim, dtype, size) & Reshaping", "Core"),
        ("Indexing, Slicing & Boolean Masking", "Core"),
        ("Vectorized Operations & Universal Functions (ufuncs)", "Core"),
        ("Broadcasting Rules & Shape Compatibility", "Important"),
        ("Aggregations & Axis Operations (sum, mean, std, min, max, argmax)", "Core"),
        ("Stacking, Splitting & Array Copies (copy vs view)", "Important"),
        ("Random Number Generation (default_rng) & Matrix Multiplication (@, dot)", "Important"),
    ],
    "Pandas": [
        ("Series & DataFrame Creation (dicts, lists, CSV, Excel, JSON)", "Core"),
        ("Inspecting Data (head, info, describe, shape, dtypes, value_counts)", "Core"),
        ("Indexing & Filtering (loc, iloc, boolean conditions, query)", "Core"),
        ("Adding, Modifying & Dropping Columns (assign, apply, map)", "Core"),
        ("Sorting (sort_values, sort_index) & Ranking", "Core"),
        ("Grouping & Aggregation (groupby, agg, transform)", "Core"),
        ("Merging, Joining & Concatenating DataFrames (merge, concat)", "Core"),
        ("Pivot Tables, Cross-Tabs & Reshaping (pivot_table, melt)", "Important"),
        ("String Methods (.str) & DateTime Handling (to_datetime, .dt)", "Important"),
        ("Exporting Clean Datasets & Memory/Speed Tips (category dtype)", "Important"),
    ],
    "Data Cleaning": [
        ("Detecting & Handling Missing Values (isna, dropna, fillna, imputation)", "Core"),
        ("Finding & Removing Duplicate Rows (duplicated, drop_duplicates)", "Core"),
        ("Fixing Incorrect Data Types & Parsing Numbers/Dates", "Core"),
        ("Cleaning Messy Text & Standardizing Categories (strip, lower, replace)", "Core"),
        ("Detecting & Handling Outliers (IQR method, Z-score, capping)", "Important"),
        ("Handling Skewed Distributions (log & power transforms)", "Important"),
        ("Encoding Categorical Variables (One-Hot, Ordinal, Label Encoding)", "Core"),
        ("Feature Scaling (StandardScaler vs MinMaxScaler & when to scale)", "Core"),
    ],
    "Data Visualization": [
        ("Choosing the Right Chart (distribution, comparison, trend, relationship)", "Core"),
        ("Matplotlib Basics (Figure, Axes, subplots, labels, legends)", "Core"),
        ("Line Charts, Bar Charts & Histograms", "Core"),
        ("Scatter Plots & Bubble Charts for Variable Relationships", "Core"),
        ("Box Plots & Violin Plots for Spread and Outliers", "Core"),
        ("Seaborn Statistical Plots (histplot, boxplot, pairplot, countplot)", "Core"),
        ("Correlation Heatmaps & Multi-Panel Facet Grids", "Important"),
        ("Interactive Dashboards & Charts with Plotly (hover, filtering)", "Important"),
    ],
    "SQL": [
        ("Basic Queries (SELECT, DISTINCT, WHERE, ORDER BY, LIMIT)", "Core"),
        ("Filtering Operators (AND, OR, IN, BETWEEN, LIKE, IS NULL)", "Core"),
        ("Aggregate Functions (COUNT, SUM, AVG, MIN, MAX)", "Core"),
        ("GROUP BY & HAVING (and WHERE vs HAVING)", "Core"),
        ("Table Joins (INNER JOIN, LEFT JOIN, RIGHT JOIN, FULL JOIN)", "Core"),
        ("Self Joins, UNION & UNION ALL", "Important"),
        ("CASE WHEN Conditional Expressions", "Core"),
        ("Subqueries & Nested Queries", "Important"),
        ("Common Table Expressions (WITH / CTEs)", "Core"),
        ("Window Functions (ROW_NUMBER, RANK, DENSE_RANK, LAG, LEAD, OVER)", "Important"),
    ],
    "Statistics": [
        ("Population vs Sample & Variable Types (Nominal, Ordinal, Numerical)", "Core"),
        ("Central Tendency (Mean, Median, Mode & sensitivity to outliers)", "Core"),
        ("Dispersion & Spread (Range, Variance, Std Dev, IQR, Percentiles)", "Core"),
        ("Skewness, Kurtosis & Normal Distribution Empirical Rule", "Important"),
        ("Sampling Techniques & Avoiding Selection/Survivorship Bias", "Important"),
        ("Central Limit Theorem (CLT) & Standard Error", "Core"),
        ("Confidence Intervals & Margin of Error", "Core"),
        ("Hypothesis Testing (Null/Alt hypotheses, p-value, alpha, Type I/II errors)", "Core"),
        ("Common Statistical Tests & Correlation (t-test, Chi-Square, ANOVA, Pearson/Spearman)", "Important"),
    ],
    "Probability": [
        ("Sample Space, Events & Basic Probability Axioms", "Core"),
        ("Addition & Multiplication Rules, Independence vs Mutual Exclusivity", "Core"),
        ("Conditional Probability P(A|B) & Tree Diagrams", "Core"),
        ("Bayes' Theorem (Prior, Likelihood, Posterior Intuition)", "Core"),
        ("Counting Principles (Permutations & Combinations)", "Important"),
        ("Random Variables (Discrete vs Continuous), Expected Value & Variance", "Core"),
        ("Discrete Distributions (Bernoulli, Binomial, Poisson)", "Core"),
        ("Continuous Distributions (Uniform, Normal/Gaussian, Exponential)", "Core"),
    ],
    "Mathematics for Data Science": [
        ("Vectors, Vector Norms (L1, L2) & Dot Product", "Core"),
        ("Matrices, Matrix Multiplication, Transpose & Identity/Inverse", "Core"),
        ("Rank, Linear Independence & Systems of Equations", "Important"),
        ("Eigenvalues, Eigenvectors & Intuition behind PCA", "Important"),
        ("Functions, Limits & Derivatives (Slope / Rate of Change)", "Core"),
        ("Partial Derivatives & Gradient Vectors", "Core"),
        ("Chain Rule (Foundation of Backpropagation)", "Important"),
        ("Optimization & Gradient Descent Intuition (Learning Rate, Minima)", "Core"),
    ],
    "Machine Learning": [
        ("Supervised vs Unsupervised Learning & End-to-End ML Workflow", "Core"),
        ("Train / Validation / Test Splits & Preventing Data Leakage", "Core"),
        ("Linear Regression & Regression Metrics (MAE, MSE, RMSE, R²)", "Core"),
        ("Bias-Variance Tradeoff & Regularization (Ridge, Lasso, ElasticNet)", "Core"),
        ("Logistic Regression & Classification Metrics (Precision, Recall, F1, ROC-AUC)", "Core"),
        ("K-Nearest Neighbors (KNN) & Support Vector Machines (SVM)", "Important"),
        ("Decision Trees & Random Forest (Bagging)", "Core"),
        ("Gradient Boosting Algorithms (XGBoost, LightGBM, GradientBoosting)", "Core"),
        ("Cross-Validation (K-Fold, Stratified) & Hyperparameter Tuning", "Core"),
        ("Scikit-Learn Pipelines (Pipeline, ColumnTransformer)", "Important"),
        ("Unsupervised Learning (K-Means Clustering, Hierarchical, PCA)", "Core"),
    ],
    "Deep Learning": [
        ("Perceptron, Multi-Layer Neural Networks & Activation Functions", "Core"),
        ("Loss Functions & Backpropagation Intuition", "Core"),
        ("Optimizers (SGD, Momentum, Adam) & Learning Rate Tuning", "Core"),
        ("Overfitting Controls (Dropout, Batch Normalization, Early Stopping)", "Important"),
        ("Building & Training Models with PyTorch or TensorFlow/Keras", "Core"),
        ("Convolutional Neural Networks (CNNs) for Computer Vision", "Important"),
        ("Sequence Models (RNN/LSTM) & Transformers / Attention Overview", "Important"),
        ("Transfer Learning & Using Pretrained Models", "Important"),
    ],
    "Projects and Portfolio": [
        ("Exploratory Data Analysis (EDA) Project with Actionable Insights", "Core"),
        ("SQL Business Analytics Case Study (KPIs & Cohorts)", "Core"),
        ("End-to-End Regression Project (Cleaning -> Modeling -> Error Analysis)", "Core"),
        ("End-to-End Classification Project (Imbalanced Data & Threshold Tuning)", "Core"),
        ("Interactive Data App / Dashboard Project (Streamlit or Plotly)", "Important"),
        ("Git & Clean GitHub Repositories (READMEs, visuals, reproducibility)", "Core"),
        ("Data Storytelling & Translating Metrics into Business Value", "Important"),
        ("Resume Writing, Python/SQL Coding Practice & Mock Interviews", "Core"),
    ],
}

VALID_TOPIC_STATUSES = ("Not Started", "In Progress", "Completed")
VALID_DIFFICULTIES = ("Easy", "Intermediate", "Hard")
VALID_BANK_STATUSES = ("Todo", "Attempted", "Solved", "Revisit")


class _DBConnection:
    """Thin wrapper giving SQLite and PostgreSQL an identical execution interface."""

    def __init__(
        self,
        raw_conn: Any,
        is_postgres: bool,
        pool: Any = None,
        db_url: str = "",
    ) -> None:
        self.raw = raw_conn
        self.is_postgres = is_postgres
        self._pool = pool
        self._db_url = db_url
        self._has_executed = False

    def _reconnect_pg(self) -> None:
        """Discard broken pooled connection/pool and open a fresh PostgreSQL connection."""
        if self._pool is not None and not getattr(self._pool, "closed", False):
            try:
                self._pool.putconn(self.raw, close=True)
            except Exception:
                pass
        self._pool, self.raw = _checkout_pg_connection(self._db_url, reset_pool=True)

    def _run_pg(self, op_fn: Any) -> Any:
        """Execute a PostgreSQL operation, transparently recovering idle-dropped connections."""
        from psycopg2 import InterfaceError, OperationalError

        max_attempts = 1 if self._has_executed else 3
        for attempt in range(max_attempts):
            try:
                res = op_fn()
                self._has_executed = True
                return res
            except (OperationalError, InterfaceError):
                if self._has_executed or attempt == max_attempts - 1:
                    raise
                time.sleep(0.35 * (attempt + 1))
                self._reconnect_pg()

    def execute(self, sql: str, params: tuple[Any, ...] = ()) -> Any:
        adapted = sql.replace("?", "%s") if self.is_postgres else sql

        def _op() -> Any:
            cur = self.raw.cursor()
            cur.execute(adapted, params)
            return cur

        if self.is_postgres:
            return self._run_pg(_op)
        return _op()

    def executemany(self, sql: str, seq_of_params: list[tuple[Any, ...]]) -> None:
        if not seq_of_params:
            return
        adapted = sql.replace("?", "%s") if self.is_postgres else sql

        def _op() -> None:
            cur = self.raw.cursor()
            if self.is_postgres:
                from psycopg2.extras import execute_batch

                execute_batch(cur, adapted, seq_of_params, page_size=100)
            else:
                cur.executemany(adapted, seq_of_params)

        if self.is_postgres:
            self._run_pg(_op)
        else:
            _op()

    def commit(self) -> None:
        self.raw.commit()
        self._has_executed = False


def get_database_url() -> str:
    """Resolve optional PostgreSQL connection URL from env vars or Streamlit secrets."""
    env_url = os.environ.get("DATABASE_URL", "").strip()
    if env_url:
        return env_url.replace("postgres://", "postgresql://", 1)

    if "streamlit" in sys.modules:
        try:
            import streamlit as st

            secret_url = str(st.secrets.get("DATABASE_URL", "")).strip()
            if secret_url:
                return secret_url.replace("postgres://", "postgresql://", 1)
        except Exception:
            pass
    return ""


def is_postgres_backend() -> bool:
    """Return True when configured to use cloud PostgreSQL instead of local SQLite."""
    return bool(get_database_url())


def get_storage_label() -> str:
    """Return a concise storage label for the sidebar footer."""
    return "PostgreSQL (Cloud)" if is_postgres_backend() else "SQLite (data/learning_os.db)"


def _get_pg_pool(db_url: str) -> Any:
    """Return or create a reusable PostgreSQL connection pool with keepalives."""
    pool = _PG_POOLS.get(db_url)
    if pool is None or getattr(pool, "closed", False):
        from psycopg2.extras import RealDictCursor
        from psycopg2.pool import ThreadedConnectionPool

        pool = ThreadedConnectionPool(
            minconn=0,
            maxconn=6,
            dsn=db_url,
            cursor_factory=RealDictCursor,
            connect_timeout=15,
            keepalives=1,
            keepalives_idle=20,
            keepalives_interval=10,
            keepalives_count=5,
        )
        _PG_POOLS[db_url] = pool
    return pool


def _reset_pg_pool(db_url: str) -> None:
    """Close and evict a cached PostgreSQL pool after dead-socket or timeout errors."""
    old_pool = _PG_POOLS.pop(db_url, None)
    if old_pool is not None and not getattr(old_pool, "closed", False):
        try:
            old_pool.closeall()
        except Exception:
            pass


def _checkout_pg_connection(db_url: str, *, reset_pool: bool = False) -> tuple[Any, Any]:
    """Check out an open PostgreSQL connection, resetting stale pools transparently."""
    from psycopg2 import InterfaceError, OperationalError

    if reset_pool:
        _reset_pg_pool(db_url)

    for attempt in range(2):
        pool = _get_pg_pool(db_url)
        try:
            raw_conn = pool.getconn()
            if getattr(raw_conn, "closed", 0):
                pool.putconn(raw_conn, close=True)
                raw_conn = pool.getconn()
            if getattr(raw_conn, "closed", 0):
                raise OperationalError("Pooled PostgreSQL connection is already closed.")
            return pool, raw_conn
        except (OperationalError, InterfaceError):
            _reset_pg_pool(db_url)
            if attempt == 1:
                raise
            time.sleep(0.35)

    raise OperationalError("Unable to acquire PostgreSQL connection.")


@contextmanager
def get_connection() -> Iterator[_DBConnection]:
    """Open a SQLite or pooled PostgreSQL connection and release it cleanly on exit."""
    db_url = get_database_url()
    if db_url:
        pool, raw_conn = _checkout_pg_connection(db_url)
        wrapper = _DBConnection(raw_conn, True, pool=pool, db_url=db_url)
        conn_broken = False
        try:
            yield wrapper
        except Exception as exc:
            from psycopg2 import InterfaceError, OperationalError

            if isinstance(exc, (OperationalError, InterfaceError)):
                conn_broken = True
            if not conn_broken and not getattr(wrapper.raw, "closed", 0):
                try:
                    wrapper.raw.rollback()
                except Exception:
                    conn_broken = True
            raise
        finally:
            active_raw = wrapper.raw
            active_pool = wrapper._pool
            is_closed = bool(getattr(active_raw, "closed", 0)) or conn_broken
            if not is_closed:
                try:
                    active_raw.rollback()
                except Exception:
                    is_closed = True
            if active_pool is not None and not getattr(active_pool, "closed", False):
                try:
                    active_pool.putconn(active_raw, close=is_closed)
                except Exception:
                    try:
                        active_raw.close()
                    except Exception:
                        pass
    else:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        raw_conn = sqlite3.connect(DB_PATH)
        raw_conn.row_factory = sqlite3.Row
        try:
            yield _DBConnection(raw_conn, False)
        finally:
            raw_conn.close()


def _query_df(sql: str, columns: list[str], params: tuple[Any, ...] = ()) -> pd.DataFrame:
    """Execute a SELECT query on SQLite or PostgreSQL and return a Pandas DataFrame."""
    with get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
    if not rows:
        return pd.DataFrame(columns=columns)
    return pd.DataFrame([dict(row) for row in rows], columns=columns)


def init_db(force: bool = False) -> None:
    """Create database tables if missing and seed roadmap stages, sub-topics, and bank."""
    db_url = get_database_url()
    backend_key = db_url or str(DB_PATH)
    if not force and backend_key in _INITIALIZED_BACKENDS:
        return

    with get_connection() as conn:
        pk_col = "SERIAL PRIMARY KEY" if conn.is_postgres else "INTEGER PRIMARY KEY AUTOINCREMENT"

        conn.execute(
            f"""
            CREATE TABLE IF NOT EXISTS roadmap_topics (
                id {pk_col},
                stage_number INTEGER NOT NULL UNIQUE,
                topic_name TEXT NOT NULL UNIQUE,
                description TEXT NOT NULL,
                target_hours REAL NOT NULL DEFAULT 10.0,
                status TEXT NOT NULL DEFAULT 'Not Started',
                updated_at TEXT NOT NULL
            )
            """
        )

        conn.execute(
            f"""
            CREATE TABLE IF NOT EXISTS roadmap_subtopics (
                id {pk_col},
                stage_number INTEGER NOT NULL,
                topic_name TEXT NOT NULL,
                subtopic_order INTEGER NOT NULL,
                subtopic_name TEXT NOT NULL,
                priority TEXT NOT NULL DEFAULT 'Core',
                is_completed INTEGER NOT NULL DEFAULT 0,
                completed_at TEXT NOT NULL DEFAULT '',
                UNIQUE(topic_name, subtopic_name)
            )
            """
        )

        conn.execute(
            f"""
            CREATE TABLE IF NOT EXISTS study_sessions (
                id {pk_col},
                session_date TEXT NOT NULL,
                session_time TEXT NOT NULL,
                topic_name TEXT NOT NULL,
                duration_minutes INTEGER NOT NULL,
                concepts_learned TEXT NOT NULL DEFAULT '',
                notes TEXT NOT NULL DEFAULT '',
                difficult_concepts TEXT NOT NULL DEFAULT '',
                questions_attempted INTEGER NOT NULL DEFAULT 0,
                questions_correct INTEGER NOT NULL DEFAULT 0,
                needs_revision INTEGER NOT NULL DEFAULT 0,
                source TEXT NOT NULL DEFAULT 'Manual',
                created_at TEXT NOT NULL
            )
            """
        )

        # Safe migration for databases created before the 'source' column existed.
        if conn.is_postgres:
            has_source = conn.execute(
                """
                SELECT 1 AS ok
                FROM information_schema.columns
                WHERE table_name = 'study_sessions' AND column_name = 'source'
                """
            ).fetchone()
            if not has_source:
                conn.execute(
                    "ALTER TABLE study_sessions ADD COLUMN source TEXT NOT NULL DEFAULT 'Manual'"
                )
        else:
            session_cols = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(study_sessions)").fetchall()
            }
            if "source" not in session_cols:
                conn.execute(
                    "ALTER TABLE study_sessions ADD COLUMN source TEXT NOT NULL DEFAULT 'Manual'"
                )

        conn.execute(
            f"""
            CREATE TABLE IF NOT EXISTS practice_logs (
                id {pk_col},
                practice_date TEXT NOT NULL,
                topic_name TEXT NOT NULL,
                subtopic_name TEXT NOT NULL DEFAULT '',
                difficulty TEXT NOT NULL DEFAULT 'Intermediate',
                questions_attempted INTEGER NOT NULL,
                questions_correct INTEGER NOT NULL,
                questions_incorrect INTEGER NOT NULL,
                notes TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            )
            """
        )

        # Standardize legacy 'Medium' entries to 'Intermediate'.
        conn.execute(
            "UPDATE practice_logs SET difficulty = 'Intermediate' WHERE difficulty = 'Medium'"
        )

        conn.execute(
            f"""
            CREATE TABLE IF NOT EXISTS question_bank (
                id {pk_col},
                topic_name TEXT NOT NULL,
                coding_path TEXT NOT NULL,
                difficulty TEXT NOT NULL,
                question_title TEXT NOT NULL,
                problem_prompt TEXT NOT NULL,
                hint_or_approach TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Todo',
                user_notes TEXT NOT NULL DEFAULT '',
                solved_at TEXT NOT NULL DEFAULT '',
                UNIQUE(topic_name, question_title)
            )
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS app_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            INSERT INTO app_settings (key, value)
            VALUES ('daily_question_target', '10')
            ON CONFLICT(key) DO NOTHING
            """
        )

        # Batch-seed roadmap stages, sub-topics, and question bank if any rows are missing.
        now_iso = datetime.now().isoformat(timespec="seconds")
        existing_topics = int(
            conn.execute("SELECT COUNT(*) AS cnt FROM roadmap_topics").fetchone()["cnt"]
        )
        if existing_topics < len(DEFAULT_ROADMAP):
            conn.executemany(
                """
                INSERT INTO roadmap_topics (
                    stage_number, topic_name, description, target_hours, status, updated_at
                )
                VALUES (?, ?, ?, ?, 'Not Started', ?)
                ON CONFLICT(topic_name) DO NOTHING
                """,
                [
                    (stage_num, t_name, desc, target_hrs, now_iso)
                    for stage_num, t_name, desc, target_hrs in DEFAULT_ROADMAP
                ],
            )

        subtopic_rows: list[tuple[int, str, int, str, str]] = []
        for stage_num, t_name, _, _ in DEFAULT_ROADMAP:
            for order_idx, (sub_name, priority) in enumerate(
                DEFAULT_SUBTOPICS.get(t_name, []), start=1
            ):
                subtopic_rows.append((stage_num, t_name, order_idx, sub_name, priority))

        existing_subs = int(
            conn.execute("SELECT COUNT(*) AS cnt FROM roadmap_subtopics").fetchone()["cnt"]
        )
        if existing_subs < len(subtopic_rows):
            conn.executemany(
                """
                INSERT INTO roadmap_subtopics (
                    stage_number, topic_name, subtopic_order, subtopic_name, priority
                )
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(topic_name, subtopic_name) DO NOTHING
                """,
                subtopic_rows,
            )

        existing_bank = int(
            conn.execute("SELECT COUNT(*) AS cnt FROM question_bank").fetchone()["cnt"]
        )
        if existing_bank < len(QUESTION_BANK_SEED):
            conn.executemany(
                """
                INSERT INTO question_bank (
                    topic_name, coding_path, difficulty, question_title, problem_prompt, hint_or_approach
                )
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(topic_name, question_title) DO NOTHING
                """,
                QUESTION_BANK_SEED,
            )

        conn.commit()
    _INITIALIZED_BACKENDS.add(backend_key)


def _sync_parent_topic_status(conn: _DBConnection, topic_name: str, now_iso: str) -> None:
    """Keep a roadmap stage's status aligned with its checked sub-topics and sessions."""
    counts = conn.execute(
        """
        SELECT
            COUNT(*) AS total_count,
            COALESCE(SUM(is_completed), 0) AS done_count
        FROM roadmap_subtopics
        WHERE topic_name = ?
        """,
        (topic_name,),
    ).fetchone()

    total_count = int(counts["total_count"])
    done_count = int(counts["done_count"])
    if total_count == 0:
        return

    if done_count == total_count:
        new_status = "Completed"
    elif done_count > 0:
        new_status = "In Progress"
    else:
        session_count = conn.execute(
            "SELECT COUNT(*) AS cnt FROM study_sessions WHERE topic_name = ?",
            (topic_name,),
        ).fetchone()["cnt"]
        new_status = "In Progress" if int(session_count) > 0 else "Not Started"

    conn.execute(
        """
        UPDATE roadmap_topics
        SET status = ?, updated_at = ?
        WHERE topic_name = ?
        """,
        (new_status, now_iso, topic_name),
    )


def add_study_session(
    session_date: str,
    session_time: str,
    topic_name: str,
    duration_minutes: int,
    concepts_learned: str = "",
    notes: str = "",
    difficult_concepts: str = "",
    questions_attempted: int = 0,
    questions_correct: int = 0,
    needs_revision: bool = False,
    completed_subtopic_ids: list[int] | None = None,
    source: str = "Manual",
) -> int:
    """Save a study session, optionally mark sub-topics done, and sync topic status."""
    if duration_minutes <= 0:
        raise ValueError("Duration must be greater than 0 minutes.")
    if questions_attempted < 0 or questions_correct < 0:
        raise ValueError("Question counts cannot be negative.")
    if questions_correct > questions_attempted:
        raise ValueError("Correct questions cannot exceed attempted questions.")

    now_iso = datetime.now().isoformat(timespec="seconds")
    revision_flag = 1 if needs_revision else 0
    clean_source = source.strip() or "Manual"

    with get_connection() as conn:
        row = conn.execute(
            """
            INSERT INTO study_sessions (
                session_date,
                session_time,
                topic_name,
                duration_minutes,
                concepts_learned,
                notes,
                difficult_concepts,
                questions_attempted,
                questions_correct,
                needs_revision,
                source,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            RETURNING id
            """,
            (
                session_date,
                session_time,
                topic_name,
                duration_minutes,
                concepts_learned.strip(),
                notes.strip(),
                difficult_concepts.strip(),
                questions_attempted,
                questions_correct,
                revision_flag,
                clean_source,
                now_iso,
            ),
        ).fetchone()
        session_id = int(row["id"])

        if completed_subtopic_ids:
            for sub_id in completed_subtopic_ids:
                conn.execute(
                    """
                    UPDATE roadmap_subtopics
                    SET is_completed = 1, completed_at = ?
                    WHERE id = ? AND topic_name = ?
                    """,
                    (now_iso, int(sub_id), topic_name),
                )
            _sync_parent_topic_status(conn, topic_name, now_iso)
        else:
            # Move a topic from 'Not Started' to 'In Progress' once studied.
            conn.execute(
                """
                UPDATE roadmap_topics
                SET status = 'In Progress', updated_at = ?
                WHERE topic_name = ? AND status = 'Not Started'
                """,
                (now_iso, topic_name),
            )

        conn.commit()
    _bump_revision()

    return session_id


def get_all_sessions() -> pd.DataFrame:
    """Fetch all study sessions ordered from newest to oldest."""
    return _query_df(
        """
        SELECT
            id,
            session_date,
            session_time,
            topic_name,
            duration_minutes,
            concepts_learned,
            notes,
            difficult_concepts,
            questions_attempted,
            questions_correct,
            needs_revision,
            source,
            created_at
        FROM study_sessions
        ORDER BY session_date DESC, session_time DESC, id DESC
        """,
        columns=[
            "id",
            "session_date",
            "session_time",
            "topic_name",
            "duration_minutes",
            "concepts_learned",
            "notes",
            "difficult_concepts",
            "questions_attempted",
            "questions_correct",
            "needs_revision",
            "source",
            "created_at",
        ],
    )


def delete_session(session_id: int) -> None:
    """Delete a study session by its ID."""
    with get_connection() as conn:
        conn.execute("DELETE FROM study_sessions WHERE id = ?", (session_id,))
        conn.commit()
    _bump_revision()


def get_roadmap_topics() -> pd.DataFrame:
    """Fetch all 13 roadmap topics ordered by stage number."""
    return _query_df(
        """
        SELECT
            id,
            stage_number,
            topic_name,
            description,
            target_hours,
            status,
            updated_at
        FROM roadmap_topics
        ORDER BY stage_number ASC
        """,
        columns=[
            "id",
            "stage_number",
            "topic_name",
            "description",
            "target_hours",
            "status",
            "updated_at",
        ],
    )


def get_roadmap_subtopics(topic_name: str | None = None) -> pd.DataFrame:
    """Fetch detailed checklist sub-topics, optionally filtered by parent stage."""
    query = """
        SELECT
            id,
            stage_number,
            topic_name,
            subtopic_order,
            subtopic_name,
            priority,
            is_completed,
            completed_at
        FROM roadmap_subtopics
    """
    params: tuple[str, ...] = ()
    if topic_name is not None:
        query += " WHERE topic_name = ?"
        params = (topic_name,)
    query += " ORDER BY stage_number ASC, subtopic_order ASC, id ASC"

    return _query_df(
        query,
        columns=[
            "id",
            "stage_number",
            "topic_name",
            "subtopic_order",
            "subtopic_name",
            "priority",
            "is_completed",
            "completed_at",
        ],
        params=params,
    )


def set_subtopic_completed(subtopic_id: int, is_completed: bool) -> None:
    """Check or uncheck a sub-topic and sync its parent roadmap stage status."""
    now_iso = datetime.now().isoformat(timespec="seconds")
    done_flag = 1 if is_completed else 0
    completed_at = now_iso if is_completed else ""

    with get_connection() as conn:
        row = conn.execute(
            "SELECT topic_name FROM roadmap_subtopics WHERE id = ?",
            (int(subtopic_id),),
        ).fetchone()
        if row is None:
            raise ValueError(f"Sub-topic ID {subtopic_id} does not exist.")

        topic_name = str(row["topic_name"])
        conn.execute(
            """
            UPDATE roadmap_subtopics
            SET is_completed = ?, completed_at = ?
            WHERE id = ?
            """,
            (done_flag, completed_at, int(subtopic_id)),
        )
        _sync_parent_topic_status(conn, topic_name, now_iso)
        conn.commit()
    _bump_revision()


def add_custom_subtopic(topic_name: str, subtopic_name: str, priority: str = "Important") -> None:
    """Allow the learner to add a custom checklist topic inside any stage."""
    cleaned_name = subtopic_name.strip()
    if not cleaned_name:
        raise ValueError("Sub-topic name cannot be empty.")

    now_iso = datetime.now().isoformat(timespec="seconds")
    with get_connection() as conn:
        stage_row = conn.execute(
            "SELECT stage_number FROM roadmap_topics WHERE topic_name = ?",
            (topic_name,),
        ).fetchone()
        if stage_row is None:
            raise ValueError(f"Unknown roadmap topic '{topic_name}'.")

        max_order_row = conn.execute(
            "SELECT COALESCE(MAX(subtopic_order), 0) AS max_order FROM roadmap_subtopics WHERE topic_name = ?",
            (topic_name,),
        ).fetchone()
        next_order = int(max_order_row["max_order"]) + 1

        conn.execute(
            """
            INSERT INTO roadmap_subtopics (
                stage_number, topic_name, subtopic_order, subtopic_name, priority
            )
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(topic_name, subtopic_name) DO NOTHING
            """,
            (int(stage_row["stage_number"]), topic_name, next_order, cleaned_name, priority),
        )
        _sync_parent_topic_status(conn, topic_name, now_iso)
        conn.commit()
    _bump_revision()


def update_topic_status(topic_name: str, new_status: str) -> None:
    """Update the completion status of a roadmap topic."""
    if new_status not in VALID_TOPIC_STATUSES:
        raise ValueError(f"Invalid status '{new_status}'. Choose from {VALID_TOPIC_STATUSES}.")

    now_iso = datetime.now().isoformat(timespec="seconds")
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE roadmap_topics
            SET status = ?, updated_at = ?
            WHERE topic_name = ?
            """,
            (new_status, now_iso, topic_name),
        )
        conn.commit()
    _bump_revision()


def add_practice_log(
    practice_date: str,
    topic_name: str,
    difficulty: str,
    questions_attempted: int,
    questions_correct: int,
    subtopic_name: str = "",
    notes: str = "",
) -> int:
    """Save a question practice set and mark unstarted topics In Progress."""
    normalized_difficulty = "Intermediate" if difficulty == "Medium" else difficulty
    if normalized_difficulty not in VALID_DIFFICULTIES:
        raise ValueError(
            f"Invalid difficulty '{difficulty}'. Choose from {VALID_DIFFICULTIES}."
        )
    if questions_attempted <= 0:
        raise ValueError("Questions attempted must be greater than 0.")
    if questions_correct < 0 or questions_correct > questions_attempted:
        raise ValueError("Questions correct must be between 0 and questions attempted.")

    incorrect = questions_attempted - questions_correct
    now_iso = datetime.now().isoformat(timespec="seconds")

    with get_connection() as conn:
        row = conn.execute(
            """
            INSERT INTO practice_logs (
                practice_date,
                topic_name,
                subtopic_name,
                difficulty,
                questions_attempted,
                questions_correct,
                questions_incorrect,
                notes,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            RETURNING id
            """,
            (
                practice_date,
                topic_name,
                subtopic_name.strip(),
                normalized_difficulty,
                int(questions_attempted),
                int(questions_correct),
                int(incorrect),
                notes.strip(),
                now_iso,
            ),
        ).fetchone()
        log_id = int(row["id"])

        conn.execute(
            """
            UPDATE roadmap_topics
            SET status = 'In Progress', updated_at = ?
            WHERE topic_name = ? AND status = 'Not Started'
            """,
            (now_iso, topic_name),
        )
        conn.commit()
    _bump_revision()

    return log_id


def get_practice_logs() -> pd.DataFrame:
    """Fetch all question practice logs ordered newest first."""
    return _query_df(
        """
        SELECT
            id,
            practice_date,
            topic_name,
            subtopic_name,
            difficulty,
            questions_attempted,
            questions_correct,
            questions_incorrect,
            notes,
            created_at
        FROM practice_logs
        ORDER BY practice_date DESC, id DESC
        """,
        columns=[
            "id",
            "practice_date",
            "topic_name",
            "subtopic_name",
            "difficulty",
            "questions_attempted",
            "questions_correct",
            "questions_incorrect",
            "notes",
            "created_at",
        ],
    )


def delete_practice_log(log_id: int) -> None:
    """Delete a question practice entry by its ID."""
    with get_connection() as conn:
        conn.execute("DELETE FROM practice_logs WHERE id = ?", (int(log_id),))
        conn.commit()
    _bump_revision()


def get_all_settings() -> dict[str, str]:
    """Fetch all persistent settings in a single query."""
    with get_connection() as conn:
        rows = conn.execute("SELECT key, value FROM app_settings").fetchall()
    return {str(row["key"]): str(row["value"]) for row in rows}


def get_setting(key: str, default: str = "") -> str:
    """Fetch a persistent app setting from SQLite or PostgreSQL."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT value FROM app_settings WHERE key = ?",
            (key,),
        ).fetchone()
    return str(row["value"]) if row is not None else default


def set_setting(key: str, value: str) -> None:
    """Insert or update a persistent app setting."""
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO app_settings (key, value)
            VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value
            """,
            (key, str(value)),
        )
        conn.commit()
    _bump_revision()


def get_question_bank(topic_name: str | None = None) -> pd.DataFrame:
    """Fetch curated company-interview & coding-path questions ordered by difficulty."""
    query = """
        SELECT
            id,
            topic_name,
            coding_path,
            difficulty,
            question_title,
            problem_prompt,
            hint_or_approach,
            status,
            user_notes,
            solved_at
        FROM question_bank
    """
    params: tuple[str, ...] = ()
    if topic_name is not None:
        query += " WHERE topic_name = ?"
        params = (topic_name,)
    query += """
        ORDER BY
            CASE difficulty
                WHEN 'Easy' THEN 1
                WHEN 'Intermediate' THEN 2
                WHEN 'Hard' THEN 3
                ELSE 4
            END,
            id ASC
    """

    return _query_df(
        query,
        columns=[
            "id",
            "topic_name",
            "coding_path",
            "difficulty",
            "question_title",
            "problem_prompt",
            "hint_or_approach",
            "status",
            "user_notes",
            "solved_at",
        ],
        params=params,
    )


def update_bank_question(
    question_id: int,
    status: str,
    user_notes: str | None = None,
    log_practice: bool = False,
) -> None:
    """Update question bank status/notes and optionally record a +1 practice attempt."""
    if status not in VALID_BANK_STATUSES:
        raise ValueError(f"Invalid status '{status}'. Choose from {VALID_BANK_STATUSES}.")

    now_iso = datetime.now().isoformat(timespec="seconds")
    solved_at = now_iso if status == "Solved" else ""

    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM question_bank WHERE id = ?",
            (int(question_id),),
        ).fetchone()
        if row is None:
            raise ValueError(f"Question ID {question_id} does not exist.")

        next_notes = str(row["user_notes"]) if user_notes is None else user_notes.strip()
        conn.execute(
            """
            UPDATE question_bank
            SET status = ?, user_notes = ?, solved_at = ?
            WHERE id = ?
            """,
            (status, next_notes, solved_at, int(question_id)),
        )

        if log_practice:
            is_correct = 1 if status == "Solved" else 0
            conn.execute(
                """
                INSERT INTO practice_logs (
                    practice_date,
                    topic_name,
                    subtopic_name,
                    difficulty,
                    questions_attempted,
                    questions_correct,
                    questions_incorrect,
                    notes,
                    created_at
                )
                VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?)
                """,
                (
                    date.today().isoformat(),
                    str(row["topic_name"]),
                    str(row["coding_path"]),
                    str(row["difficulty"]),
                    is_correct,
                    1 - is_correct,
                    f"Question Bank: {row['question_title']}",
                    now_iso,
                ),
            )
            conn.execute(
                """
                UPDATE roadmap_topics
                SET status = 'In Progress', updated_at = ?
                WHERE topic_name = ? AND status = 'Not Started'
                """,
                (now_iso, str(row["topic_name"])),
            )

        conn.commit()
    _bump_revision()


def add_custom_bank_question(
    topic_name: str,
    coding_path: str,
    difficulty: str,
    question_title: str,
    problem_prompt: str,
    hint_or_approach: str = "",
) -> int:
    """Add a custom practice question into the Question Bank."""
    if difficulty not in VALID_DIFFICULTIES:
        raise ValueError(f"Invalid difficulty '{difficulty}'. Choose from {VALID_DIFFICULTIES}.")
    if not question_title.strip() or not problem_prompt.strip():
        raise ValueError("Question title and prompt cannot be empty.")

    with get_connection() as conn:
        row = conn.execute(
            """
            INSERT INTO question_bank (
                topic_name, coding_path, difficulty, question_title, problem_prompt, hint_or_approach
            )
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(topic_name, question_title) DO NOTHING
            RETURNING id
            """,
            (
                topic_name,
                coding_path.strip() or "Custom Practice",
                difficulty,
                question_title.strip(),
                problem_prompt.strip(),
                hint_or_approach.strip(),
            ),
        ).fetchone()
        conn.commit()
        new_id = int(row["id"]) if row is not None else 0
    if new_id > 0:
        _bump_revision()
    return new_id


def get_hero_image_source(custom_val: str | None = None) -> str | None:
    """Resolve the active HD hero image (custom upload/URL or bundled Spider-Tech banner)."""
    val = (get_setting("custom_hero_image", "") if custom_val is None else custom_val).strip()
    if val:
        if val.startswith(("http://", "https://")):
            return val
        candidate = PROJECT_ROOT / val
        if candidate.exists():
            return str(candidate)

    if DEFAULT_HERO_IMAGE.exists():
        return str(DEFAULT_HERO_IMAGE)
    return None


def save_custom_hero_image(image_bytes: bytes, filename: str) -> str:
    """Persist an uploaded HD image under assets/ (optimizing huge uploads) and activate it."""
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    ext = Path(filename).suffix.lower()
    if ext not in (".png", ".jpg", ".jpeg", ".webp"):
        ext = ".png"

    out_bytes = image_bytes
    if len(image_bytes) > 1_500_000:
        try:
            from PIL import Image

            with Image.open(io.BytesIO(image_bytes)) as img:
                if img.width > 1920:
                    ratio = 1920 / img.width
                    img = img.resize((1920, max(1, int(img.height * ratio))), Image.Resampling.LANCZOS)
                buf = io.BytesIO()
                img.convert("RGB").save(buf, format="WEBP", quality=88, method=6)
                out_bytes = buf.getvalue()
                ext = ".webp"
        except Exception:
            pass

    for old_file in ASSETS_DIR.glob("custom_hero.*"):
        old_file.unlink(missing_ok=True)

    target_path = ASSETS_DIR / f"custom_hero{ext}"
    target_path.write_bytes(out_bytes)
    rel_path = f"assets/custom_hero{ext}"
    set_setting("custom_hero_image", rel_path)
    return str(target_path)


def clear_custom_hero_image() -> None:
    """Remove any custom uploaded/linked hero image and restore the default banner."""
    for old_file in ASSETS_DIR.glob("custom_hero.*"):
        old_file.unlink(missing_ok=True)
    set_setting("custom_hero_image", "")
