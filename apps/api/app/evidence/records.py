import hashlib
from urllib.parse import urlparse, urlunparse

from app.schemas import Finding, SourceDocument


AUTHORITY = {
    "company_website": "official_website",
    "news": "reputable_news",
    "web_search": "search_or_third_party",
    "wikidata": "public_database",
}


def canonical_url(url: str) -> str:
    parsed = urlparse(url.strip())
    host = parsed.netloc.lower().removeprefix("www.")
    path = parsed.path.rstrip("/") or "/"
    cleaned = parsed._replace(netloc=host, path=path, query="", fragment="")
    return urlunparse(cleaned)


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def source_id_for(url: str, text: str) -> str:
    return hashlib.sha256(f"{canonical_url(url)}|{content_hash(text)}".encode("utf-8")).hexdigest()[:16]


def stamp_sources(documents: list[SourceDocument]) -> list[SourceDocument]:
    stamped: list[SourceDocument] = []
    for document in documents:
        stamped.append(
            document.model_copy(
                update={
                    "source_id": document.source_id or source_id_for(document.url, document.text),
                    "canonical_url": document.canonical_url or canonical_url(document.url),
                    "content_hash": document.content_hash or content_hash(document.text),
                    "authority": document.authority or AUTHORITY.get(document.source_type, "other"),
                }
            )
        )
    return stamped


def stamp_findings(findings: list[Finding], documents: list[SourceDocument]) -> list[Finding]:
    by_url = {document.url.rstrip("/").lower(): document for document in documents}
    stamped: list[Finding] = []
    for finding in findings:
        source = by_url.get(finding.source_url.rstrip("/").lower())
        classification = "inference" if finding.kind == "inference" else "reported_fact"
        if source and source.source_type == "company_website" and finding.kind == "fact":
            classification = "verified_fact"
        evidence_id = finding.evidence_id or hashlib.sha256(
            f"{finding.claim}|{finding.source_url}|{finding.evidence}".encode("utf-8")
        ).hexdigest()[:16]
        stamped.append(
            finding.model_copy(
                update={
                    "evidence_id": evidence_id,
                    "source_id": finding.source_id or (source.source_id if source else None),
                    "classification": finding.classification or classification,
                    "validation_status": finding.validation_status or "source_backed",
                }
            )
        )
    return stamped
