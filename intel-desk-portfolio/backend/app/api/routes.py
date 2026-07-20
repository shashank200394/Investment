"""REST endpoints for the dashboard.

Two independent run paths:
  - /api/run-all         : the morning brief (BRIEF_AGENTS)
  - /api/run-portfolio   : analysis of the uploaded portfolio
                           (PORTFOLIO_AGENTS, FX excluded)

Portfolio reports are stored under "<agent_id>@portfolio" so a portfolio run
never overwrites the morning brief for the same agent.
"""

from datetime import datetime, timezone

from fastapi import APIRouter, File, HTTPException, UploadFile

from app.agents.base import run_agents_parallel
from app.agents.definitions import (
    AGENT_INDEX, AGENTS, BRIEF_AGENTS, CHAT_PROMPT, PORTFOLIO_AGENTS,
)
from app.schemas import AgentInfo, AgentReport, ChatRequest, DeskReport, Portfolio
from app.services import (
    llm_client, portfolio_store, report_store, vector_store, vision_service,
)

router = APIRouter(prefix="/api")

_ALLOWED_IMAGE_TYPES = {"image/png", "image/jpeg", "image/webp"}


# --- agents & morning brief -------------------------------------------------

@router.get("/agents", response_model=list[AgentInfo])
def list_agents() -> list[AgentInfo]:
    """Metadata for every configured agent (drives the dashboard layout)."""
    return [
        AgentInfo(
            id=a.id, label=a.label, persona=a.persona,
            description=a.description, modes=list(a.modes),
        )
        for a in AGENTS
    ]


@router.post("/run/{agent_id}", response_model=AgentReport)
def run_one(agent_id: str) -> AgentReport:
    """Run a single agent in brief mode."""
    agent = AGENT_INDEX.get(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail=f"Unknown agent '{agent_id}'")
    report = agent.run()
    report_store.save(report)
    return report


@router.post("/run-all", response_model=DeskReport)
def run_all() -> DeskReport:
    """Run every brief agent in parallel and return the combined desk report."""
    reports = run_agents_parallel(BRIEF_AGENTS)
    for report in reports:
        report_store.save(report)
    return DeskReport(ran_at=datetime.now(timezone.utc), reports=reports)


@router.get("/reports")
def last_reports() -> dict:
    """Latest stored report per agent — lets the UI restore state on page
    load without re-running anything."""
    return report_store.load_all()


# --- portfolio: upload, confirm, analyse ------------------------------------

@router.post("/portfolio/extract")
async def extract_portfolio(file: UploadFile = File(...)) -> dict:
    """Read a screenshot into holdings and RETURN THEM FOR REVIEW.

    Deliberately does not save. OCR misreads Indian digit grouping and fund
    plan suffixes often enough that storing unverified output would quietly
    corrupt every downstream report. The UI shows an editable table; only
    /portfolio/save commits.
    """
    if file.content_type not in _ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Upload a PNG, JPEG or WebP screenshot (got {file.content_type}).",
        )
    try:
        extracted = vision_service.extract(await file.read(), file.content_type)
    except Exception as exc:  # noqa: BLE001 — show the real reason in the UI
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {"ok": True, "review_required": True, **extracted}


@router.post("/portfolio/save")
def save_portfolio(portfolio: Portfolio) -> dict:
    """Commit the user-corrected portfolio and index it for chat."""
    if not portfolio.holdings:
        raise HTTPException(status_code=400, detail="No holdings to save.")
    saved = portfolio_store.save(portfolio.model_dump(mode="json"))
    _index_portfolio(saved)
    return saved


@router.get("/portfolio")
def get_portfolio() -> dict:
    """Current portfolio, or {} if nothing has been uploaded yet."""
    return portfolio_store.load() or {}


@router.delete("/portfolio")
def delete_portfolio() -> dict:
    """Start over: forget the portfolio, its reports and its embeddings."""
    portfolio_store.clear()
    vector_store.clear()
    for agent in PORTFOLIO_AGENTS:
        report_store.delete(_portfolio_key(agent.id))
    return {"ok": True}


@router.post("/run-portfolio", response_model=DeskReport)
def run_portfolio() -> DeskReport:
    """Run every portfolio-capable agent against the stored holdings."""
    portfolio = portfolio_store.load()
    if not portfolio or not portfolio.get("holdings"):
        raise HTTPException(
            status_code=409,
            detail="Upload and confirm a portfolio before running this.",
        )
    reports = run_agents_parallel(PORTFOLIO_AGENTS, portfolio=portfolio)
    for report in reports:
        report_store.save(report, key=_portfolio_key(report.agent_id))
    _index_reports(reports)
    return DeskReport(ran_at=datetime.now(timezone.utc), reports=reports)


# --- chat (hybrid retrieval) ------------------------------------------------

@router.post("/chat")
def chat(request: ChatRequest) -> dict:
    """Answer a question about the portfolio.

    Hybrid retrieval on purpose: exact position data comes from the
    structured store (a lookup, always right), context comes from the vector
    store (a similarity search, sometimes right). Semantic search over
    "how much do I hold in ITC" would be strictly worse than a dict lookup.
    """
    question = request.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Ask a question.")

    portfolio = portfolio_store.load()
    if not portfolio:
        raise HTTPException(
            status_code=409,
            detail="Upload a portfolio first — there is nothing to discuss.",
        )

    retrieved = vector_store.search(question, k=6)
    prompt = (
        f"{CHAT_PROMPT}\n\n"
        f"QUESTION: {question}\n\n"
        f"{portfolio_store.format_for_prompt(portfolio)}\n\n"
        f"RESEARCH (prior agent analysis, retrieved for this question):\n"
        f"{vector_store.format_for_prompt(retrieved)}"
    )
    try:
        answer = llm_client.analyze(prompt)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {"ok": True, "question": question, "answer": answer,
            "retrieved": len(retrieved)}


@router.get("/chat/status")
def chat_status() -> dict:
    """What the chat can actually draw on right now."""
    return {"portfolio": bool(portfolio_store.load()), **vector_store.stats()}


@router.get("/health")
def health() -> dict:
    return {"status": "ok"}


# --- indexing helpers -------------------------------------------------------

def _portfolio_key(agent_id: str) -> str:
    return f"{agent_id}@portfolio"


def _index_portfolio(saved: dict) -> None:
    """One chunk per holding, so a question about one fund retrieves it."""
    chunks = [
        {
            "id": f"holding:{i}",
            "text": (
                f"{h.get('name')} ({h.get('kind')}) — invested "
                f"{h.get('invested')}, current value {h.get('current_value')}, "
                f"weight {h.get('weight_pct')}%"
            ),
            "meta": {"source": "portfolio", "holding": h.get("name")},
        }
        for i, h in enumerate(saved.get("holdings") or [])
    ]
    vector_store.index(chunks, namespace="portfolio")


def _index_reports(reports: list[AgentReport]) -> None:
    """Flatten each successful report into retrievable chunks.

    One chunk per top-level list item keeps retrieval granular: asking about
    a single fund shouldn't drag in the entire sector map.
    """
    chunks: list[dict] = []
    for report in reports:
        if not report.ok or not isinstance(report.data, dict):
            continue
        for key, value in report.data.items():
            items = value if isinstance(value, list) else [value]
            for i, item in enumerate(items):
                chunks.append(
                    {
                        "id": f"{report.agent_id}:{key}:{i}",
                        "text": _flatten(item),
                        "meta": {"source": f"{report.agent_id} report", "field": key},
                    }
                )
    vector_store.index(chunks, namespace="reports")


def _flatten(value, depth: int = 0) -> str:
    """Render nested report JSON as readable text for embedding."""
    if depth > 3:
        return ""
    if isinstance(value, dict):
        return "; ".join(
            f"{k}: {_flatten(v, depth + 1)}" for k, v in value.items() if v
        )
    if isinstance(value, list):
        return ", ".join(_flatten(v, depth + 1) for v in value if v)
    return str(value)
