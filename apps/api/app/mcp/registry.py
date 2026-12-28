AGENT_TOOLS = {
    "identity": {"search_web", "fetch_public_page"},
    "site_research": {"search_web", "search_news", "fetch_public_page"},
    "industry": {"search_web", "search_news", "fetch_public_page"},
    "headcount": {"search_web", "search_news", "fetch_public_page"},
    "qualification": {"search_web", "search_news", "fetch_public_page", "get_offering_details", "list_offerings"},
    "review": {"list_offerings"},
}


class ToolPermissionError(RuntimeError):
    pass


def allowed_tools(agent: str) -> set[str]:
    return set(AGENT_TOOLS.get(agent, set()))


def invoke(agent: str, tool: str, **kwargs):
    from app.mcp.client import call_tool

    result = call_tool(agent, tool, kwargs)
    if tool == "list_offerings":
        return result.get("offerings") or []
    if tool == "get_offering_details":
        return result.get("offering")
    if tool in {"search_web", "search_news"}:
        return result.get("results") or []
    if tool == "fetch_public_page":
        return result.get("document")
    return result
