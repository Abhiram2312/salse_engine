import json
import threading
import uuid
from pathlib import Path

from app.config import settings
from app.schemas import ResearchJob


_lock = threading.Lock()
_jobs: dict[str, ResearchJob] = {}
_cancelled: set[str] = set()


def _jobs_dir() -> Path:
    path = settings.data_path / "jobs"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _persist(job: ResearchJob) -> None:
    target = _jobs_dir() / f"{job.job_id}.json"
    temporary = target.with_suffix(".tmp")
    temporary.write_text(job.model_dump_json(indent=2), encoding="utf-8")
    temporary.replace(target)


def _load_unlocked(job_id: str) -> ResearchJob | None:
    job = _jobs.get(job_id)
    if job:
        return job
    path = _jobs_dir() / f"{job_id}.json"
    if not path.exists():
        return None
    job = ResearchJob.model_validate(json.loads(path.read_text(encoding="utf-8")))
    _jobs[job_id] = job
    return job


def create_job(query: str, selected_website: str | None = None) -> ResearchJob:
    job = ResearchJob(
        job_id=uuid.uuid4().hex,
        status="queued",
        query=query,
        selected_website=selected_website,
        message="Research job queued.",
    )
    with _lock:
        _jobs[job.job_id] = job
        _cancelled.discard(job.job_id)
        _persist(job)
    return job


def get_job(job_id: str) -> ResearchJob | None:
    with _lock:
        job = _load_unlocked(job_id)
    if job is None:
        return None
    from app.schemas import AuditEvent
    from app.store import list_audit

    events = list_audit(job_id)
    if events:
        return job.model_copy(update={"audit_events": [AuditEvent.model_validate(item) for item in events]})
    return job


def update_job(job_id: str, **changes) -> ResearchJob:
    with _lock:
        job = _load_unlocked(job_id)
        if job is None:
            raise KeyError(f"Research job not found: {job_id}")
        if job_id in _cancelled and changes.get("status") not in {None, "cancelled"}:
            changes = {
                **changes,
                "status": "cancelled",
                "message": "Research cancelled.",
            }
        updated = job.model_copy(update=changes)
        _jobs[job_id] = updated
        _persist(updated)
        return updated


def cancel_job(job_id: str) -> ResearchJob | None:
    with _lock:
        job = _load_unlocked(job_id)
        if job is None:
            return None
        _cancelled.add(job_id)
        if job.status in {"completed", "partially_completed", "failed", "cancelled", "needs_clarification"}:
            return job
        updated = job.model_copy(update={"status": "cancelling", "message": "Cancellation requested."})
        _jobs[job_id] = updated
        _persist(updated)
        return updated


def list_jobs() -> list[ResearchJob]:
    jobs: list[ResearchJob] = []
    with _lock:
        for path in sorted(_jobs_dir().glob("*.json")):
            job = _load_unlocked(path.stem)
            if job:
                jobs.append(job)
    return jobs


def unfinished_jobs() -> list[ResearchJob]:
    active = {"queued", "resolving", "researching", "extracting", "cancelling"}
    return [job for job in list_jobs() if job.status in active]


def is_cancelled(job_id: str) -> bool:
    with _lock:
        return job_id in _cancelled
