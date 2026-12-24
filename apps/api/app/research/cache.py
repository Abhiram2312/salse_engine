import hashlib
import json
import time
from pathlib import Path

from app.config import settings


def _cache_dir() -> Path:
    path = settings.data_path / "cache"
    path.mkdir(parents=True, exist_ok=True)
    return path


def cache_key(url: str) -> str:
    return hashlib.sha256(url.strip().rstrip("/").lower().encode("utf-8")).hexdigest()


def read_cache(url: str) -> dict | None:
    path = _cache_dir() / f"{cache_key(url)}.json"
    if not path.exists():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    expires_at = float(payload.get("expires_at") or 0)
    if expires_at < time.time():
        return None
    return payload


def write_cache(url: str, payload: dict, ttl_seconds: int | None = None) -> None:
    ttl = ttl_seconds if ttl_seconds is not None else settings.cache_ttl_seconds
    record = {
        **payload,
        "url": url,
        "expires_at": time.time() + ttl,
    }
    target = _cache_dir() / f"{cache_key(url)}.json"
    temporary = target.with_suffix(".tmp")
    temporary.write_text(json.dumps(record), encoding="utf-8")
    temporary.replace(target)
