import json
import unittest
from pathlib import Path

from app.facts import extract_source_facts
from app.identity import clean_company_name
from app.qualify import extract_stakeholders, qualify_offerings
from app.research.relevance import filter_company_sources, filter_gap_sources
from app.schemas import ResolvedCompany, SourceDocument


REPO_ROOT = Path(__file__).resolve().parents[3]


def _load_job_sources(job_id: str) -> tuple[ResolvedCompany, list[SourceDocument]]:
    payload = json.loads((REPO_ROOT / "data" / "jobs" / f"{job_id}.json").read_text(encoding="utf-8"))
    report = payload["report"]
    company = ResolvedCompany.model_validate(report["company"])
    documents = [SourceDocument.model_validate(item) for item in report["sources"]]
    return company, documents


class StoredJobFactTests(unittest.TestCase):
    def test_zype_sources_produce_usable_profile(self) -> None:
        company, documents = _load_job_sources("7e0715302c6f409ba6df3d470080edf5")
        intelligence, findings = extract_source_facts(company, documents)
        self.assertEqual(intelligence.industry, "Digital lending")
        self.assertTrue(intelligence.business_model)
        self.assertTrue(intelligence.products_services)
        self.assertTrue(findings)
        self.assertNotIn("Chennai", intelligence.indian_locations)
        self.assertNotIn("Jaipur", intelligence.indian_locations)
        self.assertNotIn("Mumbai", intelligence.indian_locations)

    def test_qapitol_sources_produce_products_and_india_location(self) -> None:
        company, documents = _load_job_sources("18748fdbe10548eab3c3c6c377ae5e1b")
        intelligence, findings = extract_source_facts(company, documents)
        self.assertTrue(intelligence.industry)
        self.assertTrue(intelligence.products_services)
        self.assertIn("Bengaluru", intelligence.indian_locations)
        self.assertTrue(findings)
        self.assertTrue(intelligence.ai_notes)

    def test_zype_news_yields_named_ceo_and_possible_fit_only_with_evidence(self) -> None:
        _, documents = _load_job_sources("7e0715302c6f409ba6df3d470080edf5")
        stakeholders = extract_stakeholders(documents)
        names = [item.name for item in stakeholders]
        self.assertIn("Yogi Sadana", names)
        offerings = qualify_offerings(documents)
        self.assertEqual(len(offerings), 5)
        voice = next(item for item in offerings if item.offering_id == "voice_ai")
        self.assertEqual(voice.fit, "insufficient_evidence")

    def test_url_query_uses_brand_not_page_title(self) -> None:
        name = clean_company_name(
            "AI Assurance: the control layer for enterprise AI",
            "https://qapitol.ai",
            "https://qapitol.ai",
        )
        self.assertEqual(name, "Qapitol")
        zype = clean_company_name(
            "Zype: Instant Personal Loan App - Loans up to ₹5 Lakh",
            "https://www.getzype.com",
            "https://www.getzype.com",
        )
        self.assertEqual(zype, "Zype")

    def test_unrelated_ai_pages_are_dropped(self) -> None:
        company = ResolvedCompany(
            name="Qapitol",
            website="https://qapitol.ai",
            input_query="https://qapitol.ai",
            identity_source_url="https://qapitol.ai",
            india_relevance="India presence is supported by retrieved public sources.",
        )
        official = SourceDocument(
            url="https://qapitol.ai/about",
            title="About Qapitol",
            text="Qapitol is the independent control layer for enterprise AI assurance.",
            source_type="company_website",
            retrieved_at="2026-12-23T07:41:08+00:00",
        )
        unrelated = SourceDocument(
            url="https://www.disseqt.ai/guides/assurance-layer",
            title="The AI Assurance Layer for Enterprise AI",
            text="Disseqt describes an AI assurance layer for enterprise systems and governance.",
            source_type="web_search",
            retrieved_at="2026-12-23T07:41:08+00:00",
        )
        kept, dropped = filter_company_sources(company, [official, unrelated])
        self.assertEqual([item.url for item in kept], [official.url])
        self.assertEqual([item.url for item in dropped], [unrelated.url])

    def test_preview_hosts_are_dropped_from_sources(self) -> None:
        company = ResolvedCompany(
            name="Purplle",
            website="https://www.purplle.com",
            input_query="purplle",
            identity_source_url="https://www.purplle.com",
            india_relevance="India presence is supported by retrieved public sources.",
        )
        official = SourceDocument(
            url="https://www.purplle.com/pr/about-us",
            title="About Purplle",
            text="Purplle is an Indian online beauty store based in Mumbai.",
            source_type="company_website",
            retrieved_at="2026-12-24T06:41:30+00:00",
        )
        preview = SourceDocument(
            url="https://purplle.infinityfreeapp.com",
            title="",
            text="This site requires Javascript to work, please enable Javascript in your browser or use a browser with Javascript support",
            source_type="web_search",
            retrieved_at="2026-12-24T06:41:31+00:00",
        )
        kept, dropped = filter_company_sources(company, [official, preview])
        self.assertEqual([item.url for item in kept], [official.url])
        self.assertEqual([item.url for item in dropped], [preview.url])
        gap_kept, gap_dropped = filter_gap_sources(company, [preview])
        self.assertEqual(gap_kept, [])
        self.assertEqual([item.url for item in gap_dropped], [preview.url])


if __name__ == "__main__":
    unittest.main()
