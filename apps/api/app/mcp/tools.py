from pydantic import BaseModel, Field

from app.knowledge import load_offerings, offering_by_id
from app.research.fetch import FetchError, fetch_page
from app.research.search import search_news, search_web


class SearchArgs(BaseModel):
    query: str = Field(min_length=2, max_length=300)
    must_match: str | None = None
    max_results: int | None = None


class FetchArgs(BaseModel):
    url: str = Field(min_length=8, max_length=2000)
    source_type: str = "web_search"


class OfferingArgs(BaseModel):
    offering_id: str


def search_web_tool(arguments: dict) -> dict:
    payload = SearchArgs.model_validate(arguments)
    results = search_web(payload.query, max_results=payload.max_results, must_match=payload.must_match)
    return {"results": results, "provider": "public_search", "limitations": []}


def search_news_tool(arguments: dict) -> dict:
    payload = SearchArgs.model_validate(arguments)
    results = search_news(payload.query, max_results=payload.max_results, must_match=payload.must_match)
    return {"results": results, "provider": "public_news", "limitations": []}


def fetch_public_page_tool(arguments: dict) -> dict:
    payload = FetchArgs.model_validate(arguments)
    try:
        document = fetch_page(payload.url, payload.source_type)
    except FetchError as exc:
        return {"error": str(exc), "document": None}
    return {"document": document.model_dump(), "provider": "public_fetch", "limitations": []}


def list_offerings_tool(arguments: dict | None = None) -> dict:
    return {
        "offerings": [
            {"id": item.get("id"), "name": item.get("name"), "version": item.get("version")}
            for item in load_offerings()
        ]
    }


def get_offering_details_tool(arguments: dict) -> dict:
    payload = OfferingArgs.model_validate(arguments)
    offering = offering_by_id(payload.offering_id)
    if offering is None:
        return {"error": "Unknown offering."}
    return {"offering": offering}


RESEARCH_TOOLS = {
    "search_web": search_web_tool,
    "search_news": search_news_tool,
    "fetch_public_page": fetch_public_page_tool,
}

KNOWLEDGE_TOOLS = {
    "list_offerings": list_offerings_tool,
    "get_offering_details": get_offering_details_tool,
}
