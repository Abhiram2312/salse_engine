import re
import xml.etree.ElementTree as ET
from urllib.parse import parse_qs, quote_plus, unquote, urlparse

import httpx
from bs4 import BeautifulSoup

from app.config import settings
from app.research.fetch import USER_AGENT, hostname
from app.runtime import consume_search


BLOCKED_HOSTS = {
    "linkedin.com",
    "facebook.com",
    "instagram.com",
    "twitter.com",
    "x.com",
    "youtube.com",
    "tiktok.com",
}

STOP_TOKENS = {
    "the",
    "and",
    "for",
    "india",
    "official",
    "website",
    "company",
    "limited",
    "ltd",
    "pvt",
    "private",
    "plc",
    "inc",
    "corp",
}


def query_tokens(query: str) -> list[str]:
    tokens = []
    for token in re.split(r"\W+", query.lower()):
        if len(token) > 2 and token not in STOP_TOKENS:
            tokens.append(token)
    return tokens


def result_matches_query(result: dict, query: str) -> bool:
    tokens = query_tokens(query)
    if not tokens:
        return False
    haystack = " ".join(
        [
            result.get("title") or "",
            result.get("snippet") or "",
            result.get("url") or "",
        ]
    ).lower()
    distinctive = tokens[0]
    if distinctive not in haystack:
        return False
    if len(tokens) == 1:
        return True
    return sum(1 for token in tokens if token in haystack) >= 1 and distinctive in haystack


def _ddgs_client():
    try:
        from ddgs import DDGS
    except ImportError as exc:
        raise RuntimeError("The ddgs package is not installed.") from exc
    return DDGS()


def _clean_result(title: str, url: str, snippet: str, date: str | None = None) -> dict | None:
    if not url:
        return None
    return {
        "title": title or "",
        "url": url,
        "snippet": snippet or "",
        "date": date,
    }


def _filter_results(results: list[dict], must_match: str | None) -> list[dict]:
    if not must_match:
        return results
    return [item for item in results if result_matches_query(item, must_match)]


def _search_ddgs(query: str, max_results: int) -> list[dict]:
    try:
        with _ddgs_client() as client:
            raw = list(client.text(query, max_results=max_results))
    except Exception:
        return []
    cleaned: list[dict] = []
    for item in raw:
        result = _clean_result(
            item.get("title") or "",
            item.get("href") or item.get("url") or "",
            item.get("body") or item.get("snippet") or "",
        )
        if result:
            cleaned.append(result)
    return cleaned


def _unwrap_ddg_url(url: str) -> str:
    parsed = urlparse(url)
    if "duckduckgo.com" in parsed.netloc and parsed.path.startswith("/l/"):
        target = parse_qs(parsed.query).get("uddg", [""])[0]
        if target:
            return unquote(target)
    return url


def _search_ddg_html(query: str, max_results: int) -> list[dict]:
    url = f"https://html.duckduckgo.com/html/?q={quote_plus(query)}"
    try:
        with httpx.Client(
            timeout=settings.research_timeout_seconds,
            follow_redirects=True,
            headers={"User-Agent": USER_AGENT},
        ) as client:
            response = client.get(url)
            response.raise_for_status()
    except httpx.HTTPError:
        return []

    soup = BeautifulSoup(response.text, "html.parser")
    cleaned: list[dict] = []
    for anchor in soup.select("a.result__a"):
        href = _unwrap_ddg_url(anchor.get("href") or "")
        snippet_node = anchor.find_parent("div", class_="result")
        snippet = ""
        if snippet_node:
            snippet_el = snippet_node.select_one(".result__snippet")
            snippet = snippet_el.get_text(" ", strip=True) if snippet_el else ""
        result = _clean_result(anchor.get_text(" ", strip=True), href, snippet)
        if result:
            cleaned.append(result)
        if len(cleaned) >= max_results:
            break
    return cleaned


def search_web(
    query: str, max_results: int | None = None, must_match: str | None = None
) -> list[dict]:
    consume_search()
    limit = max_results or settings.search_results_per_query
    results = _filter_results(_search_ddgs(query, limit), must_match)
    if results:
        return results[:limit]
    return _filter_results(_search_ddg_html(query, limit), must_match)[:limit]


def _search_ddgs_news(query: str, max_results: int) -> list[dict]:
    try:
        with _ddgs_client() as client:
            raw = list(client.news(query, max_results=max_results))
    except Exception:
        return []
    cleaned: list[dict] = []
    for item in raw:
        result = _clean_result(
            item.get("title") or "",
            item.get("url") or item.get("href") or "",
            item.get("body") or item.get("excerpt") or "",
            item.get("date"),
        )
        if result:
            cleaned.append(result)
    return cleaned


def search_google_news_rss(query: str, max_results: int | None = None) -> list[dict]:
    limit = max_results or settings.search_results_per_query
    url = (
        "https://news.google.com/rss/search?"
        f"q={quote_plus(query)}&hl=en-IN&gl=IN&ceid=IN:en"
    )
    try:
        with httpx.Client(
            timeout=settings.research_timeout_seconds,
            follow_redirects=True,
            headers={"User-Agent": USER_AGENT},
        ) as client:
            response = client.get(url)
            response.raise_for_status()
    except httpx.HTTPError:
        return []

    cleaned: list[dict] = []
    try:
        root = ET.fromstring(response.text)
    except ET.ParseError:
        return []
    for item in root.findall("./channel/item"):
        result = _clean_result(
            (item.findtext("title") or "").strip(),
            (item.findtext("link") or "").strip(),
            (item.findtext("description") or "").strip(),
            (item.findtext("pubDate") or "").strip() or None,
        )
        if result:
            cleaned.append(result)
        if len(cleaned) >= limit:
            break
    return cleaned


def search_news(
    query: str, max_results: int | None = None, must_match: str | None = None
) -> list[dict]:
    consume_search()
    limit = max_results or settings.search_results_per_query
    results = _filter_results(_search_ddgs_news(query, limit), must_match)
    if results:
        return results[:limit]
    return _filter_results(search_google_news_rss(query, limit), must_match)[:limit]


def is_blocked_host(url: str) -> bool:
    host = hostname(url)
    return any(host == blocked or host.endswith("." + blocked) for blocked in BLOCKED_HOSTS)


def looks_like_company_site(url: str) -> bool:
    if is_blocked_host(url):
        return False
    host = hostname(url)
    path = urlparse(url).path.lower()
    blocked_paths = ("/wiki/", "/search", "/login")
    if any(token in path for token in blocked_paths):
        return False
    aggregator_hosts = {
        "wikipedia.org",
        "wikidata.org",
        "crunchbase.com",
        "bloomberg.com",
        "reuters.com",
        "zaubacorp.com",
        "tofler.in",
        "ambitionbox.com",
        "glassdoor.com",
        "indeed.com",
        "naukri.com",
        "justdial.com",
    }
    return not any(host == item or host.endswith("." + item) for item in aggregator_hosts)
