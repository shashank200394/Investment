# Intel Desk (Free Stack)

India market intelligence dashboard — four AI research agents powered by
Google Gemini (FREE tier) + DuckDuckGo news search (free, no key).

Agents: Startup Radar · Sector & Geopolitics · Policy Watch · FX Desk (USD/INR)

## Cost: ₹0
- Gemini API free tier: no credit card, ~15 req/min and generous daily limits
  on the Flash models. Key from https://aistudio.google.com
- DuckDuckGo search via the `ddgs` library: free, no key at all.
- Note: Google may use free-tier prompts to improve its products. This app
  only sends public news snippets, so that's fine — just don't add agents
  that send private data.

## Structure
```
backend/
  app/
    main.py                  FastAPI app factory (serves API + dashboard)
    config.py                env-driven settings
    schemas.py               Pydantic response models
    api/routes.py            REST (/api/agents, /api/run/{id}, /api/run-all)
    agents/base.py           Agent dataclass + search->analyze pipeline
    agents/definitions.py    the four personas, prompts & search queries
    services/search_service.py  DuckDuckGo news search (free)
    services/llm_client.py      OpenRouter (DeepSeek) + Gemini fallback
  requirements.txt
  .env.example
frontend/
  index.html                 dashboard (vanilla JS, calls the backend REST API)
```

## Run (Windows PowerShell)
```
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env      # then paste your free OPENROUTER_API_KEY
uvicorn app.main:app --reload --port 8000
```
Open http://localhost:8000 and press "Run morning brief".

## Free-tier tips
- If you hit rate limits (429 errors), set GEMINI_MODEL=gemini-2.5-flash-lite
  in .env — it allows more requests per day.
- Agents run 2-at-a-time (not 4) to stay under the free 15 req/min ceiling.

**Disclaimer:** research aid, not investment advice. Output is AI-generated
and can be wrong or stale. Short-horizon FX views are directional guesses.
Consult a SEBI-registered adviser before investing.

---

## Portfolio mode (added July 2026)

Upload a screenshot of your holdings; the desk analyses what you actually own.

    Screenshot -> vision model -> YOU CHECK THE TABLE -> saved
                                                          |
                        +-----------------------------+---+
                        |                             |
                  Analyse Portfolio              Ask the Desk
                  (4 lenses + PM)                (hybrid RAG)

### Endpoints
| Method | Path | Purpose |
|---|---|---|
| POST | `/api/portfolio/extract` | screenshot -> holdings, **returned for review, not saved** |
| POST | `/api/portfolio/save` | commit the corrected holdings + index for chat |
| GET/DELETE | `/api/portfolio` | fetch / forget the portfolio |
| POST | `/api/run-portfolio` | run every portfolio-capable agent |
| POST | `/api/chat` | question -> hybrid retrieval -> PM answer |
| GET | `/api/chat/status` | what the chat can draw on right now |

### Setup
1. `pip install -r requirements.txt` (adds `python-multipart` for uploads)
2. `GEMINI_API_KEY` is now **required** for screenshot reading and embeddings —
   the OpenRouter text models cannot see images. Free, no card:
   https://aistudio.google.com
3. Optional `.env` knobs: `GEMINI_VISION_MODELS`, `GEMINI_EMBED_MODELS`,
   `MAX_UPLOAD_BYTES`.

### Two things this deliberately will not do
- **No buy/sell calls, targets or stop losses.** Portfolio agents return
  *what argues for keeping / what argues against / what would change the
  picture*. The decision stays with you and a SEBI-registered adviser.
- **No 6-month performance predictions.** Ask "which will do better in six
  months" and the chat says nobody knows, then gives the structural
  comparison that does compound over years: expense ratio, plan type,
  manager tenure, concentration, AUM, balance-sheet strength.

### Free-tier notes (verified 20 Jul 2026)
- `gemini-3.5-flash` — free, ~60 rpm, multimodal (reads screenshots)
- `gemini-embedding-001` — free, GA, text-only; `gemini-embedding-2-preview` is multimodal
- Gemini 2.0 Flash was **shut down 1 Jun 2026** — do not add it back
- A portfolio run is ~20 search queries (5 agents x 4 holdings), so Brave's
  2,000/month free tier is roughly 100 analyses before the DDG fallback
