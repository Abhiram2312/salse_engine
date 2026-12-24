from app.agents.analysis import DeepAnalysisAgent
from app.agents.headcount import HeadcountAgent
from app.agents.identity import IdentityAgent
from app.agents.industry import IndustryAgent
from app.agents.qualification import QualificationAgent
from app.agents.review import ReviewAgent
from app.agents.site import SiteResearchAgent
from app.agents.state import ResearchState
from app.identity import IdentityError
from app.jobs import is_cancelled, update_job
from app.metrics import PerformanceTracker
from app.schemas import ResearchReport


AGENTS = (
    IdentityAgent(),
    SiteResearchAgent(),
    IndustryAgent(),
    HeadcountAgent(),
    DeepAnalysisAgent(),
    ReviewAgent(),
    QualificationAgent(),
)


def run_agentic_research(job_id: str, query: str, selected_website: str | None = None) -> None:
    tracker = PerformanceTracker()
    state = ResearchState(
        job_id=job_id,
        query=query,
        selected_website=selected_website,
        tracker=tracker,
    )
    try:
        for agent in AGENTS:
            if is_cancelled(job_id):
                update_job(
                    job_id,
                    status="cancelled",
                    message="Research cancelled.",
                    performance=tracker.snapshot(completed=True),
                )
                return
            update_job(
                job_id,
                status=agent.job_status,
                message="Researching public sources.",
                performance=tracker.snapshot(),
            )
            with tracker.stage(agent.name):
                state = agent.run(state)
            if state.stop:
                update_job(
                    job_id,
                    status=state.stop_status or "needs_clarification",
                    message=state.stop_message,
                    candidates=state.candidates,
                    performance=tracker.snapshot(completed=True),
                )
                return

        if state.company is None or state.intelligence is None:
            raise RuntimeError("The agent pipeline finished without a company report.")

        unique_limitations: list[str] = []
        seen_limitations: set[str] = set()
        for item in state.limitations:
            if item in seen_limitations:
                continue
            seen_limitations.add(item)
            unique_limitations.append(item)

        report = ResearchReport(
            company=state.company,
            intelligence=state.intelligence,
            findings=state.findings,
            sources=state.documents,
            limitations=unique_limitations,
            offerings=state.offerings,
            stakeholders=state.stakeholders,
            pitch=state.pitch,
            scores=state.scores,
            outreach=state.outreach,
            agent_steps=[],
        )
        if state.extraction_ok:
            update_job(
                job_id,
                status="completed",
                message="Research complete.",
                report=report,
                performance=tracker.snapshot(completed=True),
            )
        else:
            update_job(
                job_id,
                status="partially_completed",
                message="Sources were collected, but intelligence extraction did not complete.",
                report=report,
                error=next(
                    (
                        item
                        for item in state.extract_limitations
                        if "LLM" in item or "timed out" in item.lower() or "JSON" in item
                    ),
                    state.extract_limitations[0]
                    if state.extract_limitations
                    else "Intelligence extraction did not complete.",
                ),
                performance=tracker.snapshot(completed=True),
            )
    except IdentityError as exc:
        update_job(
            job_id,
            status="failed",
            message="Company identification failed.",
            error=str(exc),
            performance=tracker.snapshot(completed=True),
        )
    except Exception as exc:
        update_job(
            job_id,
            status="failed",
            message="Research failed.",
            error=str(exc),
            performance=tracker.snapshot(completed=True),
        )
