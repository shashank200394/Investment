"""Pydantic models shared by the API layer."""

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel


class AgentInfo(BaseModel):
    """Static metadata about one research agent."""

    id: str
    label: str
    persona: str
    description: str
    # "brief" (morning brief), "portfolio" (Analyse Portfolio), or both.
    # The dashboard uses this to decide which section each agent belongs in.
    modes: list[str] = ["brief"]


class Holding(BaseModel):
    """One line of the user's portfolio. Every number is optional because a
    screenshot may simply not show it — a missing value must stay missing
    rather than being guessed."""

    kind: str = "stock"                  # "stock" | "mf"
    name: str
    ticker: Optional[str] = None         # yfinance symbol, .NS for NSE
    units: Optional[float] = None
    avg_cost: Optional[float] = None
    invested: Optional[float] = None
    current_value: Optional[float] = None
    pnl_pct: Optional[float] = None
    weight_pct: Optional[float] = None   # computed on save


class Portfolio(BaseModel):
    """The confirmed portfolio, as corrected by the user."""

    holdings: list[Holding] = []
    note: Optional[str] = None


class ChatRequest(BaseModel):
    question: str


class AgentReport(BaseModel):
    """Result of one agent run."""

    agent_id: str
    ok: bool
    data: Optional[dict[str, Any]] = None
    error: Optional[str] = None
    ran_at: datetime


class DeskReport(BaseModel):
    """Combined result of running every agent."""

    ran_at: datetime
    reports: list[AgentReport]
