from functools import lru_cache
from pathlib import Path

import yaml

from app.config import settings


class KnowledgeError(RuntimeError):
    pass


def _schema() -> dict:
    path = Path(settings.knowledge_path) / "schemas" / "offering.schema.yaml"
    if not path.exists():
        raise KnowledgeError("Offering schema is missing.")
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def validate_offering(payload: dict, path: Path) -> dict:
    schema = _schema()
    missing = [field for field in schema.get("required", []) if not payload.get(field)]
    if missing:
        raise KnowledgeError(f"{path.name} is missing: {', '.join(missing)}")
    status = str(payload.get("status"))
    allowed = set(schema.get("allowed_status") or [])
    if allowed and status not in allowed:
        raise KnowledgeError(f"{path.name} has unsupported status: {status}")
    return payload


@lru_cache(maxsize=1)
def load_offerings() -> list[dict]:
    directory = Path(settings.knowledge_path) / "offerings"
    offerings: list[dict] = []
    if not directory.exists():
        return offerings
    for path in sorted(directory.glob("*.yaml")):
        payload = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        offerings.append(validate_offering(payload, path))
    return offerings


def knowledge_version() -> str:
    versions = {str(item.get("version")) for item in load_offerings() if item.get("version")}
    if len(versions) == 1:
        return next(iter(versions))
    return settings.knowledge_version


def offering_by_id(offering_id: str) -> dict | None:
    return next((item for item in load_offerings() if item.get("id") == offering_id), None)
