import contextvars
from concurrent.futures import ThreadPoolExecutor

from bs4 import BeautifulSoup

from app.config import settings
from app.research.fetch import FetchError, normalize_url, utc_now
from app.research.gateway import fetch_page_for, search_news_for, search_web_for
from app.research.search import is_blocked_host
from app.runtime import raise_if_cancelled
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
    agent: str = "industry",
) -> list[SourceDocument]:
    documents: list[SourceDocument] = []
    seen = {url.rstrip("/").lower() for url in existing_urls}
    ranked: list[tuple[int, str, dict]] = []
    for query in queries:
        for result in search_web_for(agent, query, must_match=company.name):
            ranked.append((_keyword_score(result, keywords), "gap_search", result))
        for result in search_news_for(agent, query, must_match=company.name):
            ranked.append((_keyword_score(result, keywords), "news", result))
    ranked.sort(key=lambda item: (-item[0], item[2].get("url") or ""))

    pending: list[tuple[str, str, dict]] = []
    for _, source_type, result in ranked:
        url = (result.get("url") or "").strip()
        if not url or is_blocked_host(url):
            continue
        key = url.rstrip("/").lower()
        if key in seen:
            continue
        seen.add(key)
        pending.append((source_type, url, result))
        if len(pending) >= settings.max_gap_pages:
            break

    def _resolve(item: tuple[str, str, dict]) -> SourceDocument | None:
        source_type, url, result = item
        raise_if_cancelled()
        page = None
        if "news.google.com" not in url:
            try:
                page = fetch_page_for(agent, normalize_url(url), source_type)
            except (FetchError, ValueError):
                page = None
        snippet_page = _snippet_document(result, source_type)
        if page is None or len(page.text.strip()) < 80:
            page = snippet_page
        elif snippet_page and keywords and _keyword_score(result, keywords) and not any(
            keyword in page.text.lower() for keyword in keywords
        ):
            page = snippet_page
        return page

    with ThreadPoolExecutor(max_workers=settings.research_concurrency) as pool:
        futures = [pool.submit(contextvars.copy_context().run, _resolve, item) for item in pending]
        for future in futures:
            page = future.result()
            if page is not None:
                documents.append(page)
    return documents
