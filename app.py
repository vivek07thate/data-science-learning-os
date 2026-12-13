"""Data Science Learning OS - Personal Study Tracker.

Run locally with:
    streamlit run app.py
"""

from __future__ import annotations

import base64
from datetime import date, datetime, timedelta
import hmac
import html
import io
import os
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from database.db import (
    VALID_TOPIC_STATUSES,
    add_custom_subtopic,
    add_study_session,
    clear_custom_hero_image,
    delete_session,
    get_all_sessions,
    get_all_settings,
    get_backend_cache_key,
    get_data_revision,
    get_hero_image_source,
    get_practice_logs,
    get_question_bank,
    get_roadmap_subtopics,
    get_roadmap_topics,
    get_setting,
    get_storage_label,
    init_db,
    save_custom_hero_image,
    set_setting,
    set_subtopic_completed,
    update_topic_status,
)
from views.analytics_page import render_analytics_page
from views.question_tracker import render_question_tracker
from services.analytics import (
    build_study_mentor_report,
    build_timeline_entries,
    compute_dashboard_metrics,
    compute_question_summary,
    compute_topic_progress,
    get_starter_recommendation,
)
from services.quotes import get_daily_quote
from services.timer import (
    calculate_logged_minutes,
    format_seconds,
    get_elapsed_seconds,
    get_phase_duration_seconds,
    get_remaining_seconds,
    init_timer_state,
    is_pomodoro_finished,
    pause_timer,
    reset_timer,
    resume_timer,
    start_timer,
    switch_pomodoro_phase,
)

# Page configuration must be the first Streamlit command in the script.
st.set_page_config(
    page_title="Data Science Learning OS · Spider-Tech",
    page_icon="🕷️",
    layout="wide",
    initial_sidebar_state="auto",
)

# Spider-Man ("Spider-Tech") dark-mode styling + Google Fonts.
# Note: We intentionally avoid a blanket '*' font rule so Streamlit's Material icon fonts stay intact.
st.markdown(
    """
    <style>
        @import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@500;600&family=Plus+Jakarta+Sans:wght@400;500;600;700&family=Space+Grotesk:wght@600;700&display=swap');

        html, body,
        [data-testid="stAppViewContainer"],
        [data-testid="stSidebar"],
        [data-testid="stMarkdownContainer"],
        .stTextInput input,
        .stTextArea textarea,
        .stNumberInput input,
        .stSelectbox,
        .stMultiSelect,
        .stCheckbox label,
        .stButton button {
            font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
        }

        /* Base Midnight Spider-Tech Canvas (keep Streamlit's native positioning & full-height scrolling intact) */
        [data-testid="stAppViewContainer"] {
            background-color: #070B14;
        }

        /* Raise the main flex pane above the fixed z-index: 0 background layers without altering position/height */
        [data-testid="stAppViewContainer"] > div:not([data-testid]) {
            z-index: 1;
        }

        [data-testid="stHeader"] {
            background: transparent !important;
        }

        [data-testid="stMain"] {
            background: transparent !important;
            overflow-y: auto !important;
            -webkit-overflow-scrolling: touch;
        }

        @keyframes bgKenBurns {
            0%, 100% {
                transform: scale(1.0) translate3d(0, 0, 0);
            }
            50% {
                transform: scale(1.06) translate3d(-1%, -1%, 0);
            }
        }

        @keyframes webGridDrift {
            0% { background-position: 0 0, 0 0, 0 0, 0 0; }
            100% { background-position: 0 0, 0 0, 140px 140px, 0 0; }
        }

        @keyframes webAmbientPulse {
            0%, 100% { opacity: 0.65; }
            50% { opacity: 0.95; }
        }

        @keyframes cardRise {
            from {
                opacity: 0;
                transform: translateY(10px);
            }
            to {
                opacity: 1;
                transform: translateY(0);
            }
        }

        @keyframes spiderSensePulse {
            0%, 100% {
                box-shadow: 0 8px 24px rgba(2, 6, 23, 0.35), 0 0 0 0 rgba(239, 68, 68, 0.0);
            }
            50% {
                box-shadow: 0 8px 28px rgba(2, 6, 23, 0.42), 0 0 18px 1px rgba(239, 68, 68, 0.24);
            }
        }

        @media (prefers-reduced-motion: reduce) {
            [data-testid="stAppViewContainer"]::before,
            [data-testid="stAppViewContainer"]::after,
            .os-quote-card,
            .os-brand-icon,
            .os-focus-console,
            div[data-testid="stMetric"],
            .os-card {
                animation: none !important;
            }
        }

        h1, h2, h3, .os-brand-title {
            font-family: 'Space Grotesk', 'Plus Jakarta Sans', sans-serif !important;
            letter-spacing: -0.02em;
        }

        code, pre, [data-testid="stMetricValue"], .os-mono {
            font-family: 'JetBrains Mono', monospace !important;
        }

        [data-testid="stMainBlockContainer"] {
            padding-top: 3.75rem;
            padding-bottom: 5.5rem;
        }

        div[data-testid="stMetric"] {
            background: linear-gradient(160deg, rgba(15, 23, 42, 0.90) 0%, rgba(11, 17, 32, 0.92) 100%);
            border: 1px solid rgba(59, 130, 246, 0.28);
            border-top: 2px solid rgba(239, 68, 68, 0.78);
            border-radius: 12px;
            padding: 14px 16px;
            box-shadow: 0 6px 18px rgba(2, 6, 23, 0.42);
            transition: transform 0.2s ease, border-color 0.2s ease;
        }

        div[data-testid="stMetric"]:hover {
            transform: translateY(-2px);
            border-color: rgba(239, 68, 68, 0.55);
        }

        div[data-testid="stVerticalBlockBorderWrapper"] {
            background: rgba(15, 23, 42, 0.88);
            border-color: rgba(59, 130, 246, 0.28) !important;
            border-radius: 14px !important;
        }

        .os-card {
            background: linear-gradient(155deg, rgba(15, 23, 42, 0.90) 0%, rgba(9, 14, 28, 0.92) 100%);
            border: 1px solid rgba(59, 130, 246, 0.28);
            border-left: 3px solid #EF4444;
            border-radius: 14px;
            padding: 18px 20px;
            margin-bottom: 1rem;
            box-shadow: 0 8px 24px rgba(2, 6, 23, 0.42);
            animation: cardRise 0.3s ease-out;
        }

        .os-quote-card {
            background: linear-gradient(125deg, rgba(239, 68, 68, 0.16) 0%, rgba(15, 23, 42, 0.90) 48%, rgba(37, 99, 235, 0.20) 100%);
            border: 1px solid rgba(239, 68, 68, 0.38);
            border-radius: 14px;
            padding: 14px 18px;
            margin-bottom: 1rem;
        }

        div[data-testid="stImage"] img {
            border-radius: 14px;
            border: 1px solid rgba(239, 68, 68, 0.36);
            box-shadow: 0 10px 28px rgba(2, 6, 23, 0.5);
        }

        .os-badge {
            display: inline-block;
            padding: 3px 10px;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 600;
            background-color: rgba(239, 68, 68, 0.16);
            color: #FCA5A5;
            border: 1px solid rgba(239, 68, 68, 0.45);
            margin-bottom: 8px;
        }

        /* Sidebar shell & custom Spider-Tech scrollbar (preserve Streamlit z-index above main pane) */
        section[data-testid="stSidebar"] {
            background: linear-gradient(180deg, #090F1E 0%, #050811 100%);
            border-right: 1px solid rgba(59, 130, 246, 0.22);
        }

        section[data-testid="stSidebar"] > div:first-child,
        section[data-testid="stSidebar"] [data-testid="stSidebarContent"] {
            height: 100%;
            max-height: 100dvh;
            overflow-y: auto !important;
            overflow-x: hidden;
            scrollbar-width: thin;
            scrollbar-color: rgba(239, 68, 68, 0.72) rgba(15, 23, 42, 0.65);
        }

        section[data-testid="stSidebar"] > div:first-child::-webkit-scrollbar,
        section[data-testid="stSidebar"] [data-testid="stSidebarContent"]::-webkit-scrollbar {
            width: 7px;
        }

        section[data-testid="stSidebar"] > div:first-child::-webkit-scrollbar-track,
        section[data-testid="stSidebar"] [data-testid="stSidebarContent"]::-webkit-scrollbar-track {
            background: rgba(15, 23, 42, 0.65);
            border-radius: 999px;
        }

        section[data-testid="stSidebar"] > div:first-child::-webkit-scrollbar-thumb,
        section[data-testid="stSidebar"] [data-testid="stSidebarContent"]::-webkit-scrollbar-thumb {
            background: linear-gradient(180deg, #EF4444 0%, #3B82F6 100%);
            border-radius: 999px;
        }

        section[data-testid="stSidebar"] > div:first-child::-webkit-scrollbar-thumb:hover,
        section[data-testid="stSidebar"] [data-testid="stSidebarContent"]::-webkit-scrollbar-thumb:hover {
            background: linear-gradient(180deg, #F87171 0%, #60A5FA 100%);
        }

        section[data-testid="stSidebar"] .block-container {
            padding-top: 1.25rem;
            padding-bottom: 1.25rem;
        }

        .os-brand-card {
            display: flex;
            align-items: center;
            gap: 12px;
            background: linear-gradient(135deg, rgba(239, 68, 68, 0.12) 0%, rgba(15, 23, 42, 0.92) 60%, rgba(37, 99, 235, 0.14) 100%);
            border: 1px solid rgba(239, 68, 68, 0.32);
            border-radius: 14px;
            padding: 12px 14px;
            margin-bottom: 1.1rem;
        }

        .os-brand-icon {
            width: 38px;
            height: 38px;
            border-radius: 10px;
            display: flex;
            align-items: center;
            justify-content: center;
            background: linear-gradient(135deg, #DC2626 0%, #2563EB 100%);
            color: #FFFFFF;
            font-size: 1.2rem;
            font-weight: 700;
            box-shadow: 0 4px 12px rgba(220, 38, 38, 0.35);
            flex-shrink: 0;
            animation: spiderSensePulse 4.5s ease-in-out infinite;
        }

        .os-brand-title {
            font-size: 1.05rem;
            font-weight: 700;
            color: #F8FAFC;
            line-height: 1.2;
            margin: 0;
        }

        .os-brand-sub {
            font-size: 0.75rem;
            color: #93C5FD;
            margin: 2px 0 0 0;
        }

        .os-nav-label {
            font-size: 0.7rem;
            font-weight: 700;
            letter-spacing: 0.09em;
            text-transform: uppercase;
            color: #64748B;
            margin: 0.25rem 0 0.5rem 0.2rem;
        }

        /* Sidebar navigation pill buttons */
        section[data-testid="stSidebar"] div[data-testid="stButton"] > button {
            width: 100%;
            justify-content: flex-start;
            text-align: left;
            border-radius: 10px;
            padding: 0.58rem 0.85rem;
            font-size: 0.9rem;
            font-weight: 500;
            transition: all 0.16s ease;
            margin-bottom: 2px;
        }

        section[data-testid="stSidebar"] div[data-testid="stButton"] > button[kind="secondary"],
        section[data-testid="stSidebar"] div[data-testid="stButton"] > button[data-testid="stBaseButton-secondary"] {
            background-color: transparent;
            border: 1px solid transparent;
            color: #94A3B8;
        }

        section[data-testid="stSidebar"] div[data-testid="stButton"] > button[kind="secondary"]:hover,
        section[data-testid="stSidebar"] div[data-testid="stButton"] > button[data-testid="stBaseButton-secondary"]:hover {
            background-color: rgba(37, 99, 235, 0.14);
            border-color: rgba(59, 130, 246, 0.3);
            color: #F8FAFC;
        }

        section[data-testid="stSidebar"] div[data-testid="stButton"] > button[kind="primary"],
        section[data-testid="stSidebar"] div[data-testid="stButton"] > button[data-testid="stBaseButton-primary"] {
            background: linear-gradient(90deg, rgba(239, 68, 68, 0.24) 0%, rgba(37, 99, 235, 0.22) 100%);
            border: 1px solid rgba(239, 68, 68, 0.45);
            border-left: 3px solid #EF4444;
            color: #F8FAFC;
            font-weight: 600;
        }

        .os-side-stats {
            background: rgba(15, 23, 42, 0.82);
            border: 1px solid rgba(59, 130, 246, 0.24);
            border-radius: 12px;
            padding: 12px 14px;
            margin-top: 0.5rem;
        }

        .os-side-grid {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 8px;
            margin-bottom: 10px;
        }

        .os-side-stat-box {
            background: #070B14;
            border: 1px solid rgba(59, 130, 246, 0.2);
            border-radius: 8px;
            padding: 8px 10px;
        }

        .os-side-stat-label {
            font-size: 0.68rem;
            color: #64748B;
            text-transform: uppercase;
            letter-spacing: 0.05em;
        }

        .os-side-stat-val {
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.98rem;
            font-weight: 600;
            color: #F8FAFC;
            margin-top: 2px;
        }

        .os-side-focus {
            font-size: 0.78rem;
            color: #CBD5E1;
            margin-top: 8px;
            padding-top: 8px;
            border-top: 1px solid rgba(59, 130, 246, 0.2);
        }

        .os-side-footer {
            font-size: 0.72rem;
            color: #64748B;
            margin-top: 0.75rem;
            text-align: center;
        }

        /* Floating live digital clock & active timer pill (frosted transparent Spider-HUD) */
        div[data-testid="stElementContainer"]:has(.os-floating-clock),
        div.element-container:has(.os-floating-clock) {
            position: fixed;
            bottom: 18px;
            right: 22px;
            z-index: 9999;
            width: auto !important;
            max-width: 290px;
            background: transparent !important;
            pointer-events: none;
        }

        .os-floating-clock {
            background: rgba(7, 11, 20, 0.22);
            backdrop-filter: blur(14px) saturate(140%);
            -webkit-backdrop-filter: blur(14px) saturate(140%);
            border: 1px solid rgba(239, 68, 68, 0.28);
            box-shadow: 0 8px 24px rgba(2, 6, 23, 0.22);
            border-radius: 14px;
            padding: 10px 14px;
            min-width: 195px;
        }

        .os-clock-time {
            font-family: 'JetBrains Mono', monospace;
            font-size: 1.05rem;
            font-weight: 600;
            color: rgba(248, 250, 252, 0.94);
            text-shadow: 0 1px 4px rgba(2, 6, 23, 0.75);
            line-height: 1.2;
        }

        .os-clock-date {
            font-size: 0.72rem;
            color: rgba(203, 213, 225, 0.84);
            text-shadow: 0 1px 3px rgba(2, 6, 23, 0.65);
            margin-top: 2px;
        }

        .os-clock-timer {
            margin-top: 8px;
            padding-top: 8px;
            border-top: 1px solid rgba(239, 68, 68, 0.25);
            font-size: 0.78rem;
            color: #93C5FD;
            text-shadow: 0 1px 3px rgba(2, 6, 23, 0.65);
        }

        .os-plan-card {
            background: #0F172A;
            border: 1px solid rgba(59, 130, 246, 0.25);
            border-left: 3px solid #EF4444;
            border-radius: 10px;
            padding: 12px 16px;
            margin-bottom: 10px;
        }

        .os-focus-console {
            background: linear-gradient(145deg, rgba(15, 23, 42, 0.96) 0%, rgba(7, 11, 20, 0.96) 100%);
            border: 1px solid rgba(239, 68, 68, 0.35);
            border-radius: 16px;
            padding: 28px 24px;
            text-align: center;
            margin-bottom: 1rem;
        }

        .os-focus-digits {
            font-family: 'JetBrains Mono', monospace;
            font-size: 4.25rem;
            font-weight: 700;
            letter-spacing: -0.02em;
            color: #F8FAFC;
            line-height: 1.05;
            margin: 10px 0;
        }

        .os-timeline-item {
            display: flex;
            gap: 14px;
            align-items: flex-start;
            background: #0F172A;
            border: 1px solid rgba(59, 130, 246, 0.22);
            border-left: 3px solid #3B82F6;
            border-radius: 10px;
            padding: 12px 16px;
            margin-bottom: 10px;
        }

        .os-timeline-time {
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.85rem;
            font-weight: 600;
            color: #FCA5A5;
            min-width: 78px;
            padding-top: 2px;
        }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data(show_spinner=False)
def _encode_image_data_uri(image_path: str, mtime: float) -> str:
    """Encode and compress oversized local wallpapers into a lightweight cached CSS data URI."""
    del mtime  # Included in cache key so file updates invalidate the cache.
    path = Path(image_path)
    raw_bytes = path.read_bytes()

    # Compress large wallpapers (e.g. multi-MB PNGs) so CSS loads rapidly over the web.
    if len(raw_bytes) > 600_000:
        try:
            from PIL import Image

            with Image.open(io.BytesIO(raw_bytes)) as img:
                if img.width > 1600:
                    ratio = 1600 / img.width
                    img = img.resize((1600, max(1, int(img.height * ratio))), Image.Resampling.LANCZOS)
                buf = io.BytesIO()
                img.convert("RGB").save(buf, format="WEBP", quality=82, method=4)
                b64 = base64.b64encode(buf.getvalue()).decode("ascii")
                return f"data:image/webp;base64,{b64}"
        except Exception:
            pass

    ext = path.suffix.lower().lstrip(".")
    mime = "image/jpeg" if ext in ("jpg", "jpeg") else f"image/{ext or 'png'}"
    b64 = base64.b64encode(raw_bytes).decode("ascii")
    return f"data:{mime};base64,{b64}"


@st.cache_data(ttl=20, show_spinner=False)
def _load_workspace_bundle(
    rev: int,
    backend_key: str,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, str]]:
    """Fetch all core tables and settings in one cached bundle per write revision."""
    del rev, backend_key
    return (
        get_all_sessions(),
        get_practice_logs(),
        get_roadmap_topics(),
        get_roadmap_subtopics(),
        get_question_bank(),
        get_all_settings(),
    )


def _resolve_background_url(hero_src: str | None) -> str:
    """Return a CSS-safe image URL or cached base64 data URI for the background."""
    if not hero_src:
        return ""
    if hero_src.startswith(("http://", "https://")):
        return hero_src.replace('"', "%22")
    path = Path(hero_src)
    if path.exists():
        return _encode_image_data_uri(str(path), path.stat().st_mtime)
    return ""


def apply_background_theme(hero_src: str | None, animations_enabled: bool = True) -> None:
    """Apply the HD Spider-Tech image theme and lightweight animated spiderwebs."""
    bg_url = _resolve_background_url(hero_src)
    bg_layer_css = (
        f'background-image: linear-gradient(155deg, rgba(7, 11, 20, 0.74) 0%, rgba(10, 16, 30, 0.68) 52%, rgba(7, 11, 20, 0.84) 100%), url("{bg_url}");'
        if bg_url
        else "background-image: radial-gradient(circle at 80% 15%, rgba(239, 68, 68, 0.2), transparent 40%), radial-gradient(circle at 18% 85%, rgba(37, 99, 235, 0.22), transparent 45%);"
    )
    web_anim = (
        "animation: webAmbientPulse 8s ease-in-out infinite;"
        if animations_enabled
        else "opacity: 0.5;"
    )

    st.markdown(
        f"""
        <style>
            [data-testid="stAppViewContainer"]::before {{
                content: "";
                position: fixed;
                inset: 0;
                z-index: 0;
                pointer-events: none;
                {bg_layer_css}
                background-size: cover;
                background-position: center center;
                background-repeat: no-repeat;
            }}

            [data-testid="stAppViewContainer"]::after {{
                content: "";
                position: fixed;
                inset: 0;
                z-index: 0;
                pointer-events: none;
                background-image:
                    radial-gradient(circle at 92% 6%, rgba(239, 68, 68, 0.16), transparent 36%),
                    radial-gradient(circle at 8% 92%, rgba(59, 130, 246, 0.18), transparent 38%),
                    url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='140' height='140' viewBox='0 0 140 140'%3E%3Cg stroke='rgba(248,250,252,0.065)' stroke-width='0.95' fill='none'%3E%3Cpath d='M0 0 L140 140 M140 0 L0 140 M70 0 L70 140 M0 70 L140 70'/%3E%3Ccircle cx='70' cy='70' r='26'/%3E%3Ccircle cx='70' cy='70' r='54'/%3E%3C/g%3E%3C/svg%3E"),
                    url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 800 500'%3E%3Cg stroke='rgba(239,68,68,0.18)' stroke-width='1.1' fill='none'%3E%3Cpath d='M800 0 L520 0 M800 0 L555 95 M800 0 L615 175 M800 0 L705 235 M800 0 L800 280'/%3E%3Cpath d='M730 0 Q738 45 800 65'/%3E%3Cpath d='M655 0 Q672 98 800 132'/%3E%3Cpath d='M580 0 Q610 155 800 202'/%3E%3C/g%3E%3C/svg%3E");
                background-size: cover, cover, 140px 140px, 600px auto;
                background-position: 0 0, 0 0, 0 0, top right;
                background-repeat: repeat, repeat, repeat, no-repeat;
                will-change: opacity;
                {web_anim}
            }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def _next_quote() -> None:
    """Advance the motivational quote index."""
    st.session_state["quote_offset"] = int(st.session_state.get("quote_offset", 0)) + 1


def render_dashboard(
    sessions_df: pd.DataFrame,
    practice_df: pd.DataFrame,
    roadmap_df: pd.DataFrame,
    subtopics_df: pd.DataFrame,
    bank_df: pd.DataFrame | None = None,
    settings: dict[str, str] | None = None,
) -> None:
    """Render the Spider-Tech overview metrics, daily quote, quick actions, and charts."""
    st.title("🕷️ Dashboard · Spider-OS")
    st.caption("Your Data Science study command center.")

    if "quote_offset" not in st.session_state:
        st.session_state["quote_offset"] = 0

    quote_data = get_daily_quote(offset=int(st.session_state["quote_offset"]))
    q_col1, q_col2 = st.columns([4.5, 1.0])
    with q_col1:
        st.markdown(
            f"""
            <div class="os-quote-card">
                <div style="font-size:0.72rem;font-weight:700;letter-spacing:0.08em;text-transform:uppercase;color:#FCA5A5;margin-bottom:4px;">
                    🕸️ Daily Fuel · Spider-Sense
                </div>
                <div style="font-size:1.04rem;font-weight:600;color:#F8FAFC;line-height:1.4;">
                    "{html.escape(quote_data['quote'])}"
                </div>
                <div style="font-size:0.8rem;color:#93C5FD;margin-top:4px;">
                    — {html.escape(quote_data['author'])}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with q_col2:
        st.write("")
        st.button("🔄 Next Quote", on_click=_next_quote, width="stretch")

    metrics = compute_dashboard_metrics(
        sessions_df,
        roadmap_df,
        subtopics_df=subtopics_df,
        practice_df=practice_df,
    )
    topic_progress_df = compute_topic_progress(
        sessions_df,
        roadmap_df,
        subtopics_df=subtopics_df,
        practice_df=practice_df,
    )
    recommendation = get_starter_recommendation(
        sessions_df,
        roadmap_df,
        subtopics_df=subtopics_df,
        practice_df=practice_df,
    )

    saved_target_str = (
        settings.get("daily_question_target", "10")
        if settings is not None
        else get_setting("daily_question_target", "10")
    )
    try:
        daily_q_target = max(1, int(saved_target_str))
    except ValueError:
        daily_q_target = 10
    q_summary = compute_question_summary(
        sessions_df=sessions_df,
        practice_df=practice_df,
        roadmap_df=roadmap_df,
        daily_target=daily_q_target,
    )
    if bank_df is None:
        bank_df = get_question_bank()
    bank_total = len(bank_df)
    bank_solved = int((bank_df["status"] == "Solved").sum()) if not bank_df.empty else 0

    col1, col2, col3, col4, col5 = st.columns(5)
    col1.metric("Total Study Hours", f"{metrics['total_hours']} h")
    col2.metric("Studied Today", f"{metrics['today_hours']} h")
    col3.metric(
        "Questions Solved",
        f"{metrics['total_correct']} / {metrics['total_questions']}",
    )
    col4.metric("Practice Accuracy", f"{metrics['accuracy_pct']}%")
    col5.metric("Study Streak", f"{metrics['streak_days']} days")

    # Quick launch actions
    qa1, qa2, qa3, qa4 = st.columns(4)
    qa1.button("⏱️ Focus Room", on_click=_set_active_page, args=("Focus Room",), width="stretch")
    qa2.button("📝 Daily Logbook", on_click=_set_active_page, args=("Daily Logbook",), width="stretch")
    qa3.button("🧩 Interview Bank", on_click=_set_active_page, args=("Question Tracker",), width="stretch")
    qa4.button("🤖 AI Study Mentor", on_click=_set_active_page, args=("AI Study Mentor",), width="stretch")

    st.markdown("")
    left_col, right_col = st.columns([1.35, 1.05])

    with left_col:
        rec_action = html.escape(str(recommendation["action_type"]))
        rec_topic = html.escape(str(recommendation["primary_topic"]))
        rec_sub = html.escape(str(recommendation["next_subtopic"]))
        rec_reason = html.escape(str(recommendation["reason"]))
        st.markdown(
            f"""
            <div class="os-card">
                <span class="os-badge">Recommended Next · {rec_action}</span>
                <h3 style="margin: 4px 0 6px 0;">{rec_topic}</h3>
                <p style="color: #93C5FD; font-weight: 600; margin-bottom: 8px;">
                    Next checklist topic: {rec_sub}
                </p>
                <p style="color: #CBD5E1; margin-bottom: 10px;">{rec_reason}</p>
                <p style="color: #94A3B8; font-size: 0.9rem; margin: 0;">
                    Suggested block: <b>{recommendation['suggested_minutes']} mins</b> ·
                    Practice target: <b>{recommendation['suggested_questions']} questions</b>
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with right_col:
        completed_stages = int(metrics["completed_topics"])
        total_stages = int(metrics["total_topics"]) or 13
        done_subtopics = int(metrics["completed_subtopics"])
        total_subtopics = int(metrics["total_subtopics"]) or 1
        subtopic_ratio = min(1.0, max(0.0, done_subtopics / total_subtopics))
        bank_ratio = min(1.0, max(0.0, bank_solved / max(1, bank_total)))
        daily_q_ratio = min(1.0, max(0.0, q_summary["target_progress_pct"] / 100.0))

        with st.container(border=True):
            st.subheader("Progress & Daily Targets")
            st.progress(
                subtopic_ratio,
                text=f"Roadmap Checklists: {done_subtopics}/{total_subtopics} ({round(subtopic_ratio * 100)}%) · Stages: {completed_stages}/{total_stages}",
            )
            st.progress(
                daily_q_ratio,
                text=f"Daily Question Target: {q_summary['today_attempted']}/{q_summary['daily_target']} today ({q_summary['today_correct']} correct)",
            )
            st.progress(
                bank_ratio,
                text=f"Interview Bank Solved: {bank_solved}/{bank_total} problems",
            )
            st.caption(f"Last 7 days logged: **{metrics['week_hours']} hours**")
            if recommendation["revision_topic"] != "None":
                st.warning(f"Revision reminder: **{recommendation['revision_topic']}**")
            else:
                st.success("No urgent revision alerts right now.")

    if sessions_df.empty:
        st.info(
            "No study sessions logged yet. Start a timer in **Focus Room** or log your first session in **Daily Logbook**!"
        )
        return

    chart_col1, chart_col2 = st.columns(2)

    with chart_col1:
        daily_df = (
            sessions_df.groupby("session_date", as_index=False)["duration_minutes"]
            .sum()
            .sort_values("session_date")
        )
        daily_df["hours"] = (daily_df["duration_minutes"] / 60.0).round(2)
        fig_daily = px.bar(
            daily_df.tail(14),
            x="session_date",
            y="hours",
            title="Daily Study Hours (Recent Days)",
            labels={"session_date": "Date", "hours": "Hours"},
            template="plotly_dark",
            color_discrete_sequence=["#3B82F6"],
        )
        fig_daily.update_layout(paper_bgcolor="#0F172A", plot_bgcolor="#0F172A", margin=dict(t=45, b=30, l=20, r=20))
        st.plotly_chart(fig_daily, width="stretch")

    with chart_col2:
        studied_topics = topic_progress_df[topic_progress_df["hours_studied"] > 0]
        if not studied_topics.empty:
            fig_topics = px.bar(
                studied_topics.sort_values("hours_studied", ascending=True),
                x="hours_studied",
                y="topic_name",
                orientation="h",
                title="Study Hours by Topic",
                labels={"hours_studied": "Hours", "topic_name": "Topic"},
                template="plotly_dark",
                color_discrete_sequence=["#EF4444"],
            )
            fig_topics.update_layout(paper_bgcolor="#0F172A", plot_bgcolor="#0F172A", margin=dict(t=45, b=30, l=20, r=20))
            st.plotly_chart(fig_topics, width="stretch")

    st.subheader("Recent Study Sessions")
    recent_cols = [
        "session_date",
        "session_time",
        "topic_name",
        "duration_minutes",
        "questions_attempted",
        "questions_correct",
        "concepts_learned",
    ]
    st.dataframe(sessions_df[recent_cols].head(5), width="stretch", hide_index=True)


def render_daily_logbook(roadmap_df: pd.DataFrame, subtopics_df: pd.DataFrame) -> None:
    """Render the form to log a new study session and optionally check off sub-topics."""
    st.title("📝 Daily Logbook")
    st.caption("Record what you studied, practiced, and completed today.")

    topic_names = roadmap_df["topic_name"].tolist()
    # Keeping the stage selector outside st.form updates the sub-topic options live.
    topic_name = st.selectbox("Topic Stage Studied", options=topic_names)

    pending_subtopics = subtopics_df[
        (subtopics_df["topic_name"] == topic_name) & (subtopics_df["is_completed"] == 0)
    ]
    subtopic_options = {
        int(row["id"]): str(row["subtopic_name"])
        for _, row in pending_subtopics.iterrows()
    }

    with st.form("log_session_form", clear_on_submit=True):
        row1_col1, row1_col2, row1_col3 = st.columns(3)
        session_date = row1_col1.date_input("Date", value=date.today())
        session_time = row1_col2.time_input("Start Time", value=datetime.now().time().replace(second=0, microsecond=0))
        duration_minutes = row1_col3.number_input("Time Spent (minutes)", min_value=5, max_value=720, value=45, step=5)

        if subtopic_options:
            selected_subtopic_ids = st.multiselect(
                f"Sub-topics Completed in {topic_name} (auto-checks them on Roadmap)",
                options=list(subtopic_options.keys()),
                format_func=lambda sub_id: subtopic_options[sub_id],
            )
        else:
            selected_subtopic_ids = []
            st.info(f"All checklist sub-topics in **{topic_name}** are already checked!")

        row2_col1, row2_col2 = st.columns(2)
        questions_attempted = row2_col1.number_input("Questions Attempted", min_value=0, max_value=500, value=0, step=1)
        questions_correct = row2_col2.number_input("Questions Solved Correctly", min_value=0, max_value=500, value=0, step=1)

        concepts_learned = st.text_input(
            "Concepts Learned",
            placeholder="e.g., for loops, while loops, range(), break and continue",
        )
        difficult_concepts = st.text_input(
            "Difficult Concepts (optional)",
            placeholder="e.g., nested loops and index off-by-one errors",
        )
        notes = st.text_area(
            "Notes & Important Points (optional)",
            placeholder="Write key takeaways in your own words...",
            height=100,
        )
        needs_revision = st.checkbox("Mark this topic as needing revision")

        submitted = st.form_submit_button("Save Study Session", type="primary")

    if submitted:
        if questions_correct > questions_attempted:
            st.error("Questions solved correctly cannot be greater than questions attempted.")
            return

        add_study_session(
            session_date=session_date.isoformat(),
            session_time=session_time.strftime("%H:%M"),
            topic_name=topic_name,
            duration_minutes=int(duration_minutes),
            concepts_learned=concepts_learned,
            notes=notes,
            difficult_concepts=difficult_concepts,
            questions_attempted=int(questions_attempted),
            questions_correct=int(questions_correct),
            needs_revision=needs_revision,
            completed_subtopic_ids=selected_subtopic_ids,
        )
        st.success(f"Saved {duration_minutes} minutes of **{topic_name}** to your SQLite database!")
        st.rerun()


def _save_timer_session(duration_minutes: int, source: str) -> None:
    """Persist a completed Focus Room session into SQLite."""
    started_dt = st.session_state.get("timer_session_started_dt") or datetime.now()
    topic_name = str(st.session_state.get("timer_target_topic", "Python Fundamentals"))
    focus_note = str(st.session_state.get("timer_focus_note", "")).strip()
    subtopic_id = st.session_state.get("timer_subtopic_id")

    completed_ids = [int(subtopic_id)] if subtopic_id else None
    concepts = focus_note or f"{source} focused study session"

    add_study_session(
        session_date=started_dt.date().isoformat(),
        session_time=started_dt.strftime("%H:%M"),
        topic_name=topic_name,
        duration_minutes=max(1, int(duration_minutes)),
        concepts_learned=concepts,
        source=source,
        completed_subtopic_ids=completed_ids,
    )
    st.session_state["timer_last_saved_message"] = (
        f"Auto-recorded {duration_minutes} min of {topic_name} ({source})!"
    )


def _handle_pomodoro_auto_completion() -> None:
    """Detect when a running Pomodoro countdown finishes and log focus sessions once."""
    if not is_pomodoro_finished(st.session_state):
        return
    if st.session_state.get("timer_auto_saved"):
        return

    phase = str(st.session_state.get("timer_phase", "focus"))
    target_secs = float(get_phase_duration_seconds(st.session_state))
    st.session_state["timer_elapsed_before_pause"] = target_secs
    st.session_state["timer_started_at"] = None
    st.session_state["timer_status"] = "completed"
    st.session_state["timer_auto_saved"] = True

    if phase == "focus":
        focus_mins = int(st.session_state.get("timer_focus_minutes", 25))
        _save_timer_session(focus_mins, source="Pomodoro")
        st.session_state["timer_completed_pomodoros"] = (
            int(st.session_state.get("timer_completed_pomodoros", 0)) + 1
        )
        st.toast(f"Pomodoro complete! Saved {focus_mins} min to SQLite.")
    else:
        st.session_state["timer_last_saved_message"] = (
            "Break finished! Ready to start your next focus block."
        )
        st.toast("Break complete! Ready to focus.")

    st.rerun()


def _draw_floating_clock_html(show_seconds: bool) -> None:
    """Render the bottom-right transparent live clock & optional timer badge."""
    _handle_pomodoro_auto_completion()

    now_dt = datetime.now()
    time_fmt = "%I:%M:%S %p" if show_seconds else "%I:%M %p"
    clock_str = now_dt.strftime(time_fmt).lstrip("0")
    date_str = now_dt.strftime("%a, %b %d · %Y")

    status = str(st.session_state.get("timer_status", "idle"))
    mode = str(st.session_state.get("timer_mode", "Pomodoro"))
    phase = str(st.session_state.get("timer_phase", "focus"))
    topic = html.escape(str(st.session_state.get("timer_target_topic", "")))

    timer_html = ""
    if status in ("running", "paused", "completed"):
        if mode == "Pomodoro":
            clock_val = format_seconds(get_remaining_seconds(st.session_state))
            badge_label = "🍅 Focus" if phase == "focus" else "☕ Break"
        else:
            clock_val = format_seconds(get_elapsed_seconds(st.session_state), show_hours=True)
            badge_label = "⏱ Stopwatch"

        state_tag = "Paused" if status == "paused" else ("Done" if status == "completed" else "Live")
        timer_html = (
            f'<div class="os-clock-timer">'
            f'<div style="display:flex;justify-content:space-between;align-items:center;">'
            f'<span>{badge_label} · <b>{state_tag}</b></span>'
            f'<span class="os-mono" style="font-weight:700;">{clock_val}</span>'
            f'</div>'
            f'<div style="color:#94A3B8;font-size:0.7rem;margin-top:2px;">{topic}</div>'
            f'</div>'
        )

    st.markdown(
        f"""
        <div class="os-floating-clock">
            <div class="os-clock-time">🕒 {clock_str}</div>
            <div class="os-clock-date">{date_str}</div>
            {timer_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


@st.fragment(run_every=1)
def _render_floating_clock_live() -> None:
    """1-second live ticking floating clock when a timer is active."""
    _draw_floating_clock_html(show_seconds=True)


@st.fragment(run_every=30)
def _render_floating_clock_idle() -> None:
    """Low-overhead floating clock refreshed every 30s when no timer is running."""
    _draw_floating_clock_html(show_seconds=False)


def render_floating_clock_widget(active_page: str = "Dashboard") -> None:
    """Use 1-second ticks only when timer is running or inside Focus Room."""
    is_running = st.session_state.get("timer_status") == "running"
    if is_running or active_page == "Focus Room":
        _render_floating_clock_live()
    else:
        _render_floating_clock_idle()


def _draw_focus_console_html() -> None:
    """Draw the Focus Room console readout."""
    _handle_pomodoro_auto_completion()

    now_dt = datetime.now()
    live_clock = now_dt.strftime("%I:%M:%S %p").lstrip("0")
    mode = str(st.session_state["timer_mode"])
    status = str(st.session_state["timer_status"])
    phase = str(st.session_state["timer_phase"])
    topic = html.escape(str(st.session_state["timer_target_topic"]))

    if mode == "Pomodoro":
        remaining = get_remaining_seconds(st.session_state)
        total_secs = max(1, get_phase_duration_seconds(st.session_state))
        display_digits = format_seconds(remaining)
        ratio = min(1.0, max(0.0, (total_secs - remaining) / total_secs))
        badge_text = "🍅 POMODORO FOCUS" if phase == "focus" else "☕ BREAK TIMER"
        accent_color = "#EF4444" if phase == "focus" else "#3B82F6"
    else:
        elapsed = get_elapsed_seconds(st.session_state)
        display_digits = format_seconds(elapsed, show_hours=True)
        ratio = min(1.0, (elapsed % 3600) / 3600)
        badge_text = "⏱️ STUDY STOPWATCH"
        accent_color = "#38BDF8"

    status_label = {
        "idle": "Ready",
        "running": "In Progress",
        "paused": "Paused",
        "completed": "Completed",
    }.get(status, status.title())

    st.markdown(
        f"""
        <div class="os-focus-console">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
                <span class="os-badge" style="margin:0;color:{accent_color};">{badge_text} · {status_label}</span>
                <span class="os-mono" style="color:#94A3B8;font-size:0.9rem;">Clock: {live_clock}</span>
            </div>
            <div class="os-focus-digits">{display_digits}</div>
            <div style="color:#CBD5E1;font-size:0.95rem;margin-bottom:14px;">
                Studying: <b>{topic}</b>
            </div>
            <div style="background:#1E293B;border-radius:999px;height:8px;overflow:hidden;max-width:520px;margin:0 auto;">
                <div style="width:{round(ratio * 100, 1)}%;background:{accent_color};height:100%;border-radius:999px;"></div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


@st.fragment(run_every=1)
def _render_focus_live_display() -> None:
    """Render the live 1-second digital clock and timer console when timer is running."""
    _draw_focus_console_html()


def render_focus_room(
    sessions_df: pd.DataFrame,
    roadmap_df: pd.DataFrame,
    subtopics_df: pd.DataFrame,
) -> None:
    """Render Focus Room with Live Clock, Stopwatch, Pomodoro Timer, and auto-logging."""
    st.title("⏱️ Focus Room")
    st.caption("Stay in deep work with live Pomodoro or Stopwatch tracking and automatic session saving.")

    topic_names = roadmap_df["topic_name"].tolist()
    timer_status = str(st.session_state["timer_status"])
    is_locked = timer_status in ("running", "paused")

    if st.session_state.get("timer_last_saved_message"):
        st.success(st.session_state["timer_last_saved_message"])

    setup_col1, setup_col2 = st.columns([1.2, 1.8])
    with setup_col1:
        selected_mode = st.radio(
            "Timer Mode",
            options=["Pomodoro", "Stopwatch"],
            index=0 if st.session_state["timer_mode"] == "Pomodoro" else 1,
            horizontal=True,
            disabled=is_locked,
        )
        if not is_locked and selected_mode != st.session_state["timer_mode"]:
            st.session_state["timer_mode"] = selected_mode
            st.session_state["timer_phase"] = "focus"
            reset_timer(st.session_state)
            st.rerun()

    with setup_col2:
        current_topic = str(st.session_state.get("timer_target_topic", topic_names[0]))
        topic_idx = topic_names.index(current_topic) if current_topic in topic_names else 0
        chosen_topic = st.selectbox(
            "Study Stage",
            options=topic_names,
            index=topic_idx,
            disabled=is_locked,
        )
        st.session_state["timer_target_topic"] = chosen_topic

    sub_col, note_col = st.columns([1.2, 1.8])
    with sub_col:
        pending_subs = subtopics_df[
            (subtopics_df["topic_name"] == chosen_topic) & (subtopics_df["is_completed"] == 0)
        ]
        sub_options: list[int | None] = [None] + [int(sid) for sid in pending_subs["id"].tolist()]
        sub_labels = {
            int(row["id"]): str(row["subtopic_name"])
            for _, row in pending_subs.iterrows()
        }
        selected_sub = st.selectbox(
            "Mark Checklist Topic on Save (optional)",
            options=sub_options,
            format_func=lambda x: "General Study (no checklist change)" if x is None else sub_labels[x],
            disabled=is_locked,
        )
        st.session_state["timer_subtopic_id"] = selected_sub

    with note_col:
        focus_note = st.text_input(
            "Session Focus Goal / Concept",
            value=str(st.session_state.get("timer_focus_note", "")),
            placeholder="e.g., Practice nested loop patterns and list slicing",
            disabled=is_locked,
        )
        st.session_state["timer_focus_note"] = focus_note

    if st.session_state["timer_mode"] == "Pomodoro":
        dur_col1, dur_col2, preset_col = st.columns([1, 1, 1.6])
        focus_mins = dur_col1.number_input(
            "Focus Duration (min)",
            min_value=1,
            max_value=180,
            value=int(st.session_state["timer_focus_minutes"]),
            step=5,
            disabled=is_locked,
        )
        break_mins = dur_col2.number_input(
            "Break Duration (min)",
            min_value=1,
            max_value=60,
            value=int(st.session_state["timer_break_minutes"]),
            step=1,
            disabled=is_locked,
        )
        st.session_state["timer_focus_minutes"] = int(focus_mins)
        st.session_state["timer_break_minutes"] = int(break_mins)

        with preset_col:
            st.caption("Quick Presets")
            p1, p2, p3 = st.columns(3)
            if p1.button("25 / 5", disabled=is_locked, width="stretch"):
                st.session_state["timer_focus_minutes"] = 25
                st.session_state["timer_break_minutes"] = 5
                reset_timer(st.session_state)
                st.rerun()
            if p2.button("45 / 10", disabled=is_locked, width="stretch"):
                st.session_state["timer_focus_minutes"] = 45
                st.session_state["timer_break_minutes"] = 10
                reset_timer(st.session_state)
                st.rerun()
            if p3.button("50 / 10", disabled=is_locked, width="stretch"):
                st.session_state["timer_focus_minutes"] = 50
                st.session_state["timer_break_minutes"] = 10
                reset_timer(st.session_state)
                st.rerun()

    # Render live 1-second display only while running; draw static console when idle/paused.
    if timer_status == "running":
        _render_focus_live_display()
    else:
        _draw_focus_console_html()

    # Control buttons sit outside the 1-second ticker so clicks are always crisp.
    timer_status = str(st.session_state["timer_status"])
    timer_mode = str(st.session_state["timer_mode"])
    timer_phase = str(st.session_state["timer_phase"])
    elapsed_now = get_elapsed_seconds(st.session_state)

    btn1, btn2, btn3, btn4 = st.columns(4)

    if timer_status == "idle":
        start_label = (
            "▶️ Start Break"
            if (timer_mode == "Pomodoro" and timer_phase == "break")
            else "▶️ Start Focus"
        )
        if btn1.button(start_label, type="primary", width="stretch"):
            start_timer(st.session_state)
            st.rerun()
        if timer_mode == "Pomodoro" and timer_phase == "break":
            if btn2.button("⏭️ Skip to Focus", width="stretch"):
                switch_pomodoro_phase(st.session_state, "focus", auto_start=False)
                st.rerun()

    elif timer_status == "running":
        if btn1.button("⏸️ Pause", type="primary", width="stretch"):
            pause_timer(st.session_state)
            st.rerun()
        if btn2.button("🔄 Reset", width="stretch"):
            reset_timer(st.session_state)
            st.rerun()
        if timer_phase == "focus" or timer_mode == "Stopwatch":
            if btn3.button("✅ Finish & Save", width="stretch"):
                logged_mins = calculate_logged_minutes(elapsed_now)
                _save_timer_session(logged_mins, source=timer_mode)
                reset_timer(st.session_state)
                st.rerun()

    elif timer_status == "paused":
        if btn1.button("▶️ Resume", type="primary", width="stretch"):
            resume_timer(st.session_state)
            st.rerun()
        if timer_phase == "focus" or timer_mode == "Stopwatch":
            if btn2.button("✅ Finish & Save", width="stretch"):
                logged_mins = calculate_logged_minutes(elapsed_now)
                _save_timer_session(logged_mins, source=timer_mode)
                reset_timer(st.session_state)
                st.rerun()
        if btn3.button("🔄 Reset", width="stretch"):
            reset_timer(st.session_state)
            st.rerun()

    elif timer_status == "completed":
        if timer_mode == "Pomodoro" and timer_phase == "focus":
            if btn1.button("☕ Start Break", type="primary", width="stretch"):
                switch_pomodoro_phase(st.session_state, "break", auto_start=True)
                st.rerun()
            if btn2.button("▶️ Another Focus", width="stretch"):
                switch_pomodoro_phase(st.session_state, "focus", auto_start=True)
                st.rerun()
        else:
            if btn1.button("▶️ Start Focus", type="primary", width="stretch"):
                switch_pomodoro_phase(st.session_state, "focus", auto_start=True)
                st.rerun()
        if btn3.button("🔄 Reset", width="stretch"):
            switch_pomodoro_phase(st.session_state, "focus", auto_start=False)
            st.rerun()

    st.divider()
    today_str = date.today().isoformat()
    today_sessions = sessions_df[sessions_df["session_date"] == today_str] if not sessions_df.empty else pd.DataFrame()
    today_mins = int(today_sessions["duration_minutes"].sum()) if not today_sessions.empty else 0
    today_timer_mins = (
        int(
            today_sessions[today_sessions["source"].isin(["Pomodoro", "Stopwatch"])]["duration_minutes"].sum()
        )
        if not today_sessions.empty and "source" in today_sessions.columns
        else 0
    )

    m1, m2, m3 = st.columns(3)
    m1.metric("Total Studied Today", f"{round(today_mins / 60.0, 2)} h")
    m2.metric("Timer Focus Today", f"{today_timer_mins} min")
    m3.metric("Pomodoros Completed (Session)", str(st.session_state["timer_completed_pomodoros"]))


def render_timeline_and_history(sessions_df: pd.DataFrame, roadmap_df: pd.DataFrame) -> None:
    """Render chronological Learning Timeline plus filterable History table & CSV export."""
    st.title("🕒 Timeline & History")
    st.caption("Chronological log of your learning activities, study history, and CSV export.")

    if sessions_df.empty:
        st.info("Your learning timeline is empty. Log a session in **Daily Logbook** or complete one in **Focus Room**.")
        return

    timeline_tab, table_tab = st.tabs(["🕒 Learning Timeline", "📋 History Table & CSV Export"])

    with timeline_tab:
        t_col1, t_col2 = st.columns([1.4, 1.4])
        range_filter = t_col1.selectbox(
            "Time Range",
            options=["All Time", "Today", "Last 7 Days"],
        )
        topic_filter = t_col2.selectbox(
            "Topic Filter",
            options=["All Topics"] + roadmap_df["topic_name"].tolist(),
            key="timeline_topic_filter",
        )

        timeline_source_df = sessions_df.copy()
        today_obj = date.today()
        if range_filter == "Today":
            timeline_source_df = timeline_source_df[timeline_source_df["session_date"] == today_obj.isoformat()]
        elif range_filter == "Last 7 Days":
            week_ago = (today_obj - timedelta(days=6)).isoformat()
            timeline_source_df = timeline_source_df[timeline_source_df["session_date"] >= week_ago]

        if topic_filter != "All Topics":
            timeline_source_df = timeline_source_df[timeline_source_df["topic_name"] == topic_filter]

        timeline_df = build_timeline_entries(timeline_source_df)
        if timeline_df.empty:
            st.info("No learning activities match this filter.")
        else:
            yesterday_str = (today_obj - timedelta(days=1)).isoformat()
            for day_str, day_group in timeline_df.groupby("session_date", sort=False):
                if day_str == today_obj.isoformat():
                    day_heading = f"Today · {day_str}"
                elif day_str == yesterday_str:
                    day_heading = f"Yesterday · {day_str}"
                else:
                    day_heading = str(day_str)

                day_total_mins = int(day_group["duration_minutes"].sum())
                st.subheader(f"{day_heading} ({day_total_mins} min)")

                for _, entry in day_group.iterrows():
                    time_lbl = html.escape(str(entry["time_label"]))
                    summary_lbl = html.escape(str(entry["summary"]))
                    source_val = str(entry.get("source", "Manual"))
                    source_icon = "🍅" if source_val == "Pomodoro" else ("⏱️" if source_val == "Stopwatch" else "📝")
                    rev_badge = (
                        '<span style="color:#F59E0B;font-size:0.78rem;margin-left:8px;">⚠ Needs revision</span>'
                        if int(entry["needs_revision"]) == 1
                        else ""
                    )
                    notes_text = str(entry.get("notes", "")).strip()
                    notes_html = (
                        f'<div style="color:#94A3B8;font-size:0.82rem;margin-top:4px;">{html.escape(notes_text)}</div>'
                        if notes_text
                        else ""
                    )

                    st.markdown(
                        f"""
                        <div class="os-timeline-item">
                            <div class="os-timeline-time">{time_lbl}</div>
                            <div style="flex:1;">
                                <div style="color:#F8FAFC;font-weight:500;">
                                    {summary_lbl}
                                    <span style="color:#64748B;font-size:0.8rem;margin-left:8px;">{source_icon} {html.escape(source_val)}</span>
                                    {rev_badge}
                                </div>
                                {notes_html}
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

    with table_tab:
        filter_col1, filter_col2 = st.columns([2, 1])
        topic_options = ["All Topics"] + roadmap_df["topic_name"].tolist()
        selected_topic = filter_col1.selectbox("Filter by Topic", options=topic_options, key="table_topic_filter")
        only_revision = filter_col2.checkbox("Only show sessions needing revision")

        filtered_df = sessions_df.copy()
        if selected_topic != "All Topics":
            filtered_df = filtered_df[filtered_df["topic_name"] == selected_topic]
        if only_revision:
            filtered_df = filtered_df[filtered_df["needs_revision"] == 1]

        display_df = filtered_df.copy()
        display_df["needs_revision"] = display_df["needs_revision"].map({1: "Yes", 0: "No"})
        st.dataframe(display_df, width="stretch", hide_index=True)

        csv_bytes = filtered_df.to_csv(index=False).encode("utf-8")
        st.download_button(
            label="⬇️ Download Study History (CSV)",
            data=csv_bytes,
            file_name=f"ds_study_history_{date.today().isoformat()}.csv",
            mime="text/csv",
        )

        with st.expander("Delete a Study Session (if you made a typo)"):
            session_ids = filtered_df["id"].tolist()
            if session_ids:
                delete_col1, delete_col2 = st.columns([2, 1])
                target_id = delete_col1.selectbox("Select Session ID to delete", options=session_ids)
                if delete_col2.button("Delete Selected Entry"):
                    delete_session(int(target_id))
                    st.success(f"Deleted session #{target_id}.")
                    st.rerun()


def render_roadmap(
    sessions_df: pd.DataFrame,
    practice_df: pd.DataFrame,
    roadmap_df: pd.DataFrame,
    subtopics_df: pd.DataFrame,
) -> None:
    """Render the 13-stage Data Science roadmap with detailed interactive checkmarks."""
    st.title("🗺️ Data Science Learning Roadmap")
    st.caption("Check off every important sub-topic as you master each stage.")

    progress_df = compute_topic_progress(
        sessions_df,
        roadmap_df,
        subtopics_df=subtopics_df,
        practice_df=practice_df,
    )

    total_subtopics = len(subtopics_df)
    done_subtopics = int((subtopics_df["is_completed"] == 1).sum()) if not subtopics_df.empty else 0
    overall_pct = round((done_subtopics / total_subtopics) * 100, 1) if total_subtopics > 0 else 0.0

    summary_col1, summary_col2, summary_col3 = st.columns(3)
    summary_col1.metric("Topics Checked", f"{done_subtopics} / {total_subtopics}")
    summary_col2.metric("Overall Mastery", f"{overall_pct}%")
    completed_stages = int((progress_df["status"] == "Completed").sum())
    summary_col3.metric("Stages Completed", f"{completed_stages} / {len(progress_df)}")
    st.progress(min(1.0, max(0.0, overall_pct / 100.0)))

    filter_col1, filter_col2 = st.columns(2)
    status_filter = filter_col1.selectbox(
        "Filter Stages by Status",
        options=["All Stages", "In Progress", "Not Started", "Completed"],
    )
    priority_filter = filter_col2.selectbox(
        "Filter Checklist Priority",
        options=["All Priorities", "Core", "Important"],
    )

    filtered_stages = progress_df.copy()
    if status_filter != "All Stages":
        filtered_stages = filtered_stages[filtered_stages["status"] == status_filter]

    has_active_stage = bool((progress_df["status"] == "In Progress").any())

    if filtered_stages.empty:
        st.info("No stages match the selected filter.")

    for _, row in filtered_stages.iterrows():
        stage_num = int(row["stage_number"])
        topic_name = str(row["topic_name"])
        current_status = str(row["status"])
        done_cnt = int(row["subtopics_done"])
        total_cnt = int(row["subtopics_total"])
        pct = float(row["progress_pct"])

        status_icon = "✅" if current_status == "Completed" else ("🔵" if current_status == "In Progress" else "⚪")
        expander_label = (
            f"{status_icon} Stage {stage_num}: {topic_name} — "
            f"{done_cnt}/{total_cnt} topics ({pct}%)"
        )
        # Expand active stages automatically, or Stage 1 when starting fresh.
        expand_by_default = (current_status == "In Progress") or (not has_active_stage and stage_num == 1)

        with st.expander(expander_label, expanded=expand_by_default):
            top_left, top_mid, top_right = st.columns([2.2, 1.4, 1.1])
            with top_left:
                st.caption(row["description"])
            with top_mid:
                st.write(f"⏱️ **{row['hours_studied']}h** / {row['target_hours']}h target")
                st.progress(min(1.0, max(0.0, pct / 100.0)))
                if row["questions_attempted"] > 0:
                    st.caption(
                        f"Accuracy: {row['accuracy_pct']}% ({row['questions_correct']}/{row['questions_attempted']})"
                    )
            with top_right:
                new_status = st.selectbox(
                    "Stage Status",
                    options=list(VALID_TOPIC_STATUSES),
                    index=VALID_TOPIC_STATUSES.index(current_status),
                    key=f"status_{topic_name}",
                )
                if new_status != current_status:
                    update_topic_status(topic_name, new_status)
                    st.toast(f"Updated {topic_name} -> {new_status}")
                    st.rerun()

            st.markdown("**Important Topics Checklist:**")
            stage_subtopics = subtopics_df[subtopics_df["topic_name"] == topic_name]
            if priority_filter != "All Priorities":
                stage_subtopics = stage_subtopics[stage_subtopics["priority"] == priority_filter]

            if stage_subtopics.empty:
                st.caption("No sub-topics match this priority filter.")
            else:
                for _, sub in stage_subtopics.iterrows():
                    sub_id = int(sub["id"])
                    is_done = bool(sub["is_completed"])
                    priority_tag = str(sub["priority"])
                    label = f"{sub['subtopic_name']}  `{priority_tag}`"
                    checked = st.checkbox(label, value=is_done, key=f"subtopic_{sub_id}")
                    if checked != is_done:
                        set_subtopic_completed(sub_id, checked)
                        st.rerun()

    with st.expander("➕ Add a Custom Checklist Topic"):
        with st.form("add_custom_subtopic_form", clear_on_submit=True):
            c1, c2, c3 = st.columns([1.5, 2.2, 1.0])
            target_stage = c1.selectbox("Stage", options=roadmap_df["topic_name"].tolist())
            new_subtopic_name = c2.text_input("New Sub-topic Name", placeholder="e.g., List Slicing Tricks & Patterns")
            new_priority = c3.selectbox("Priority", options=["Core", "Important"])
            add_clicked = st.form_submit_button("Add Topic to Checklist")

        if add_clicked:
            if not new_subtopic_name.strip():
                st.error("Please enter a sub-topic name.")
            else:
                add_custom_subtopic(target_stage, new_subtopic_name, new_priority)
                st.success(f"Added **{new_subtopic_name.strip()}** under **{target_stage}**.")
                st.rerun()


def _launch_mentor_focus(topic_name: str, focus_note: str, focus_minutes: int) -> None:
    """Pre-load Focus Room with the Study Mentor's recommended session and open it."""
    if st.session_state.get("timer_status") not in ("running", "paused"):
        st.session_state["timer_mode"] = "Pomodoro"
        st.session_state["timer_phase"] = "focus"
        st.session_state["timer_target_topic"] = topic_name
        st.session_state["timer_focus_note"] = focus_note
        st.session_state["timer_focus_minutes"] = max(15, min(120, int(focus_minutes)))
        reset_timer(st.session_state)
    st.session_state["active_page"] = "Focus Room"


def render_study_mentor(
    sessions_df: pd.DataFrame,
    practice_df: pd.DataFrame,
    roadmap_df: pd.DataFrame,
    subtopics_df: pd.DataFrame,
) -> None:
    """Render the adaptive AI Study Mentor with readiness checks and daily plan."""
    st.title("🤖 AI Study Mentor")
    st.caption(
        "Personalized study guidance based on your pace, question accuracy, weak concepts, and roadmap progress."
    )

    budget_col1, budget_col2 = st.columns([2.2, 1.2])
    daily_budget = budget_col1.slider(
        "Available Study Time Today (minutes)",
        min_value=30,
        max_value=180,
        value=90,
        step=15,
    )

    report = build_study_mentor_report(
        sessions_df,
        roadmap_df,
        subtopics_df=subtopics_df,
        practice_df=practice_df,
        daily_budget_minutes=daily_budget,
    )
    metrics = report["metrics"]
    pace = report["pace"]
    rec = report["recommendation"]
    readiness = report["readiness"]
    weak_topics = report["weak_topics"]

    with budget_col2:
        st.write("")
        st.button(
            "⏱️ Launch Focus Session",
            type="primary",
            width="stretch",
            on_click=_launch_mentor_focus,
            args=(rec["primary_topic"], rec["next_subtopic"], rec["suggested_minutes"]),
        )

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Studied Today", f"{pace['today_minutes']} min")
    k2.metric("7-Day Daily Avg", f"{pace['avg_daily_7d']} min")
    k3.metric("Practice Accuracy", f"{metrics['accuracy_pct']}%")
    k4.metric(
        "Checklist Mastery",
        f"{metrics['completed_subtopics']} / {metrics['total_subtopics']}",
    )

    st.markdown("")
    hero_topic = html.escape(rec["primary_topic"])
    hero_sub = html.escape(rec["next_subtopic"])
    hero_reason = html.escape(rec["reason"])
    hero_action = html.escape(rec["action_type"])

    st.markdown(
        f"""
        <div class="os-card">
            <span class="os-badge">{hero_action}</span>
            <h2 style="margin: 4px 0 8px 0;">Next Study Priority: {hero_topic}</h2>
            <p style="color: #38BDF8; font-weight: 600; margin-bottom: 8px;">
                Exact topic to master next: {hero_sub}
            </p>
            <p style="color: #CBD5E1; margin-bottom: 10px;">{hero_reason}</p>
            <p style="color: #94A3B8; margin-bottom: 0;">
                Recommended deep work block: <b>{rec['suggested_minutes']} minutes</b> ·
                Target practice volume: <b>{rec['suggested_questions']} questions</b>
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    left_col, right_col = st.columns(2)

    with left_col:
        st.subheader("🎯 Stage Readiness Gate")
        st.markdown(
            f"""
            <div class="os-card" style="margin-bottom: 0.6rem;">
                <div style="display:flex;justify-content:space-between;align-items:center;">
                    <span style="color:#94A3B8;font-size:0.85rem;">Stage {readiness['stage_number']}: {html.escape(readiness['stage_name'])}</span>
                    <span class="os-badge" style="margin:0;">{html.escape(readiness['verdict'])}</span>
                </div>
                <div class="os-mono" style="font-size:1.7rem;font-weight:700;color:#F8FAFC;margin:8px 0 6px 0;">
                    {readiness['score']}% Readiness
                </div>
                <div style="font-size:0.82rem;color:#94A3B8;">
                    Next milestone: <b style="color:#CBD5E1;">{html.escape(readiness['next_stage_name'])}</b>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.progress(min(1.0, max(0.0, readiness["score"] / 100.0)))
        for check in readiness["checks"]:
            icon = "✅" if check["passed"] else "⬜"
            st.caption(f"{icon} {check['label']}")

    with right_col:
        st.subheader("🩺 Weak Topics & Concepts to Improve")
        if not weak_topics and not report["recent_difficult"]:
            st.success(
                "No weak topics or unresolved revision alerts right now. Keep logging difficult concepts and practice accuracy!"
            )
        else:
            for item in weak_topics[:4]:
                diff_text = (
                    f"Difficult concepts: {', '.join(item['difficult_notes'])}"
                    if item["difficult_notes"]
                    else "Flagged for revision or accuracy below 70%."
                )
                st.warning(
                    f"**{item['topic_name']}** — Accuracy: **{item['accuracy_pct']}%** "
                    f"({item['questions_attempted']} Qs) · Revision flags: **{item['revision_flags']}**\n\n"
                    f"{diff_text}"
                )
            if not weak_topics and report["recent_difficult"]:
                st.info(
                    "**Recent difficult concepts to revisit:** "
                    + " · ".join(report["recent_difficult"][:4])
                )

    st.subheader(f"📅 Personalized Today's Study Plan ({daily_budget} min)")
    for block in report["daily_plan"]:
        st.markdown(
            f"""
            <div class="os-plan-card">
                <div style="display:flex;justify-content:space-between;align-items:center;">
                    <b style="color:#F8FAFC;">{html.escape(block['block'])} · {html.escape(block['topic'])}</b>
                    <span class="os-mono" style="color:#38BDF8;font-weight:600;">{block['minutes']} min</span>
                </div>
                <div style="color:#CBD5E1;font-size:0.9rem;margin-top:4px;">
                    {html.escape(block['task'])}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with st.expander("📊 Full Topic Health Matrix"):
        summary_cols = [
            "stage_number",
            "topic_name",
            "status",
            "subtopics_done",
            "subtopics_total",
            "progress_pct",
            "hours_studied",
            "questions_attempted",
            "accuracy_pct",
            "revision_flags",
        ]
        st.dataframe(report["progress_df"][summary_cols], width="stretch", hide_index=True)


NAV_ITEMS: list[tuple[str, str]] = [
    ("Dashboard", "📊  Dashboard"),
    ("Focus Room", "⏱️  Focus Room"),
    ("Daily Logbook", "📝  Daily Logbook"),
    ("Timeline & History", "🕒  Timeline & History"),
    ("Learning Roadmap", "🗺️  Learning Roadmap"),
    ("Question Tracker", "🎯  Question Tracker"),
    ("Analytics", "📈  Analytics"),
    ("AI Study Mentor", "🤖  AI Study Mentor"),
]


def _set_active_page(page_name: str) -> None:
    """Update the active sidebar page in Streamlit session state."""
    st.session_state["active_page"] = page_name


def render_sidebar(
    sessions_df: pd.DataFrame,
    practice_df: pd.DataFrame,
    roadmap_df: pd.DataFrame,
    subtopics_df: pd.DataFrame,
    settings: dict[str, str] | None = None,
) -> str:
    """Render the styled navigation sidebar and live study snapshot."""
    valid_page_ids = {page_id for page_id, _ in NAV_ITEMS}
    if st.session_state.get("active_page") not in valid_page_ids:
        st.session_state["active_page"] = "Dashboard"

    metrics = compute_dashboard_metrics(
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

    done_topics = int(metrics["completed_subtopics"])
    total_topics = int(metrics["total_subtopics"]) or 1
    mastery_ratio = done_topics / total_topics

    with st.sidebar:
        st.markdown(
            """
            <div class="os-brand-card">
                <div class="os-brand-icon">🕷️</div>
                <div>
                    <p class="os-brand-title">DS Learning OS</p>
                    <p class="os-brand-sub">Spider-Tech Edition</p>
                </div>
            </div>
            <div class="os-nav-label">Workspace</div>
            """,
            unsafe_allow_html=True,
        )

        active_page = str(st.session_state["active_page"])
        for page_id, label in NAV_ITEMS:
            is_active = active_page == page_id
            st.button(
                label,
                key=f"nav_{page_id}",
                on_click=_set_active_page,
                args=(page_id,),
                type="primary" if is_active else "secondary",
                width="stretch",
            )

        mastery_pct = round(mastery_ratio * 100, 1)
        st.markdown(
            f"""
            <div class="os-side-stats">
                <div class="os-side-grid">
                    <div class="os-side-stat-box">
                        <div class="os-side-stat-label">Streak</div>
                        <div class="os-side-stat-val">🔥 {metrics['streak_days']}d</div>
                    </div>
                    <div class="os-side-stat-box">
                        <div class="os-side-stat-label">Logged</div>
                        <div class="os-side-stat-val">⏱ {metrics['total_hours']}h</div>
                    </div>
                </div>
                <div style="display: flex; justify-content: space-between; font-size: 0.75rem; color: #94A3B8; margin-bottom: 6px;">
                    <span>Checklist Mastery</span>
                    <b class="os-mono" style="color: #F8FAFC;">{done_topics}/{total_topics} ({mastery_pct}%)</b>
                </div>
                <div style="background: #1E293B; border-radius: 999px; height: 7px; overflow: hidden;">
                    <div style="width: {mastery_pct}%; background: linear-gradient(90deg, #EF4444 0%, #3B82F6 100%); height: 100%; border-radius: 999px;"></div>
                </div>
                <div class="os-side-focus">
                    <span style="color: #64748B;">Next up:</span>
                    <b style="color: #93C5FD;">{html.escape(str(rec['primary_topic']))}</b>
                </div>
            </div>
            <div class="os-side-footer">Storage · <span class="os-mono">{html.escape(get_storage_label())}</span></div>
            """,
            unsafe_allow_html=True,
        )

        animations_on = (
            (settings.get("web_animations", "1") == "1")
            if settings is not None
            else (get_setting("web_animations", "1") == "1")
        )
        toggled_anim = st.toggle("🕸️ Background Web Animation", value=animations_on, key="sidebar_web_anim")
        if toggled_anim != animations_on:
            set_setting("web_animations", "1" if toggled_anim else "0")
            st.rerun()

        with st.expander("🖼️ Theme Background Image"):
            uploaded_bg = st.file_uploader(
                "Upload HD Wallpaper (e.g. Andrew Amazing Spider-Man)",
                type=["png", "jpg", "jpeg", "webp"],
                key="sidebar_bg_uploader",
            )
            if uploaded_bg is not None:
                if st.button("Apply Uploaded Theme", type="primary", key="apply_sidebar_bg", width="stretch"):
                    save_custom_hero_image(uploaded_bg.getvalue(), uploaded_bg.name)
                    st.toast("Background theme image updated!")
                    st.rerun()
            bg_url_input = st.text_input(
                "Or Paste Image URL",
                placeholder="https://.../amazing-spiderman-hd.jpg",
                key="sidebar_bg_url",
            )
            u_btn1, u_btn2 = st.columns(2)
            if u_btn1.button("Set URL", key="apply_sidebar_bg_url", width="stretch"):
                cleaned_url = bg_url_input.strip()
                if cleaned_url.startswith(("http://", "https://")):
                    set_setting("custom_hero_image", cleaned_url)
                    st.toast("Background URL saved!")
                    st.rerun()
                else:
                    st.error("Enter a valid http:// or https:// URL.")
            if u_btn2.button("Reset", key="reset_sidebar_bg", width="stretch"):
                clear_custom_hero_image()
                st.toast("Restored default Spider-Tech wallpaper.")
                st.rerun()

        if get_configured_password():
            if st.button("🔒 Lock Workspace", key="lock_app_btn", width="stretch"):
                st.session_state["is_authenticated"] = False
                st.rerun()

    return str(st.session_state["active_page"])


def get_configured_password() -> str:
    """Read optional APP_PASSWORD from env vars or Streamlit secrets."""
    env_pw = os.environ.get("APP_PASSWORD", "").strip()
    if env_pw:
        return env_pw
    try:
        secret_pw = str(st.secrets.get("APP_PASSWORD", "")).strip()
        if secret_pw:
            return secret_pw
    except Exception:
        pass
    return ""


@st.cache_data(ttl=60, show_spinner=False)
def _load_login_hero_src(rev: int, backend_key: str) -> str | None:
    """Resolve lock-screen wallpaper cleanly without uncached DB calls or cold-boot crashes."""
    del rev, backend_key
    try:
        return get_hero_image_source()
    except Exception:
        return get_hero_image_source(custom_val="")


def check_password_gate() -> bool:
    """Require password unlock when APP_PASSWORD is configured (recommended for cloud)."""
    expected_pw = get_configured_password()
    if not expected_pw:
        return True
    if st.session_state.get("is_authenticated"):
        return True

    hero_src = _load_login_hero_src(get_data_revision(), get_backend_cache_key())
    apply_background_theme(hero_src=hero_src, animations_enabled=True)
    _, center_col, _ = st.columns([1.1, 1.4, 1.1])
    with center_col:
        st.markdown(
            """
            <div class="os-card" style="margin-top: 3rem; text-align: center;">
                <div class="os-brand-icon" style="margin: 0 auto 12px auto;">🕷️</div>
                <h2 style="margin: 0 0 6px 0;">DS Learning OS</h2>
                <p style="color: #93C5FD; margin: 0;">Enter your workspace password to continue.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        with st.form("workspace_login_form"):
            entered_pw = st.text_input("Password", type="password", placeholder="Enter workspace password")
            unlock_clicked = st.form_submit_button("🔓 Unlock Workspace", type="primary", width="stretch")

        if unlock_clicked:
            if hmac.compare_digest(entered_pw, expected_pw):
                st.session_state["is_authenticated"] = True
                st.rerun()
            else:
                st.error("Incorrect password. Please try again.")

    return False


def main() -> None:
    """Initialize database, enforce optional login gate, and route to the active page."""
    init_db()
    if not check_password_gate():
        return
    sessions_df, practice_df, roadmap_df, subtopics_df, bank_df, settings = _load_workspace_bundle(
        get_data_revision(),
        get_backend_cache_key(),
    )

    default_topic = str(roadmap_df.iloc[0]["topic_name"]) if not roadmap_df.empty else "Python Fundamentals"
    init_timer_state(st.session_state, default_topic=default_topic)

    page = render_sidebar(sessions_df, practice_df, roadmap_df, subtopics_df, settings=settings)

    # Apply the HD image & lightweight spiderweb background theme across all pages.
    apply_background_theme(
        hero_src=get_hero_image_source(settings.get("custom_hero_image", "")),
        animations_enabled=(settings.get("web_animations", "1") == "1"),
    )
    render_floating_clock_widget(active_page=page)

    if page == "Dashboard":
        render_dashboard(
            sessions_df,
            practice_df,
            roadmap_df,
            subtopics_df,
            bank_df=bank_df,
            settings=settings,
        )
    elif page == "Focus Room":
        render_focus_room(sessions_df, roadmap_df, subtopics_df)
    elif page == "Daily Logbook":
        render_daily_logbook(roadmap_df, subtopics_df)
    elif page == "Timeline & History":
        render_timeline_and_history(sessions_df, roadmap_df)
    elif page == "Learning Roadmap":
        render_roadmap(sessions_df, practice_df, roadmap_df, subtopics_df)
    elif page == "Question Tracker":
        render_question_tracker(
            sessions_df,
            practice_df,
            roadmap_df,
            subtopics_df,
            bank_df=bank_df,
            settings=settings,
        )
    elif page == "Analytics":
        render_analytics_page(sessions_df, practice_df, roadmap_df, subtopics_df)
    elif page == "AI Study Mentor":
        render_study_mentor(sessions_df, practice_df, roadmap_df, subtopics_df)


if __name__ == "__main__":
    main()
