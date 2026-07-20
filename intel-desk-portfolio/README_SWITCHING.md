# Switching Platforms (OpenRouter ⇄ Gemini)

The desk can run on **OpenRouter (DeepSeek, free)** or **Google Gemini (free
tier)**. When one platform's free limit is exhausted, switch to the other in
seconds — or let `auto` mode do it for you.

---

## Option 1 — one line in `.env` (recommended)

Open `backend/.env` and set ONE of:

```ini
LLM_PROVIDER=auto          # try OpenRouter first, auto-switch to Gemini on failure
LLM_PROVIDER=openrouter    # force OpenRouter only
LLM_PROVIDER=gemini        # force Gemini only
```

Save the file. If the server is running with `--reload`, just re-run the
agents; otherwise restart:

```powershell
uvicorn app.main:app --reload --port 8000
```

No code changes. Nothing else to touch.

---

## Option 2 — comment lines in code

Open `backend/app/services/providers/__init__.py` and reorder/comment the
`PROVIDER_ORDER` list. The first uncommented entry is the primary; the rest
are fallbacks for `auto` mode:

```python
PROVIDER_ORDER = [
    openrouter,   # <- primary
    gemini,       # <- fallback
]
```

Make Gemini primary by swapping the two lines. Disable a platform entirely by
commenting its line out.

---

## When to switch (spotting an exhausted limit)

| Symptom in dashboard / logs                  | Meaning                          | Do this                       |
|----------------------------------------------|----------------------------------|-------------------------------|
| `429` / "rate limit" from openrouter         | 50 free requests/day used up     | `LLM_PROVIDER=gemini`         |
| `429` / "RESOURCE_EXHAUSTED" from gemini     | Gemini daily/minute cap hit      | `LLM_PROVIDER=openrouter`     |
| Both errors shown, separated by `|`          | Both providers failed            | Wait for reset (see below)    |
| "model not found" from openrouter            | Free model rotated away          | Update `OPENROUTER_MODEL`     |

Limit resets: OpenRouter's free daily cap resets every 24 h; Gemini's daily
quota resets at midnight **Pacific time**. In `auto` mode you usually never
see these — the chain fails over by itself and only errors when *both* are
exhausted.

---

## Keys & models

| Platform   | Free key from                  | Env vars                              | Notes                                             |
|------------|--------------------------------|---------------------------------------|---------------------------------------------------|
| OpenRouter | https://openrouter.ai/keys     | `OPENROUTER_API_KEY`, `OPENROUTER_MODEL` | ~20 req/min, 50 req/day free (1,000/day after one-time $10 credit). Strongest free reasoning (DeepSeek R1). Slower — it "thinks". |
| Gemini     | https://aistudio.google.com    | `GEMINI_API_KEY`, `GEMINI_MODEL`      | ~15 req/min on Flash. Faster replies. Free-tier prompts may be used by Google to improve products. |

Both platforms take a COMMA-SEPARATED candidate list — each model is tried
in order, so one retired ID no longer breaks the app:

```ini
OPENROUTER_MODELS=openai/gpt-oss-120b:free,meta-llama/llama-3.3-70b-instruct:free
GEMINI_MODELS=gemini-3.5-flash,gemini-flash-latest,gemini-2.5-flash-lite
```

⚠ History lesson (July 2026): ALL DeepSeek `:free` models on OpenRouter were
retired and are now paid-only, and `gemini-2.5-flash` was closed to new
users. Free IDs rotate weekly. When every candidate 404s, refresh the list
from https://openrouter.ai/models (filter `:free`) and
https://ai.google.dev/gemini-api/docs/models — paste new IDs into `.env`,
no code changes needed.

---

## Adding a third platform later (e.g. Groq)

1. Copy `providers/openrouter.py` to `providers/groq.py`; set `NAME = "groq"`,
   change `base_url` to Groq's endpoint and the env var names.
2. Add the new settings to `app/config.py` and `.env`.
3. Import it in `providers/__init__.py` and add it to `PROVIDER_ORDER`.

That's it — `LLM_PROVIDER=groq` and `auto` failover pick it up automatically.

---

**Disclaimer:** research aid, not investment advice. Verify sources before
acting; consult a SEBI-registered adviser for investment decisions.


---

## Search platform switching (Brave ⇄ DuckDuckGo)

Search follows the exact same pattern as the LLM providers:

```ini
SEARCH_PROVIDER=auto     # Brave first (if key set), DDG fallback
SEARCH_PROVIDER=brave    # force Brave only
SEARCH_PROVIDER=ddg      # force DuckDuckGo only
```

Or reorder `PROVIDER_ORDER` in `app/services/search_providers/__init__.py`.

| Search | Free limit | Quality | Key |
|--------|-----------|---------|-----|
| Brave  | 2,000 queries/month, 1/sec | Best (topped 2026 agent benchmarks) | https://api-dashboard.search.brave.com |
| DDG    | Unlimited (unofficial) | Thinner snippets | none |

In `auto`, Brave quota exhaustion (429) automatically falls back to DDG
mid-run. With no BRAVE_API_KEY set, the app runs on DDG alone.

## Financial numbers (yfinance)

Agents with a `tickers` list (like the screener) also fetch exact
fundamentals — P/E, P/B, ROE, debt/equity, dividend yield — via yfinance
(free, no key; NSE tickers end in .NS). These are injected as "ground
truth" so the model doesn't rely on search snippets for numbers.
yfinance is unofficial and occasionally breaks when Yahoo changes
things; failures degrade gracefully to search-only evidence.
