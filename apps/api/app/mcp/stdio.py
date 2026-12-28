import asyncio
import json
import os
import sys
import threading
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from app.config import REPO_ROOT, settings


class StdioMcpError(RuntimeError):
    pass


def _server_script(tool: str) -> str:
    if tool in {"search_web", "search_news", "fetch_public_page"}:
        return str(REPO_ROOT / "mcp_servers" / "research" / "server.py")
    return str(REPO_ROOT / "mcp_servers" / "qapitol_knowledge" / "server.py")


def _server_env() -> dict[str, str]:
    env = {
        "PYTHONPATH": str(REPO_ROOT / "apps" / "api"),
        "DATA_DIR": str(settings.data_path),
        "KNOWLEDGE_DIR": str(settings.knowledge_path),
    }
    for key in ("PATH", "HOME", "LANG", "LC_ALL", "SYSTEMROOT", "WINDIR"):
        value = os.environ.get(key)
        if value:
            env[key] = value
    return env


def _payload_from_result(result: Any) -> dict:
    structured = getattr(result, "structuredContent", None) or getattr(result, "structured_content", None)
    if isinstance(structured, dict):
        if "result" in structured and isinstance(structured["result"], dict) and len(structured) == 1:
            return structured["result"]
        return structured
    content = getattr(result, "content", None) or []
    if content:
        text = getattr(content[0], "text", None)
        if text:
            parsed = json.loads(text)
            if isinstance(parsed, dict):
                return parsed
    raise StdioMcpError("MCP tool returned no structured result.")


class OfficialStdioClient:
    def __init__(self) -> None:
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._loop.run_forever, daemon=True, name="mcp-stdio")
        self._thread.start()
        self._sessions: dict[str, tuple[Any, ClientSession]] = {}
        self._lock = threading.Lock()

    def call(self, tool: str, arguments: dict) -> dict:
        future = asyncio.run_coroutine_threadsafe(self._call(tool, arguments), self._loop)
        return future.result(timeout=max(settings.research_timeout_seconds + 30, 60))

    async def _session_for(self, tool: str) -> ClientSession:
        name = "research" if tool in {"search_web", "search_news", "fetch_public_page"} else "knowledge"
        if name in self._sessions:
            return self._sessions[name][1]
        params = StdioServerParameters(
            command=sys.executable,
            args=[_server_script(tool)],
            env=_server_env(),
            cwd=str(REPO_ROOT),
        )
        transport = stdio_client(params)
        read, write = await transport.__aenter__()
        session = ClientSession(read, write)
        await session.__aenter__()
        await session.initialize()
        self._sessions[name] = (transport, session)
        return session

    async def _call(self, tool: str, arguments: dict) -> dict:
        session = await self._session_for(tool)
        result = await session.call_tool(tool, arguments)
        if getattr(result, "isError", False) or getattr(result, "is_error", False):
            raise StdioMcpError(f"MCP tool {tool} failed.")
        return _payload_from_result(result)


_client: OfficialStdioClient | None = None
_client_lock = threading.Lock()


def call_stdio_tool(tool: str, arguments: dict) -> dict:
    global _client
    with _client_lock:
        if _client is None:
            _client = OfficialStdioClient()
        client = _client
    return client.call(tool, arguments)
