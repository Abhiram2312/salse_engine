import re

from app.schemas import CompanyIntelligence, Finding, ResolvedCompany, SourceDocument


INDIAN_PLACES = (
    ("bengaluru", "Bengaluru"),
    ("bangalore", "Bengaluru"),
    ("mumbai", "Mumbai"),
    ("new delhi", "New Delhi"),
    ("delhi", "Delhi"),
    ("hyderabad", "Hyderabad"),
    ("chennai", "Chennai"),
    ("pune", "Pune"),
    ("kolkata", "Kolkata"),
    ("noida", "Noida"),
    ("gurugram", "Gurugram"),
    ("gurgaon", "Gurugram"),
    ("ahmedabad", "Ahmedabad"),
    ("jaipur", "Jaipur"),
    ("kochi", "Kochi"),
    ("mysuru", "Mysuru"),
    ("mysore", "Mysuru"),
)

LOCATION_CONTEXT = (
    "headquarter",
    "office",
    "based in",
    "located in",
    "footprint",
    "role in",
    "roles in",
    "team in",
    "presence in",
    "operates in",
    "operations in",
    "india and",
    "where we are",
    "our locations",
    "locations",
)

HQ_PATTERNS = (
    re.compile(r"headquartered in ([^\n]{3,180})", re.IGNORECASE),
    re.compile(r"headquarters(?: are| is)? (?:located )?(?:in|at) ([^\n]{3,180})", re.IGNORECASE),
    re.compile(r"headquarters location\s+([^\n]{8,180})", re.IGNORECASE),
    re.compile(r"india headquarters\s+([^\n]{3,180})", re.IGNORECASE),
    re.compile(r"registered address is ([^\n]{8,200})", re.IGNORECASE),
    re.compile(r"registered office[:\s]+([^\n]{8,200})", re.IGNORECASE),
    re.compile(r"corporate office[:\s]+([^\n]{3,180})", re.IGNORECASE),
    re.compile(r"based in ([^\n]{3,180})", re.IGNORECASE),
)

EMPLOYEE_PATTERNS = (
    re.compile(r"team size of (\d[\d,]*)", re.IGNORECASE),
    re.compile(r"(\d[\d,]+\+?)\s+total employees", re.IGNORECASE),
    re.compile(r"approximately (\d[\d,]+\+?) total employees", re.IGNORECASE),
    re.compile(r"(\d[\d,]+\+?)\s+(?:full[- ]time\s+)?employees", re.IGNORECASE),
    re.compile(r"more than (\d[\d,]+\+?) employees", re.IGNORECASE),
    re.compile(r"over (\d[\d,]+\+?) employees", re.IGNORECASE),
    re.compile(r"employs (?:over |more than |about |around )?(\d[\d,]+\+?)(?:\s+people)?", re.IGNORECASE),
    re.compile(r"workforce of (?:over |more than |about |around )?(\d[\d,]+\+?)", re.IGNORECASE),
    re.compile(r"headcount(?: of)? (?:over |more than |about |around )?(\d[\d,]+\+?)", re.IGNORECASE),
    re.compile(r"(\d[\d,]+\+?)\s+(?:people|staff|workers)\b", re.IGNORECASE),
    re.compile(r"(\d[\d,]+\+?)\s+dedicated team", re.IGNORECASE),
    re.compile(r"(\d[\d,]+\+?)\s+(?:passionate\s+)?professionals", re.IGNORECASE),
    re.compile(r"team of (\d[\d,]+\+?)", re.IGNORECASE),
    re.compile(r"(\d[\d,]*\s*[-–]\s*\d[\d,]*)\s+employees", re.IGNORECASE),
    re.compile(r"india employee count\s+(\d{2,4}-\d{2,4})", re.IGNORECASE),
)

INDUSTRY_PATTERNS = (
    (re.compile(r"online beauty (?:store|retailer)|beauty (?:store|retailer)|beauty and personal care|cosmetic products", re.IGNORECASE), "Beauty and personal care retail"),
    (re.compile(r"digital lending", re.IGNORECASE), "Digital lending"),
    (re.compile(r"ai assurance|quality engineering|software testing", re.IGNORECASE), "AI assurance and quality engineering"),
    (re.compile(r"personal loan", re.IGNORECASE), "Consumer lending"),
    (re.compile(r"e-?commerce|online retail(?:er)?|online store", re.IGNORECASE), "E-commerce"),
    (re.compile(r"\bfintech\b", re.IGNORECASE), "Fintech"),
    (re.compile(r"\bbanking\b|\bcommercial bank\b", re.IGNORECASE), "Banking"),
    (re.compile(r"\binsurance\b|\binsurer\b", re.IGNORECASE), "Insurance"),
    (re.compile(r"\bhealthcare\b|\bhospital\b|\bpharma(?:ceutical)?s?\b", re.IGNORECASE), "Healthcare"),
    (re.compile(r"\bedtech\b|education technology", re.IGNORECASE), "Education technology"),
    (re.compile(r"\blogistics\b", re.IGNORECASE), "Logistics"),
    (re.compile(r"\bsaas\b|software as a service", re.IGNORECASE), "SaaS"),
    (re.compile(r"it services", re.IGNORECASE), "IT services"),
    (re.compile(r"\btelecom(?:munications)?\b", re.IGNORECASE), "Telecommunications"),
    (re.compile(r"\bmanufactur(?:e|ing)\b", re.IGNORECASE), "Manufacturing"),
)

PRODUCT_HINTS = (
    ("personal loan", "Personal loans"),
    ("ai evaluation", "AI evaluation and red teaming"),
    ("managed ai assurance", "Managed AI assurance"),
    ("ai compliance", "AI compliance and evidence"),
    ("ai exposure", "AI exposure snapshot"),
)

CUSTOMER_HINTS = (
    ("salaried", "Salaried borrowers in India"),
    ("bfsi", "BFSI"),
    ("financial services", "Financial services"),
    ("fintech", "Fintech"),
    ("regulated enterprise", "Regulated enterprises"),
    ("enterprise", "Enterprises"),
)

TECH_HINTS = (
    ("kubernetes", "Public pages mention Kubernetes infrastructure."),
    ("100% digital", "The company describes a fully digital process."),
    ("kyc", "Public pages describe digital KYC checks."),
    ("open api", "Public pages mention open APIs."),
    ("llm", "Public pages mention LLM systems."),
    ("rag", "Public pages mention RAG systems."),
)

AI_HINTS = (
    ("generative ai", "Public pages mention generative AI."),
    ("llm", "Public pages mention LLM systems."),
    ("copilot", "Public pages mention copilots."),
    ("ai agent", "Public pages mention AI agents."),
    ("machine learning", "Public pages mention machine learning."),
    ("red team", "Public pages mention AI red teaming."),
)

TRIGGER_PATTERNS = (
    re.compile(r"\b(?:raises|raised|funding round|series [a-d]|funded by)\b", re.IGNORECASE),
    re.compile(r"\b(?:partners with|partnership with|partnered with)\b", re.IGNORECASE),
    re.compile(r"\b(?:expands into|expansion into|now hiring|launches|launched)\b", re.IGNORECASE),
)

LOW_VALUE_LOCATION_PATHS = (
    "personal-loan-in-",
    "product-terms",
    "privacy",
    "terms",
    "calculator",
)


def _sentence_with(text: str, needle: str) -> str:
    lowered = text.lower()
    index = lowered.find(needle.lower())
    if index < 0:
        return needle
    start = max(text.rfind(".", 0, index), text.rfind("\n", 0, index))
    end_period = text.find(".", index)
    end_line = text.find("\n", index)
    ends = [value for value in (end_period, end_line) if value > index]
    end = min(ends) if ends else index + len(needle) + 80
    snippet = text[start + 1 : end]
    return " ".join(snippet.split())[:240]


def _finding(claim: str, category: str, document: SourceDocument, evidence: str) -> Finding:
    return Finding(
        claim=claim,
        category=category,  # type: ignore[arg-type]
        source_url=document.url,
        evidence=evidence,
        confidence="high",
        kind="fact",
    )


def _looks_like_place(value: str) -> bool:
    lowered = value.lower()
    if any(token in lowered for token in ("location", "office", "contact", "address")) and not any(
        needle in lowered for needle, _ in INDIAN_PLACES
    ):
        return False
    return any(needle in lowered for needle, _ in INDIAN_PLACES) or "," in value or "india" in lowered


def _is_low_value_page(document: SourceDocument) -> bool:
    url = document.url.lower()
    return any(token in url for token in LOW_VALUE_LOCATION_PATHS)


def _has_location_context(text: str, needle: str) -> bool:
    lowered = text.lower()
    index = lowered.find(needle)
    if index < 0:
        return False
    window = lowered[max(0, index - 80) : index + len(needle) + 80]
    return any(token in window for token in LOCATION_CONTEXT)


def _indian_locations(documents: list[SourceDocument]) -> tuple[list[str], list[Finding]]:
    found: list[str] = []
    findings: list[Finding] = []
    for document in documents:
        if _is_low_value_page(document):
            continue
        lowered = document.text.lower()
        for needle, label in INDIAN_PLACES:
            if needle not in lowered or label in found:
                continue
            if not _has_location_context(document.text, needle):
                continue
            found.append(label)
            findings.append(
                _finding(
                    f"{label} is mentioned as a company location.",
                    "profile",
                    document,
                    _sentence_with(document.text, needle),
                )
            )
    return found, findings


def _first_match(documents: list[SourceDocument], patterns: tuple[re.Pattern[str], ...]) -> tuple[str, SourceDocument, str] | None:
    for document in documents:
        if _is_low_value_page(document):
            continue
        for pattern in patterns:
            match = pattern.search(document.text)
            if match:
                value = " ".join(match.group(1).split())
                if patterns is HQ_PATTERNS:
                    value = re.split(r", that | that |, and | and has |;", value)[0].strip(" ,")
                    value = re.split(r"\.\s+(?:The|This|It|They|We|Our)\b", value)[0].strip(" ,")
                    india_at = value.lower().find("india")
                    if india_at >= 0:
                        end = india_at + 5
                        if end < len(value) and value[end] == ")":
                            end += 1
                        value = value[:end].strip(" ,")
                        value = value.replace("(India)", ", India").replace("(india)", ", India")
                    value = " ".join(value.replace(" ,", ",").split())
                    if not _looks_like_place(value):
                        continue
                return value, document, _sentence_with(document.text, match.group(0))
    return None


def _product_key(label: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", label.lower().replace("&", " and ")).replace(" and ", " ").strip()


def _products(documents: list[SourceDocument]) -> tuple[list[str], list[Finding]]:
    products: list[str] = []
    findings: list[Finding] = []
    seen: set[str] = set()
    for document in documents:
        if _is_low_value_page(document):
            continue
        title = document.title.split("|")[0].strip()
        lowered_url = document.url.lower()
        if any(token in lowered_url for token in ("/solution", "/product", "/service", "/personal-loan")) and title:
            label = title.split(":")[0].strip()
            key = _product_key(label)
            if label and key not in seen and 8 <= len(label) <= 80:
                seen.add(key)
                products.append(label)
                findings.append(_finding(f"The company publishes {label}.", "profile", document, document.text[:180]))
        own_brands = re.search(r"own brands?\s+([A-Z][A-Za-z0-9 ,&+-]{8,120})", document.text)
        if own_brands:
            label = "Own brands: " + " ".join(own_brands.group(1).split())
            key = _product_key(label)
            if key not in seen:
                seen.add(key)
                products.append(label[:80])
                findings.append(_finding(f"Public pages list {label.lower()}.", "profile", document, own_brands.group(0)[:180]))
        sells = re.search(r"sells ([^.]{12,120})", document.text, re.IGNORECASE)
        if sells:
            label = " ".join(sells.group(1).split())
            key = _product_key(label)
            if key not in seen and 12 <= len(label) <= 80:
                seen.add(key)
                products.append(label)
                findings.append(_finding(f"Public pages say the company sells {label}.", "profile", document, sells.group(0)[:180]))
        lowered_text = f"{document.title} {document.text[:1500]}".lower()
        for needle, label in PRODUCT_HINTS:
            key = _product_key(label)
            if needle in lowered_text and key not in seen:
                seen.add(key)
                products.append(label)
                findings.append(
                    _finding(
                        f"Public pages describe {label.lower()}.",
                        "profile",
                        document,
                        _sentence_with(document.text, needle),
                    )
                )
    return products[:8], findings[:4]


def _business_model(company: ResolvedCompany, documents: list[SourceDocument]) -> tuple[str | None, Finding | None]:
    name = company.name.lower()
    preferred = sorted(
        documents,
        key=lambda document: (
            0 if "about" in document.url.lower() else 1,
            0 if document.source_type == "company_website" else 1,
        ),
    )
    for document in preferred:
        if _is_low_value_page(document):
            continue
        for sentence in re.split(r"(?<=[.])\s+", document.text.replace("\n", " ")):
            cleaned = " ".join(sentence.split())
            cleaned = re.sub(r"^(about us|about)\s+", "", cleaned, flags=re.IGNORECASE)
            lowered = cleaned.lower()
            name_at = lowered.find(name)
            if name_at > 0:
                cleaned = cleaned[name_at:]
                lowered = cleaned.lower()
            if any(
                hint in lowered
                for hint in (
                    "it services and it consulting",
                    "located in in with",
                    "company located in",
                )
            ):
                continue
            if name in lowered and 40 <= len(cleaned) <= 280 and (" is " in lowered or " helps " in lowered):
                return cleaned, _finding(cleaned, "profile", document, cleaned)
    return None, None


def classify_industry(documents: list[SourceDocument]) -> tuple[str | None, Finding | None]:
    ranked = sorted(
        [document for document in documents if not _is_low_value_page(document)],
        key=lambda document: (
            0 if document.source_type == "company_website" else 1,
            0 if "about" in document.url.lower() else 1,
        ),
    )
    for pattern, label in INDUSTRY_PATTERNS:
        for document in ranked:
            match = pattern.search(document.text)
            source_text = document.text
            if not match:
                match = pattern.search(document.title)
                source_text = document.title
            if match:
                return label, _finding(
                    f"Public pages describe the company in the {label.lower()} space.",
                    "profile",
                    document,
                    _sentence_with(source_text, match.group(0)),
                )
    return None, None


def _employee_match_score(text: str, match: re.Match[str]) -> int:
    window = text[max(0, match.start() - 80) : match.end() + 80].lower()
    score = 0
    if any(hint in window for hint in ("as of", "approximately", "currently", "worldwide")):
        score += 3
    if "as of" in window and not re.search(r"20\d{2}", window):
        score -= 4
    if re.search(r"\bfrom\b.+\bto\b", window):
        score -= 3
    if re.search(r"\bin 20\d{2}\b", window) and "as of" not in window:
        score -= 1
    years = [int(year) for year in re.findall(r"20\d{2}", window)]
    if years:
        score += max(years) - 2020
    return score


def extract_employee_strength(
    documents: list[SourceDocument],
) -> tuple[str, SourceDocument, str] | None:
    best: tuple[int, str, SourceDocument, str] | None = None
    for document in documents:
        if _is_low_value_page(document):
            continue
        for pattern in EMPLOYEE_PATTERNS:
            for match in pattern.finditer(document.text):
                value = " ".join(match.group(1).split())
                evidence = _sentence_with(document.text, match.group(0))
                score = _employee_match_score(document.text, match)
                candidate = (score, value, document, evidence)
                if best is None or candidate[0] > best[0]:
                    best = candidate
    if best is None:
        return None
    return best[1], best[2], best[3]


def _industry(documents: list[SourceDocument]) -> tuple[str | None, Finding | None]:
    return classify_industry(documents)


def _notes_from_hints(
    documents: list[SourceDocument],
    hints: tuple[tuple[str, str], ...],
    category: str,
    limit: int = 4,
) -> tuple[list[str], list[Finding]]:
    notes: list[str] = []
    findings: list[Finding] = []
    for document in documents:
        if _is_low_value_page(document):
            continue
        haystack = f"{document.title} {document.text}".lower()
        for needle, note in hints:
            matched = (
                re.search(rf"(?<![a-z]){re.escape(needle)}(?![a-z])", haystack)
                if len(needle) <= 3
                else needle in haystack
            )
            if matched and note not in notes:
                notes.append(note)
                findings.append(_finding(note, category, document, _sentence_with(document.text, needle)))
            if len(notes) >= limit:
                return notes, findings
    return notes, findings


def _customers(documents: list[SourceDocument]) -> list[str]:
    found: list[str] = []
    for document in documents:
        if _is_low_value_page(document):
            continue
        haystack = f"{document.title} {document.text}".lower()
        for needle, label in CUSTOMER_HINTS:
            if needle in haystack and label not in found:
                found.append(label)
    return found[:6]


def _triggers(
    documents: list[SourceDocument], company_name: str = ""
) -> tuple[list[str], list[Finding]]:
    notes: list[str] = []
    findings: list[Finding] = []
    blocked = ("great place to work", "certified", "employee survey")
    for document in documents:
        if _is_low_value_page(document):
            continue
        haystack = f"{document.title} {document.text}".lower()
        if company_name and company_name.lower() not in haystack:
            continue
        if any(token in haystack for token in blocked) and "partner" not in haystack:
            continue
        for pattern in TRIGGER_PATTERNS:
            match = pattern.search(document.text) or pattern.search(document.title)
            if not match:
                continue
            note = _sentence_with(f"{document.title}. {document.text}", match.group(0))
            if note and note not in notes:
                notes.append(note)
                findings.append(_finding(note, "trigger", document, note))
            if len(notes) >= 4:
                return notes, findings
    return notes, findings


def extract_source_facts(
    company: ResolvedCompany, documents: list[SourceDocument]
) -> tuple[CompanyIntelligence, list[Finding]]:
    official = [document for document in documents if document.source_type == "company_website"] or documents
    usable = official + [document for document in documents if document not in official]
    locations, location_findings = _indian_locations(usable)
    products, product_findings = _products(usable)
    business_model, business_finding = _business_model(company, usable)
    industry, industry_finding = _industry(usable)
    headquarters = _first_match(usable, HQ_PATTERNS)
    employees = extract_employee_strength(usable)
    technology_notes, technology_findings = _notes_from_hints(usable, TECH_HINTS, "technology")
    ai_notes, ai_findings = _notes_from_hints(usable, AI_HINTS, "ai")
    trigger_notes, trigger_findings = _triggers(usable, company.name)

    findings = location_findings[:3] + product_findings[:3]
    if business_finding:
        findings.insert(0, business_finding)
    if industry_finding:
        findings.append(industry_finding)
    if headquarters:
        value, document, evidence = headquarters
        findings.append(_finding(f"A source states the location as {value}.", "profile", document, evidence))
    if employees:
        value, document, evidence = employees
        findings.append(_finding(f"A source states employee strength as {value}.", "profile", document, evidence))
    findings.extend(technology_findings[:2])
    findings.extend(ai_findings[:2])
    findings.extend(trigger_findings[:2])

    unique: list[Finding] = []
    seen: set[str] = set()
    for finding in findings:
        key = finding.claim.lower()
        if key in seen:
            continue
        seen.add(key)
        unique.append(finding)

    return (
        CompanyIntelligence(
            company_name=company.name,
            website=company.website,
            headquarters=headquarters[0] if headquarters else None,
            indian_locations=filter_indian_locations(locations),
            industry=industry,
            business_model=business_model,
            products_services=products,
            employee_strength=employees[0] if employees else None,
            customers_or_markets=_customers(usable),
            technology_notes=technology_notes,
            ai_notes=ai_notes,
            trigger_notes=trigger_notes,
        ),
        unique[:10],
    )


def filter_indian_locations(values: list[str]) -> list[str]:
    blocked = ("dubai", "uae", "abu dhabi", "singapore", "london", "new york")
    aliases = {"bangalore": "Bengaluru", "bengaluru": "Bengaluru", "gurgaon": "Gurugram", "gurugram": "Gurugram"}
    cleaned: list[str] = []
    for value in values:
        lowered = value.lower().strip()
        if any(token in lowered for token in blocked):
            continue
        label = aliases.get(lowered, value)
        if label not in cleaned:
            cleaned.append(label)
    return cleaned
