"""
Tiny local JSON storage -- no database needed. Everything lives in data/*.json
on your machine only.
"""
import json
import os
from datetime import date

DATA_DIR = os.path.join(os.path.dirname(__file__), "career_data")
os.makedirs(DATA_DIR, exist_ok=True)

PROFILE_PATH = os.path.join(DATA_DIR, "profile.json")
PLAN_PATH = os.path.join(DATA_DIR, "plan.json")
PROGRESS_PATH = os.path.join(DATA_DIR, "progress.json")


def _load(path, default):
    if not os.path.exists(path):
        return default
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _save(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def load_profile():
    return _load(PROFILE_PATH, {})


def save_profile(profile: dict):
    _save(PROFILE_PATH, profile)


def load_plan():
    return _load(PLAN_PATH, {})


def save_plan(plan: dict):
    _save(PLAN_PATH, plan)


def load_progress():
    return _load(PROGRESS_PATH, {
        "task_done": {},          # task_id -> date string completed
        "daily_habits_log": {},   # date string -> list of habit indices completed that day
        "query_log": [],          # list of {date, question, answer}
        "streak": 0,
        "last_active_date": None,
    })


def save_progress(progress: dict):
    _save(PROGRESS_PATH, progress)


def touch_streak(progress: dict):
    """Call whenever the user completes any action today. Updates streak."""
    today = date.today().isoformat()
    last = progress.get("last_active_date")
    if last == today:
        pass  # already counted today
    elif last is None:
        progress["streak"] = 1
    else:
        from datetime import date as d
        last_date = d.fromisoformat(last)
        gap = (date.today() - last_date).days
        if gap == 1:
            progress["streak"] = progress.get("streak", 0) + 1
        else:
            progress["streak"] = 1
    progress["last_active_date"] = today
    return progress
