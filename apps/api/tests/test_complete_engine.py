import unittest

from app.facts import extract_source_facts
from app.identity import _candidate_from_result
from app.outreach import build_outreach
from app.qualify import extract_stakeholders
from app.jobs import cancel_job, create_job, get_job
from app.research.cache import cache_key, read_cache, write_cache
from app.research.ssrf import SsrfError, assert_public_url
from app.schemas import (
    CompanyIntelligence,
    OfferingFit,
    ResolvedCompany,
    SourceDocument,
    StadiumPitch,
)
from app.scoring import score_account


def _doc(url: str, title: str, text: str) -> SourceDocument:
    return SourceDocument(
        url=url,
        title=title,
        text=text,
        source_type="company_website",
        retrieved_at="2026-12-24T05:54:50+00:00",
    )


class ReportQualityTests(unittest.TestCase):
    def test_purplle_business_model_starts_with_the_company(self) -> None:
        company = ResolvedCompany(
            name="Purplle",
            website="https://www.purplle.com",
            input_query="purplle",
            identity_source_url="https://www.purplle.com",
            india_relevance="India presence is supported by retrieved public sources.",
        )
        documents = [
            _doc(
                "https://www.purplle.com/pr/about-us",
                "About Purplle",
                "Manish Taneja Co-founder and CEO Purplle is an Indian online beauty store, founded in 2012 and based in Mumbai, that sells makeup, skincare, haircare and fragrance from 1,000+ brands. Registered office: Unit 101-B, 1st Floor, Raheja Plaza-I, LBS Marg, Ghatkopar (West), Mumbai, Maharashtra 400086, India. Own brands DERMDOC, Alps Goodness, Good Vibes, NY Bae, Carmesi and Faces Canada.",
            )
        ]
        intelligence, _ = extract_source_facts(company, documents)
        self.assertTrue(intelligence.business_model)
        assert intelligence.business_model is not None
        self.assertTrue(intelligence.business_model.startswith("Purplle is"))
        self.assertTrue(intelligence.headquarters)
        self.assertIn("Mumbai", intelligence.headquarters or "")
        self.assertNotIn("Be Humble", intelligence.headquarters or "")
        self.assertTrue(intelligence.products_services)
        people = extract_stakeholders(documents, "Purplle")
        self.assertIn("Manish Taneja", [item.name for item in people])
        self.assertNotIn("CEO Co", [item.name for item in people])

    def test_purplle_team_page_does_not_invent_title_fragments(self) -> None:
        documents = [
            _doc(
                "https://www.purplle.com/pr/our-team",
                "Meet The Team",
                "Manish Taneja Co-Founder, CEO He has a strong background in finance. Rahul Dash Co-Founder, COO Rahul loves technology. Suyash Katyayani CTO",
            )
        ]
        names = [item.name for item in extract_stakeholders(documents, "Purplle")]
        self.assertEqual(names[:3], ["Manish Taneja", "Rahul Dash", "Suyash Katyayani"])
        self.assertEqual(extract_stakeholders(documents, "Purplle")[0].name, "Manish Taneja")
        self.assertNotIn("CEO He", names)

    def test_qapitol_leadership_page_extracts_named_ceo(self) -> None:
        documents = [
            _doc(
                "https://www.cbinsights.com/company/qapitol-qa/people",
                "Qapitol QA CEO, Founder, Key Executive Team",
                "Qapitol QA has 7 executives. Qapitol QA's current Co-Founder & CEO is Panguluri SK Mohan. Panguluri SK Mohan | Co-Founder & CEO | Current",
            )
        ]
        people = extract_stakeholders(documents, "Qapitol")
        self.assertTrue(people)
        self.assertEqual(people[0].name, "Panguluri SK Mohan")
        self.assertIn("CEO", people[0].title)

    def test_founded_by_sentence_extracts_named_founders(self) -> None:
        documents = [
            _doc(
                "https://tracxn.example/qapitol",
                "Qapitol",
                "Qapitol is an unfunded company based in Bengaluru (India), founded in 2015 by Sridhar Krishna Mohan Panguluri and Kalyan Chakravarthy Chandrapu.",
            )
        ]
        names = [item.name for item in extract_stakeholders(documents, "Qapitol")]
        self.assertIn("Sridhar Krishna Mohan Panguluri", names)
        self.assertIn("Kalyan Chakravarthy Chandrapu", names)

    def test_offering_fit_uses_company_activity_not_a_keyword_label(self) -> None:
        from app.qualify import qualify_offerings

        documents = [
            _doc(
                "https://examplebank.example/news",
                "Example Bank AI launch",
                "Example Bank launched a customer-facing AI assistant and is preparing audit evidence for AI risk and compliance reviews.",
            )
        ]
        offerings = qualify_offerings(documents, "Example Bank", "https://examplebank.example")
        compliance = next(item for item in offerings if item.offering_id == "ai_compliance")
        evaluation = next(item for item in offerings if item.offering_id == "ai_evaluation")
        self.assertEqual(compliance.fit, "strong_hypothesis")
        self.assertEqual(evaluation.fit, "strong_hypothesis")
        self.assertTrue(compliance.buying_signals)
        self.assertTrue(evaluation.buying_signals)
        self.assertNotIn("mention '", compliance.reason)
        self.assertIn("Example Bank", compliance.evidence)

    def test_activity_without_buying_signal_is_not_treated_as_fit(self) -> None:
        from app.qualify import POSITIVE_FITS, qualify_offerings

        documents = [
            SourceDocument(
                url="https://examplebank.example/about",
                title="Example Bank technology",
                text="Example Bank uses a customer-facing AI assistant for account servicing.",
                source_type="news",
                retrieved_at="2026-12-24T05:54:50+00:00",
            )
        ]
        offerings = qualify_offerings(documents, "Example Bank", "https://examplebank.example")
        evaluation = next(item for item in offerings if item.offering_id == "ai_evaluation")
        self.assertEqual(evaluation.fit, "possible_hypothesis")
        self.assertNotIn(evaluation.fit, POSITIVE_FITS)
        self.assertIn("not treated as a fit", evaluation.reason)

    def test_vendor_news_about_its_own_testing_practice_is_not_sdm_demand(self) -> None:
        from app.qualify import qualify_offerings

        documents = [
            SourceDocument(
                url="https://www.prnewswire.com/in/news-releases/qapitol-qa-rejigging-test-automation-space-with-quality-and-speed-894819029.html",
                title="Qapitol QA rejigging test automation space with quality and speed",
                text="Qapitol QA has become one of the fastest-growing independent Quality Engineering solutions providers with a 400+ dedicated team of passionate professionals helping tech leaders.",
                source_type="news",
                retrieved_at="2026-12-24T05:54:50+00:00",
            )
        ]
        offerings = qualify_offerings(documents, "Qapitol", "https://qapitol.ai")
        sdm = next(item for item in offerings if item.offering_id == "sdm")
        self.assertIn(sdm.fit, {"insufficient_evidence", "disqualified"})

    def test_headquarters_keeps_initials_in_street_address(self) -> None:
        from app.facts import extract_source_facts

        company = ResolvedCompany(
            name="Qapitol",
            website="https://qapitol.ai",
            input_query="qapitol ai",
            identity_source_url="https://qapitol.ai",
            india_relevance="India presence is supported by retrieved public sources.",
        )
        documents = [
            SourceDocument(
                url="https://craft.co/qapitol-qa/locations",
                title="Qapitol locations",
                text="Qapitol QA is headquartered in Bengaluru, Bannerghatta Main Rd, Dollars Colony, Phase 4, J. P. Nagar, India, and has 2 office locations.",
                source_type="gap_search",
                retrieved_at="2026-12-24T05:54:50+00:00",
            )
        ]
        intelligence, _ = extract_source_facts(company, documents)
        self.assertIn("J. P. Nagar", intelligence.headquarters or "")
        self.assertIn("India", intelligence.headquarters or "")

    def test_vendor_pages_are_not_treated_as_a_buying_need(self) -> None:
        from app.qualify import qualify_offerings

        documents = [
            _doc(
                "https://qapitol.ai",
                "AI Assurance",
                "We evaluate enterprise AI systems and we assure AI risk across applications, agents and models.",
            )
        ]
        offerings = qualify_offerings(documents, "Qapitol", "https://qapitol.ai")
        evaluation = next(item for item in offerings if item.offering_id == "ai_evaluation")
        self.assertIn(evaluation.fit, {"insufficient_evidence", "disqualified"})
        self.assertTrue(
            "provide this kind of service" in evaluation.reason
            or evaluation.fit == "disqualified"
        )

    def test_preview_hosts_rank_below_official_domains(self) -> None:
        official = _candidate_from_result(
            {
                "title": "Purplle",
                "url": "https://www.purplle.com/",
                "snippet": "Purplle is an online beauty store in India.",
            },
            "purplle",
        )
        preview = _candidate_from_result(
            {
                "title": "Purplle",
                "url": "https://purplle.infinityfreeapp.com/",
                "snippet": "Purplle is an online beauty store in India.",
            },
            "purplle",
        )
        self.assertIsNotNone(official)
        self.assertIsNotNone(preview)
        assert official is not None and preview is not None
        self.assertGreater(official.score, preview.score)

    def test_careers_portal_ranks_below_official_domain(self) -> None:
        official = _candidate_from_result(
            {
                "title": "Purplle",
                "url": "https://www.purplle.com/",
                "snippet": "Purplle is an online beauty store in India.",
            },
            "purplle",
        )
        careers = _candidate_from_result(
            {
                "title": "Purplle",
                "url": "https://purplle.darwinbox.in/",
                "snippet": "Powered By Darwinbox. Cookie Policy Terms Of Use Privacy Policy",
            },
            "purplle",
        )
        self.assertIsNotNone(official)
        self.assertIsNotNone(careers)
        assert official is not None and careers is not None
        self.assertGreater(official.score, careers.score)
        self.assertGreaterEqual(official.score - careers.score, 0.12)


class SafetyAndScoringTests(unittest.TestCase):
    def test_ssrf_blocks_localhost_and_private_ips(self) -> None:
        with self.assertRaises(SsrfError):
            assert_public_url("http://127.0.0.1/admin")
        with self.assertRaises(SsrfError):
            assert_public_url("http://localhost:8000/health")
        with self.assertRaises(SsrfError):
            assert_public_url("http://192.168.1.10/internal")

    def test_missing_evidence_does_not_create_negative_fit(self) -> None:
        intelligence = CompanyIntelligence(
            company_name="Example",
            website="https://example.com",
            industry="E-commerce",
        )
        offerings = [
            OfferingFit(
                offering_id="voice_ai",
                name="Voice AI Evaluation",
                fit="insufficient_evidence",
                reason="No evidence",
            )
        ]
        scores = score_account(
            intelligence,
            offerings,
            [],
            [_doc("https://example.com", "Example", "Example sells goods in India.")],
            "India presence is supported by retrieved public sources.",
        )
        self.assertEqual(scores.offering_fit, 0)
        self.assertGreaterEqual(scores.evidence_coverage, 0)
        self.assertTrue(any("not treated as a negative fit" in note for note in scores.notes))

    def test_outreach_drafts_stay_unsent_and_uninvented(self) -> None:
        company = ResolvedCompany(
            name="Qapitol",
            website="https://qapitol.ai",
            input_query="qapitol ai",
            identity_source_url="https://qapitol.ai",
            india_relevance="India presence is supported by retrieved public sources.",
        )
        intelligence = CompanyIntelligence(
            company_name="Qapitol",
            website="https://qapitol.ai",
            business_model="Qapitol is the independent control layer for enterprise AI.",
        )
        pitch = StadiumPitch(
            observation=intelligence.business_model or "",
            insight="Public pages describe AI assurance.",
            opportunity="This is a discovery lead, not a confirmed problem.",
            capability="AI Evaluation & Assurance",
            discovery_question="How does Qapitol currently evaluate AI systems?",
            main_pitch="Draft pitch",
        )
        drafts = build_outreach(company, intelligence, [], [], pitch)
        self.assertIsNotNone(drafts)
        assert drafts is not None
        self.assertTrue(drafts.draft_only)
        self.assertLessEqual(len(drafts.linkedin_message), 580)
        self.assertNotIn("@", drafts.email_body)
        self.assertNotIn("linkedin.com/in/", drafts.linkedin_message.lower())

    def test_review_keeps_a_supported_business_sentence(self) -> None:
        from app.review import review_intelligence

        company = ResolvedCompany(
            name="Purplle",
            website="https://www.purplle.com",
            input_query="purplle",
            identity_source_url="https://www.purplle.com",
            india_relevance="India presence is supported by retrieved public sources.",
        )
        documents = [
            _doc(
                "https://www.purplle.com/pr/about-us",
                "About Purplle",
                "Purplle is an Indian online beauty store, founded in 2012 and based in Mumbai, that sells makeup, skincare, haircare and fragrance from 1,000+ brands.",
            )
        ]
        intelligence = CompanyIntelligence(
            company_name="Purplle",
            website="https://www.purplle.com",
            business_model="Beauty without Barriers",
            headquarters="Mumbai",
        )
        reviewed, findings, _ = review_intelligence(company, intelligence, [], documents)
        self.assertTrue(reviewed.business_model)
        self.assertIn("Purplle is an Indian online beauty store", reviewed.business_model or "")
        self.assertTrue(findings)

    def test_two_step_approval_requires_sales_lead_after_sdr(self) -> None:
        from fastapi.testclient import TestClient

        from app.jobs import create_job, update_job
        from app.main import app
        from app.schemas import OutreachDrafts, ResearchReport

        job = create_job("approval-test")
        report = ResearchReport(
            company=ResolvedCompany(
                name="Example",
                website="https://example.com",
                input_query="example",
                identity_source_url="https://example.com",
                india_relevance="India presence is supported by retrieved public sources.",
            ),
            intelligence=CompanyIntelligence(company_name="Example", website="https://example.com"),
            findings=[],
            sources=[],
            outreach_drafts=[
                OutreachDrafts(
                    email_subject="Draft",
                    email_body="Hello team.",
                    linkedin_message="Hello team.",
                    cold_call_script="Opener.",
                    audience="the team",
                    draft_id="team-discovery",
                )
            ],
        )
        update_job(job.job_id, status="completed", report=report)
        client = TestClient(app)
        blocked = client.post(
            f"/accounts/research/{job.job_id}/approve",
            params={"draft_id": "team-discovery", "role": "sales_lead"},
        )
        self.assertEqual(blocked.status_code, 409)
        sdr = client.post(
            f"/accounts/research/{job.job_id}/approve",
            params={"draft_id": "team-discovery", "role": "sdr"},
        )
        self.assertEqual(sdr.status_code, 200)
        self.assertEqual(sdr.json()["report"]["outreach_drafts"][0]["approval_status"], "sdr_reviewed")
        lead = client.post(
            f"/accounts/research/{job.job_id}/approve",
            params={"draft_id": "team-discovery", "role": "sales_lead"},
        )
        self.assertEqual(lead.status_code, 200)
        self.assertEqual(
            lead.json()["report"]["outreach_drafts"][0]["approval_status"],
            "approved_by_sales_lead",
        )

    def test_cache_round_trip_and_job_cancel(self) -> None:
        url = "https://example.com/qapitol-cache-test"
        write_cache(url, {"kind": "html", "html": "<html>cached</html>", "final_url": url})
        cached = read_cache(url)
        self.assertIsNotNone(cached)
        assert cached is not None
        self.assertEqual(cached.get("html"), "<html>cached</html>")
        self.assertEqual(cache_key(url), cache_key(url.rstrip("/") + "/"))

        job = create_job("cancel-test-company")
        cancelled = cancel_job(job.job_id)
        self.assertIsNotNone(cancelled)
        assert cancelled is not None
        self.assertEqual(cancelled.status, "cancelling")
        loaded = get_job(job.job_id)
        self.assertIsNotNone(loaded)
        assert loaded is not None
        self.assertEqual(loaded.status, "cancelling")


if __name__ == "__main__":
    unittest.main()
