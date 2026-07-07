"""Local state ledger — persists after every job for crash-resume."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from config import STATE_FILE


def load_state() -> dict:
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE) as f:
            return json.load(f)
    return {}


def save_state(state: dict):
    with open(STATE_FILE, "w") as f:
        json.dump(state, f, indent=2)


def get_job_state(state: dict, job_id: str) -> dict:
    return state.get(job_id, {
        "status": "pending", "output_file": None, "attempts": 0, "error": None,
    })


def update_job_state(state: dict, job_id: str, **kwargs):
    if job_id not in state:
        state[job_id] = {"status": "pending", "output_file": None, "attempts": 0, "error": None}
    state[job_id].update(kwargs)
    save_state(state)
