from app.agents.orchestrator import run_agentic_research


def run_research_job(job_id: str, query: str, selected_website: str | None = None) -> None:
    run_agentic_research(job_id, query, selected_website)
