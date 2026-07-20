"""Search provider: DuckDuckGo (ddgs library) — free, no key, no cap.

The unlimited fallback. Snippets are thinner than Brave/Tavily but it can
never run out of quota.
"""

from ddgs import DDGS

NAME = "ddg"
MAX_RESULTS_PER_QUERY = 5


def is_configured() -> bool:
    """DDG needs no key — always available."""
    return True


def search(queries: list[str]) -> list[dict]:
    """Run DuckDuckGo News searches; fall back to web search per query."""
    results: list[dict] = []
    with DDGS() as ddgs:
        for query in queries:
            try:
                hits = ddgs.news(query, max_results=MAX_RESULTS_PER_QUERY)
                if not hits:
                    hits = ddgs.text(query, max_results=MAX_RESULTS_PER_QUERY)
            except Exception:
                continue  # one bad query shouldn't sink the run
            for hit in hits or []:
                results.append(
                    {
                        "title": hit.get("title", ""),
                        "url": hit.get("url") or hit.get("href") or "",
                        "date": hit.get("date", ""),
                        "source": hit.get("source", ""),
                        "snippet": hit.get("body", ""),
                    }
                )
    return results
