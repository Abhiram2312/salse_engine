import json
import time
import unittest
from pathlib import Path

from app.metrics import PerformanceTracker
from app.schemas import ResearchJob


REPO_ROOT = Path(__file__).resolve().parents[3]
JOBS_DIR = REPO_ROOT / "data" / "jobs"


class PerformanceTrackerTests(unittest.TestCase):
    def test_stage_duration_is_non_negative(self) -> None:
        tracker = PerformanceTracker()
        with tracker.stage("identity_resolution"):
            time.sleep(0.01)
        snapshot = tracker.snapshot()
        self.assertIn("identity_resolution", snapshot.stages)
        self.assertGreaterEqual(snapshot.stages["identity_resolution"].duration_ms, 0)
        self.assertGreaterEqual(snapshot.total_duration_ms, 0)

    def test_completed_snapshot_sets_completed_at(self) -> None:
        tracker = PerformanceTracker()
        with tracker.stage("research"):
            pass
        snapshot = tracker.snapshot(completed=True)
        self.assertIsNotNone(snapshot.completed_at)
        self.assertEqual(snapshot.started_at, tracker.started_at)

    def test_failed_stage_still_records_duration(self) -> None:
        tracker = PerformanceTracker()
        with self.assertRaises(RuntimeError):
            with tracker.stage("llm_extraction"):
                raise RuntimeError("model unavailable")
        snapshot = tracker.snapshot(completed=True)
        self.assertIn("llm_extraction", snapshot.stages)
        self.assertGreaterEqual(snapshot.stages["llm_extraction"].duration_ms, 0)


class JobSchemaCompatibilityTests(unittest.TestCase):
    def test_existing_job_json_loads_without_performance(self) -> None:
        job_files = sorted(JOBS_DIR.glob("*.json"))
        self.assertTrue(job_files, "Expected existing Phase 1 job files to remain readable.")
        for path in job_files:
            payload = json.loads(path.read_text(encoding="utf-8"))
            job = ResearchJob.model_validate(payload)
            self.assertEqual(job.job_id, payload["job_id"])
            if "performance" not in payload:
                self.assertIsNone(job.performance)

    def test_job_accepts_performance_payload(self) -> None:
        job = ResearchJob.model_validate(
            {
                "job_id": "abc123",
                "status": "completed",
                "query": "qapitol ai",
                "performance": {
                    "started_at": "2026-12-23T07:00:00+00:00",
                    "completed_at": "2026-12-23T07:01:30+00:00",
                    "stages": {
                        "identity_resolution": {"duration_ms": 1200},
                        "research": {"duration_ms": 14000},
                        "llm_extraction": {"duration_ms": 74000},
                    },
                    "pages_fetched": 11,
                    "sources_retained": 11,
                    "llm_calls": 1,
                    "total_duration_ms": 90000,
                },
            }
        )
        self.assertIsNotNone(job.performance)
        assert job.performance is not None
        self.assertEqual(job.performance.llm_calls, 1)
        self.assertEqual(job.performance.stages["research"].duration_ms, 14000)


if __name__ == "__main__":
    unittest.main()
