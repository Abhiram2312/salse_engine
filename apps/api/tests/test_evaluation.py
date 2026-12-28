import unittest

from app.evaluation import evaluate_quality_gate, evaluate_report, load_evaluation_set
from app.qualify import POSITIVE_FITS, qualify_offerings
from app.schemas import (
    CompanyIntelligence,
    OfferingFit,
    OutreachDrafts,
    ResearchReport,
    ResolvedCompany,
    SourceDocument,
)


class EvaluationSetTests(unittest.TestCase):
    def test_evaluation_set_has_twenty_cases(self) -> None:
        payload = load_evaluation_set()
        cases = payload.get("cases") or []
        self.assertGreaterEqual(len(cases), 20)
        self.assertTrue(any(case.get("id") == "qapitol" and case.get("review_status") == "reviewed" for case in cases))
        self.assertTrue(any(case.get("review_status") == "pending_manual_review" for case in cases))

    def test_quality_gate_stays_closed_until_twenty_cases_are_reviewed(self) -> None:
        gate = evaluate_quality_gate()
        self.assertGreaterEqual(gate["case_count"], 20)
        self.assertFalse(gate["ready_for_production_quality_gate"])
        self.assertGreater(gate["pending_count"], 0)

    def test_reviewed_qapitol_case_rejects_seller_fit(self) -> None:
        documents = [
            SourceDocument(
                url="https://qapitol.ai",
                title="AI Assurance",
                text="We evaluate enterprise AI systems and we assure AI risk across applications, agents and models.",
                source_type="company_website",
                retrieved_at="2026-12-24T05:54:50+00:00",
            )
        ]
        offerings = qualify_offerings(documents, "Qapitol", "https://qapitol.ai")
        evaluation = next(item for item in offerings if item.offering_id == "ai_evaluation")
        self.assertEqual(evaluation.fit, "disqualified")
        self.assertFalse(any(item.fit in POSITIVE_FITS for item in offerings))

        case = next(item for item in load_evaluation_set()["cases"] if item["id"] == "qapitol")
        reviewed_offerings = [
            OfferingFit(
                offering_id=offering_id,
                name=offering_id,
                fit=fit,
                reason="Reviewed expected fit.",
            )
            for offering_id, fit in (case.get("expected_offerings") or {}).items()
        ]
        report = ResearchReport(
            company=ResolvedCompany(
                name="Qapitol",
                website="https://qapitol.ai",
                input_query="qapitol ai",
                identity_source_url="https://qapitol.ai",
                india_relevance="India presence is supported by retrieved public sources.",
            ),
            intelligence=CompanyIntelligence(
                company_name="Qapitol",
                website="https://qapitol.ai",
                industry="AI assurance and quality engineering",
                employee_strength="382",
            ),
            findings=[],
            sources=documents,
            offerings=reviewed_offerings,
            outreach_drafts=[
                OutreachDrafts(
                    email_subject="Draft",
                    email_body="Hello team. This is a draft.",
                    linkedin_message="Hello team.",
                    cold_call_script="Opener.",
                    audience="the team",
                    draft_only=True,
                )
            ],
        )
        result = evaluate_report(case, report)
        self.assertTrue(result["passed"], result["failures"])


if __name__ == "__main__":
    unittest.main()
