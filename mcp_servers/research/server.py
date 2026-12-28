"""Official MCP SDK server for approved public research tools."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "apps" / "api"
sys.path.insert(0, str(ROOT))

from mcp.server.fastmcp import FastMCP

from app.mcp.tools import fetch_public_page_tool, search_news_tool, search_web_tool

mcp = FastMCP("qapitol-research")


@mcp.tool()
def search_web(query: str, max_results: int | None = None, must_match: str | None = None) -> dict:
    """Search public web pages for a company query."""
    return search_web_tool({"query": query, "max_results": max_results, "must_match": must_match})


@mcp.tool()
def search_news(query: str, max_results: int | None = None, must_match: str | None = None) -> dict:
    """Search public news for a company query."""
    return search_news_tool({"query": query, "max_results": max_results, "must_match": must_match})


@mcp.tool()
def fetch_public_page(url: str, source_type: str = "web_search") -> dict:
    """Fetch one public HTTP(S) page."""
    return fetch_public_page_tool({"url": url, "source_type": source_type})


if __name__ == "__main__":
    mcp.run()
