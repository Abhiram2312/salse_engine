import re

from app.schemas import CompanyIntelligence, Finding, ResolvedCompany, SourceDocument


DOING_VERBS = (
    " is a ",
    " is an ",
    " is the ",
    " sells ",
    " provides ",
    " builds ",
    " offers ",
    " helps ",
    " operates ",
    " develops ",
)
SLOGAN_HINTS = ("makes it", "visible, measurable", "without barriers")
DIRECTORY_HINTS = (
    "it services and it consulting",
    "located in in with",
    "company located in",
)


def _normalize(value: str) -> str:
    return " ".join(value.lower().split())


def _sentences(document: SourceDocument) -> list[str]:
    text = f"{document.title}. {document.text}"
    parts = re.split(r"(?<=[.!?])\s+|\n+", text)
    cleaned: list[str] = []
    for part in parts:
        sentence = " ".join(part.split())
        if 40 <= len(sentence) <= 280:
            cleaned.append(sentence)
    return cleaned


def _source_blob(documents: list[SourceDocument]) -> str:
    return _normalize(" ".join(f"{document.title} {document.text}" for document in documents))


def _supported(value: str | None, documents: list[SourceDocument]) -> bool:
    if not value:
        return True
    blob = _source_blob(documents)
    compact = re.sub(r"[^\w+]+", "", value.lower())
    if value.lower() in blob:
        return True
    return bool(compact) and compact in re.sub(r"[^\w+]+", "", blob)


def _best_business_sentence(company: ResolvedCompany, documents: list[SourceDocument]) -> str | None:
    ranked = sorted(
        documents,
        key=lambda document: (
            0 if "about" in document.url.lower() or "profile" in document.url.lower() else 1,
            0 if document.source_type == "company_website" else 1,
        ),
    )
    name = company.name.lower()
    fallback = None
    for document in ranked:
        for sentence in _sentences(document):
            lowered = f" {sentence.lower()} "
            if name not in sentence.lower():
                continue
            if any(hint in sentence.lower() for hint in SLOGAN_HINTS + DIRECTORY_HINTS):
                fallback = fallback or sentence
                continue
            if any(verb in lowered for verb in DOING_VERBS):
                return sentence
            fallback = fallback or sentence
    return fallback


def _sentence_notes(
    documents: list[SourceDocument],
    topics: tuple[str, ...],
    limit: int = 4,
) -> list[str]:
    notes: list[str] = []
    for document in documents:
        for sentence in _sentences(document):
            lowered = sentence.lower()
            if any(topic in lowered for topic in topics) and sentence not in notes:
                notes.append(sentence)
            if len(notes) >= limit:
                return notes
    return notes


def _finding_supported(finding: Finding, documents: list[SourceDocument]) -> bool:
    evidence = _normalize(finding.evidence)
    if len(evidence) < 12:
        return False
    for document in documents:
        if document.url.rstrip("/") != finding.source_url.rstrip("/"):
            continue
        haystack = _normalize(f"{document.title} {document.text}")
        if evidence[:80] in haystack or evidence in haystack:
            return True
    blob = _source_blob(documents)
    return evidence[:80] in blob


def review_intelligence(
    company: ResolvedCompany,
    intelligence: CompanyIntelligence,
    findings: list[Finding],
    documents: list[SourceDocument],
) -> tuple[CompanyIntelligence, list[Finding], list[str]]:
    limitations: list[str] = []
    reviewed = intelligence.model_copy()

    better_model = _best_business_sentence(company, documents)
    if better_model:
        reviewed.business_model = better_model
    elif reviewed.business_model and not _supported(reviewed.business_model[:40], documents):
        reviewed.business_model = None
        limitations.append("The business description could not be confirmed from the retrieved sources.")

    if reviewed.headquarters and not _supported(reviewed.headquarters, documents):
        reviewed.headquarters = None
        limitations.append("Headquarters was not confirmed after checking the retrieved sources.")
    if reviewed.employee_strength and not _supported(reviewed.employee_strength, documents):
        reviewed.employee_strength = None
        limitations.append("Employee strength was not confirmed after checking the retrieved sources.")

    reviewed.technology_notes = _sentence_notes(
        documents,
        ("software", "platform", "cloud", "api", "data", "digital", "infrastructure", "system"),
    )
    reviewed.ai_notes = _sentence_notes(
        documents,
        ("artificial intelligence", "machine learning", "generative", "model", "assistant", "automation"),
    )

    kept_findings = [finding for finding in findings if _finding_supported(finding, documents)]
    if reviewed.business_model:
        kept_findings.insert(
            0,
            Finding(
                claim=reviewed.business_model,
                category="profile",
                source_url=next(
                    (
                        document.url
                        for document in documents
                        if reviewed.business_model[:40].lower() in f"{document.title} {document.text}".lower()
                    ),
                    documents[0].url if documents else company.website,
                ),
                evidence=reviewed.business_model,
                confidence="high",
                kind="fact",
            ),
        )

    unique: list[Finding] = []
    seen: set[str] = set()
    for finding in kept_findings:
        key = finding.claim.lower()
        if key in seen:
            continue
        seen.add(key)
        unique.append(finding)
    return reviewed, unique[:10], limitations
