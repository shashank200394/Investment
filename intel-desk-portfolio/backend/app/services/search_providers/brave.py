"""Search provider: Brave Search API — independent index, agent-benchmark leader.

Key   : free, no card — https://api-dashboard.search.brave.com
Env   : BRAVE_API_KEY
Limits: free tier ~2,000 queries/month at 1 query/second.

Watch the monthly cap: an agent loop that retries on failure can burn
through quota fast, so the facade falls back to DDG when Brave errors.
"""

import time

import httpx

from app.config import settings

NAME = "brave"
MAX_RESULTS_PER_QUERY = 5
_ENDPOINT = "https://api.search.brave.com/res/v1/web/search"


def is_configured() -> bool:
    return bool(settings.BRAVE_API_KEY)


def search(queries: list[str]) -> list[dict]:
    """Query Brave web search for each query; normalize the results.

    Raises on hard failures (bad key, quota exhausted) so the facade can
    fail over to the next provider.
    """
    if not is_configured():
        raise RuntimeError("BRAVE_API_KEY is not set")

    headers = {
        "Accept": "application/json",
        "X-Subscription-Token": settings.BRAVE_API_KEY,
    }
    results: list[dict] = []
    with httpx.Client(timeout=20) as client:
        for i, query in enumerate(queries):
            if i > 0:
                time.sleep(1.1)  # free tier allows 1 query/second
            resp = client.get(
                _ENDPOINT,
                params={"q": query, "count": MAX_RESULTS_PER_QUERY},
                headers=headers,
            )
            resp.raise_for_status()  # 401/429 -> facade fails over to DDG
            data = resp.json()
            for hit in (data.get("web", {}) or {}).get("results", []) or []:
                results.append(
                    {
                        "title": hit.get("title", ""),
                        "url": hit.get("url", ""),
                        "date": hit.get("age", ""),
                        "source": (hit.get("profile", {}) or {}).get("name", "web"),
                        "snippet": hit.get("description", ""),
                    }
                )
    return results
