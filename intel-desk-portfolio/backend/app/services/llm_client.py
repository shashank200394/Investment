"""LLM facade: parses JSON reports, delegating text generation to whichever
provider(s) are active. Switching platforms happens in ONE place:
app/services/providers/__init__.py (or the LLM_PROVIDER line in .env) —
see README_SWITCHING.md.
"""

import json
import re

from app.services.providers import get_active_providers


def _parse_json(raw: str) -> dict:
    """Extract the first JSON object; tolerates fences and reasoning preamble."""
    clean = re.sub(r"```json|```", "", raw or "").strip()
    start, end = clean.find("{"), clean.rfind("}")
    if start == -1 or end == -1:
        raise ValueError(f"No JSON object found in model output: {clean[:300]}")
    return json.loads(clean[start : end + 1])


def analyze(prompt: str) -> dict:
    """Run one analysis prompt through the active provider chain.

    Tries each active provider in order; raises only if all fail, with
    every provider's error included so the dashboard shows what happened.
    """
    failures: list[str] = []
    for provider in get_active_providers():
        try:
            return _parse_json(provider.complete(prompt))
        except Exception as exc:  # noqa: BLE001 — try the next provider
            failures.append(f"{provider.NAME}: {exc}")
    raise RuntimeError(" | ".join(failures))
