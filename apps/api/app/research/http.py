import httpx

from app.config import settings
from app.research.fetch import USER_AGENT


_client: httpx.Client | None = None


def shared_client() -> httpx.Client:
    global _client
    if _client is None or _client.is_closed:
        _client = httpx.Client(
            timeout=settings.research_timeout_seconds,
            follow_redirects=True,
            headers={"User-Agent": USER_AGENT},
            limits=httpx.Limits(
                max_connections=settings.research_concurrency,
                max_keepalive_connections=settings.research_concurrency,
            ),
        )
    return _client
