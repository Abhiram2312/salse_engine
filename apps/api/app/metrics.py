from __future__ import annotations

import time
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Iterator

from app.schemas import JobPerformance, StageTiming


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class PerformanceTracker:
    """Records wall-clock stage timings without changing pipeline behaviour."""

    def __init__(self) -> None:
        self.started_at = utc_now()
        self._started_perf = time.perf_counter()
        self.stages: dict[str, StageTiming] = {}
        self.pages_fetched = 0
        self.sources_retained = 0
        self.llm_calls = 0
        self.completed_at: str | None = None

    @contextmanager
    def stage(self, name: str) -> Iterator[None]:
        started = time.perf_counter()
        try:
            yield
        finally:
            duration_ms = max(0, int((time.perf_counter() - started) * 1000))
            self.stages[name] = StageTiming(duration_ms=duration_ms)

    def snapshot(self, completed: bool = False) -> JobPerformance:
        if completed and self.completed_at is None:
            self.completed_at = utc_now()
        total_duration_ms = max(0, int((time.perf_counter() - self._started_perf) * 1000))
        return JobPerformance(
            started_at=self.started_at,
            completed_at=self.completed_at,
            stages=dict(self.stages),
            pages_fetched=self.pages_fetched,
            sources_retained=self.sources_retained,
            llm_calls=self.llm_calls,
            total_duration_ms=total_duration_ms,
        )
