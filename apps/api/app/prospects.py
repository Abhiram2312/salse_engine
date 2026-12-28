from app.knowledge import load_offerings
from app.scoring import SCORING
from app.schemas import OfferingFit, SourceDocument, Stakeholder


def _role_tokens(offering: dict) -> set[str]:
    tokens: set[str] = set()
    for role in offering.get("primary_stakeholders") or []:
        for token in str(role).lower().replace("/", " ").split():
            if len(token) > 2:
                tokens.add(token)
    return tokens


def verify_prospects(
    stakeholders: list[Stakeholder],
    documents: list[SourceDocument],
    offerings: list[OfferingFit],
    company_name: str,
) -> list[Stakeholder]:
    by_url = {document.url.rstrip("/").lower(): document for document in documents}
    offering_roles = {str(item.get("id")): _role_tokens(item) for item in load_offerings()}
    verified: list[Stakeholder] = []
    for person in stakeholders:
        source = by_url.get(person.source_url.rstrip("/").lower())
        haystack = f"{source.title} {source.text}" if source else person.evidence
        company_present = company_name.lower() in haystack.lower() or company_name.lower() in person.evidence.lower()
        name_present = person.name.lower() in haystack.lower() or person.name.lower() in person.evidence.lower()
        verified_now = bool(company_present and name_present and person.title.strip())
        offering_scores: dict[str, int] = {}
        title = person.title.lower()
        for offering in offerings:
            tokens = offering_roles.get(offering.offering_id, set())
            hits = sum(1 for token in tokens if token in title)
            offering_scores[offering.offering_id] = min(100, 40 + hits * 20)
        best_offering = max(offering_scores, key=offering_scores.get) if offering_scores else None
        weights = SCORING.get("prospect_weights") or {
            "role_relevance": 0.30,
            "influence": 0.25,
            "department": 0.20,
            "evidence_quality": 0.15,
            "timing": 0.10,
        }
        influence = 80 if any(token in title for token in ("ceo", "founder", "cto", "cio", "chief")) else 50
        evidence_quality = 80 if person.current_role_confidence == "high" else 55
        prospect_score = round(
            (offering_scores.get(best_offering or "", 40) * float(weights["role_relevance"]))
            + (influence * float(weights["influence"]))
            + (60 * float(weights["department"]))
            + (evidence_quality * float(weights["evidence_quality"]))
            + (40 * float(weights["timing"]))
        )
        verified.append(
            person.model_copy(
                update={
                    "verified": verified_now,
                    "offering_match": best_offering,
                    "offering_scores": offering_scores,
                    "prospect_score": prospect_score if verified_now else max(prospect_score - 20, 0),
                    "verification_notes": (
                        "Name, title, and company association appear together in a retrieved public source. "
                        "Current employment is supported by that source and is not independently reconfirmed."
                        if verified_now
                        else "Named in a retrieved public source. Company association or current employment is not fully confirmed."
                    ),
                }
            )
        )
    verified.sort(key=lambda item: (not item.verified, -item.prospect_score, item.name))
    return verified[:5]
