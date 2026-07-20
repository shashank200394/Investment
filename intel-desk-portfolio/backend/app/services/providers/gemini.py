"""Provider: Google Gemini — free tier Flash models.

Key   : free, no card — https://aistudio.google.com
Env   : GEMINI_API_KEY, GEMINI_MODEL
Limits: ~15 req/min on Flash; use gemini-2.5-flash-lite for a higher
        daily allowance. Note: Google may use free-tier prompts to
        improve its products (fine for public news snippets).
"""

from app.config import settings

NAME = "gemini"

_client = None


def _get_client():
    global _client
    if _client is None:
        if not settings.GEMINI_API_KEY:
            raise RuntimeError(
                "GEMINI_API_KEY is not set — get a free key at "
                "https://aistudio.google.com"
            )
        from google import genai  # lazy import keeps the SDK optional

        _client = genai.Client(api_key=settings.GEMINI_API_KEY)
    return _client


def complete(prompt: str) -> str:
    """Send one prompt, return the raw text reply.

    Tries each model in GEMINI_MODELS in order — Google retires model IDs
    and closes them to new users, so candidates provide resilience.
    """
    errors: list[str] = []
    for model in settings.GEMINI_MODELS:
        try:
            response = _get_client().models.generate_content(
                model=model, contents=prompt,
            )
            return response.text or ""
        except Exception as exc:  # noqa: BLE001 — try the next model
            errors.append(f"{model}: {exc}")
    raise RuntimeError("all Gemini models failed — " + " ; ".join(errors))
