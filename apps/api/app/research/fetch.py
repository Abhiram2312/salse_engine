from datetime import datetime, timezone
from urllib.parse import urlparse, urlunparse

import httpx
import trafilatura
from bs4 import BeautifulSoup

from app.config import settings
from app.research.cache import read_cache, write_cache
from app.research.ssrf import SsrfError, assert_public_url
from app.schemas import SourceDocument


USER_AGENT = (
    "QapitolSDRResearch/0.1 (+internal research; public pages only)"
)


class FetchError(RuntimeError):
    pass


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def normalize_url(value: str) -> str:
    raw = value.strip()
    if not raw:
        raise FetchError("URL is empty.")
    if not raw.startswith(("http://", "https://")):
        raw = "https://" + raw
    parsed = urlparse(raw)
    if not parsed.netloc:
        raise FetchError(f"Could not parse URL: {value}")
    cleaned = parsed._replace(fragment="")
    return urlunparse(cleaned)


def hostname(url: str) -> str:
    return urlparse(url).netloc.lower().removeprefix("www.")


def fetch_html(url: str) -> tuple[str, str]:
    try:
        assert_public_url(url)
    except SsrfError as exc:
        raise FetchError(str(exc)) from exc
    cached = read_cache(url)
    if cached and cached.get("kind") == "html" and cached.get("html"):
        return str(cached.get("final_url") or url), str(cached["html"])
    try:
        with httpx.Client(
            timeout=settings.research_timeout_seconds,
            follow_redirects=True,
            headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml"},
        ) as client:
            response = client.get(url)
            response.raise_for_status()
            final_url = str(response.url)
            assert_public_url(final_url)
    except SsrfError as exc:
        raise FetchError(str(exc)) from exc
    except httpx.HTTPError as exc:
        raise FetchError(f"Failed to fetch {url}") from exc

    content_type = response.headers.get("content-type", "")
    if "html" not in content_type and "text/" not in content_type and content_type:
        raise FetchError(f"Unsupported content type for {url}: {content_type}")
    html = response.text
    write_cache(url, {"kind": "html", "final_url": final_url, "html": html})
    if final_url.rstrip("/") != url.rstrip("/"):
        write_cache(final_url, {"kind": "html", "final_url": final_url, "html": html})
    return final_url, html


def extract_text(html: str, url: str) -> tuple[str, str]:
    extracted = trafilatura.extract(html, url=url, include_comments=False, include_tables=True)
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    if extracted and extracted.strip():
        return title, extracted.strip()
    text = soup.get_text(" ", strip=True)
    return title, text[: settings.max_page_chars]


def fetch_json(url: str) -> dict:
    try:
        assert_public_url(url)
    except SsrfError as exc:
        raise FetchError(str(exc)) from exc
    cached = read_cache(url)
    if cached and cached.get("kind") == "json" and isinstance(cached.get("payload"), dict):
        return cached["payload"]
    try:
        with httpx.Client(
            timeout=settings.research_timeout_seconds,
            follow_redirects=True,
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
        ) as client:
            response = client.get(url)
            response.raise_for_status()
            assert_public_url(str(response.url))
            payload = response.json()
    except SsrfError as exc:
        raise FetchError(str(exc)) from exc
    except (httpx.HTTPError, ValueError) as exc:
        raise FetchError(f"Failed to fetch JSON from {url}") from exc
    write_cache(url, {"kind": "json", "payload": payload}, ttl_seconds=settings.cache_ttl_seconds)
    return payload


def fetch_page(url: str, source_type: str) -> SourceDocument:
    final_url, html = fetch_html(url)
    title, text = extract_text(html, final_url)
    if not text:
        raise FetchError(f"No readable text found at {final_url}")
    return SourceDocument(
        url=final_url,
        title=title,
        text=text[: settings.max_page_chars],
        source_type=source_type,
        retrieved_at=utc_now(),
    )
