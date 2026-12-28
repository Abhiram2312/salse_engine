import contextvars
import threading
import time

from app.config import settings
from app.jobs import is_cancelled


_job_id: contextvars.ContextVar[str | None] = contextvars.ContextVar("job_id", default=None)
_budgets: dict[str, dict[str, float | int]] = {}
_budget_lock = threading.Lock()


class JobCancelled(RuntimeError):
    pass


class BudgetExceeded(RuntimeError):
    pass


def bind_job(job_id: str) -> None:
    _job_id.set(job_id)
    with _budget_lock:
        _budgets[job_id] = {
            "started": time.monotonic(),
            "searches": 0,
            "fetches": 0,
            "llm_calls": 0,
        }


def current_job_id() -> str | None:
    return _job_id.get()


def _budget(job_id: str) -> dict[str, float | int]:
    with _budget_lock:
        budget = _budgets.get(job_id)
        if budget is None:
            budget = {
                "started": time.monotonic(),
                "searches": 0,
                "fetches": 0,
                "llm_calls": 0,
            }
            _budgets[job_id] = budget
        return budget


def raise_if_cancelled() -> None:
    job_id = _job_id.get()
    if job_id and is_cancelled(job_id):
        raise JobCancelled("Research cancelled.")
    if job_id is None:
        return
    started = float(_budget(job_id)["started"])
    if time.monotonic() - started > settings.max_job_seconds:
        raise BudgetExceeded("Research exceeded the job time budget.")


def _consume(kind: str, limit: int, message: str) -> None:
    raise_if_cancelled()
    job_id = current_job_id()
    if job_id is None:
        return
    with _budget_lock:
        budget = _budgets.setdefault(
            job_id,
            {"started": time.monotonic(), "searches": 0, "fetches": 0, "llm_calls": 0},
        )
        used = int(budget[kind]) + 1
        budget[kind] = used
    if used > limit:
        raise BudgetExceeded(message)


def consume_search() -> None:
    _consume("searches", settings.max_job_searches, "Research exceeded the search budget.")


def consume_fetch() -> None:
    _consume("fetches", settings.max_job_fetches, "Research exceeded the page-fetch budget.")


def consume_llm() -> None:
    _consume("llm_calls", settings.max_job_llm_calls, "Research exceeded the local-model call budget.")
