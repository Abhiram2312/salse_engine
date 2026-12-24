import unittest
from unittest.mock import patch

import httpx

from app.intelligence import _source_pack, _usable_documents, extract_intelligence
from app.llm import LlmError, chat_json
from app.research.relevance import filter_company_sources
from app.schemas import ResolvedCompany, SourceDocument


def _doc(url: str, title: str, text: str, source_type: str = "company_website") -> SourceDocument:
    return SourceDocument(
        url=url,
        title=title,
        text=text,
        source_type=source_type,
        retrieved_at="2026-12-23T07:24:15+00:00",
    )


class LlmErrorTests(unittest.TestCase):
    def test_timeout_is_reported_as_timeout(self) -> None:
        with patch("app.llm.httpx.Client") as client_cls:
            client = client_cls.return_value.__enter__.return_value
            client.post.side_effect = httpx.TimeoutException("timed out")
            with self.assertRaises(LlmError) as raised:
                chat_json("system", "user")
        self.assertIn("timed out", str(raised.exception).lower())
        self.assertNotIn("Could not reach", str(raised.exception))

    def test_malformed_json_is_an_llm_error(self) -> None:
        with patch("app.llm.httpx.Client") as client_cls:
            client = client_cls.return_value.__enter__.return_value
            response = client.post.return_value
            response.json.return_value = {
                "choices": [{"message": {"content": '{"intelligence": {"industry": "Digital lending"} "findings": []}'}}]
            }
            with self.assertRaises(LlmError) as raised:
                chat_json("system", "user")
        self.assertIn("json", str(raised.exception).lower())


class SourceFilterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.company = ResolvedCompany(
            name="Zype",
            website="https://www.getzype.com",
            input_query="zype",
            identity_source_url="https://www.getzype.com",
            india_relevance="India presence is supported by retrieved public sources.",
        )
        self.official = _doc(
            "https://www.getzype.com/about-us/",
            "About Zype",
            "Zype is a digital lending platform for salaried people in India. Loans are disbursed by RBI-registered NBFCs.",
        )

    def test_drops_unrelated_same_name_company(self) -> None:
        video = _doc(
            "https://www.zype.com/",
            "Zype video platform",
            "Zype runs live, linear and on-demand video for broadcasters and streaming networks.",
            "web_search",
        )
        kept, dropped = filter_company_sources(self.company, [self.official, video])
        self.assertEqual([item.url for item in kept], [self.official.url])
        self.assertEqual([item.url for item in dropped], [video.url])

        video_ai = _doc(
            "https://www.zype.com/platform/ai-automation",
            "Zype AI Automation",
            "Zype uses AI automation and open APIs for live linear and on-demand video workflows.",
            "web_search",
        )
        kept, dropped = filter_company_sources(self.company, [self.official, video_ai])
        self.assertEqual([item.url for item in kept], [self.official.url])
        self.assertEqual([item.url for item in dropped], [video_ai.url])

    def test_keeps_news_about_confirmed_lender(self) -> None:
        news = _doc(
            "https://cxotoday.com/media-coverage/digital-lending-startup-zype/",
            "Digital Lending Startup Zype Targets Tier II markets",
            "Zype is a digital lending startup offering unsecured credit to salaried individuals in India.",
            "news",
        )
        kept, dropped = filter_company_sources(self.company, [self.official, news])
        self.assertIn(news.url, [item.url for item in kept])
        self.assertEqual(dropped, [])


class ExtractionPackTests(unittest.TestCase):
    def test_extraction_uses_limited_high_value_sources(self) -> None:
        documents = [
            _doc("https://www.getzype.com", "Home", "Personal loan app for salaried people in India. " * 20),
            _doc("https://www.getzype.com/about-us/", "About", "About the digital lending company in India. " * 20),
            _doc("https://www.getzype.com/job-openings/", "Careers", "Open roles at the lending company in India. " * 20),
            _doc(
                "https://www.getzype.com/personal-loan-in-chennai/",
                "Chennai",
                "Personal loan guide for Chennai borrowers and EMI examples. " * 20,
            ),
            _doc(
                "https://www.getzype.com/personal-loan-in-mumbai/",
                "Mumbai",
                "Personal loan guide for Mumbai borrowers and EMI examples. " * 20,
            ),
            _doc(
                "https://www.getzype.com/product-terms/",
                "Terms",
                "Product terms for the loan facility and late payment charges. " * 20,
            ),
            _doc(
                "https://cxotoday.com/zype-lending",
                "News",
                "Digital lending startup Zype expands in India with NBFC partners. " * 20,
                "news",
            ),
        ]
        usable = _usable_documents(documents)
        self.assertLessEqual(len(usable), 6)
        packed = _source_pack(usable)
        self.assertIn("https://www.getzype.com/about-us/", packed)
        self.assertNotIn("product-terms", packed)
        self.assertLessEqual(len(packed), 6000)

    def test_failed_extraction_is_not_marked_successful(self) -> None:
        company = ResolvedCompany(
            name="Zype",
            website="https://www.getzype.com",
            input_query="zype",
            identity_source_url="https://www.getzype.com",
            india_relevance="India presence is supported by retrieved public sources.",
        )
        documents = [
            _doc(
                "https://www.getzype.com/about-us/",
                "About Zype",
                "Zype is a digital lending platform for salaried people in India with instant personal loans.",
            )
        ]
        with patch("app.intelligence.chat_json", side_effect=LlmError("Local LLM timed out after 180 seconds.")):
            intelligence, findings, limitations, extraction_ok = extract_intelligence(company, documents)
        self.assertTrue(extraction_ok)
        self.assertTrue(findings)
        self.assertEqual(intelligence.industry, "Digital lending")
        self.assertTrue(any("timed out" in item.lower() for item in limitations))


if __name__ == "__main__":
    unittest.main()
