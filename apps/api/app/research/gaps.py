import time

from bs4 import BeautifulSoup

from app.config import settings
from app.research.fetch import FetchError, fetch_page, normalize_url, utc_now
from app.research.search import is_blocked_host, search_news, search_web
from app.schemas import ResolvedCompany, SourceDocument


def _clean(value: str) -> str:
    return BeautifulSoup(value or "", "html.parser").get_text(" ", strip=True)


def _snippet_document(result: dict, source_type: str) -> SourceDocument | None:
    title = _clean(result.get("title") or "")
    snippet = _clean(result.get("snippet") or "")
    url = (result.get("url") or "").strip()
    text = f"{title}\n{snippet}".strip()
    if not url or len(text) < 40:
        return None
    if "news.google.com" in url and len(snippet) < 40:
        return None
    return SourceDocument(
        url=url,
        title=title,
        text=text,
        source_type=source_type,
        retrieved_at=utc_now(),
    )


def _keyword_score(result: dict, keywords: tuple[str, ...]) -> int:
    haystack = f"{result.get('title') or ''} {result.get('snippet') or ''} {result.get('url') or ''}".lower()
    return sum(1 for keyword in keywords if keyword in haystack)


def collect_gap_sources(
    company: ResolvedCompany,
    queries: list[str],
    existing_urls: set[str],
    keywords: tuple[str, ...] = (),
) -> list[SourceDocument]:
    documents: list[SourceDocument] = []
    seen = {url.rstrip("/").lower() for url in existing_urls}
    ranked: list[tuple[int, str, dict]] = []
    for query in queries:
        for result in search_web(query, must_match=company.name):
            ranked.append((_keyword_score(result, keywords), "gap_search", result))
        for result in search_news(query, must_match=company.name):
            ranked.append((_keyword_score(result, keywords), "news", result))
    ranked.sort(key=lambda item: (-item[0], item[2].get("url") or ""))

    for _, source_type, result in ranked:
        url = (result.get("url") or "").strip()
        if not url or is_blocked_host(url):
            continue
        key = url.rstrip("/").lower()
        if key in seen:
            continue
        page = None
        if "news.google.com" not in url:
            try:
                page = fetch_page(normalize_url(url), source_type)
            except (FetchError, ValueError):
                page = None
        snippet_page = _snippet_document(result, source_type)
        if page is None or len(page.text.strip()) < 80:
            page = snippet_page
        elif snippet_page and keywords and _keyword_score(result, keywords) and not any(
            keyword in page.text.lower() for keyword in keywords
        ):
            page = snippet_page
        if page is None:
            continue
        seen.add(page.url.rstrip("/").lower())
        documents.append(page)
        if len(documents) >= settings.max_gap_pages:
            return documents
        time.sleep(settings.research_delay_seconds)
    return documents
