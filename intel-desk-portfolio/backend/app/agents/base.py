"""Agent model and execution logic.

Pipeline per agent (free stack):
  1. Web search (Brave -> DDG failover) using the agent's queries
  2. Optional yfinance fundamentals as structured ground truth
  3. Inject numbered evidence into the analysis prompt
  4. LLM synthesizes the strict-JSON report, citing the provided URLs

Agents run in two MODES:
  - "brief"     : the morning brief. Fixed queries, fixed tickers.
  - "portfolio" : the same persona, pointed at YOUR uploaded holdings.
                  Queries and tickers are derived from the portfolio, and
                  portfolio_prompt replaces prompt.

An agent with no portfolio_prompt simply never runs in portfolio mode, so
adding this cost the brief path nothing.
"""

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import datetime, timezone

from app.schemas import AgentReport
from app.services import fundamentals, llm_client, portfolio_store, search_service


@dataclass(frozen=True)
class Agent:
    """One research persona: search queries + a strict-JSON analysis prompt."""

    id: str
    label: str
    persona: str
    description: str
    prompt: str
    search_queries: list[str] = field(default_factory=list)
    tickers: list[str] = field(default_factory=list)  # optional yfinance symbols

    # --- portfolio mode ---
    # Prompt used when analysing the user's own holdings.
    portfolio_prompt: str = ""
    # Query template applied per holding, e.g. "{name} results outlook".
    # Falls back to search_queries when empty.
    portfolio_query_template: str = ""
    # Which run buttons this agent answers to.
    modes: tuple[str, ...] = ("brief",)

    def run(self, portfolio: dict | None = None) -> AgentReport:
        """Execute this agent. Pass a portfolio to run in portfolio mode.

        Never raises — failures come back as ok=False so one dead agent
        can't take down the whole desk.
        """
        try:
            if portfolio:
                prompt = self.portfolio_prompt or self.prompt
                queries = self._portfolio_queries(portfolio)
                tickers = portfolio_store.tickers(portfolio)
            else:
                prompt = self.prompt
                queries = self.search_queries
                tickers = self.tickers

            blocks = []
            if portfolio:
                blocks.append(portfolio_store.format_for_prompt(portfolio))
            if tickers:
                numbers = fundamentals.format_for_prompt(
                    fundamentals.get_fundamentals(tickers)
                )
                if numbers:
                    blocks.append(numbers)
            evidence = search_service.format_for_prompt(
                search_service.search_news(queries)
            )
            blocks.append(
                "FRESH SEARCH RESULTS (use their real URLs/titles for sources "
                "fields — never invent URLs):\n" + evidence
            )

            full_prompt = (
                f"{prompt}\n\n"
                "Base your analysis ONLY on the evidence below. Prefer the "
                "structured fundamentals for any numbers.\n\n"
                + "\n\n".join(b for b in blocks if b)
            )
            data = llm_client.analyze(full_prompt)
            return AgentReport(
                agent_id=self.id, ok=True, data=data,
                ran_at=datetime.now(timezone.utc),
            )
        except Exception as exc:  # noqa: BLE001 — surface per-agent failures
            return AgentReport(
                agent_id=self.id, ok=False, error=str(exc),
                ran_at=datetime.now(timezone.utc),
            )

    def _portfolio_queries(self, portfolio: dict) -> list[str]:
        """Build searches around the actual holdings.

        Capped at four: a full portfolio run is 5 agents, and Brave's free
        tier is 2,000 queries/month. 5 x 4 = 20 per analysis keeps you at
        roughly 100 analyses a month before the DDG fallback kicks in.
        """
        if not self.portfolio_query_template:
            return self.search_queries
        return [
            self.portfolio_query_template.format(name=name)
            for name in portfolio_store.names(portfolio, limit=4)
        ] or self.search_queries


def run_agents_parallel(
    agents: list[Agent],
    max_workers: int = 2,
    portfolio: dict | None = None,
) -> list[AgentReport]:
    """Run agents concurrently (modest parallelism: free-tier rate limits).

    Results are returned in the agents' original order.
    """
    results: dict[str, AgentReport] = {}
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = {pool.submit(a.run, portfolio): a for a in agents}
        for fut in as_completed(futures):
            report = fut.result()
            results[report.agent_id] = report
    return [results[a.id] for a in agents]
