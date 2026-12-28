import json
import time
from threading import Lock, Thread

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse, StreamingResponse

from app.config import settings
from app.jobs import cancel_job, create_job, get_job, unfinished_jobs, update_job
from app.pipeline import run_research_job
from app.schemas import ResearchJob, ResearchRequest
from app.store import append_audit, init_store

app = FastAPI(
    title="Qapitol SDR Research Engine",
    version="0.2.0",
    description="Internal account research and lead qualification API.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:3000",
        "http://localhost:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_workers: dict[str, Thread] = {}
_worker_lock = Lock()


def _start_worker(job_id: str, query: str, selected_website: str | None) -> None:
    with _worker_lock:
        existing = _workers.get(job_id)
        if existing and existing.is_alive():
            return
        worker = Thread(
            target=run_research_job,
            args=(job_id, query, selected_website),
            daemon=False,
            name=f"research-{job_id[:8]}",
        )
        _workers[job_id] = worker
        worker.start()


@app.on_event("startup")
def recover_unfinished_jobs() -> None:
    init_store()
    for job in unfinished_jobs():
        if job.status == "cancelling":
            update_job(job.job_id, status="cancelled", message="Research cancelled.")
            continue
        if job.report is not None:
            continue
        update_job(job.job_id, status="queued", message="Recovered unfinished research job.")
        _start_worker(job.job_id, job.query, job.selected_website)


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "service": "qapitol-sdr-api",
        "llm_provider": settings.llm_provider,
        "llm_model": settings.llm_model,
        "llm_base_url": settings.llm_base_url,
    }


@app.post("/accounts/research", response_model=ResearchJob)
def start_research(payload: ResearchRequest) -> ResearchJob:
    query = payload.query.strip()
    if payload.job_id and payload.selected_website:
        job = get_job(payload.job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Research job not found.")
        if job.status != "needs_clarification":
            raise HTTPException(status_code=409, detail="This job is not waiting for clarification.")
        update_job(
            payload.job_id,
            status="queued",
            selected_website=payload.selected_website,
            message="Continuing research with the selected website.",
            candidates=[],
        )
        _start_worker(payload.job_id, query, payload.selected_website)
        continued = get_job(payload.job_id)
        if continued is None:
            raise HTTPException(status_code=404, detail="Research job not found.")
        return continued

    job = create_job(query, payload.selected_website)
    _start_worker(job.job_id, query, payload.selected_website)
    return job


@app.get("/accounts/research/{job_id}", response_model=ResearchJob)
def read_research(job_id: str) -> ResearchJob:
    job = get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Research job not found.")
    return job


@app.post("/accounts/research/{job_id}/cancel", response_model=ResearchJob)
def cancel_research(job_id: str) -> ResearchJob:
    job = cancel_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Research job not found.")
    return job


@app.post("/accounts/research/{job_id}/approve", response_model=ResearchJob)
def approve_draft(job_id: str, draft_id: str, role: str = "sdr") -> ResearchJob:
    job = get_job(job_id)
    if job is None or job.report is None:
        raise HTTPException(status_code=404, detail="Research report not found.")
    if role not in {"sdr", "sales_lead"}:
        raise HTTPException(status_code=400, detail="Role must be sdr or sales_lead.")
    drafts = []
    found = False
    next_status = None
    for draft in job.report.outreach_drafts or ([job.report.outreach] if job.report.outreach else []):
        if draft.draft_id != draft_id:
            drafts.append(draft)
            continue
        found = True
        current = draft.approval_status or "draft_only"
        if role == "sdr":
            if current not in {"draft_only", "sdr_reviewed"}:
                raise HTTPException(status_code=409, detail="This draft is already past SDR review.")
            next_status = "sdr_reviewed"
        else:
            if current != "sdr_reviewed":
                raise HTTPException(
                    status_code=409,
                    detail="Sales lead approval requires SDR review first.",
                )
            next_status = "approved_by_sales_lead"
        drafts.append(draft.model_copy(update={"approval_status": next_status}))
    if not found:
        raise HTTPException(status_code=404, detail="Draft not found.")
    report = job.report.model_copy(
        update={
            "outreach_drafts": drafts,
            "outreach": next(
                (item for item in drafts if item.draft_id == (job.report.outreach.draft_id if job.report.outreach else None)),
                drafts[0] if drafts else job.report.outreach,
            ),
        }
    )
    event = "draft_sdr_reviewed" if role == "sdr" else "draft_sales_lead_approved"
    append_audit(job_id, event, f"{draft_id}:{role}")
    message = (
        "SDR reviewed the draft locally. Sales lead approval is still required. Nothing was sent."
        if role == "sdr"
        else "Sales lead approved the draft locally. Nothing was sent."
    )
    update_job(job_id, report=report, message=message)
    updated = get_job(job_id)
    if updated is None:
        raise HTTPException(status_code=404, detail="Research job not found.")
    return updated


@app.get("/accounts/research/{job_id}/events")
def research_events(job_id: str) -> StreamingResponse:
    if get_job(job_id) is None:
        raise HTTPException(status_code=404, detail="Research job not found.")

    def generate():
        last = ""
        terminal = {"needs_clarification", "completed", "partially_completed", "failed", "cancelled"}
        for _ in range(600):
            job = get_job(job_id)
            if job is None:
                break
            payload = json.dumps(
                {
                    "job_id": job.job_id,
                    "status": job.status,
                    "message": job.message,
                    "error": job.error,
                }
            )
            if payload != last:
                event = "job_completed" if job.status in terminal else "task_completed"
                yield f"event: {event}\ndata: {payload}\n\n"
                last = payload
            if job.status in terminal:
                break
            time.sleep(1)

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/accounts/research/{job_id}/export")
def export_research(job_id: str) -> PlainTextResponse:
    job = get_job(job_id)
    if job is None or job.report is None:
        raise HTTPException(status_code=404, detail="Research report not found.")
    report = job.report
    lines = [
        f"# {report.company.name}",
        report.company.website,
        "",
        report.intelligence.business_model or "Business model not confirmed.",
        f"Industry: {report.intelligence.industry or 'Not confirmed'}",
        f"Employees: {report.intelligence.employee_strength or 'Not confirmed'}",
        "",
        "## Offerings",
    ]
    for offering in report.offerings:
        lines.append(f"- {offering.name}: {offering.fit}. {offering.reason}")
    lines.append("")
    lines.append("## Prospects")
    for person in report.stakeholders:
        lines.append(f"- {person.name}, {person.title} ({person.source_url})")
    lines.append("")
    lines.append("## Drafts")
    lines.append("All outreach remains draft-only.")
    append_audit(job_id, "report_exported", "markdown")
    return PlainTextResponse("\n".join(lines), media_type="text/markdown")
