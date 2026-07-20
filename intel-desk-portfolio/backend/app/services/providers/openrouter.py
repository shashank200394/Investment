"""Provider: OpenRouter — free DeepSeek reasoning models.

Key   : free, no card — https://openrouter.ai/keys
Env   : OPENROUTER_API_KEY, OPENROUTER_MODEL
Limits: free tier ~20 req/min, 50 req/day
        (1,000/day after a one-time $10 credit purchase)
"""

from openai import OpenAI

from app.config import settings

NAME = "openrouter"

_client: OpenAI | None = None


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        if not settings.OPENROUTER_API_KEY:
            raise RuntimeError(
                "OPENROUTER_API_KEY is not set — get a free key at "
                "https://openrouter.ai/keys"
            )
        _client = OpenAI(
            api_key=settings.OPENROUTER_API_KEY,
            base_url=settings.OPENROUTER_BASE_URL,
            timeout=settings.REQUEST_TIMEOUT_SECONDS,
        )
    return _client


def complete(prompt: str) -> str:
    """Send one prompt, return the raw text reply.

    Tries each model in OPENROUTER_MODELS in order — free model IDs rotate
    weekly, so when one returns 404/unavailable the next candidate is used.
    """
    errors: list[str] = []
    for model in settings.OPENROUTER_MODELS:
        try:
            response = _get_client().chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
            )
            return response.choices[0].message.content or ""
        except Exception as exc:  # noqa: BLE001 — try the next model
            errors.append(f"{model}: {exc}")
    raise RuntimeError("all OpenRouter models failed — " + " ; ".join(errors))
