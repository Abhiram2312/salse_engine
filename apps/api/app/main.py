from threading import Thread

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.jobs import cancel_job, create_job, get_job, update_job
from app.pipeline import run_research_job
from app.schemas import ResearchJob, ResearchRequest

app = FastAPI(
    title="Qapitol SDR Research Engine",
    version="0.1.0",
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


def _start_worker(job_id: str, query: str, selected_website: str | None) -> None:
    worker = Thread(
        target=run_research_job,
        args=(job_id, query, selected_website),
        daemon=True,
    )
    worker.start()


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
