"""Persist bot state (last briefing timestamp) to disk."""
import json
import logging
from datetime import datetime, timezone
from pathlib import Path

logger = logging.getLogger(__name__)

STATE_PATH = Path("data/state.json")


def load_state() -> dict:
    if not STATE_PATH.exists():
        return {}
    try:
        with open(STATE_PATH, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        logger.exception("Failed to load state file")
        return {}


def save_state(state: dict) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)


def get_days_since_last_briefing(state: dict) -> int:
    """Return how many days have passed since the last briefing (min 1, max 30)."""
    last = state.get("last_briefing_at")
    if not last:
        return 1  # first time: fetch last 24h
    delta = datetime.now(timezone.utc) - datetime.fromisoformat(last)
    days = max(1, delta.days)
    return min(days, 30)  # cap at 30 to avoid Tavily limits


def record_briefing(state: dict) -> dict:
    """Update the last_briefing_at timestamp and return the updated state."""
    state["last_briefing_at"] = datetime.now(timezone.utc).isoformat()
    save_state(state)
    return state
