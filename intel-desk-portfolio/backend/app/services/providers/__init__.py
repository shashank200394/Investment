"""Provider registry — THE ONLY PLACE YOU TOUCH TO SWITCH PLATFORMS.

Two ways to switch (pick whichever you prefer):

  A) .env file (recommended, no code change):
         LLM_PROVIDER=openrouter    # or: gemini, auto

  B) Comment/uncomment ONE line in PROVIDER_ORDER below.

"auto" mode tries providers top-to-bottom: when the first one is rate-limited
or errors (e.g. daily quota exhausted), the next takes over automatically.
"""

from app.config import settings
from app.services.providers import gemini, openrouter

# ----------------------------------------------------------------------
# SWITCH HERE (option B): the first UNCOMMENTED provider is primary; any
# others below it are fallbacks used in "auto" mode.
# ----------------------------------------------------------------------
PROVIDER_ORDER = [
    openrouter,        # DeepSeek reasoning via OpenRouter (free)
    gemini,            # Gemini Flash free tier
    # To make Gemini primary instead, list it first:
    # gemini,
    # openrouter,
]

_BY_NAME = {p.NAME: p for p in PROVIDER_ORDER}


def get_active_providers() -> list:
    """Resolve which providers to use, in order, from LLM_PROVIDER.

      - "auto"       -> everything in PROVIDER_ORDER (failover chain)
      - "openrouter" -> only OpenRouter
      - "gemini"     -> only Gemini
    """
    choice = settings.LLM_PROVIDER.strip().lower()
    if choice == "auto":
        return list(PROVIDER_ORDER)
    provider = _BY_NAME.get(choice)
    if provider is None:
        raise RuntimeError(
            f"Unknown LLM_PROVIDER '{choice}'. "
            f"Valid options: auto, {', '.join(_BY_NAME)}"
        )
    return [provider]
