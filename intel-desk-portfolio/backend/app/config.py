"""Application settings, loaded from environment variables / .env file."""

import os

from dotenv import load_dotenv

load_dotenv()


class Settings:
    """Central configuration for the Intel Desk backend (free stack)."""

    # --- Provider switch: "openrouter", "gemini", or "auto" (failover) ---
    LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "auto")

    # --- Primary LLM: OpenRouter (DeepSeek reasoning, free tier) ---
    # Free key (no card) from https://openrouter.ai/keys
    OPENROUTER_API_KEY: str = os.getenv("OPENROUTER_API_KEY", "")
    OPENROUTER_BASE_URL: str = os.getenv(
        "OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"
    )
    # Comma-separated candidates, tried in order when one is unavailable.
    # Free IDs rotate weekly - current list: https://openrouter.ai/models
    # (filter ":free"). All DeepSeek :free variants were retired in 2026.
    OPENROUTER_MODELS: list = [
        m.strip() for m in os.getenv(
            "OPENROUTER_MODELS",
            "openai/gpt-oss-120b:free,meta-llama/llama-3.3-70b-instruct:free",
        ).split(",") if m.strip()
    ]

    # --- Fallback LLM: Google Gemini free tier (optional) ---
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    # gemini-2.5-flash is closed to new users; 3.5 Flash is the current GA.
    GEMINI_MODELS: list = [
        m.strip() for m in os.getenv(
            "GEMINI_MODELS",
            "gemini-3.5-flash,gemini-flash-latest,gemini-2.5-flash-lite",
        ).split(",") if m.strip()
    ]

    # --- Vision: reading portfolio screenshots (needs a MULTIMODAL model) ---
    # Text-only models (gpt-oss, llama-3.3) cannot see images at all, so
    # this is a separate list from OPENROUTER_MODELS/GEMINI_MODELS.
    # Verified Jul 2026: Flash models are multimodal + free (3.5 Flash
    # ~60 rpm, no card). Gemini 2.0 Flash was shut down 1 Jun 2026.
    GEMINI_VISION_MODELS: list = [
        m.strip() for m in os.getenv(
            "GEMINI_VISION_MODELS",
            "gemini-3.5-flash,gemini-flash-latest,gemini-2.5-flash-lite",
        ).split(",") if m.strip()
    ]

    # --- Embeddings: RAG over stored reports ---
    # gemini-embedding-001 is GA and free-tier; -2-preview is multimodal.
    GEMINI_EMBED_MODELS: list = [
        m.strip() for m in os.getenv(
            "GEMINI_EMBED_MODELS",
            "gemini-embedding-001,gemini-embedding-2-preview",
        ).split(",") if m.strip()
    ]

    # Reject oversized uploads before they reach the model (bytes).
    MAX_UPLOAD_BYTES: int = int(os.getenv("MAX_UPLOAD_BYTES", "8000000"))

    # --- Search switch: "brave", "ddg", or "auto" (Brave then DDG) ---
    SEARCH_PROVIDER: str = os.getenv("SEARCH_PROVIDER", "auto")
    # Brave Search API — free 2,000 queries/month, key (no card) from
    # https://api-dashboard.search.brave.com . Leave empty to use DDG only.
    BRAVE_API_KEY: str = os.getenv("BRAVE_API_KEY", "")

    REQUEST_TIMEOUT_SECONDS: float = float(os.getenv("REQUEST_TIMEOUT_SECONDS", "300"))

    # CORS origins for the dashboard (comma-separated). "*" for local dev.
    CORS_ORIGINS: list = os.getenv("CORS_ORIGINS", "*").split(",")


settings = Settings()
