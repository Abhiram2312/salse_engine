"""Official MCP SDK server for approved Qapitol knowledge tools."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "apps" / "api"
sys.path.insert(0, str(ROOT))

from mcp.server.fastmcp import FastMCP

from app.mcp.tools import get_offering_details_tool, list_offerings_tool

mcp = FastMCP("qapitol-knowledge")


@mcp.tool()
def list_offerings() -> dict:
    """List the five versioned Qapitol offerings."""
    return list_offerings_tool()


@mcp.tool()
def get_offering_details(offering_id: str) -> dict:
    """Return one versioned offering record."""
    return get_offering_details_tool({"offering_id": offering_id})


if __name__ == "__main__":
    mcp.run()
