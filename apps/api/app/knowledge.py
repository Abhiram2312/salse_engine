from functools import lru_cache
from pathlib import Path

import yaml

from app.config import settings


@lru_cache(maxsize=1)
def load_offerings() -> list[dict]:
    directory = Path(settings.knowledge_path) / "offerings"
    offerings: list[dict] = []
    if not directory.exists():
        return offerings
    for path in sorted(directory.glob("*.yaml")):
        payload = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if payload.get("id") and payload.get("name"):
            offerings.append(payload)
    return offerings
