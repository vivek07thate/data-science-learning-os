"""Analytics, progress calculations, and starter recommendations.

Keeping calculations in this separate module keeps app.py clean and easy to read.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

import pandas as pd


def calculate_study_streak(sessions_df: pd.DataFrame, today: date | None = None) -> int:
    """Count consecutive days with at least one study session.

    If you have not logged a session yet today, the streak still counts
    consecutive days ending yesterday so you do not lose your streak mid-day.
    """
    if sessions_df.empty:
        return 0

    current_day = today or date.today()
    studied_dates = set(pd.to_datetime(sessions_df["session_date"]).dt.date)

    # Start counting from today if studied today; otherwise check yesterday.
    if current_day in studied_dates:
        check_day = current_day
    elif (current_day - timedelta(days=1)) in studied_dates:
        check_day = current_day - timedelta(days=1)
    else:
        return 0

    streak = 0
    while check_day in studied_dates:
        streak += 1
        check_day -= timedelta(days=1)

    return streak


def compute_dashboard_metrics(
    sessions_df: pd.DataFrame,
    roadmap_df: pd.DataFrame,
    subtopics_df: pd.DataFrame | None = None,
    practice_df: pd.DataFrame | None = None,
    today: date | None = None,
) -> dict[str, float | int]:
    """Calculate summary KPIs shown on the main Dashboard."""
    current_day = today or date.today()
    today_str = current_day.isoformat()
    week_start_str = (current_day - timedelta(days=6)).isoformat()

    total_topics = len(roadmap_df)
    completed_topics = int((roadmap_df["status"] == "Completed").sum()) if not roadmap_df.empty else 0

    if subtopics_df is not None and not subtopics_df.empty:
        total_subtopics = len(subtopics_df)
        completed_subtopics = int((subtopics_df["is_completed"] == 1).sum())
    else:
        total_subtopics = 0
        completed_subtopics = 0

    if sessions_df.empty:
        total_minutes = 0
        today_minutes = 0
        week_minutes = 0
        session_q_att = 0
        session_q_corr = 0
        streak_days = 0
    else:
        total_minutes = int(sessions_df["duration_minutes"].sum())
        today_minutes = int(
            sessions_df.loc[sessions_df["session_date"] == today_str, "duration_minutes"].sum()
        )
        week_minutes = int(
            sessions_df.loc[sessions_df["session_date"] >= week_start_str, "duration_minutes"].sum()
        )
        session_q_att = int(sessions_df["questions_attempted"].sum())
        session_q_corr = int(sessions_df["questions_correct"].sum())
        streak_days = calculate_study_streak(sessions_df, today=current_day)

    if practice_df is not None and not practice_df.empty:
        prac_q_att = int(practice_df["questions_attempted"].sum())
        prac_q_corr = int(practice_df["questions_correct"].sum())
    else:
        prac_q_att = 0
        prac_q_corr = 0

    total_questions = session_q_att + prac_q_att
    total_correct = session_q_corr + prac_q_corr
    accuracy_pct = (total_correct / total_questions * 100.0) if total_questions > 0 else 0.0

    return {
        "total_hours": round(total_minutes / 60.0, 2),
        "today_hours": round(today_minutes / 60.0, 2),
        "week_hours": round(week_minutes / 60.0, 2),
        "total_questions": total_questions,
        "total_correct": total_correct,
        "accuracy_pct": round(accuracy_pct, 1),
        "streak_days": streak_days,
        "completed_topics": completed_topics,
        "total_topics": total_topics,
        "completed_subtopics": completed_subtopics,
        "total_subtopics": total_subtopics,
    }


def compute_topic_progress(
    sessions_df: pd.DataFrame,
    roadmap_df: pd.DataFrame,
    subtopics_df: pd.DataFrame | None = None,
    practice_df: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Combine roadmap stages with logged study hours, accuracy, and checklist progress."""
    if roadmap_df.empty:
        return pd.DataFrame()

    merged = roadmap_df.copy()

    # Aggregate session metrics by topic.
    if sessions_df.empty:
        merged["hours_studied"] = 0.0
        merged["sessions_count"] = 0
        merged["questions_attempted"] = 0
        merged["questions_correct"] = 0
        merged["revision_flags"] = 0
    else:
        topic_stats = (
            sessions_df.groupby("topic_name", as_index=False)
            .agg(
                total_minutes=("duration_minutes", "sum"),
                sessions_count=("id", "count"),
                questions_attempted=("questions_attempted", "sum"),
                questions_correct=("questions_correct", "sum"),
                revision_flags=("needs_revision", "sum"),
            )
        )
        topic_stats["hours_studied"] = (topic_stats["total_minutes"] / 60.0).round(2)
        merged = merged.merge(
            topic_stats.drop(columns=["total_minutes"]),
            on="topic_name",
            how="left",
        )
        for col in [
            "hours_studied",
            "sessions_count",
            "questions_attempted",
            "questions_correct",
            "revision_flags",
        ]:
            merged[col] = merged[col].fillna(0)

    # Merge dedicated question practice logs into per-topic question counts.
    if practice_df is not None and not practice_df.empty:
        prac_stats = (
            practice_df.groupby("topic_name", as_index=False)
            .agg(
                prac_attempted=("questions_attempted", "sum"),
                prac_correct=("questions_correct", "sum"),
            )
        )
        merged = merged.merge(prac_stats, on="topic_name", how="left")
        merged["questions_attempted"] = merged["questions_attempted"] + merged["prac_attempted"].fillna(0)
        merged["questions_correct"] = merged["questions_correct"] + merged["prac_correct"].fillna(0)
        merged = merged.drop(columns=["prac_attempted", "prac_correct"])

    merged["accuracy_pct"] = merged.apply(
        lambda row: round(row["questions_correct"] / row["questions_attempted"] * 100.0, 1)
        if row["questions_attempted"] > 0
        else 0.0,
        axis=1,
    )

    # Aggregate sub-topic checklist completion by topic.
    if subtopics_df is not None and not subtopics_df.empty:
        sub_stats = (
            subtopics_df.groupby("topic_name", as_index=False)
            .agg(
                subtopics_total=("id", "count"),
                subtopics_done=("is_completed", "sum"),
            )
        )
        merged = merged.merge(sub_stats, on="topic_name", how="left")
        merged["subtopics_total"] = merged["subtopics_total"].fillna(0)
        merged["subtopics_done"] = merged["subtopics_done"].fillna(0)
    else:
        merged["subtopics_total"] = 0
        merged["subtopics_done"] = 0

    int_cols = [
        "sessions_count",
        "questions_attempted",
        "questions_correct",
        "revision_flags",
        "subtopics_total",
        "subtopics_done",
    ]
    for col in int_cols:
        merged[col] = merged[col].astype(int)

    def _calc_progress(row: pd.Series) -> float:
        if row["status"] == "Completed":
            return 100.0
        if int(row["subtopics_total"]) > 0:
            return round((int(row["subtopics_done"]) / int(row["subtopics_total"])) * 100.0, 1)
        target = float(row["target_hours"]) if row["target_hours"] > 0 else 10.0
        return round(min(99.0, (float(row["hours_studied"]) / target) * 100.0), 1)

    merged["progress_pct"] = merged.apply(_calc_progress, axis=1)
    return merged


def _first_pending_subtopic(subtopics_df: pd.DataFrame | None, topic_name: str) -> str:
    """Return the next unchecked sub-topic name inside a given stage."""
    if subtopics_df is None or subtopics_df.empty:
        return "Review core concepts and practice problems"

    pending = subtopics_df[
        (subtopics_df["topic_name"] == topic_name) & (subtopics_df["is_completed"] == 0)
    ]
    if pending.empty:
        return "All checklist items completed — solve mixed practice problems"
    return str(pending.iloc[0]["subtopic_name"])


def get_starter_recommendation(
    sessions_df: pd.DataFrame,
    roadmap_df: pd.DataFrame,
    subtopics_df: pd.DataFrame | None = None,
    practice_df: pd.DataFrame | None = None,
) -> dict[str, str | int]:
    """Generate a simple rule-based study recommendation including next sub-topic."""
    progress_df = compute_topic_progress(
        sessions_df,
        roadmap_df,
        subtopics_df=subtopics_df,
        practice_df=practice_df,
    )
    if progress_df.empty:
        return {
            "primary_topic": "Python Fundamentals",
            "next_subtopic": "Variables, Naming Rules & Data Types (int, float, str, bool)",
            "action_type": "Start Learning",
            "reason": "Initialize your roadmap to begin tracking topics.",
            "suggested_minutes": 45,
            "suggested_questions": 5,
            "revision_topic": "None",
        }

    # Rule 1: Check for topics explicitly flagged for revision or low accuracy (< 65%).
    needs_rev = progress_df[progress_df["revision_flags"] > 0]
    weak_accuracy = progress_df[
        (progress_df["questions_attempted"] >= 5) & (progress_df["accuracy_pct"] < 65.0)
    ]

    revision_topic = "None"
    if not weak_accuracy.empty:
        weak_row = weak_accuracy.sort_values("accuracy_pct", ascending=True).iloc[0]
        revision_topic = str(weak_row["topic_name"])
    elif not needs_rev.empty:
        rev_row = needs_rev.sort_values("revision_flags", ascending=False).iloc[0]
        revision_topic = str(rev_row["topic_name"])

    if revision_topic != "None" and not weak_accuracy.empty:
        target_row = weak_accuracy.sort_values("accuracy_pct", ascending=True).iloc[0]
        topic_name = str(target_row["topic_name"])
        return {
            "primary_topic": topic_name,
            "next_subtopic": _first_pending_subtopic(subtopics_df, topic_name),
            "action_type": "Targeted Revision & Practice",
            "reason": (
                f"Your practice accuracy in {topic_name} is "
                f"{target_row['accuracy_pct']}% across {target_row['questions_attempted']} questions. "
                "Strengthening this foundation before advancing will make later topics much easier."
            ),
            "suggested_minutes": 45,
            "suggested_questions": 10,
            "revision_topic": revision_topic,
        }

    in_progress = progress_df[progress_df["status"] == "In Progress"]
    not_started = progress_df[progress_df["status"] == "Not Started"]

    if not in_progress.empty:
        next_row = in_progress.iloc[0]
        topic_name = str(next_row["topic_name"])
        next_sub = _first_pending_subtopic(subtopics_df, topic_name)
        checklist_note = (
            f"{next_row['subtopics_done']}/{next_row['subtopics_total']} topics checked"
            if int(next_row["subtopics_total"]) > 0
            else f"{next_row['hours_studied']}h / {next_row['target_hours']}h logged"
        )
        return {
            "primary_topic": topic_name,
            "next_subtopic": next_sub,
            "action_type": "Continue Active Stage",
            "reason": (
                f"Stage {next_row['stage_number']} ({topic_name}) is currently In Progress "
                f"({checklist_note}, {next_row['hours_studied']}h studied)."
            ),
            "suggested_minutes": 60,
            "suggested_questions": 8,
            "revision_topic": revision_topic,
        }

    if not not_started.empty:
        next_row = not_started.iloc[0]
        topic_name = str(next_row["topic_name"])
        return {
            "primary_topic": topic_name,
            "next_subtopic": _first_pending_subtopic(subtopics_df, topic_name),
            "action_type": "Start Next Roadmap Stage",
            "reason": (
                f"Stage {next_row['stage_number']} ({topic_name}) is the next unstarted "
                f"milestone in your roadmap: {next_row['description']}"
            ),
            "suggested_minutes": 45,
            "suggested_questions": 5,
            "revision_topic": revision_topic,
        }

    return {
        "primary_topic": "Projects and Portfolio",
        "next_subtopic": _first_pending_subtopic(subtopics_df, "Projects and Portfolio"),
        "action_type": "Portfolio & Mock Interviews",
        "reason": "All 13 roadmap stages are marked Completed! Focus on end-to-end projects and revision.",
        "suggested_minutes": 60,
        "suggested_questions": 5,
        "revision_topic": revision_topic,
    }


def format_time_12h(time_str: str) -> str:
    """Convert 'HH:MM' 24-hour string into a clean '9:00 AM' label."""
    try:
        parsed = datetime.strptime(time_str.strip(), "%H:%M")
        hour_12 = parsed.hour % 12 or 12
        suffix = "AM" if parsed.hour < 12 else "PM"
        return f"{hour_12}:{parsed.minute:02d} {suffix}"
    except ValueError:
        return time_str


def build_timeline_entries(sessions_df: pd.DataFrame) -> pd.DataFrame:
    """Sort study sessions chronologically and generate readable timeline summaries."""
    if sessions_df.empty:
        return pd.DataFrame()

    timeline_df = sessions_df.sort_values(
        by=["session_date", "session_time", "id"],
        ascending=[False, True, True],
    ).copy()

    timeline_df["time_label"] = timeline_df["session_time"].astype(str).map(format_time_12h)

    def _summarize(row: pd.Series) -> str:
        parts = [f"Studied {row['topic_name']} ({int(row['duration_minutes'])} min)"]
        concepts = str(row.get("concepts_learned", "")).strip()
        if concepts:
            parts.append(concepts)
        attempted = int(row.get("questions_attempted", 0))
        correct = int(row.get("questions_correct", 0))
        if attempted > 0:
            parts.append(f"Solved {correct}/{attempted} questions")
        return " · ".join(parts)

    timeline_df["summary"] = timeline_df.apply(_summarize, axis=1)
    return timeline_df


def _collect_difficult_concepts(sessions_df: pd.DataFrame, topic_name: str | None = None, limit: int = 5) -> list[str]:
    """Extract unique non-empty difficult concepts from recent study sessions."""
    if sessions_df.empty or "difficult_concepts" not in sessions_df.columns:
        return []

    subset = sessions_df if topic_name is None else sessions_df[sessions_df["topic_name"] == topic_name]
    items: list[str] = []
    seen: set[str] = set()
    for raw in subset["difficult_concepts"].astype(str):
        cleaned = raw.strip()
        if cleaned and cleaned.lower() not in seen:
            seen.add(cleaned.lower())
            items.append(cleaned)
        if len(items) >= limit:
            break
    return items


def build_study_mentor_report(
    sessions_df: pd.DataFrame,
    roadmap_df: pd.DataFrame,
    subtopics_df: pd.DataFrame | None = None,
    practice_df: pd.DataFrame | None = None,
    daily_budget_minutes: int = 90,
    today: date | None = None,
) -> dict:
    """Analyze sessions, roadmap checkmarks, and accuracy to generate an adaptive study plan."""
    current_day = today or date.today()
    today_str = current_day.isoformat()
    week_start_str = (current_day - timedelta(days=6)).isoformat()

    metrics = compute_dashboard_metrics(
        sessions_df,
        roadmap_df,
        subtopics_df=subtopics_df,
        practice_df=practice_df,
        today=current_day,
    )
    progress_df = compute_topic_progress(
        sessions_df,
        roadmap_df,
        subtopics_df=subtopics_df,
        practice_df=practice_df,
    )
    rec = get_starter_recommendation(
        sessions_df,
        roadmap_df,
        subtopics_df=subtopics_df,
        practice_df=practice_df,
    )

    # 1. Pace analysis.
    if sessions_df.empty:
        today_minutes = 0
        avg_daily_7d = 0
    else:
        today_minutes = int(
            sessions_df.loc[sessions_df["session_date"] == today_str, "duration_minutes"].sum()
        )
        week_df = sessions_df[sessions_df["session_date"] >= week_start_str]
        active_days_7d = max(1, week_df["session_date"].nunique()) if not week_df.empty else 0
        avg_daily_7d = round(int(week_df["duration_minutes"].sum()) / active_days_7d) if active_days_7d else 0

    # 2. Weak topics & revision needs.
    weak_topics: list[dict] = []
    if not progress_df.empty:
        weak_mask = (progress_df["revision_flags"] > 0) | (
            (progress_df["questions_attempted"] >= 5) & (progress_df["accuracy_pct"] < 70.0)
        )
        for _, row in progress_df[weak_mask].sort_values(
            by=["revision_flags", "accuracy_pct"], ascending=[False, True]
        ).iterrows():
            t_name = str(row["topic_name"])
            weak_topics.append(
                {
                    "topic_name": t_name,
                    "accuracy_pct": float(row["accuracy_pct"]),
                    "questions_attempted": int(row["questions_attempted"]),
                    "revision_flags": int(row["revision_flags"]),
                    "difficult_notes": _collect_difficult_concepts(sessions_df, topic_name=t_name, limit=3),
                }
            )

    recent_difficult = _collect_difficult_concepts(sessions_df, limit=6)

    # 3. Stage readiness evaluation for the active/recommended topic.
    primary_topic = str(rec["primary_topic"])
    stage_row = (
        progress_df[progress_df["topic_name"] == primary_topic].iloc[0]
        if not progress_df.empty and (progress_df["topic_name"] == primary_topic).any()
        else None
    )

    if stage_row is not None:
        stage_num = int(stage_row["stage_number"])
        sub_done = int(stage_row["subtopics_done"])
        sub_total = int(stage_row["subtopics_total"])
        sub_pct = (sub_done / sub_total * 100.0) if sub_total > 0 else float(stage_row["progress_pct"])
        q_att = int(stage_row["questions_attempted"])
        acc = float(stage_row["accuracy_pct"])
        rev_flags = int(stage_row["revision_flags"])
        sess_cnt = int(stage_row["sessions_count"])

        checklist_pts = min(45.0, sub_pct * 0.45)
        practice_pts = (
            0.0
            if q_att == 0
            else min(35.0, (min(1.0, q_att / 15.0) * 15.0) + (acc / 100.0 * 20.0))
        )
        revision_pts = 20.0 if (rev_flags == 0 and sess_cnt > 0) else (10.0 if rev_flags == 0 else 0.0)
        readiness_score = int(round(checklist_pts + practice_pts + revision_pts))
        is_ready = sub_pct >= 80.0 and q_att >= 10 and acc >= 75.0 and rev_flags == 0

        if is_ready:
            verdict = "Ready to Advance ✅"
        elif readiness_score >= 60:
            verdict = "Almost Ready 🔵"
        else:
            verdict = "Keep Building 🟡"

        next_stage_rows = progress_df[progress_df["stage_number"] > stage_num]
        next_stage_name = (
            str(next_stage_rows.iloc[0]["topic_name"])
            if not next_stage_rows.empty
            else "Portfolio Mastery"
        )
        checks = [
            {
                "label": f"Checklist Mastery ({sub_done}/{sub_total} topics, target >= 80%)",
                "passed": sub_pct >= 80.0,
            },
            {
                "label": f"Question Volume ({q_att} attempted, target >= 10)",
                "passed": q_att >= 10,
            },
            {
                "label": f"Practice Accuracy ({acc}%, target >= 75%)",
                "passed": q_att > 0 and acc >= 75.0,
            },
            {
                "label": f"Revision Alerts ({rev_flags} flagged, target 0)",
                "passed": rev_flags == 0,
            },
        ]
    else:
        stage_num = 1
        readiness_score = 0
        is_ready = False
        verdict = "Keep Building 🟡"
        next_stage_name = "Python Advanced Concepts"
        checks = []

    # 4. Generate personalized daily study plan totaling daily_budget_minutes.
    budget = max(30, int(daily_budget_minutes))
    warmup_mins = max(10, round(budget * 0.20))
    review_mins = max(5, round(budget * 0.10))
    practice_mins = max(15, round(budget * 0.30))
    core_mins = max(15, budget - warmup_mins - practice_mins - review_mins)

    is_low_accuracy = any(
        w["topic_name"] == primary_topic and w["questions_attempted"] >= 5 and w["accuracy_pct"] < 65.0
        for w in weak_topics
    )
    target_questions = (
        max(8, round(practice_mins / 2.5)) if is_low_accuracy else max(5, round(practice_mins / 3.0))
    )

    if weak_topics:
        top_weak = weak_topics[0]
        weak_detail = (
            f"Focus on: {', '.join(top_weak['difficult_notes'])}"
            if top_weak["difficult_notes"]
            else f"Review notes & rework missed problems ({top_weak['accuracy_pct']}% accuracy)."
        )
        block1 = {
            "block": "1. Targeted Revision",
            "minutes": warmup_mins,
            "topic": top_weak["topic_name"],
            "task": weak_detail,
        }
    else:
        block1 = {
            "block": "1. Warm-Up Recall",
            "minutes": warmup_mins,
            "topic": primary_topic,
            "task": f"Briefly review your last notes on {primary_topic} without looking at solutions.",
        }

    daily_plan = [
        block1,
        {
            "block": "2. Deep Focus Concept",
            "minutes": core_mins,
            "topic": primary_topic,
            "task": f"Study & code examples for: {rec['next_subtopic']}",
        },
        {
            "block": "3. Practice & Drills",
            "minutes": practice_mins,
            "topic": primary_topic,
            "task": f"Solve {target_questions} practice questions on {rec['next_subtopic']}.",
        },
        {
            "block": "4. Reflect & Log",
            "minutes": review_mins,
            "topic": primary_topic,
            "task": "Write difficult concepts in Daily Logbook and check off completed roadmap topics.",
        },
    ]

    return {
        "metrics": metrics,
        "pace": {
            "today_minutes": today_minutes,
            "avg_daily_7d": avg_daily_7d,
            "streak_days": int(metrics["streak_days"]),
        },
        "recommendation": {
            "primary_topic": primary_topic,
            "next_subtopic": str(rec["next_subtopic"]),
            "action_type": str(rec["action_type"]),
            "reason": str(rec["reason"]),
            "suggested_minutes": core_mins,
            "suggested_questions": target_questions,
            "revision_topic": str(rec["revision_topic"]),
        },
        "weak_topics": weak_topics,
        "recent_difficult": recent_difficult,
        "readiness": {
            "stage_number": stage_num,
            "stage_name": primary_topic,
            "next_stage_name": next_stage_name,
            "score": readiness_score,
            "is_ready": is_ready,
            "verdict": verdict,
            "checks": checks,
        },
        "daily_plan": daily_plan,
        "progress_df": progress_df,
    }


def compute_question_summary(
    sessions_df: pd.DataFrame,
    practice_df: pd.DataFrame,
    roadmap_df: pd.DataFrame,
    daily_target: int = 10,
    today: date | None = None,
) -> dict:
    """Summarize daily targets, difficulty breakdown, and topic-wise question accuracy."""
    current_day = today or date.today()
    today_str = current_day.isoformat()

    # Combine today's questions across both study_sessions and practice_logs.
    today_sess_att = (
        int(sessions_df.loc[sessions_df["session_date"] == today_str, "questions_attempted"].sum())
        if not sessions_df.empty
        else 0
    )
    today_sess_corr = (
        int(sessions_df.loc[sessions_df["session_date"] == today_str, "questions_correct"].sum())
        if not sessions_df.empty
        else 0
    )
    today_prac_att = (
        int(practice_df.loc[practice_df["practice_date"] == today_str, "questions_attempted"].sum())
        if not practice_df.empty
        else 0
    )
    today_prac_corr = (
        int(practice_df.loc[practice_df["practice_date"] == today_str, "questions_correct"].sum())
        if not practice_df.empty
        else 0
    )

    today_attempted = today_sess_att + today_prac_att
    today_correct = today_sess_corr + today_prac_corr
    safe_target = max(1, int(daily_target))
    target_progress_pct = round(min(100.0, (today_attempted / safe_target) * 100.0), 1)

    total_sess_att = int(sessions_df["questions_attempted"].sum()) if not sessions_df.empty else 0
    total_sess_corr = int(sessions_df["questions_correct"].sum()) if not sessions_df.empty else 0
    total_prac_att = int(practice_df["questions_attempted"].sum()) if not practice_df.empty else 0
    total_prac_corr = int(practice_df["questions_correct"].sum()) if not practice_df.empty else 0

    total_attempted = total_sess_att + total_prac_att
    total_correct = total_sess_corr + total_prac_corr
    total_incorrect = max(0, total_attempted - total_correct)
    overall_accuracy = round((total_correct / total_attempted * 100.0), 1) if total_attempted > 0 else 0.0

    # Difficulty breakdown from practice_logs.
    if practice_df.empty:
        difficulty_df = pd.DataFrame(
            columns=["difficulty", "questions_attempted", "questions_correct", "questions_incorrect", "accuracy_pct"]
        )
    else:
        prac_norm = practice_df.copy()
        prac_norm["difficulty"] = prac_norm["difficulty"].replace({"Medium": "Intermediate"})
        difficulty_df = (
            prac_norm.groupby("difficulty", as_index=False)
            .agg(
                questions_attempted=("questions_attempted", "sum"),
                questions_correct=("questions_correct", "sum"),
                questions_incorrect=("questions_incorrect", "sum"),
            )
        )
        difficulty_df["accuracy_pct"] = difficulty_df.apply(
            lambda r: round(r["questions_correct"] / r["questions_attempted"] * 100.0, 1)
            if r["questions_attempted"] > 0
            else 0.0,
            axis=1,
        )
        order_map = {"Easy": 0, "Intermediate": 1, "Hard": 2}
        difficulty_df["_sort"] = difficulty_df["difficulty"].map(lambda d: order_map.get(d, 99))
        difficulty_df = difficulty_df.sort_values("_sort").drop(columns=["_sort"]).reset_index(drop=True)

    topic_progress = compute_topic_progress(
        sessions_df,
        roadmap_df,
        practice_df=practice_df,
    )
    topic_questions_df = topic_progress[topic_progress["questions_attempted"] > 0][
        ["stage_number", "topic_name", "questions_attempted", "questions_correct", "accuracy_pct"]
    ].copy()
    if not topic_questions_df.empty:
        topic_questions_df["questions_incorrect"] = (
            topic_questions_df["questions_attempted"] - topic_questions_df["questions_correct"]
        )
        topic_questions_df = topic_questions_df[
            ["stage_number", "topic_name", "questions_attempted", "questions_correct", "questions_incorrect", "accuracy_pct"]
        ]

    return {
        "today_attempted": today_attempted,
        "today_correct": today_correct,
        "daily_target": safe_target,
        "target_progress_pct": target_progress_pct,
        "total_attempted": total_attempted,
        "total_correct": total_correct,
        "total_incorrect": total_incorrect,
        "overall_accuracy": overall_accuracy,
        "difficulty_df": difficulty_df,
        "topic_questions_df": topic_questions_df,
    }


def compute_analytics_report(
    sessions_df: pd.DataFrame,
    practice_df: pd.DataFrame,
    roadmap_df: pd.DataFrame,
    subtopics_df: pd.DataFrame | None = None,
    today: date | None = None,
) -> dict:
    """Build daily, weekly, monthly, accuracy-trend, consistency, and weak-topic analytics."""
    current_day = today or date.today()
    start_30d = current_day - timedelta(days=29)
    date_index = pd.date_range(start=start_30d, end=current_day, freq="D")

    # 1. Continuous 30-day study hours & consistency.
    daily_30d_df = pd.DataFrame({"date_str": [d.strftime("%Y-%m-%d") for d in date_index]})
    if sessions_df.empty:
        daily_30d_df["minutes"] = 0
        daily_30d_df["hours"] = 0.0
        weekly_df = pd.DataFrame(columns=["week", "hours"])
        monthly_df = pd.DataFrame(columns=["month", "hours"])
        avg_session_minutes = 0.0
        active_days_30d = 0
    else:
        sess_copy = sessions_df.copy()
        sess_copy["dt"] = pd.to_datetime(sess_copy["session_date"])
        by_day = sess_copy.groupby("session_date", as_index=False)["duration_minutes"].sum()
        daily_30d_df = daily_30d_df.merge(
            by_day.rename(columns={"session_date": "date_str", "duration_minutes": "minutes"}),
            on="date_str",
            how="left",
        )
        daily_30d_df["minutes"] = daily_30d_df["minutes"].fillna(0).astype(int)
        daily_30d_df["hours"] = (daily_30d_df["minutes"] / 60.0).round(2)
        active_days_30d = int((daily_30d_df["minutes"] > 0).sum())

        iso_cal = sess_copy["dt"].dt.isocalendar()
        sess_copy["week"] = iso_cal.year.astype(str) + "-W" + iso_cal.week.astype(str).str.zfill(2)
        weekly_df = sess_copy.groupby("week", as_index=False)["duration_minutes"].sum().sort_values("week")
        weekly_df["hours"] = (weekly_df["duration_minutes"] / 60.0).round(2)

        sess_copy["month"] = sess_copy["dt"].dt.strftime("%Y-%m")
        monthly_df = sess_copy.groupby("month", as_index=False)["duration_minutes"].sum().sort_values("month")
        monthly_df["hours"] = (monthly_df["duration_minutes"] / 60.0).round(2)

        avg_session_minutes = round(float(sess_copy["duration_minutes"].mean()), 1)

    consistency_pct = round((active_days_30d / 30.0) * 100.0, 1)

    # 2. Combined date-level question accuracy trend.
    trend_frames: list[pd.DataFrame] = []
    if not sessions_df.empty:
        s_q = sessions_df[sessions_df["questions_attempted"] > 0][
            ["session_date", "questions_attempted", "questions_correct"]
        ].rename(columns={"session_date": "date_str"})
        if not s_q.empty:
            trend_frames.append(s_q)
    if not practice_df.empty:
        p_q = practice_df[practice_df["questions_attempted"] > 0][
            ["practice_date", "questions_attempted", "questions_correct"]
        ].rename(columns={"practice_date": "date_str"})
        if not p_q.empty:
            trend_frames.append(p_q)

    if trend_frames:
        combined_q = pd.concat(trend_frames, ignore_index=True)
        accuracy_trend_df = (
            combined_q.groupby("date_str", as_index=False)
            .agg(
                questions_attempted=("questions_attempted", "sum"),
                questions_correct=("questions_correct", "sum"),
            )
            .sort_values("date_str")
        )
        accuracy_trend_df["accuracy_pct"] = (
            accuracy_trend_df["questions_correct"] / accuracy_trend_df["questions_attempted"] * 100.0
        ).round(1)
    else:
        accuracy_trend_df = pd.DataFrame(
            columns=["date_str", "questions_attempted", "questions_correct", "accuracy_pct"]
        )

    # 3. Topic progress & weak-topic ranking.
    topic_progress_df = compute_topic_progress(
        sessions_df,
        roadmap_df,
        subtopics_df=subtopics_df,
        practice_df=practice_df,
    )
    weak_topics_df = topic_progress_df[
        (topic_progress_df["questions_attempted"] > 0) | (topic_progress_df["revision_flags"] > 0)
    ].sort_values(by=["accuracy_pct", "revision_flags"], ascending=[True, False])

    return {
        "daily_30d_df": daily_30d_df,
        "weekly_df": weekly_df,
        "monthly_df": monthly_df,
        "accuracy_trend_df": accuracy_trend_df,
        "topic_progress_df": topic_progress_df,
        "weak_topics_df": weak_topics_df,
        "active_days_30d": active_days_30d,
        "consistency_pct": consistency_pct,
        "avg_session_minutes": avg_session_minutes,
    }
