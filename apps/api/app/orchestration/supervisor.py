import contextvars
from concurrent.futures import ThreadPoolExecutor

from app.agents.analysis import DeepAnalysisAgent
from app.agents.headcount import HeadcountAgent
from app.agents.identity import IdentityAgent
from app.agents.industry import IndustryAgent
from app.agents.qualification import QualificationAgent
from app.agents.review import ReviewAgent
from app.agents.site import SiteResearchAgent
from app.agents.state import ResearchState, merge_documents
from app.checkpoint import dump_state, load_state
from app.config import settings
from app.evidence import detect_conflicts, stamp_findings, stamp_sources
from app.identity import IdentityError
from app.jobs import get_job, is_cancelled, update_job
from app.knowledge import knowledge_version
from app.metrics import PerformanceTracker
from app.orchestration.planner import run_bounded_follow_up
from app.runtime import BudgetExceeded, JobCancelled, bind_job, raise_if_cancelled
from app.schemas import AuditEvent, ResearchReport
from app.store import append_audit, completed_tasks, list_audit, load_checkpoint, record_task, save_checkpoint, utc_now


SEQUENTIAL = (
    IdentityAgent(),
    SiteResearchAgent(),
)
PARALLEL = (
    IndustryAgent(),
    HeadcountAgent(),
)
AFTER = (
    DeepAnalysisAgent(),
    ReviewAgent(),
    QualificationAgent(),
)


def _audit(job_id: str, event: str, detail: str = "") -> None:
    append_audit(job_id, event, detail)
    job = get_job(job_id)
    if job is None:
        return
    events = list(job.audit_events)
    events.append(AuditEvent(event=event, detail=detail, created_at=utc_now()))
    update_job(job_id, audit_events=events)


def _run_agent(agent, state: ResearchState) -> ResearchState:
    last_error: Exception | None = None
    for attempt in (1, 2):
        record_task(state.job_id, agent.name, "running", attempt)
        try:
            result = agent.run(state)
            record_task(state.job_id, agent.name, "completed", attempt)
            return result
        except (JobCancelled, BudgetExceeded, IdentityError):
            raise
        except Exception as exc:
            last_error = exc
            record_task(state.job_id, agent.name, "failed", attempt, str(exc))
            if attempt == 2:
                raise
    raise last_error or RuntimeError(agent.name)


def _merge_parallel(base: ResearchState, results: list[ResearchState]) -> ResearchState:
    merged = base
    for result in results:
        merged.documents = merge_documents(merged.documents, result.documents)
        merged.dropped_count = max(merged.dropped_count, result.dropped_count)
        for finding in result.findings:
            if finding not in merged.findings:
                merged.findings.append(finding)
        for limitation in result.limitations:
            if limitation not in merged.limitations:
                merged.limitations.append(limitation)
        for step in result.agent_steps:
            if step not in merged.agent_steps:
                merged.agent_steps.append(step)
        if result.specialist_industry:
            merged.specialist_industry = result.specialist_industry
        if result.specialist_employees:
            merged.specialist_employees = result.specialist_employees
    return merged


def _checkpoint(state: ResearchState, task_name: str) -> None:
    save_checkpoint(state.job_id, task_name, dump_state(state))
    _audit(state.job_id, "task_completed", task_name)


def run_supervised_research(job_id: str, query: str, selected_website: str | None = None) -> None:
    tracker = PerformanceTracker()
    bind_job(job_id)
    done = completed_tasks(job_id)
    checkpoint = load_checkpoint(job_id)
    if checkpoint:
        state = load_state(job_id, checkpoint, tracker)
        _audit(job_id, "job_resumed", "Loaded the last completed checkpoint.")
    else:
        state = ResearchState(
            job_id=job_id,
            query=query,
            selected_website=selected_website,
            tracker=tracker,
        )
        _audit(job_id, "job_created", query)

    try:
        for agent in SEQUENTIAL:
            raise_if_cancelled()
            if is_cancelled(job_id):
                raise JobCancelled("Research cancelled.")
            if agent.name in done and state.company is not None:
                continue
            update_job(job_id, status=agent.job_status, message="Researching public sources.", performance=tracker.snapshot())
            _audit(job_id, "task_started", agent.name)
            with tracker.stage(agent.name):
                state = _run_agent(agent, state)
            _checkpoint(state, agent.name)
            if state.stop:
                update_job(
                    job_id,
                    status=state.stop_status or "needs_clarification",
                    message=state.stop_message,
                    candidates=state.candidates,
                    performance=tracker.snapshot(completed=True),
                )
                return

        pending = [agent for agent in PARALLEL if agent.name not in done]
        if pending:
            update_job(job_id, status="researching", message="Researching public sources.", performance=tracker.snapshot())
            copies = []
            for agent in pending:
                copied = load_state(job_id, dump_state(state), tracker)
                copies.append((agent, copied))
            results: list[ResearchState] = []
            with ThreadPoolExecutor(max_workers=min(2, settings.research_concurrency)) as pool:
                futures = []
                for agent, copied in copies:
                    context = contextvars.copy_context()
                    _audit(job_id, "task_started", agent.name)
                    futures.append(pool.submit(context.run, _run_agent, agent, copied))
                for future in futures:
                    results.append(future.result())
            state = _merge_parallel(state, results)
            _checkpoint(state, "industry_headcount")
            for agent in pending:
                record_task(job_id, agent.name, "completed", 1)

        if "follow_up" not in done:
            update_job(job_id, status="researching", message="Checking remaining research gaps.", performance=tracker.snapshot())
            _audit(job_id, "task_started", "follow_up")
            state = run_bounded_follow_up(state)
            record_task(job_id, "follow_up", "completed", 1)
            _checkpoint(state, "follow_up")

        for agent in AFTER:
            raise_if_cancelled()
            if agent.name in done and state.intelligence is not None and agent.name != "qualification":
                continue
            if agent.name in done and agent.name == "qualification" and state.offerings and state.pitches:
                continue
            update_job(job_id, status=agent.job_status, message="Researching public sources.", performance=tracker.snapshot())
            _audit(job_id, "task_started", agent.name)
            with tracker.stage(agent.name):
                state = _run_agent(agent, state)
            _checkpoint(state, agent.name)

        if state.company is None or state.intelligence is None:
            raise RuntimeError("The agent pipeline finished without a company report.")

        unique_limitations: list[str] = []
        seen: set[str] = set()
        for item in state.limitations + state.research_loop_notes:
            if item in seen:
                continue
            seen.add(item)
            unique_limitations.append(item)

        sources = stamp_sources(state.documents)
        findings = stamp_findings(state.findings, sources)
        findings, conflicts = detect_conflicts(findings, sources)
        if conflicts:
            unique_limitations.append(
                "Conflicting public claims were preserved instead of being collapsed into one value."
            )
        report = ResearchReport(
            company=state.company,
            intelligence=state.intelligence,
            findings=findings,
            sources=sources,
            limitations=unique_limitations,
            offerings=state.offerings,
            stakeholders=state.stakeholders,
            pitch=state.pitch,
            pitches=state.pitches or ([state.pitch] if state.pitch else []),
            conflicts=conflicts,
            scores=state.scores,
            outreach=state.outreach,
            outreach_drafts=state.outreach_drafts,
            agent_steps=state.agent_steps,
            knowledge_version=knowledge_version(),
            prompt_version=settings.prompt_version,
            model_version=settings.llm_model,
            score_version=settings.score_version,
        )
        status = "completed" if state.extraction_ok else "partially_completed"
        message = "Research complete." if state.extraction_ok else "Sources were collected, but intelligence extraction did not complete."
        error = None
        if not state.extraction_ok:
            error = next(
                (
                    item
                    for item in state.extract_limitations
                    if "LLM" in item or "timed out" in item.lower() or "JSON" in item
                ),
                state.extract_limitations[0] if state.extract_limitations else "Intelligence extraction did not complete.",
            )
        update_job(
            job_id,
            status=status,
            message=message,
            report=report,
            error=error,
            performance=tracker.snapshot(completed=True),
            audit_events=[AuditEvent.model_validate(item) for item in list_audit(job_id)],
        )
        _audit(job_id, "job_completed" if state.extraction_ok else "job_partially_completed", message)
    except JobCancelled:
        update_job(job_id, status="cancelled", message="Research cancelled.", performance=tracker.snapshot(completed=True))
        _audit(job_id, "job_cancelled", "Research cancelled.")
    except BudgetExceeded as exc:
        report = None
        if state.company is not None and state.intelligence is not None:
            sources = stamp_sources(state.documents)
            findings = stamp_findings(state.findings, sources)
            findings, conflicts = detect_conflicts(findings, sources)
            report = ResearchReport(
                company=state.company,
                intelligence=state.intelligence,
                findings=findings,
                sources=sources,
                limitations=state.limitations + [str(exc)],
                offerings=state.offerings,
                stakeholders=state.stakeholders,
                pitch=state.pitch,
                pitches=state.pitches,
                conflicts=conflicts,
                scores=state.scores,
                outreach=state.outreach,
                outreach_drafts=state.outreach_drafts,
                agent_steps=state.agent_steps,
                knowledge_version=knowledge_version(),
                prompt_version=settings.prompt_version,
                model_version=settings.llm_model,
                score_version=settings.score_version,
            )
        update_job(
            job_id,
            status="partially_completed" if report or state.documents else "failed",
            message="Research stopped because a job budget was reached.",
            error=str(exc),
            report=report,
            performance=tracker.snapshot(completed=True),
        )
        _audit(job_id, "job_budget_stopped", str(exc))
    except IdentityError as exc:
        update_job(job_id, status="failed", message="Company identification failed.", error=str(exc), performance=tracker.snapshot(completed=True))
        _audit(job_id, "job_failed", str(exc))
    except Exception as exc:
        update_job(job_id, status="failed", message="Research failed.", error=str(exc), performance=tracker.snapshot(completed=True))
        _audit(job_id, "job_failed", str(exc))
