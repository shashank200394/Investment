"""Structured financial data via yfinance (Yahoo Finance, free, no key).

Search engines return snippets ABOUT numbers; this returns the numbers.
NSE tickers use the .NS suffix (e.g. HDFCBANK.NS), BSE uses .BO.

Caveat: yfinance is an unofficial wrapper — Yahoo occasionally changes
things and breaks it briefly. Every lookup is therefore fail-soft: a
broken ticker yields a note in the evidence, never a crashed agent.
"""

import yfinance as yf

_FIELDS = {
    "trailingPE": ("P/E (trailing)", ""),
    "forwardPE": ("P/E (forward)", ""),
    "priceToBook": ("P/B", ""),
    "dividendYield": ("Dividend yield", "%"),
    "returnOnEquity": ("Return on equity", "%"),
    "debtToEquity": ("Debt/Equity", ""),
    "profitMargins": ("Profit margin", "%"),
    "revenueGrowth": ("Revenue growth (yoy)", "%"),
    "marketCap": ("Market cap", ""),
    "currentPrice": ("Price", ""),
}

_PERCENT_FIELDS = {"dividendYield", "returnOnEquity", "profitMargins", "revenueGrowth"}


def _fmt(key: str, value) -> str:
    if value is None:
        return "n/a"
    try:
        num = float(value)
    except (TypeError, ValueError):
        return str(value)
    if key in _PERCENT_FIELDS:
        # yfinance returns ratios (0.014) for some fields, percents for others;
        # treat values < 1 as ratios.
        return f"{num * 100:.2f}%" if abs(num) < 1 else f"{num:.2f}%"
    if key == "marketCap":
        return f"₹{num / 1e7:,.0f} Cr"
    return f"{num:,.2f}"


def get_fundamentals(tickers: list[str]) -> list[dict]:
    """Fetch key ratios for each ticker. Never raises; failures become notes."""
    out: list[dict] = []
    for symbol in tickers:
        try:
            info = yf.Ticker(symbol).info or {}
            metrics = {
                label: _fmt(key, info.get(key))
                for key, (label, _) in _FIELDS.items()
            }
            out.append(
                {
                    "ticker": symbol,
                    "name": info.get("longName", symbol),
                    "sector": info.get("sector", ""),
                    "metrics": metrics,
                    "error": None,
                }
            )
        except Exception as exc:  # noqa: BLE001 — fail soft per ticker
            out.append({"ticker": symbol, "name": symbol, "sector": "",
                        "metrics": {}, "error": str(exc)})
    return out


def format_for_prompt(rows: list[dict]) -> str:
    """Render fundamentals as a text block for the model prompt."""
    if not rows:
        return ""
    lines = ["STRUCTURED FUNDAMENTALS (from Yahoo Finance — treat as ground truth):"]
    for r in rows:
        if r["error"]:
            lines.append(f"* {r['ticker']}: data unavailable ({r['error'][:80]})")
            continue
        metrics = ", ".join(f"{k}: {v}" for k, v in r["metrics"].items())
        lines.append(f"* {r['name']} [{r['ticker']}] ({r['sector']}) — {metrics}")
    return "\n".join(lines)
