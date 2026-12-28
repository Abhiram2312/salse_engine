from app.config import settings
from app.mcp.registry import ToolPermissionError, allowed_tools


class McpUnavailable(RuntimeError):
    pass


_force_outage = False


def set_outage(enabled: bool) -> None:
    global _force_outage
    _force_outage = enabled


def _call_inprocess(tool: str, payload: dict) -> dict:
    from app.mcp.tools import KNOWLEDGE_TOOLS, RESEARCH_TOOLS

    handler = RESEARCH_TOOLS.get(tool) or KNOWLEDGE_TOOLS.get(tool)
    if handler is None:
        raise ToolPermissionError(f"Unknown tool: {tool}")
    return handler(payload)


def call_tool(agent: str, tool: str, arguments: dict | None = None) -> dict:
    if tool not in allowed_tools(agent):
        raise ToolPermissionError(f"{agent} is not allowed to call {tool}.")
    if _force_outage:
        raise McpUnavailable("MCP tool server is unavailable.")
    payload = arguments or {}
    if settings.mcp_transport == "stdio":
        try:
            from app.mcp.stdio import call_stdio_tool

            return call_stdio_tool(tool, payload)
        except Exception:
            return _call_inprocess(tool, payload)
    return _call_inprocess(tool, payload)
