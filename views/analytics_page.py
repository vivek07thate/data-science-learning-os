"""Analytics & Performance Reports view."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from services.analytics import compute_analytics_report, compute_question_summary


def render_analytics_page(
    sessions_df: pd.DataFrame,
    practice_df: pd.DataFrame,
    roadmap_df: pd.DataFrame,
    subtopics_df: pd.DataFrame,
) -> None:
    """Render interactive Plotly analytics for study time, accuracy trends, and weak topics."""
    st.title("📈 Analytics")
    st.caption("Deep insights into your study consistency, weekly/monthly volume, and weak topics.")

    report = compute_analytics_report(
        sessions_df=sessions_df,
        practice_df=practice_df,
        roadmap_df=roadmap_df,
        subtopics_df=subtopics_df,
    )
    q_summary = compute_question_summary(
        sessions_df=sessions_df,
        practice_df=practice_df,
        roadmap_df=roadmap_df,
    )

    if sessions_df.empty and practice_df.empty:
        st.info("Log study sessions or practice questions first to unlock charts and trend analytics!")
        return

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("30-Day Consistency", f"{report['consistency_pct']}%", f"{report['active_days_30d']}/30 days")
    k2.metric("Avg Session Length", f"{report['avg_session_minutes']} min")
    k3.metric("Total Questions", str(q_summary["total_attempted"]))
    k4.metric("Overall Accuracy", f"{q_summary['overall_accuracy']}%")

    tab_time, tab_questions, tab_weak = st.tabs(
        ["⏱️ Study Time & Consistency", "🎯 Accuracy & Questions", "🩺 Weak-Topic Analysis"]
    )

    with tab_time:
        daily_df = report["daily_30d_df"]
        fig_30d = px.bar(
            daily_df,
            x="date_str",
            y="hours",
            title="Daily Study Hours (Last 30 Days)",
            labels={"date_str": "Date", "hours": "Hours"},
            template="plotly_dark",
            color_discrete_sequence=["#3B82F6"],
        )
        fig_30d.update_layout(paper_bgcolor="#0F172A", plot_bgcolor="#0F172A", margin=dict(t=45, b=25, l=20, r=20))
        st.plotly_chart(fig_30d, width="stretch")

        c1, c2 = st.columns(2)
        with c1:
            weekly_df = report["weekly_df"]
            if not weekly_df.empty:
                fig_wk = px.bar(
                    weekly_df,
                    x="week",
                    y="hours",
                    title="Weekly Study Report",
                    labels={"week": "ISO Week", "hours": "Hours"},
                    template="plotly_dark",
                    color_discrete_sequence=["#EF4444"],
                )
                fig_wk.update_layout(paper_bgcolor="#0F172A", plot_bgcolor="#0F172A", margin=dict(t=45, b=25, l=20, r=20))
                st.plotly_chart(fig_wk, width="stretch")

        with c2:
            monthly_df = report["monthly_df"]
            if not monthly_df.empty:
                fig_mo = px.bar(
                    monthly_df,
                    x="month",
                    y="hours",
                    title="Monthly Study Report",
                    labels={"month": "Month", "hours": "Hours"},
                    template="plotly_dark",
                    color_discrete_sequence=["#38BDF8"],
                )
                fig_mo.update_layout(paper_bgcolor="#0F172A", plot_bgcolor="#0F172A", margin=dict(t=45, b=25, l=20, r=20))
                st.plotly_chart(fig_mo, width="stretch")

        # Topic-wise hours studied vs target hours
        topic_df = report["topic_progress_df"]
        studied_or_active = topic_df[(topic_df["hours_studied"] > 0) | (topic_df["status"] == "In Progress")]
        if not studied_or_active.empty:
            fig_vs = go.Figure(
                data=[
                    go.Bar(name="Hours Studied", x=studied_or_active["topic_name"], y=studied_or_active["hours_studied"], marker_color="#EF4444"),
                    go.Bar(name="Target Hours", x=studied_or_active["topic_name"], y=studied_or_active["target_hours"], marker_color="#1E3A8A"),
                ]
            )
            fig_vs.update_layout(
                barmode="group",
                title="Topic Study Hours vs. Target Hours",
                template="plotly_dark",
                paper_bgcolor="#0F172A",
                plot_bgcolor="#0F172A",
                margin=dict(t=45, b=30, l=20, r=20),
            )
            st.plotly_chart(fig_vs, width="stretch")

    with tab_questions:
        acc_trend = report["accuracy_trend_df"]
        if acc_trend.empty:
            st.info("Log question attempts in **Question Tracker** or **Daily Logbook** to view accuracy trends.")
        else:
            fig_acc = px.line(
                acc_trend,
                x="date_str",
                y="accuracy_pct",
                markers=True,
                title="Practice Accuracy Trend Over Time",
                labels={"date_str": "Date", "accuracy_pct": "Accuracy (%)"},
                template="plotly_dark",
                color_discrete_sequence=["#38BDF8"],
            )
            fig_acc.add_hline(y=75, line_dash="dash", line_color="#22C55E", annotation_text="75% Readiness Target")
            fig_acc.update_layout(
                paper_bgcolor="#0F172A",
                plot_bgcolor="#0F172A",
                yaxis_range=[0, 105],
                margin=dict(t=45, b=25, l=20, r=20),
            )
            st.plotly_chart(fig_acc, width="stretch")

        topic_q_df = q_summary["topic_questions_df"]
        if not topic_q_df.empty:
            fig_tq = go.Figure(
                data=[
                    go.Bar(name="Correct", x=topic_q_df["topic_name"], y=topic_q_df["questions_correct"], marker_color="#3B82F6"),
                    go.Bar(name="Incorrect", x=topic_q_df["topic_name"], y=topic_q_df["questions_incorrect"], marker_color="#EF4444"),
                ]
            )
            fig_tq.update_layout(
                barmode="stack",
                title="Correct vs. Incorrect Questions by Topic",
                template="plotly_dark",
                paper_bgcolor="#0F172A",
                plot_bgcolor="#0F172A",
                margin=dict(t=45, b=30, l=20, r=20),
            )
            st.plotly_chart(fig_tq, width="stretch")

    with tab_weak:
        weak_df = report["weak_topics_df"]
        if weak_df.empty:
            st.info("No topic accuracy or revision data recorded yet.")
        else:
            fig_weak = px.bar(
                weak_df.sort_values("accuracy_pct", ascending=True),
                x="accuracy_pct",
                y="topic_name",
                orientation="h",
                title="Topics Ranked by Practice Accuracy (Lowest First)",
                labels={"accuracy_pct": "Accuracy (%)", "topic_name": "Topic"},
                template="plotly_dark",
                color="accuracy_pct",
                color_continuous_scale=["#EF4444", "#F59E0B", "#22C55E"],
                range_color=[0, 100],
            )
            fig_weak.update_layout(
                paper_bgcolor="#0F172A",
                plot_bgcolor="#0F172A",
                xaxis_range=[0, 105],
                margin=dict(t=45, b=25, l=20, r=20),
            )
            st.plotly_chart(fig_weak, width="stretch")

            cols = [
                "stage_number",
                "topic_name",
                "hours_studied",
                "questions_attempted",
                "accuracy_pct",
                "revision_flags",
                "progress_pct",
            ]
            st.dataframe(weak_df[cols], width="stretch", hide_index=True)
