"""Screenshot -> structured holdings, via a multimodal (vision) model.

Why this doesn't reuse services/providers/: those are TEXT providers. The
current free OpenRouter models in your .env (gpt-oss-120b, llama-3.3-70b)
cannot see an image at all — they would silently "read" nothing and
hallucinate a portfolio. So vision has its own path with an explicit
"no vision model configured" error instead of a quiet wrong answer.

Verified July 2026: Gemini Flash models are multimodal and on the free
tier (3.5 Flash ~60 req/min, no card). Gemini 2.0 Flash was shut down on
1 June 2026 — don't put it back in the candidate list.

NOTE: extraction is never trusted blindly. The route returns this to the
UI for the user to eyeball and correct BEFORE anything is stored. OCR on a
broker screenshot mis-reads Indian digit grouping (₹1,04,500) and mangles
fund plan/option suffixes often enough that a silent error would poison
every downstream report.
"""

import json
import re

from app.config import settings

_PROMPT = """You are reading a screenshot of an Indian investment portfolio
(Groww / Zerodha / Kuvera / MF Central / broker statement).

Extract EVERY holding you can actually see. Do not guess, do not add
holdings that are not visible, do not fill in numbers that are not shown —
use null for anything missing or unreadable.

Indian number formatting: "1,04,500" means 104500 (lakh grouping), not
1045.00. Strip currency symbols and commas; return plain numbers.

For "kind": use "mf" for mutual funds (names usually contain Fund / Direct /
Growth / IDCW), "stock" for listed equities.
For "ticker": ONLY for stocks, give the NSE yfinance symbol with a .NS
suffix (e.g. Reliance -> RELIANCE.NS, ITC -> ITC.NS). Use null if you are
not confident. Mutual funds have no ticker — always null.

Respond ONLY with raw JSON, no markdown fences, no preamble:
{"holdings":[{"kind":"stock|mf","name":"as shown on screen","ticker":null,
"units":null,"avg_cost":null,"invested":null,"current_value":null,
"pnl_pct":null}],
"unreadable_notes":"anything you could not read clearly, or empty string"}"""


def extract(image_bytes: bytes, mime_type: str) -> dict:
    """Read a portfolio screenshot into structured holdings.

    Raises RuntimeError if no vision model is available, so the UI can say
    so plainly rather than showing an empty portfolio.
    """
    if not settings.GEMINI_API_KEY:
        raise RuntimeError(
            "Screenshot reading needs a vision model. Set GEMINI_API_KEY "
            "(free, no card: https://aistudio.google.com) — the current "
            "OpenRouter text models cannot read images."
        )
    if len(image_bytes) > settings.MAX_UPLOAD_BYTES:
        raise RuntimeError(
            f"Image is larger than {settings.MAX_UPLOAD_BYTES // 1_000_000} MB. "
            "Crop or compress it."
        )

    from google import genai
    from google.genai import types

    client = genai.Client(api_key=settings.GEMINI_API_KEY)
    errors: list[str] = []
    for model in settings.GEMINI_VISION_MODELS:
        try:
            response = client.models.generate_content(
                model=model,
                contents=[
                    types.Part.from_bytes(data=image_bytes, mime_type=mime_type),
                    _PROMPT,
                ],
            )
            return _normalize(_parse_json(response.text or ""))
        except Exception as exc:  # noqa: BLE001 — try the next model ID
            errors.append(f"{model}: {exc}")
    raise RuntimeError("all vision models failed — " + " ; ".join(errors))


def _parse_json(raw: str) -> dict:
    clean = re.sub(r"```json|```", "", raw).strip()
    start, end = clean.find("{"), clean.rfind("}")
    if start == -1 or end == -1:
        raise ValueError(f"No JSON in vision output: {clean[:200]}")
    return json.loads(clean[start : end + 1])


def _normalize(data: dict) -> dict:
    """Coerce the model's numbers into floats; keep nulls as nulls."""
    holdings = []
    for row in data.get("holdings") or []:
        clean = {
            "kind": (row.get("kind") or "stock").lower(),
            "name": (row.get("name") or "").strip(),
            "ticker": (row.get("ticker") or None),
        }
        for key in ("units", "avg_cost", "invested", "current_value", "pnl_pct"):
            clean[key] = _to_number(row.get(key))
        if clean["name"]:
            holdings.append(clean)
    return {
        "holdings": holdings,
        "unreadable_notes": data.get("unreadable_notes") or "",
    }


def _to_number(value) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    cleaned = re.sub(r"[^\d.\-]", "", str(value))  # drop ₹, commas, %, spaces
    try:
        return float(cleaned)
    except ValueError:
        return None
