"""Question Practice Tracker and Company Interview Question Bank view."""

from __future__ import annotations

from datetime import date
import html

import pandas as pd
import plotly.express as px
import streamlit as st

from database.db import (
    VALID_BANK_STATUSES,
    VALID_DIFFICULTIES,
    add_custom_bank_question,
    add_practice_log,
    delete_practice_log,
    get_question_bank,
    get_setting,
    set_setting,
    update_bank_question,
)
from services.analytics import compute_question_summary

DIFF_COLORS = {
    "Easy": ("#22C55E", "rgba(34, 197, 94, 0.14)"),
    "Intermediate": ("#38BDF8", "rgba(56, 189, 248, 0.14)"),
    "Hard": ("#F59E0B", "rgba(245, 158, 11, 0.14)"),
}


def _render_question_bank_tab(
    roadmap_df: pd.DataFrame,
    bank_df: pd.DataFrame | None = None,
) -> None:
    """Render the curated takeUforward-style coding & Data Science interview bank."""
    if bank_df is None:
        bank_df = get_question_bank()
    if bank_df.empty:
        st.info("Question bank is empty.")
        return

    topic_names = roadmap_df["topic_name"].tolist()
    total_q = len(bank_df)
    solved_q = int((bank_df["status"] == "Solved").sum())
    revisit_q = int((bank_df["status"] == "Revisit").sum())

    b1, b2, b3, b4 = st.columns(4)
    b1.metric("Bank Problems", str(total_q))
    b2.metric("Solved", f"{solved_q} / {total_q}")
    b3.metric("Marked Revisit", str(revisit_q))
    easy_solved = int(((bank_df["difficulty"] == "Easy") & (bank_df["status"] == "Solved")).sum())
    inter_solved = int(((bank_df["difficulty"] == "Intermediate") & (bank_df["status"] == "Solved")).sum())
    hard_solved = int(((bank_df["difficulty"] == "Hard") & (bank_df["status"] == "Solved")).sum())
    b4.metric("E / I / H Solved", f"{easy_solved} / {inter_solved} / {hard_solved}")

    # Filters
    f1, f2, f3, f4 = st.columns([1.4, 1.0, 1.0, 1.3])
    sel_stage = f1.selectbox("Subject / Stage", options=["All Stages"] + topic_names, key="bank_stage")
    sel_diff = f2.selectbox("Difficulty", options=["All"] + list(VALID_DIFFICULTIES), key="bank_diff")
    sel_status = f3.selectbox("Status", options=["All"] + list(VALID_BANK_STATUSES), key="bank_status")
    search_kw = f4.text_input("Search topic/problem", placeholder="e.g., Kadane, JOIN, Bayes", key="bank_search")

    filtered = bank_df.copy()
    if sel_stage != "All Stages":
        filtered = filtered[filtered["topic_name"] == sel_stage]
    if sel_diff != "All":
        filtered = filtered[filtered["difficulty"] == sel_diff]
    if sel_status != "All":
        filtered = filtered[filtered["status"] == sel_status]
    if search_kw.strip():
        kw = search_kw.strip().lower()
        filtered = filtered[
            filtered["question_title"].str.lower().str.contains(kw, na=False)
            | filtered["coding_path"].str.lower().str.contains(kw, na=False)
            | filtered["problem_prompt"].str.lower().str.contains(kw, na=False)
        ]

    # Coding-path filter when a single stage is chosen
    if sel_stage != "All Stages" and not filtered.empty:
        paths = ["All Paths"] + sorted(filtered["coding_path"].unique().tolist())
        sel_path = st.selectbox("Coding / Interview Path", options=paths, key="bank_path")
        if sel_path != "All Paths":
            filtered = filtered[filtered["coding_path"] == sel_path]

    total_filtered = len(filtered)
    solved_filtered = int((filtered["status"] == "Solved").sum())
    page_size = 15
    total_pages = max(1, (total_filtered + page_size - 1) // page_size)

    if "bank_page_num" not in st.session_state:
        st.session_state["bank_page_num"] = 1
    current_page = min(max(1, int(st.session_state["bank_page_num"])), total_pages)
    st.session_state["bank_page_num"] = current_page

    start_idx = (current_page - 1) * page_size
    end_idx = min(total_filtered, start_idx + page_size)
    page_df = filtered.iloc[start_idx:end_idx]

    nav_c1, nav_c2, nav_c3, nav_c4 = st.columns([2.4, 0.8, 1.0, 0.8])
    nav_c1.caption(
        f"Showing **{start_idx + 1 if total_filtered else 0}–{end_idx}** of **{total_filtered}** problems "
        f"({solved_filtered} solved in filter)"
    )
    if nav_c2.button("◀ Prev", disabled=(current_page <= 1), key="bank_prev_btn", width="stretch"):
        st.session_state["bank_page_num"] = current_page - 1
        st.rerun()
    nav_c3.caption(f"Page **{current_page} / {total_pages}**")
    if nav_c4.button("Next ▶", disabled=(current_page >= total_pages), key="bank_next_btn", width="stretch"):
        st.session_state["bank_page_num"] = current_page + 1
        st.rerun()

    if page_df.empty:
        st.info("No problems match these filters.")
    else:
        for _, q in page_df.iterrows():
            qid = int(q["id"])
            q_title = str(q["question_title"])
            q_stage = str(q["topic_name"])
            q_path = str(q["coding_path"])
            q_diff = str(q["difficulty"])
            q_status = str(q["status"])
            fg, bg = DIFF_COLORS.get(q_diff, ("#38BDF8", "rgba(56,189,248,0.14)"))
            status_icon = "✅" if q_status == "Solved" else ("🔁" if q_status == "Revisit" else ("🟡" if q_status == "Attempted" else "⬜"))

            header = f"{status_icon} [{q_diff}] {q_title}  ·  {q_stage} ({q_path})"
            with st.expander(header, expanded=False):
                st.markdown(
                    f"""
                    <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:8px;">
                        <span style="padding:2px 10px;border-radius:999px;font-size:0.76rem;font-weight:600;color:{fg};background:{bg};border:1px solid {fg};">
                            {html.escape(q_diff)}
                        </span>
                        <span style="padding:2px 10px;border-radius:999px;font-size:0.76rem;color:#CBD5E1;background:#1E293B;">
                            {html.escape(q_stage)} · {html.escape(q_path)}
                        </span>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                st.markdown(f"**Problem:** {q['problem_prompt']}")

                if str(q["hint_or_approach"]).strip():
                    if st.checkbox("💡 Show Optimal Approach & Complexity", key=f"hint_{qid}"):
                        st.info(q["hint_or_approach"])

                notes_val = st.text_area(
                    "Your Solution Notes / Code Key Takeaways",
                    value=str(q["user_notes"]),
                    key=f"bank_notes_{qid}",
                    height=75,
                    placeholder="Write time/space complexity, edge cases, or your Python/SQL snippet...",
                )

                act1, act2, act3, act4 = st.columns([1.2, 1.3, 1.3, 1.0])
                new_status = act1.selectbox(
                    "Status",
                    options=list(VALID_BANK_STATUSES),
                    index=VALID_BANK_STATUSES.index(q_status) if q_status in VALID_BANK_STATUSES else 0,
                    key=f"bank_status_{qid}",
                    label_visibility="collapsed",
                )
                if new_status != q_status:
                    update_bank_question(qid, new_status, user_notes=notes_val, log_practice=False)
                    st.toast(f"Updated '{q_title}' -> {new_status}")
                    st.rerun()

                if act2.button("✅ Solved (+1 Log)", key=f"bank_solve_{qid}", type="primary", width="stretch"):
                    already_solved = q_status == "Solved"
                    update_bank_question(
                        qid,
                        "Solved",
                        user_notes=notes_val,
                        log_practice=not already_solved,
                    )
                    msg = (
                        f"Marked '{q_title}' Solved (+1 logged to today's target)!"
                        if not already_solved
                        else f"Saved notes for '{q_title}'."
                    )
                    st.toast(msg)
                    st.rerun()

                if act3.button("🔁 Revisit (+1 Attempt)", key=f"bank_rev_{qid}", width="stretch"):
                    update_bank_question(qid, "Revisit", user_notes=notes_val, log_practice=True)
                    st.toast(f"Flagged '{q_title}' for Revisit (+1 attempt logged).")
                    st.rerun()

                if act4.button("💾 Save Notes", key=f"bank_save_{qid}", width="stretch"):
                    update_bank_question(qid, q_status, user_notes=notes_val, log_practice=False)
                    st.toast("Solution notes saved.")

    with st.expander("➕ Add Your Own Interview Question to the Bank"):
        with st.form("add_custom_bank_q_form", clear_on_submit=True):
            c1, c2, c3 = st.columns([1.3, 1.2, 0.9])
            custom_stage = c1.selectbox("Stage", options=topic_names, key="custom_q_stage")
            custom_path = c2.text_input("Coding / Topic Path", placeholder="e.g., TUF Step 6 · LinkedList")
            custom_diff = c3.selectbox("Difficulty", options=list(VALID_DIFFICULTIES), index=1, key="custom_q_diff")
            custom_title = st.text_input("Question Title", placeholder="e.g., Detect Cycle in Linked List")
            custom_prompt = st.text_area("Problem Prompt", height=80)
            custom_hint = st.text_input("Hint / Optimal Complexity (optional)", placeholder="e.g., Floyd's slow/fast pointers in O(N) time, O(1) space")
            add_q_btn = st.form_submit_button("Add to Question Bank")

        if add_q_btn:
            if not custom_title.strip() or not custom_prompt.strip():
                st.error("Please enter both a Question Title and Problem Prompt.")
            else:
                add_custom_bank_question(
                    topic_name=custom_stage,
                    coding_path=custom_path,
                    difficulty=custom_diff,
                    question_title=custom_title,
                    problem_prompt=custom_prompt,
                    hint_or_approach=custom_hint,
                )
                st.success(f"Added **{custom_title.strip()}** to **{custom_stage}**!")
                st.rerun()


def render_question_tracker(
    sessions_df: pd.DataFrame,
    practice_df: pd.DataFrame,
    roadmap_df: pd.DataFrame,
    subtopics_df: pd.DataFrame,
    bank_df: pd.DataFrame | None = None,
    settings: dict[str, str] | None = None,
) -> None:
    """Render the Question Practice Tracker and Company Interview Question Bank."""
    st.title("🎯 Question Practice Tracker")
    st.caption(
        "Master Easy, Intermediate, and Hard problems (takeUforward coding paths + Data Science interviews) and track accuracy."
    )

    saved_target_str = (
        settings.get("daily_question_target", "10")
        if settings is not None
        else get_setting("daily_question_target", "10")
    )
    try:
        saved_target = max(1, int(saved_target_str))
    except ValueError:
        saved_target = 10

    summary = compute_question_summary(
        sessions_df=sessions_df,
        practice_df=practice_df,
        roadmap_df=roadmap_df,
        daily_target=saved_target,
    )

    # Top KPI row
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Questions Attempted", str(summary["total_attempted"]))
    k2.metric("Correctly Solved", str(summary["total_correct"]))
    k3.metric("Incorrect Answers", str(summary["total_incorrect"]))
    k4.metric("Practice Accuracy", f"{summary['overall_accuracy']}%")

    # Daily Target card
    t_col1, t_col2 = st.columns([2.2, 1.0])
    with t_col1:
        st.subheader("Daily Question Target")
        st.progress(
            min(1.0, max(0.0, summary["target_progress_pct"] / 100.0)),
            text=(
                f"Today: {summary['today_attempted']} / {summary['daily_target']} attempted "
                f"({summary['today_correct']} correct · {summary['target_progress_pct']}%)"
            ),
        )
    with t_col2:
        new_target = st.number_input(
            "Daily Target (questions)",
            min_value=1,
            max_value=200,
            value=saved_target,
            step=1,
        )
        if int(new_target) != saved_target:
            set_setting("daily_question_target", str(int(new_target)))
            st.toast(f"Daily question target updated to {int(new_target)}.")
            st.rerun()

    tab_bank, tab_log, tab_history = st.tabs(
        ["🧩 Interview Question Bank (TUF & DS)", "📝 Log Custom Practice Set", "📜 Practice History & Breakdown"]
    )

    with tab_bank:
        _render_question_bank_tab(roadmap_df, bank_df=bank_df)

    with tab_log:
        st.subheader("Log a Practice Set")
        topic_names = roadmap_df["topic_name"].tolist()
        selected_topic = st.selectbox("Topic Stage", options=topic_names, key="prac_topic_select")

        stage_subtopics = subtopics_df[subtopics_df["topic_name"] == selected_topic]
        subtopic_options = ["General / Mixed Practice"] + stage_subtopics["subtopic_name"].tolist()

        with st.form("log_practice_form", clear_on_submit=True):
            r1_c1, r1_c2, r1_c3 = st.columns(3)
            practice_date = r1_c1.date_input("Practice Date", value=date.today())
            difficulty = r1_c2.selectbox("Difficulty Level", options=list(VALID_DIFFICULTIES), index=1)
            subtopic_choice = r1_c3.selectbox("Sub-topic (optional)", options=subtopic_options)

            r2_c1, r2_c2 = st.columns(2)
            attempted = r2_c1.number_input("Questions Attempted", min_value=1, max_value=500, value=10, step=1)
            correct = r2_c2.number_input("Questions Solved Correctly", min_value=0, max_value=500, value=7, step=1)

            notes = st.text_input(
                "Practice Notes / Mistakes to Remember (optional)",
                placeholder="e.g., Missed edge cases on empty list and nested loop bounds",
            )
            submitted = st.form_submit_button("Save Practice Set", type="primary")

        if submitted:
            if correct > attempted:
                st.error("Correct questions cannot exceed attempted questions.")
                return

            sub_val = "" if subtopic_choice == "General / Mixed Practice" else subtopic_choice
            add_practice_log(
                practice_date=practice_date.isoformat(),
                topic_name=selected_topic,
                difficulty=difficulty,
                questions_attempted=int(attempted),
                questions_correct=int(correct),
                subtopic_name=sub_val,
                notes=notes,
            )
            st.success(f"Logged {correct}/{attempted} ({difficulty}) for **{selected_topic}**!")
            st.rerun()

    with tab_history:
        chart_col1, chart_col2 = st.columns(2)

        with chart_col1:
            st.subheader("Accuracy by Difficulty")
            diff_df = summary["difficulty_df"]
            if diff_df.empty:
                st.info("Solve questions in the Bank or log a practice set to see Easy / Intermediate / Hard stats.")
            else:
                fig_diff = px.bar(
                    diff_df,
                    x="difficulty",
                    y="accuracy_pct",
                    text="accuracy_pct",
                    color="difficulty",
                    color_discrete_map={"Easy": "#22C55E", "Intermediate": "#3B82F6", "Hard": "#EF4444"},
                    labels={"difficulty": "Difficulty", "accuracy_pct": "Accuracy (%)"},
                    template="plotly_dark",
                )
                fig_diff.update_traces(texttemplate="%{text}%", textposition="outside")
                fig_diff.update_layout(
                    paper_bgcolor="#0F172A",
                    plot_bgcolor="#0F172A",
                    yaxis_range=[0, 112],
                    showlegend=False,
                    margin=dict(t=25, b=20, l=20, r=20),
                )
                st.plotly_chart(fig_diff, width="stretch")
                st.dataframe(diff_df, width="stretch", hide_index=True)

        with chart_col2:
            st.subheader("Topic-Wise Question Stats")
            topic_q_df = summary["topic_questions_df"]
            if topic_q_df.empty:
                st.info("No question attempts recorded across topics yet.")
            else:
                st.dataframe(topic_q_df, width="stretch", hide_index=True)

        st.subheader("Question-Solving History")
        if practice_df.empty:
            st.caption("No practice sets logged yet.")
        else:
            topic_names = roadmap_df["topic_name"].tolist()
            f_col1, f_col2 = st.columns(2)
            filter_topic = f_col1.selectbox("Filter History by Topic", options=["All Topics"] + topic_names)
            filter_diff = f_col2.selectbox("Filter by Difficulty", options=["All"] + list(VALID_DIFFICULTIES))

            filtered = practice_df.copy()
            if filter_topic != "All Topics":
                filtered = filtered[filtered["topic_name"] == filter_topic]
            if filter_diff != "All":
                filtered = filtered[filtered["difficulty"] == filter_diff]

            st.dataframe(filtered, width="stretch", hide_index=True)

            if not filtered.empty:
                with st.expander("Delete a Practice Entry"):
                    d_col1, d_col2 = st.columns([2, 1])
                    del_id = d_col1.selectbox("Select Practice Log ID", options=filtered["id"].tolist())
                    if d_col2.button("Delete Practice Entry"):
                        delete_practice_log(int(del_id))
                        st.success(f"Deleted practice entry #{del_id}.")
                        st.rerun()
