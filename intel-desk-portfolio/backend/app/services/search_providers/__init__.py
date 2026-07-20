"""Search provider registry — same switching pattern as the LLM providers.

Switch in .env (SEARCH_PROVIDER=auto|brave|ddg) or by reordering/commenting
the PROVIDER_ORDER list below. "auto" tries providers top-to-bottom and
skips any that aren't configured (e.g. Brave without a key).
"""

from app.config import settings
from app.services.search_providers import brave, ddg

# ----------------------------------------------------------------------
# SWITCH HERE: first entry is primary; later entries are fallbacks.
# ----------------------------------------------------------------------
PROVIDER_ORDER = [
    brave,   # best quality; free 2,000 queries/month (needs BRAVE_API_KEY)
    ddg,     # unlimited free fallback, thinner snippets
]

_BY_NAME = {p.NAME: p for p in PROVIDER_ORDER}


def get_active_providers() -> list:
    """Resolve providers in order from SEARCH_PROVIDER ('auto' or a name)."""
    choice = settings.SEARCH_PROVIDER.strip().lower()
    if choice == "auto":
        return [p for p in PROVIDER_ORDER if p.is_configured()]
    provider = _BY_NAME.get(choice)
    if provider is None:
        raise RuntimeError(
            f"Unknown SEARCH_PROVIDER '{choice}'. "
            f"Valid options: auto, {', '.join(_BY_NAME)}"
        )
    return [provider]
