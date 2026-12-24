import json
import unittest
from pathlib import Path
from unittest.mock import patch

from app.agents.headcount import HeadcountAgent
from app.agents.industry import IndustryAgent
from app.agents.orchestrator import AGENTS
from app.agents.state import ResearchState
from app.facts import classify_industry, extract_employee_strength, extract_source_facts
from app.metrics import PerformanceTracker
from app.schemas import ResolvedCompany, SourceDocument


REPO_ROOT = Path(__file__).resolve().parents[3]


def _doc(url: str, title: str, text: str, source_type: str = "company_website") -> SourceDocument:
    return SourceDocument(
        url=url,
        title=title,
        text=text,
        source_type=source_type,
        retrieved_at="2026-12-23T10:56:32+00:00",
    )


def _company(name: str, website: str) -> ResolvedCompany:
    return ResolvedCompany(
        name=name,
        website=website,
        input_query=name,
        identity_source_url=website,
        india_relevance="India presence is supported by retrieved public sources.",
    )


def _load_job_sources(job_id: str) -> tuple[ResolvedCompany, list[SourceDocument]]:
    payload = json.loads((REPO_ROOT / "data" / "jobs" / f"{job_id}.json").read_text(encoding="utf-8"))
    report = payload["report"]
    company = ResolvedCompany.model_validate(report["company"])
    documents = [SourceDocument.model_validate(item) for item in report["sources"]]
    return company, documents


class FactClassificationTests(unittest.TestCase):
    def test_purplle_sources_classify_beauty_and_headcount(self) -> None:
        company, documents = _load_job_sources("e8f650aeb9454f2aad20d6f0eca36b3f")
        intelligence, findings = extract_source_facts(company, documents)
        self.assertEqual(intelligence.industry, "Beauty and personal care retail")
        self.assertEqual(intelligence.employee_strength, "3,000+")
        self.assertTrue(findings)

    def test_qapitol_and_zype_keep_existing_industry_labels(self) -> None:
        qapitol, qapitol_docs = _load_job_sources("18748fdbe10548eab3c3c6c377ae5e1b")
        zype, zype_docs = _load_job_sources("7e0715302c6f409ba6df3d470080edf5")
        qapitol_intelligence, _ = extract_source_facts(qapitol, qapitol_docs)
        zype_intelligence, _ = extract_source_facts(zype, zype_docs)
        self.assertEqual(qapitol_intelligence.industry, "AI assurance and quality engineering")
        self.assertEqual(zype_intelligence.industry, "Digital lending")

    def test_qapitol_live_sources_capture_team_size_when_present(self) -> None:
        documents = [
            _doc(
                "https://www.prnewswire.com/in/news-releases/qapitol-qa-rejigging-test-automation-space-with-quality-and-speed-894819029.html",
                "Qapitol QA rejigging test automation space with quality and speed",
                "Qapitol QA has become one of the fastest-growing independent Quality Engineering solutions providers with a 400+ dedicated team of passionate professionals helping tech leaders.",
                "news",
            )
        ]
        employees = extract_employee_strength(documents)
        self.assertIsNotNone(employees)
        assert employees is not None
        self.assertEqual(employees[0], "400+")

    def test_current_headcount_beats_historical_comparison(self) -> None:
        documents = [
            _doc(
                "https://www.reveliolabs.com/companies/qapitol-qa-services/employees",
                "Qapitol employee count",
                "Qapitol Qa Services Pte Ltd. has approximately 382 total employees worldwide as of June 2026. Headcount has declined 7.7% from 414 employees in 2023 to 382 in 2026.",
                "gap_search",
            )
        ]
        employees = extract_employee_strength(documents)
        self.assertIsNotNone(employees)
        assert employees is not None
        self.assertEqual(employees[0], "382")

    def test_dated_headcount_beats_undated_as_of_figure(self) -> None:
        documents = [
            _doc(
                "https://tracxn.example/qapitol",
                "Qapitol",
                "Qapitol has 346 employees as of Oct 26.",
                "gap_search",
            ),
            _doc(
                "https://www.reveliolabs.com/companies/qapitol-qa-services/employees",
                "Qapitol employee count",
                "Qapitol Qa Services has approximately 382 total employees worldwide as of June 2026.",
                "gap_search",
            ),
        ]
        employees = extract_employee_strength(documents)
        self.assertIsNotNone(employees)
        assert employees is not None
        self.assertEqual(employees[0], "382")

    def test_registered_address_keeps_numbered_street(self) -> None:
        company = ResolvedCompany(
            name="Qapitol",
            website="https://qapitol.ai",
            input_query="qapitol ai",
            identity_source_url="https://qapitol.ai",
            india_relevance="India presence is supported by retrieved public sources.",
        )
        documents = [
            _doc(
                "https://tracxn.example/qapitol",
                "Qapitol",
                "Its registered address is 5th Floor, No. 22, Gopalan Innovation mall, Bannerghata main Road, J P Nagar, Bangalore, Karnataka, India, 560078.",
                "web_search",
            )
        ]
        intelligence, _ = extract_source_facts(company, documents)
        self.assertTrue(intelligence.headquarters)
        self.assertIn("No. 22", intelligence.headquarters or "")
        self.assertIn("Bangalore", intelligence.headquarters or "")

    def test_headquarters_keeps_india_parentheses(self) -> None:
        company = ResolvedCompany(
            name="Qapitol",
            website="https://qapitol.ai",
            input_query="qapitol ai",
            identity_source_url="https://qapitol.ai",
            india_relevance="India presence is supported by retrieved public sources.",
        )
        documents = [
            _doc(
                "https://tracxn.example/qapitol",
                "Qapitol",
                "Qapitol is an unfunded company based in Bengaluru (India), founded in 2015.",
                "web_search",
            )
        ]
        intelligence, _ = extract_source_facts(company, documents)
        self.assertEqual(intelligence.headquarters, "Bengaluru, India")

    def test_customer_language_is_not_treated_as_headcount(self) -> None:
        documents = [
            _doc(
                "https://www.example.com/about",
                "About",
                "The product helps millions of people discover useful services across India.",
            )
        ]
        self.assertIsNone(extract_employee_strength(documents))
        industry, _ = classify_industry(documents)
        self.assertIsNone(industry)


class GapFillAgentTests(unittest.TestCase):
    def setUp(self) -> None:
        self.company = _company("Northwind", "https://www.northwind.example")
        self.state = ResearchState(
            job_id="job-gap",
            query="northwind",
            selected_website=None,
            tracker=PerformanceTracker(),
            company=self.company,
            documents=[
                _doc(
                    "https://www.northwind.example",
                    "Northwind",
                    "Northwind builds internal tools for operations teams in India.",
                )
            ],
        )

    def test_industry_agent_broadens_when_first_pass_is_empty(self) -> None:
        extra = [
            _doc(
                "https://news.example/northwind-profile",
                "Northwind company profile",
                "Northwind is an Indian e-commerce company serving retail brands.",
                "gap_search",
            )
        ]
        with (
            patch("app.agents.industry.update_job"),
            patch("app.agents.industry.lookup_company_profile", return_value=None),
            patch("app.agents.industry.collect_gap_sources", return_value=extra) as gap_search,
        ):
            state = IndustryAgent().run(self.state)
        gap_search.assert_called_once()
        self.assertEqual(state.specialist_industry, "E-commerce")
        self.assertTrue(any(step.agent == "industry" for step in state.agent_steps))

    def test_headcount_agent_broadens_when_first_pass_is_empty(self) -> None:
        extra = [
            _doc(
                "https://news.example/northwind-team",
                "Northwind team",
                "Northwind now has 1,200 employees across its India offices.",
                "gap_search",
            )
        ]
        with (
            patch("app.agents.headcount.update_job"),
            patch("app.agents.headcount.lookup_company_profile", return_value=None),
            patch("app.agents.headcount.collect_gap_sources", return_value=extra) as gap_search,
        ):
            state = HeadcountAgent().run(self.state)
        gap_search.assert_called_once()
        self.assertEqual(state.specialist_employees, "1,200")

    def test_agents_run_one_task_each_in_order(self) -> None:
        self.assertEqual(
            [agent.name for agent in AGENTS],
            [
                "identity",
                "site_research",
                "industry",
                "headcount",
                "deep_analysis",
                "review",
                "qualification",
            ],
        )


if __name__ == "__main__":
    unittest.main()
