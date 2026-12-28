import re

from app.knowledge import knowledge_version, load_offerings
from app.research.fetch import hostname
from app.schemas import (
    CompanyIntelligence,
    Finding,
    OfferingFit,
    ResolvedCompany,
    SourceDocument,
    Stakeholder,
    StadiumPitch,
)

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


def _terms(offering: dict, key: str) -> tuple[str, ...]:
    values = []
    for item in offering.get(key) or []:
        value = str(item).strip().lower()
        if value:
            values.append(value)
    return tuple(values)

SELLER_MARKERS = (
    "we offer",
    "we provide",
    "we evaluate",
    "we assure",
    "our platform",
    "our services",
    "our product",
    "independent ai",
    "enables organizations",
    "independently evaluate",
    "independently evaluates",
    "control layer",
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


POSITIVE_FITS = {"possible", "strong_hypothesis"}


def _official_document(document: SourceDocument, official_host: str) -> bool:
    if document.source_type == "company_website":
        return True
    if not official_host:
        return False
    host = hostname(document.url)
    return host == official_host or host.endswith("." + official_host)


def qualify_offerings(
    documents: list[SourceDocument],
    company_name: str = "",
    official_website: str = "",
) -> list[OfferingFit]:
    results: list[OfferingFit] = []
    version = knowledge_version()
    official_host = hostname(official_website) if official_website else ""
    for offering in load_offerings():
        offering_id = str(offering.get("id"))
        matching_terms = _terms(offering, "matching_terms")
        activity_terms = _terms(offering, "activity_terms")
        buying_terms = _terms(offering, "buying_signal_terms")
        best: tuple[int, SourceDocument, str, list[str]] | None = None
        independent_best: tuple[int, SourceDocument, str, list[str]] | None = None
        seller_hit: tuple[SourceDocument, str] | None = None
        for document in documents:
            official = _official_document(document, official_host)
            for sentence in _sentences(document):
                if company_name and company_name.lower() not in sentence.lower() and not official:
                    continue
                if company_name and company_name.lower() not in f"{document.title} {document.text} {sentence}".lower():
                    if not official:
                        continue
                match_hits = _topic_hits(sentence, matching_terms)
                activity_hits = _topic_hits(sentence, activity_terms)
                if match_hits < 1 and activity_hits < 2:
                    continue
                if not official and match_hits < 1:
                    continue
                padded = f" {sentence.lower()} "
                official_marketing = official and any(
                    token in padded for token in (" we ", " our ", " you ", " your ")
                )
                product_page = official and any(
                    token in document.url.lower()
                    for token in ("/solutions", "/services", "/products", "/offerings", "/platform")
                )
                company_provides = bool(company_name) and company_name.lower() in sentence.lower() and bool(
                    re.search(
                        r"\b(provides|offers|evaluate|evaluates|assurance|partnership|validates|provider|quality engineering)\b",
                        sentence.lower(),
                    )
                )
                brand_as_vendor = bool(company_name) and f"{company_name.lower()} qa" in sentence.lower()
                provider_language = bool(
                    re.search(
                        r"\b(focuses on|provides|offers|services|assurance firm|testing services|solutions provider)\b",
                        sentence.lower(),
                    )
                )
                if (
                    official
                    and (
                        _looks_like_seller(sentence)
                        or official_marketing
                        or product_page
                        or company_provides
                    )
                ) or (company_provides or provider_language or brand_as_vendor):
                    seller_hit = seller_hit or (document, sentence)
                    continue
                buying_hits = [
                    term for term in buying_terms if term in f" {sentence.lower()} "
                ]
                score = match_hits * 3 + activity_hits + len(buying_hits) * 2
                candidate = (score, document, sentence, buying_hits)
                if best is None or score > best[0]:
                    best = candidate
                if not official and (independent_best is None or score > independent_best[0]):
                    independent_best = candidate
        if seller_hit and independent_best is None:
            best = None
        elif independent_best is not None:
            best = independent_best
        roles = list(offering.get("primary_stakeholders") or [])[:4]
        question = str(offering.get("discovery_question") or "")
        disqualifiers = [str(item) for item in offering.get("disqualifiers") or []]
        if best:
            score, document, sentence, buying_hits = best
            if buying_hits:
                fit = "strong_hypothesis"
                reason = (
                    f"Public pages describe this activity at the company: {sentence} "
                    "A buying signal is present, but this is still a discovery lead, not a confirmed need."
                )
                missing = ["Confirmed owner, urgency, and current solution"]
                rank_score = score + 20
            else:
                fit = "possible_hypothesis"
                reason = (
                    f"Public pages describe related activity at the company: {sentence} "
                    "No buying signal was found, so this is not treated as a fit."
                )
                missing = ["Buying signal", "Confirmed owner, urgency, and current solution"]
                rank_score = score
            results.append(
                OfferingFit(
                    offering_id=offering_id,
                    name=str(offering.get("name")),
                    fit=fit,
                    reason=reason,
                    evidence=sentence,
                    source_url=document.url,
                    suggested_roles=roles,
                    observed_activity=sentence,
                    pain_hypothesis=(
                        "A related operating challenge may exist, but the public sources do not confirm it."
                    ),
                    buying_signals=buying_hits,
                    disqualifiers=[],
                    missing_information=missing,
                    discovery_question=question,
                    knowledge_version=version,
                    rank_score=rank_score,
                )
            )
        elif seller_hit:
            document, sentence = seller_hit
            results.append(
                OfferingFit(
                    offering_id=offering_id,
                    name=str(offering.get("name")),
                    fit="disqualified",
                    reason=(
                        "The company appears to provide this kind of service itself, "
                        "so the retrieved pages do not show a buying need."
                    ),
                    evidence=sentence,
                    source_url=document.url,
                    suggested_roles=roles,
                    observed_activity=sentence,
                    disqualifiers=disqualifiers[:2] or ["Company appears to sell this capability"],
                    discovery_question=question,
                    knowledge_version=version,
                    rank_score=0,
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
                    suggested_roles=roles,
                    missing_information=["Company-specific activity or buying signal"],
                    discovery_question=question,
                    knowledge_version=version,
                    rank_score=0,
                )
            )
    results.sort(key=lambda item: (-item.rank_score, item.name))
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
                    confidence = (
                        "high"
                        if document.source_type in {"company_website", "news"}
                        else "medium"
                    )
                    found.append(
                        Stakeholder(
                            name=cleaned,
                            title=" ".join(str(title).split()),
                            source_url=document.url,
                            evidence=" ".join(match.group(0).split()),
                            current_role_confidence=confidence,
                            verification_notes=(
                                "Named in a retrieved public source. Current employment is not independently confirmed beyond that source."
                            ),
                            rank_score=40 if confidence == "high" else 25,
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
    offering: OfferingFit | None = None,
    prospect: Stakeholder | None = None,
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
    ranked = sorted(
        [item for item in offerings if item.fit in POSITIVE_FITS],
        key=lambda item: (-item.rank_score, item.name),
    )
    possible = offering or (ranked[0] if ranked else None)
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
        question = possible.discovery_question or (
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
    if prospect:
        main = f"For {prospect.name}, {prospect.title}. {main}"
    return StadiumPitch(
        observation=observation,
        insight=insight,
        opportunity=opportunity,
        capability=capability,
        discovery_question=question,
        main_pitch=main,
        draft_only=True,
        prospect_name=prospect.name if prospect else None,
        offering_id=possible.offering_id if possible else None,
    )


def build_pitches(
    company: ResolvedCompany,
    intelligence: CompanyIntelligence,
    findings: list[Finding],
    offerings: list[OfferingFit],
    stakeholders: list[Stakeholder],
) -> list[StadiumPitch]:
    relevant = [item for item in offerings if item.fit in POSITIVE_FITS][:2]
    people = stakeholders[:5] or [None]
    pitches: list[StadiumPitch] = []
    if not relevant:
        pitch = build_pitch(company, intelligence, findings, offerings)
        return [pitch] if pitch else []
    for offering in relevant:
        for person in people:
            pitch = build_pitch(
                company,
                intelligence,
                findings,
                offerings,
                offering=offering,
                prospect=person,
            )
            if pitch:
                pitches.append(pitch)
    return pitches
