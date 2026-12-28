import contextvars
import re
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from app.config import settings
from app.research.fetch import FetchError, fetch_html, hostname, normalize_url, utc_now
from app.research.gateway import fetch_page_for, search_news_for, search_web_for
from app.research.search import is_blocked_host
from app.runtime import raise_if_cancelled
from app.schemas import ResolvedCompany, SourceDocument


PRIORITY_HINTS = (
    "about",
    "company",
    "who-we-are",
    "leadership",
    "management",
    "team",
    "career",
    "job",
    "news",
    "press",
    "media",
    "investor",
    "technology",
    "digital",
    "innovation",
    "ai",
    "product",
    "solution",
    "contact",
    "service",
)

LOW_VALUE_PATHS = (
    "privacy",
    "cookie",
    "terms",
    "login",
    "signin",
    "personal-loan-in-",
    "product-terms",
    "calculator",
    "help-center",
)


def _link_score(url: str, anchor_text: str) -> int:
    haystack = f"{url} {anchor_text}".lower()
    if any(token in url.lower() for token in LOW_VALUE_PATHS):
        return 0
    score = 0
    for hint in PRIORITY_HINTS:
        if len(hint) <= 3:
            if re.search(rf"(?<![a-z]){re.escape(hint)}(?![a-z])", haystack):
                score += 1
        elif hint in haystack:
            score += 1
    return score


def _same_site(base: str, candidate: str) -> bool:
    return hostname(base) == hostname(candidate)


def discover_internal_links(base_url: str, html: str) -> list[str]:
    soup = BeautifulSoup(html, "html.parser")
    scored: list[tuple[int, str]] = []
    seen: set[str] = set()
    for anchor in soup.find_all("a", href=True):
        href = urljoin(base_url, anchor["href"])
        parsed = urlparse(href)
        if parsed.scheme not in {"http", "https"}:
            continue
        clean = parsed._replace(fragment="", query="").geturl()
        if clean in seen or not _same_site(base_url, clean):
            continue
        seen.add(clean)
        score = _link_score(clean, anchor.get_text(" ", strip=True))
        if score:
            scored.append((score, clean))
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [url for _, url in scored[: settings.max_internal_pages]]


def crawl_company_site(website: str) -> list[SourceDocument]:
    documents: list[SourceDocument] = []
    homepage = fetch_page_for("site_research", website, "company_website")
    documents.append(homepage)
    try:
        final_url, html = fetch_html(homepage.url)
    except FetchError:
        return documents

    links = discover_internal_links(final_url, html)[: max(0, settings.max_site_pages - 1)]

    def _fetch(link: str) -> SourceDocument | None:
        raise_if_cancelled()
        try:
            return fetch_page_for("site_research", link, "company_website")
        except FetchError:
            return None

    with ThreadPoolExecutor(max_workers=settings.research_concurrency) as pool:
        futures = [pool.submit(contextvars.copy_context().run, _fetch, link) for link in links]
        for future in futures:
            page = future.result()
            if page is not None:
                documents.append(page)
            if len(documents) >= settings.max_site_pages:
                break
    return documents


def _canonical(url: str) -> str:
    return url.strip().rstrip("/").lower()


def _append_unique(documents: list[SourceDocument], document: SourceDocument) -> None:
    key = _canonical(document.url)
    if any(_canonical(existing.url) == key for existing in documents):
        return
    documents.append(document)


def _news_document_from_result(result: dict) -> SourceDocument | None:
    title = (result.get("title") or "").strip()
    snippet = (result.get("snippet") or "").strip()
    url = (result.get("url") or "").strip()
    if not url or not title:
        return None
    snippet = BeautifulSoup(snippet, "html.parser").get_text(" ", strip=True)
    title = BeautifulSoup(title, "html.parser").get_text(" ", strip=True)
    text = f"{title}\n{snippet}".strip()
    if len(text) < 40:
        return None
    return SourceDocument(
        url=url,
        title=title,
        text=text,
        source_type="news",
        retrieved_at=utc_now(),
    )


def collect_public_mentions(company: ResolvedCompany) -> list[SourceDocument]:
    documents: list[SourceDocument] = []
    queries = [
        f"{company.name} company",
        f"{company.name} about",
        f"{company.name} news",
        f"{company.name} India",
        f"{company.name} products services",
    ]
    for query in queries:
        for result in search_web_for("site_research", query, must_match=company.name):
            url = result["url"]
            if is_blocked_host(url):
                continue
            try:
                page = fetch_page_for("site_research", normalize_url(url), "web_search")
            except (FetchError, ValueError):
                continue
            _append_unique(documents, page)
            if len(documents) >= settings.max_external_pages:
                return documents

    news_query = f"{company.name} India"
    news_added = 0
    for result in search_news_for("site_research", news_query, must_match=company.name):
        url = result["url"]
        if is_blocked_host(url):
            continue
        page = None
        if "news.google.com" not in url:
            try:
                page = fetch_page_for("site_research", normalize_url(url), "news")
            except (FetchError, ValueError):
                page = None
        if (
            page is None
            or len(page.text.strip()) < 80
            or page.title.strip().lower() == "google news"
            or "<a href" in page.text.lower()
            or "<font" in page.text.lower()
        ):
            page = _news_document_from_result(result)
        if page is None:
            continue
        _append_unique(documents, page)
        news_added += 1
        if news_added >= settings.max_news_pages:
            break
        time.sleep(settings.research_delay_seconds)
    return documents


def collect_research(company: ResolvedCompany) -> tuple[list[SourceDocument], list[str]]:
    limitations: list[str] = []
    documents: list[SourceDocument] = []
    try:
        documents.extend(crawl_company_site(company.website))
    except FetchError:
        limitations.append(f"Could not crawl the company website: {company.website}")

    mentions = collect_public_mentions(company)
    for document in mentions:
        _append_unique(documents, document)

    if not documents:
        limitations.append("No public pages could be retrieved for this company.")
    elif len(documents) < 3:
        limitations.append("Only a small number of public pages were retrieved.")
    return documents, limitations
