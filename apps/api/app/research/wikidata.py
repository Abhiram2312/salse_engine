from urllib.parse import quote

from app.research.fetch import FetchError, fetch_json, hostname, utc_now
from app.research.search import query_tokens
from app.schemas import ResolvedCompany, SourceDocument


def _claim_values(claims: dict, property_id: str) -> list:
    values = []
    for claim in claims.get(property_id) or []:
        datavalue = claim.get("mainsnak", {}).get("datavalue", {})
        if "value" in datavalue:
            values.append(datavalue["value"])
    return values


def _entity_payload(entity_id: str) -> dict:
    payload = fetch_json(f"https://www.wikidata.org/wiki/Special:EntityData/{entity_id}.json")
    return payload.get("entities", {}).get(entity_id, {})


def _english_label(entity: dict) -> str:
    return ((entity.get("labels") or {}).get("en") or {}).get("value") or ""


def _item_label(item_id: str) -> str:
    try:
        return _english_label(_entity_payload(item_id))
    except FetchError:
        return ""


def _website_matches(company: ResolvedCompany, claims: dict) -> bool:
    company_host = hostname(company.website)
    for value in _claim_values(claims, "P856"):
        if isinstance(value, str) and hostname(value) == company_host:
            return True
    return False


def lookup_company_profile(company: ResolvedCompany) -> tuple[dict[str, str], SourceDocument] | None:
    tokens = query_tokens(company.name)
    search_term = tokens[0] if tokens else company.name
    url = (
        "https://www.wikidata.org/w/api.php?action=wbsearchentities"
        f"&search={quote(search_term)}&language=en&limit=5&format=json"
    )
    try:
        payload = fetch_json(url)
    except FetchError:
        return None

    for item in payload.get("search") or []:
        entity_id = item.get("id")
        if not entity_id:
            continue
        try:
            entity = _entity_payload(entity_id)
        except FetchError:
            continue
        claims = entity.get("claims") or {}
        if not _website_matches(company, claims):
            continue

        facts: dict[str, str] = {}
        industry_ids = [
            value.get("id")
            for value in _claim_values(claims, "P452")
            if isinstance(value, dict) and value.get("id")
        ]
        industry_labels = [label for label in (_item_label(item_id) for item_id in industry_ids[:2]) if label]
        if industry_labels:
            facts["industry"] = industry_labels[0]

        for value in _claim_values(claims, "P1128"):
            amount = ""
            if isinstance(value, dict):
                amount = str(value.get("amount") or "").lstrip("+")
            elif value:
                amount = str(value).lstrip("+")
            if amount:
                facts["employee_strength"] = amount
                break

        if not facts:
            continue

        label = _english_label(entity) or company.name
        description = ((entity.get("descriptions") or {}).get("en") or {}).get("value") or ""
        parts = [label]
        if description:
            parts.append(description)
        if facts.get("industry"):
            parts.append(f"Industry: {facts['industry']}.")
        if facts.get("employee_strength"):
            parts.append(f"Employees: {facts['employee_strength']}.")
        document = SourceDocument(
            url=f"https://www.wikidata.org/wiki/{entity_id}",
            title=label,
            text=" ".join(parts),
            source_type="wikidata",
            retrieved_at=utc_now(),
        )
        return facts, document
    return None
