"""Search facade: delegates to whichever search provider(s) are active,
with automatic failover (e.g. Brave quota exhausted -> DDG). Switching
lives in app/services/search_providers/__init__.py or SEARCH_PROVIDER
in .env — same pattern as the LLM providers.
"""

from app.services.search_providers import get_active_providers


def search_news(queries: list[str]) -> list[dict]:
    """Try each active provider in order; return the first non-empty result set."""
    for provider in get_active_providers():
        try:
            results = provider.search(queries)
        except Exception:
            continue  # quota/key errors -> next provider
        if results:
            return _dedupe(results)
    return []


def _dedupe(results: list[dict]) -> list[dict]:
    seen: set[str] = set()
    unique: list[dict] = []
    for r in results:
        url = r.get("url", "")
        if url and url not in seen:
            seen.add(url)
            unique.append(r)
    return unique


def format_for_prompt(results: list[dict]) -> str:
    """Render search results as a numbered block for the model prompt."""
    if not results:
        return "(No search results were retrieved — say so honestly in your output.)"
    lines = []
    for i, r in enumerate(results, 1):
        lines.append(
            f"[{i}] {r['title']} ({r['source']}, {r['date']})\n"
            f"    URL: {r['url']}\n"
            f"    {r['snippet']}"
        )
    return "\n".join(lines)
