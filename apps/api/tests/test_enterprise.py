import unittest

from app.evidence import stamp_findings, stamp_sources
from app.knowledge import load_offerings
from app.mcp.registry import ToolPermissionError, invoke
from app.qualify import qualify_offerings
from app.schemas import Finding, ResearchReport, ResolvedCompany, SourceDocument
from app.scoring import score_account
from app.schemas import CompanyIntelligence


def _doc(url: str, title: str, text: str) -> SourceDocument:
    return SourceDocument(
        url=url,
        title=title,
        text=text,
        source_type="news",
        retrieved_at="2026-12-24T05:54:50+00:00",
    )


class EnterpriseFoundationTests(unittest.TestCase):
    def test_offering_yaml_validates_against_schema(self) -> None:
        offerings = load_offerings()
        self.assertEqual(len(offerings), 5)
        for offering in offerings:
            self.assertTrue(offering.get("matching_terms"))
            self.assertTrue(offering.get("version"))
            self.assertTrue(offering.get("discovery_question"))

    def test_qualification_uses_yaml_matching_terms(self) -> None:
        documents = [
            _doc(
                "https://examplebank.example/news",
                "Example Bank AI launch",
                "Example Bank launched a customer-facing AI assistant and is preparing audit evidence for AI risk and compliance reviews.",
            )
        ]
        offerings = qualify_offerings(documents, "Example Bank")
        evaluation = next(item for item in offerings if item.offering_id == "ai_evaluation")
        self.assertTrue(evaluation.knowledge_version)
        self.assertTrue(evaluation.discovery_question)
        self.assertGreaterEqual(evaluation.rank_score, 0)

    def test_report_keeps_agent_steps_field(self) -> None:
        report = ResearchReport(
            company=ResolvedCompany(
                name="Example",
                website="https://example.com",
                input_query="example",
                identity_source_url="https://example.com",
                india_relevance="India presence is supported by retrieved public sources.",
            ),
            intelligence=CompanyIntelligence(
                company_name="Example",
                website="https://example.com",
            ),
            findings=[],
            sources=[],
        )
        self.assertEqual(report.agent_steps, [])

    def test_evidence_stamps_source_and_finding_ids(self) -> None:
        sources = stamp_sources(
            [_doc("https://example.com/about", "About", "Example Bank operates in India.")]
        )
        findings = stamp_findings(
            [
                Finding(
                    claim="Example Bank operates in India.",
                    category="profile",
                    source_url="https://example.com/about",
                    evidence="Example Bank operates in India.",
                    confidence="medium",
                    kind="fact",
                )
            ],
            sources,
        )
        self.assertTrue(sources[0].source_id)
        self.assertTrue(findings[0].evidence_id)
        self.assertEqual(findings[0].classification, "reported_fact")

    def test_mcp_permissions_block_unapproved_tools(self) -> None:
        offerings = invoke("qualification", "list_offerings")
        self.assertEqual(len(offerings), 5)
        with self.assertRaises(ToolPermissionError):
            invoke("review", "fetch_public_page", url="https://example.com")

    def test_best_fit_scoring_does_not_reward_many_weak_matches(self) -> None:
        intelligence = CompanyIntelligence(
            company_name="Example",
            website="https://example.com",
            industry="Banking",
        )
        offerings = qualify_offerings(
            [
                _doc(
                    "https://example.com/news",
                    "Example launch",
                    "Example launched a customer-facing AI assistant for account servicing.",
                )
            ],
            "Example",
        )
        scores = score_account(
            intelligence,
            offerings,
            [],
            [_doc("https://example.com", "Example", "Example operates in India.")],
            "India presence is supported by retrieved public sources.",
        )
        self.assertTrue(scores.tier)
        self.assertIn("strongest single offering", " ".join(scores.notes))


if __name__ == "__main__":
    unittest.main()
