import re

from app.knowledge import load_offerings
from app.schemas import (
    CompanyIntelligence,
    Finding,
    OfferingFit,
    ResolvedCompany,
    SourceDocument,
    Stakeholder,
    StadiumPitch,
)


SIGNAL_PHRASES = {
    "sdm": (
        "test data",
        "data masking",
        "synthetic data",
        "qa environment",
        "regression testing",
        "test automation",
        "sensitive production data",
    ),
    "ai_evaluation": (
        "llm",
        "generative ai",
        "genai",
        "copilot",
        "ai agent",
        "ai evaluation",
        "model evaluation",
        "ai in production",
        "machine learning",
    ),
    "voice_ai": (
        "voicebot",
        "voice ai",
        "speech-to-text",
        "text-to-speech",
        "ai calling",
        "voice-based",
        "voice agent",
    ),
    "ai_compliance": (
        "eu ai act",
        "dpdp",
        "ai governance",
        "responsible ai",
        "ai risk",
        "audit-ready",
        "ai compliance",
    ),
    "devrev_computer": (
        "service desk",
        "contact centre",
        "contact center",
        "support operations",
        "itsm",
        "knowledge silo",
        "enterprise search",
        "it service management",
    ),
}

NAME_TOKEN = r"(?:(?!CEO|CTO|CFO|COO)[A-Z]{2,3}|[A-Z][a-z]+|[A-Z]\.)"
PERSON_NAME = rf"{NAME_TOKEN}(?:\s+{NAME_TOKEN}){{1,4}}"
TITLE = (
    r"(?:Co-?[Ff]ounder(?:\s*(?:&|and|,)\s*(?:CEO|CTO|COO|CFO))?"
    r"|Founder(?:\s*(?:&|and)\s*CEO)?"
    r"|Chief Executive Officer|Chief Technology Officer|Chief Operating Officer|Chief Financial Officer"
    r"|Managing Director|CEO|CTO|CFO|COO)"
)
BLOCKED_NAME_TOKENS = {
    "team",
    "history",
    "status",
    "current",
    "loading",
    "title",
    "name",
    "work",
    "leadership",
    "company",
    "private",
    "limited",
    "india",
    "services",
    "management",
    "executive",
    "board",
    "directors",
    "ceo",
    "cto",
    "cfo",
    "coo",
    "founder",
    "cofounder",
}

STAKEHOLDER_PATTERNS = (
    re.compile(rf"(?:current\s+)?({TITLE})\s+(?:is\s+)?({PERSON_NAME})"),
    re.compile(rf"({PERSON_NAME}),\s+({TITLE})"),
    re.compile(rf"({PERSON_NAME})\s*[|,]\s*({TITLE})"),
    re.compile(rf"({PERSON_NAME})\s+({TITLE})"),
    re.compile(rf"led by ({TITLE})\s+({PERSON_NAME})", re.IGNORECASE),
    re.compile(rf"founded in \d{{4}} by ({PERSON_NAME})(?: and ({PERSON_NAME}))?"),
)


def _clean_person_name(name: str, company_name: str = "") -> str | None:
    cleaned = " ".join(name.split()).strip(" ,.|")
    tokens = cleaned.split()
    if len(tokens) < 2 or len(tokens) > 5:
        return None
    lowered = cleaned.lower()
    if company_name and company_name.lower() in lowered:
        return None
    if any(token.lower().strip(".") in BLOCKED_NAME_TOKENS for token in tokens):
        return None
    return cleaned


def _offering_phrases(offering: dict) -> tuple[str, ...]:
    offering_id = str(offering.get("id"))
    phrases = [phrase.lower() for phrase in SIGNAL_PHRASES.get(offering_id, ())]
    for signal in offering.get("buying_signals") or []:
        value = str(signal).strip().lower()
        if value and value not in phrases:
            phrases.append(value)
    return tuple(phrases)


def _snippet_around(text: str, index: int, phrase_len: int) -> str:
    start = max(0, index - 80)
    end = min(len(text), index + phrase_len + 100)
    if start > 0:
        space = text.find(" ", start)
        if 0 <= space < index:
            start = space + 1
    if end < len(text):
        space = text.rfind(" ", index + phrase_len, end)
        if space > index:
            end = space
    snippet = " ".join(text[start:end].split())
    if len(snippet) > 240:
        snippet = snippet[:240].rsplit(" ", 1)[0]
    return snippet


def _evidence_hits(documents: list[SourceDocument], phrases: tuple[str, ...]) -> list[tuple[str, SourceDocument, str]]:
    hits: list[tuple[str, SourceDocument, str]] = []
    ordered = sorted(
        documents,
        key=lambda document: 0 if document.source_type == "company_website" else 1,
    )
    for document in ordered:
        haystack = f"{document.title} {document.text}"
        lowered = haystack.lower()
        for phrase in phrases:
            if len(phrase) <= 3:
                match = re.search(rf"(?<![a-z]){re.escape(phrase)}(?![a-z])", lowered)
                if not match:
                    continue
                index = match.start()
            else:
                index = lowered.find(phrase)
                if index < 0:
                    continue
            hits.append((phrase, document, _snippet_around(haystack, index, len(phrase))))
            break
    return hits


OFFERING_TOPICS = {
    "sdm": (
        "test data",
        "testing",
        "quality assurance",
        "regression",
        "sensitive data",
        "production data",
        "masking",
        "synthetic",
    ),
    "ai_evaluation": (
        "artificial intelligence",
        "machine learning",
        "generative",
        "assistant",
        "chatbot",
        "model",
        "automation",
        "ai ",
    ),
    "voice_ai": (
        "voice",
        "speech",
        "call centre",
        "call center",
        "contact centre",
        "contact center",
        "conversational",
    ),
    "ai_compliance": (
        "governance",
        "regulation",
        "compliance",
        "audit",
        "responsible",
        "risk",
        "policy",
    ),
    "devrev_computer": (
        "customer support",
        "service desk",
        "helpdesk",
        "help desk",
        "knowledge base",
        "support team",
        "ticket",
    ),
}

SELLER_MARKERS = (
    "we offer",
    "we provide",
    "we evaluate",
    "we assure",
    "our platform",
    "our services",
    "our product",
    "independent ai",
)


def _sentences(document: SourceDocument) -> list[str]:
    text = f"{document.title}. {document.text}"
    parts = re.split(r"(?<=[.!?])\s+|\n+", text)
    return [" ".join(part.split()) for part in parts if 40 <= len(" ".join(part.split())) <= 320]


def _topic_hits(sentence: str, topics: tuple[str, ...]) -> int:
    lowered = f" {sentence.lower()} "
    return sum(1 for topic in topics if topic in lowered)


def _looks_like_seller(sentence: str) -> bool:
    lowered = sentence.lower()
    return any(marker in lowered for marker in SELLER_MARKERS)


def qualify_offerings(
    documents: list[SourceDocument], company_name: str = ""
) -> list[OfferingFit]:
    results: list[OfferingFit] = []
    for offering in load_offerings():
        offering_id = str(offering.get("id"))
        topics = OFFERING_TOPICS.get(offering_id, ())
        best: tuple[int, SourceDocument, str] | None = None
        seller_hit: tuple[SourceDocument, str] | None = None
        for document in documents:
            for sentence in _sentences(document):
                if company_name and company_name.lower() not in f"{document.title} {document.text} {sentence}".lower():
                    if document.source_type != "company_website":
                        continue
                score = _topic_hits(sentence, topics)
                if score < 2:
                    continue
                padded = f" {sentence.lower()} "
                official_marketing = document.source_type == "company_website" and any(
                    token in padded for token in (" we ", " our ", " you ", " your ")
                )
                if (_looks_like_seller(sentence) or official_marketing) and document.source_type == "company_website":
                    seller_hit = seller_hit or (document, sentence)
                    continue
                if best is None or score > best[0]:
                    best = (score, document, sentence)
        if best:
            _, document, sentence = best
            results.append(
                OfferingFit(
                    offering_id=offering_id,
                    name=str(offering.get("name")),
                    fit="possible",
                    reason=(
                        f"Public pages describe this activity at the company: {sentence} "
                        "This is a discovery lead, not a confirmed need."
                    ),
                    evidence=sentence,
                    source_url=document.url,
                    suggested_roles=list(offering.get("primary_stakeholders") or [])[:4],
                )
            )
        elif seller_hit:
            document, sentence = seller_hit
            results.append(
                OfferingFit(
                    offering_id=offering_id,
                    name=str(offering.get("name")),
                    fit="insufficient_evidence",
                    reason=(
                        "The company appears to provide this kind of service itself, "
                        "so the retrieved pages do not show a buying need."
                    ),
                    evidence=sentence,
                    source_url=document.url,
                    suggested_roles=list(offering.get("primary_stakeholders") or [])[:4],
                )
            )
        else:
            results.append(
                OfferingFit(
                    offering_id=offering_id,
                    name=str(offering.get("name")),
                    fit="insufficient_evidence",
                    reason="The retrieved pages describe the business, but they do not show a clear need for this offering.",
                    evidence="",
                    source_url=None,
                    suggested_roles=list(offering.get("primary_stakeholders") or [])[:4],
                )
            )
    return results


def extract_stakeholders(
    documents: list[SourceDocument], company_name: str = ""
) -> list[Stakeholder]:
    found: list[Stakeholder] = []
    seen: set[str] = set()
    for document in documents:
        text = " ".join(f"{document.title}. {document.text}".split())
        for index, pattern in enumerate(STAKEHOLDER_PATTERNS):
            for match in pattern.finditer(text):
                groups = match.groups()
                extracted: list[tuple[str, str]] = []
                if index == 5:
                    for founder in groups:
                        if founder:
                            extracted.append((founder, "Founder"))
                elif index in {1, 2, 3}:
                    extracted.append((groups[0], groups[1]))
                else:
                    extracted.append((groups[1], groups[0]))
                for name, title in extracted:
                    cleaned = _clean_person_name(str(name), company_name)
                    if not cleaned or not title:
                        continue
                    key = cleaned.lower()
                    if key in seen:
                        continue
                    seen.add(key)
                    found.append(
                        Stakeholder(
                            name=cleaned,
                            title=" ".join(str(title).split()),
                            source_url=document.url,
                            evidence=" ".join(match.group(0).split()),
                        )
                    )
                if len(found) >= 12:
                    break
            if len(found) >= 12:
                break
        if len(found) >= 12:
            break
    found.sort(key=_stakeholder_rank)
    return found[:5]


def _stakeholder_rank(person: Stakeholder) -> tuple[int, str]:
    title = person.title.lower()
    if "ceo" in title:
        return (0, person.name)
    if "founder" in title:
        return (1, person.name)
    if "cto" in title:
        return (2, person.name)
    return (3, person.name)


def build_pitch(
    company: ResolvedCompany,
    intelligence: CompanyIntelligence,
    findings: list[Finding],
    offerings: list[OfferingFit],
) -> StadiumPitch | None:
    observation = intelligence.business_model
    if not observation and intelligence.industry:
        observation = f"{company.name} is described in public sources as operating in {intelligence.industry.lower()}."
    if not observation:
        observation = next(
            (finding.claim for finding in findings if "location" not in finding.claim.lower()),
            findings[0].claim if findings else None,
        )
    if not observation:
        return None
    possible = next((item for item in offerings if item.fit == "possible"), None)
    preferred_triggers = [
        note
        for note in intelligence.trigger_notes
        if any(token in note.lower() for token in ("launch", "partner", "expand", "hiring"))
    ]
    insight = (
        preferred_triggers[0]
        if preferred_triggers
        else intelligence.trigger_notes[0]
        if intelligence.trigger_notes
        else (findings[1].claim if len(findings) > 1 else observation)
    )
    if possible:
        opportunity = (
            f"Public sources show activity related to {possible.name}. "
            "This is a discovery lead, not a confirmed problem."
        )
        capability = possible.name
        question = (
            f"How does {company.name} currently evaluate or control the work described in those public sources?"
        )
    else:
        opportunity = (
            "The retrieved sources describe the business, but they do not yet confirm a Qapitol buying need."
        )
        capability = "Qapitol discovery, limited to approved offering descriptions"
        question = f"Which quality, data, or AI-control problem is currently hardest for {company.name} to evidence?"
    main = " ".join(
        [
            observation,
            insight,
            opportunity,
            f"That matters because outreach should stay tied to public evidence about {company.name}.",
            f"Relevant capability to explore: {capability}.",
            question,
        ]
    )
    return StadiumPitch(
        observation=observation,
        insight=insight,
        opportunity=opportunity,
        capability=capability,
        discovery_question=question,
        main_pitch=main,
        draft_only=True,
    )
