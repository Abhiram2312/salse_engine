from app.mcp.client import McpUnavailable, call_tool
from app.research.fetch import FetchError, fetch_page
from app.research.search import search_news, search_web
from app.schemas import SourceDocument


def search_web_for(agent: str, query: str, max_results: int | None = None, must_match: str | None = None) -> list[dict]:
    try:
        payload = call_tool(
            agent,
            "search_web",
            {"query": query, "max_results": max_results, "must_match": must_match},
        )
        return list(payload.get("results") or [])
    except McpUnavailable:
        return search_web(query, max_results=max_results, must_match=must_match)


def search_news_for(agent: str, query: str, max_results: int | None = None, must_match: str | None = None) -> list[dict]:
    try:
        payload = call_tool(
            agent,
            "search_news",
            {"query": query, "max_results": max_results, "must_match": must_match},
        )
        return list(payload.get("results") or [])
    except McpUnavailable:
        return search_news(query, max_results=max_results, must_match=must_match)


def fetch_page_for(agent: str, url: str, source_type: str) -> SourceDocument:
    try:
        payload = call_tool(agent, "fetch_public_page", {"url": url, "source_type": source_type})
    except McpUnavailable:
        return fetch_page(url, source_type)
    if payload.get("error") or not payload.get("document"):
        raise FetchError(str(payload.get("error") or f"Failed to fetch {url}"))
    return SourceDocument.model_validate(payload["document"])
