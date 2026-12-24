import re

from app.research.fetch import hostname
from app.research.search import query_tokens
from app.schemas import ResolvedCompany, SourceDocument


LOW_VALUE_PATHS = (
    "privacy",
    "terms",
    "cookie",
    "login",
    "signin",
    "product-terms",
    "personal-loan-in-",
    "calculator",
)

HIGH_VALUE_HINTS = (
    "about",
    "company",
    "career",
    "leadership",
    "news",
    "press",
    "media",
)

PREVIEW_HOSTS = (
    "vercel.app",
    "netlify.app",
    "github.io",
    "web.app",
    "herokuapp.com",
    "infinityfreeapp.com",
    "pages.dev",
)


def _is_preview_host(host: str) -> bool:
    return any(host == item or host.endswith("." + item) for item in PREVIEW_HOSTS)


def _is_unusable_page(document: SourceDocument) -> bool:
    text = document.text.strip().lower()
    return "requires javascript" in text and len(text) < 240


def _tokens(text: str) -> set[str]:
    return {token for token in re.split(r"\W+", text.lower()) if len(token) > 4}


def _same_company_host(company_host: str, document_host: str) -> bool:
    return document_host == company_host or document_host.endswith("." + company_host)


def filter_company_sources(
    company: ResolvedCompany, documents: list[SourceDocument]
) -> tuple[list[SourceDocument], list[SourceDocument]]:
    company_host = hostname(company.website)
    official = [
        document
        for document in documents
        if _same_company_host(company_host, hostname(document.url))
    ]
    official_text = " ".join(f"{document.title} {document.text[:2500]}" for document in official)
    distinctive = _tokens(official_text) - set(query_tokens(company.name))

    kept: list[SourceDocument] = []
    dropped: list[SourceDocument] = []
    for document in documents:
        document_host = hostname(document.url)
        haystack = f"{document.title} {document.text} {document.url}".lower()
        if document_host.startswith("stage") or document_host.startswith("stage2-"):
            dropped.append(document)
            continue
        if _is_preview_host(document_host) and not _same_company_host(company_host, document_host):
            dropped.append(document)
            continue
        if _is_unusable_page(document):
            dropped.append(document)
            continue
        if _same_company_host(company_host, document_host) or company_host in haystack:
            kept.append(document)
            continue
        if company.name.lower() not in haystack:
            dropped.append(document)
            continue
        document_slug = document_host.split(".")[0]
        official_slug = company_host.split(".")[0]
        if (
            company.name.lower() in document_slug
            and document_slug != official_slug
            and not _same_company_host(company_host, document_host)
            and company_host not in haystack
        ):
            dropped.append(document)
            continue
        if official and distinctive and len(distinctive.intersection(_tokens(haystack))) < 2:
            dropped.append(document)
            continue
        kept.append(document)
    return kept, dropped


def filter_gap_sources(
    company: ResolvedCompany, documents: list[SourceDocument]
) -> tuple[list[SourceDocument], list[SourceDocument]]:
    company_host = hostname(company.website)
    official_slug = company_host.split(".")[0]
    kept: list[SourceDocument] = []
    dropped: list[SourceDocument] = []
    for document in documents:
        document_host = hostname(document.url)
        haystack = f"{document.title} {document.text} {document.url}".lower()
        if document_host.startswith("stage") or document_host.startswith("stage2-"):
            dropped.append(document)
            continue
        if _is_preview_host(document_host) and not _same_company_host(company_host, document_host):
            dropped.append(document)
            continue
        if _is_unusable_page(document):
            dropped.append(document)
            continue
        if _same_company_host(company_host, document_host) or company_host in haystack:
            kept.append(document)
            continue
        if company.name.lower() not in haystack:
            dropped.append(document)
            continue
        document_slug = document_host.split(".")[0]
        if (
            company.name.lower() in document_slug
            and document_slug != official_slug
            and company_host not in haystack
        ):
            dropped.append(document)
            continue
        kept.append(document)
    return kept, dropped


def extraction_priority(document: SourceDocument) -> tuple[int, str]:
    url = document.url.lower()
    score = 0
    if document.source_type == "company_website":
        score += 50
    elif document.source_type == "news":
        score += 35
    elif document.source_type in {"wikidata", "gap_search"}:
        score += 40
    if any(hint in url for hint in HIGH_VALUE_HINTS):
        score += 25
    if url.rstrip("/").count("/") <= 3:
        score += 10
    if any(token in url for token in LOW_VALUE_PATHS):
        score -= 80
    if "personal-loan-in-" in url or "product-terms" in url:
        score -= 80
    return (-score, document.url)
