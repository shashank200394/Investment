"""FastAPI application factory.

Run from the backend/ directory:
    uvicorn app.main:app --reload --port 8000

Then open http://localhost:8000 — the dashboard is served at the root.
"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes import router
from app.config import settings

FRONTEND_DIR = Path(__file__).resolve().parent.parent.parent / "frontend"


def create_app() -> FastAPI:
    app = FastAPI(
        title="Grok Intel Desk",
        description=(
            "India market intelligence — four AI research agents powered by "
            "Google Gemini (free tier) with free DuckDuckGo news search. Research aid, not investment advice."
        ),
        version="1.0.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(router)

    # Serve the dashboard at / (frontend/index.html)
    if FRONTEND_DIR.exists():
        app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="dashboard")

    return app


app = create_app()
