# Data Science Learning OS

A personal study tracker and learning companion built with **Python**, **Streamlit**, **SQLite**, **Pandas**, and **Plotly**.

## Features Implemented (Milestones 1–3)
- Dark-themed **Dashboard** with study hours, question accuracy, study streak, and Plotly charts
- **Focus Room & Transparent Floating Clock** with Pomodoro timer (custom focus/break durations), Stopwatch, Start/Pause/Resume/Reset, and automatic SQLite session recording
- **Daily Logbook** form saved persistently to SQLite (`data/learning_os.db`)
- **Timeline & History** with chronological daily activity timeline, filtering, CSV export, and entry deletion
- **13-Stage Data Science Learning Roadmap** with **115 detailed topic checkmarks** across all stages + custom sub-topic creation
- **Question Practice Tracker** with Easy/Medium/Hard difficulty levels, daily question targets, and accuracy breakdowns
- **Analytics** with 30-day consistency, weekly/monthly study reports, accuracy trends over time, and weak-topic analysis
- **AI Study Mentor** with pace tracking, Stage Readiness Gate, weak concepts summary, personalized daily study plan, and 1-click Focus Room launch

## Project Structure
```text
data_science_tracker/
├── .streamlit/
│   └── config.toml          # Dark theme colors for Streamlit
├── data/
│   └── learning_os.db       # Created automatically on first run
├── database/
│   ├── __init__.py
│   └── db.py                # SQLite tables, migrations, seeding, and CRUD helpers
├── services/
│   ├── __init__.py
│   ├── analytics.py         # Metrics, streak, timeline, question stats, analytics, and Study Mentor
│   └── timer.py             # Pomodoro & Stopwatch state and duration math
├── views/
│   ├── __init__.py
│   ├── analytics_page.py    # Interactive Plotly Analytics view
│   └── question_tracker.py  # Question Practice Tracker view
├── tests/
│   ├── test_milestone1.py   # Milestone 1 database, checklists, and analytics tests
│   ├── test_milestone2.py   # Milestone 2 timer, source tracking, timeline, and mentor tests
│   └── test_milestone3.py   # Milestone 3 practice logs, settings, and analytics tests
├── app.py                   # Main Streamlit web application
├── requirements.txt         # Python dependencies
└── README.md
```

## Setup & Run (Windows PowerShell)

1. Activate the virtual environment:
   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```
2. Install dependencies (already done if following setup):
   ```powershell
   pip install -r requirements.txt
   ```
3. Launch the app:
   ```powershell
   streamlit run app.py
   ```
