"""A small local vector store for RAG over your portfolio research.

WHY NOT CHROMA/FAISS: this store holds tens-to-low-hundreds of chunks (your
holdings plus a handful of agent reports). Brute-force cosine over 200
vectors is sub-millisecond. A vector database would add a heavy dependency
and a Windows install risk for zero measurable speed-up. If this ever grows
past a few thousand chunks, swap _search_vectors() for a real index — the
rest of the file won't change.

Embeddings: Gemini free tier (verified July 2026 — gemini-embedding-001 is
GA and free; gemini-embedding-2-preview is the multimodal successor).

GOTCHA we code around: embedding-001 returns one vector per input string,
but Embedding 2 AGGREGATES a list into a single vector. Passing a batch
would therefore mean something different on each model. We embed one text
per call so behaviour is identical whichever model ID is live.

If embeddings are unavailable (no key, quota exhausted), search degrades to
keyword overlap rather than failing. Worse retrieval, still an answer.

Storage: backend/data/vector_store.json
"""

import json
import math
import re
import threading
from pathlib import Path

from app.config import settings

_DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"
_STORE_FILE = _DATA_DIR / "vector_store.json"
_lock = threading.Lock()


# --- writing ---------------------------------------------------------------

def index(chunks: list[dict], namespace: str) -> int:
    """Store chunks, replacing everything previously in this namespace.

    chunk = {"id": str, "text": str, "meta": dict}
    Namespaces keep the portfolio snapshot separate from agent reports, so
    re-running analysis doesn't orphan stale text.
    """
    rows = []
    for chunk in chunks:
        text = (chunk.get("text") or "").strip()
        if not text:
            continue
        rows.append(
            {
                "id": chunk["id"],
                "namespace": namespace,
                "text": text,
                "meta": chunk.get("meta") or {},
                "vector": _embed_one(text),  # None if embeddings unavailable
            }
        )
    with _lock:
        existing = [r for r in _read() if r.get("namespace") != namespace]
        _write(existing + rows)
    return len(rows)


def clear() -> None:
    with _lock:
        _STORE_FILE.unlink(missing_ok=True)


def stats() -> dict:
    rows = _read()
    return {
        "chunks": len(rows),
        "embedded": sum(1 for r in rows if r.get("vector")),
        "namespaces": sorted({r.get("namespace", "") for r in rows}),
    }


# --- reading ---------------------------------------------------------------

def search(query: str, k: int = 6) -> list[dict]:
    """Return the k most relevant chunks for a question."""
    rows = _read()
    if not rows:
        return []
    query_vector = _embed_one(query)
    scored = (
        _search_vectors(query_vector, rows)
        if query_vector
        else _search_keywords(query, rows)
    )
    return [r for _, r in sorted(scored, key=lambda p: p[0], reverse=True)[:k]]


def format_for_prompt(rows: list[dict]) -> str:
    if not rows:
        return "(No stored research found for this question.)"
    lines = []
    for i, r in enumerate(rows, 1):
        source = r.get("meta", {}).get("source", r.get("namespace", ""))
        lines.append(f"[R{i}] ({source})\n    {r['text']}")
    return "\n".join(lines)


def _search_vectors(query_vector: list[float], rows: list[dict]):
    for r in rows:
        if r.get("vector"):
            yield _cosine(query_vector, r["vector"]), r


def _search_keywords(query: str, rows: list[dict]):
    """Fallback when embeddings are unavailable: term overlap."""
    terms = set(_tokens(query))
    if not terms:
        return
    for r in rows:
        words = set(_tokens(r["text"]))
        overlap = len(terms & words)
        if overlap:
            yield overlap / math.sqrt(len(words) or 1), r


def _tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if len(t) > 2]


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


# --- embeddings ------------------------------------------------------------

def _embed_one(text: str) -> list[float] | None:
    """Embed a single string. Returns None if no embedding model works."""
    if not settings.GEMINI_API_KEY:
        return None
    try:
        from google import genai

        client = genai.Client(api_key=settings.GEMINI_API_KEY)
    except Exception:  # noqa: BLE001 — SDK missing or bad key
        return None
    for model in settings.GEMINI_EMBED_MODELS:
        try:
            result = client.models.embed_content(model=model, contents=text)
            return list(result.embeddings[0].values)
        except Exception:  # noqa: BLE001 — model retired or quota hit
            continue
    return None


# --- disk ------------------------------------------------------------------

def _read() -> list[dict]:
    if not _STORE_FILE.exists():
        return []
    try:
        return json.loads(_STORE_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []


def _write(rows: list[dict]) -> None:
    _DATA_DIR.mkdir(parents=True, exist_ok=True)
    _STORE_FILE.write_text(json.dumps(rows), encoding="utf-8")
