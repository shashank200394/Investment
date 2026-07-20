"""Persistence for agent reports.

Saves the latest report per agent to a JSON file so the dashboard can
show the last results after a page refresh or server restart, without
re-running any agents. Agents only re-run when the user presses a button.

Storage: backend/data/last_reports.json (created on first run).
"""

import json
import threading
from pathlib import Path

from app.schemas import AgentReport

_DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"
_STORE_FILE = _DATA_DIR / "last_reports.json"
_lock = threading.Lock()  # runs happen in parallel threads


def save(report: AgentReport, key: str | None = None) -> None:
    """Persist one agent's latest report (overwrites its previous one).

    `key` lets the same agent hold two reports at once: the morning brief
    lands under its agent id, the portfolio run under "<id>@portfolio", so
    analysing your holdings never wipes the brief.
    """
    with _lock:
        data = _read_all()
        data[key or report.agent_id] = report.model_dump(mode="json")
        _DATA_DIR.mkdir(parents=True, exist_ok=True)
        _STORE_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")


def delete(key: str) -> None:
    """Forget one stored report. Missing keys are not an error."""
    with _lock:
        data = _read_all()
        if data.pop(key, None) is not None:
            _STORE_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")


def load_all() -> dict:
    """Return {agent_id: report_dict} for every stored report."""
    with _lock:
        return _read_all()


def _read_all() -> dict:
    if not _STORE_FILE.exists():
        return {}
    try:
        return json.loads(_STORE_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}  # corrupt/unreadable store: start fresh rather than crash
