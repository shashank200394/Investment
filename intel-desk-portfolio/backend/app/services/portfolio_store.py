"""Persistence for the user's uploaded portfolio.

This is the SOURCE OF TRUTH for holdings: names, units, cost, value.
Exact numbers live here, not in the vector store — "how much do I hold in
ITC" is a lookup, not a similarity search, and embedding it would make the
answer less reliable, not more.

Storage: backend/data/portfolio.json (created on first upload).
"""

import json
import threading
from datetime import datetime, timezone
from pathlib import Path

_DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"
_STORE_FILE = _DATA_DIR / "portfolio.json"
_lock = threading.Lock()


def save(portfolio: dict) -> dict:
    """Persist the confirmed portfolio, stamping the save time."""
    payload = dict(portfolio)
    payload["saved_at"] = datetime.now(timezone.utc).isoformat()
    payload["holdings"] = _with_weights(payload.get("holdings") or [])
    payload.update(_totals(payload["holdings"]))
    with _lock:
        _DATA_DIR.mkdir(parents=True, exist_ok=True)
        _STORE_FILE.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def load() -> dict | None:
    """Return the stored portfolio, or None if nothing has been uploaded."""
    with _lock:
        if not _STORE_FILE.exists():
            return None
        try:
            return json.loads(_STORE_FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return None


def clear() -> None:
    """Delete the stored portfolio (the UI's 'start over' button)."""
    with _lock:
        _STORE_FILE.unlink(missing_ok=True)


def tickers(portfolio: dict | None) -> list[str]:
    """yfinance symbols for the stock holdings (mutual funds have none)."""
    if not portfolio:
        return []
    out = []
    for h in portfolio.get("holdings") or []:
        symbol = (h.get("ticker") or "").strip()
        if symbol and symbol not in out:
            out.append(symbol)
    return out[:8]  # cap: each ticker is a network call


def names(portfolio: dict | None, limit: int = 4) -> list[str]:
    """Holding names, largest first — used to build search queries."""
    if not portfolio:
        return []
    holdings = sorted(
        portfolio.get("holdings") or [],
        key=lambda h: _num(h.get("current_value")) or _num(h.get("invested")) or 0,
        reverse=True,
    )
    return [h["name"] for h in holdings if h.get("name")][:limit]


def format_for_prompt(portfolio: dict | None) -> str:
    """Render the portfolio as a text block for an agent prompt."""
    if not portfolio or not portfolio.get("holdings"):
        return ""
    lines = ["THE USER'S ACTUAL PORTFOLIO (ground truth — never invent holdings):"]
    for h in portfolio["holdings"]:
        bits = [f"{h.get('name', '?')} [{h.get('kind', '?')}]"]
        if h.get("ticker"):
            bits.append(f"ticker {h['ticker']}")
        for key, label in (
            ("units", "units"), ("avg_cost", "avg cost"),
            ("invested", "invested ₹"), ("current_value", "current ₹"),
            ("pnl_pct", "P&L %"), ("weight_pct", "weight %"),
        ):
            if h.get(key) is not None:
                bits.append(f"{label} {h[key]}")
        lines.append("* " + ", ".join(bits))
    if portfolio.get("total_value"):
        lines.append(
            f"Totals: invested ₹{portfolio.get('total_invested')}, "
            f"current value ₹{portfolio.get('total_value')}"
        )
    return "\n".join(lines)


# --- helpers ---------------------------------------------------------------

def _num(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _with_weights(holdings: list[dict]) -> list[dict]:
    """Add weight_pct to each holding so agents can see concentration."""
    total = sum(
        _num(h.get("current_value")) or _num(h.get("invested")) or 0
        for h in holdings
    )
    out = []
    for h in holdings:
        row = dict(h)
        value = _num(h.get("current_value")) or _num(h.get("invested")) or 0
        row["weight_pct"] = round(value / total * 100, 1) if total else None
        out.append(row)
    return out


def _totals(holdings: list[dict]) -> dict:
    invested = sum(_num(h.get("invested")) or 0 for h in holdings)
    value = sum(_num(h.get("current_value")) or 0 for h in holdings)
    return {
        "total_invested": round(invested, 2) or None,
        "total_value": round(value, 2) or None,
    }
