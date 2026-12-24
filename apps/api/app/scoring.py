from app.schemas import CompanyIntelligence, OfferingFit, ScoreCard, SourceDocument, Stakeholder


WEIGHTS = {
    "evidence_coverage": 0.35,
    "offering_fit": 0.30,
    "india_relevance": 0.15,
    "stakeholder_coverage": 0.10,
    "trigger_coverage": 0.10,
}


def _coverage(intelligence: CompanyIntelligence, sources: list[SourceDocument]) -> int:
    fields = [
        intelligence.headquarters,
        intelligence.industry,
        intelligence.business_model,
        intelligence.employee_strength,
        intelligence.indian_locations,
        intelligence.products_services,
    ]
    filled = sum(1 for value in fields if value)
    source_points = min(len(sources), 8) / 8
    return round(((filled / len(fields)) * 0.75 + source_points * 0.25) * 100)


def score_account(
    intelligence: CompanyIntelligence,
    offerings: list[OfferingFit],
    stakeholders: list[Stakeholder],
    sources: list[SourceDocument],
    india_relevance: str,
) -> ScoreCard:
    coverage = _coverage(intelligence, sources)
    possible = sum(1 for item in offerings if item.fit == "possible")
    offering_fit = round((possible / max(len(offerings), 1)) * 100)
    india = 100 if "supported" in india_relevance.lower() or intelligence.indian_locations else 40
    stakeholder_coverage = min(len(stakeholders), 5) * 20
    trigger_coverage = min(len(intelligence.trigger_notes), 3) * 33
    priority = round(
        coverage * WEIGHTS["evidence_coverage"]
        + offering_fit * WEIGHTS["offering_fit"]
        + india * WEIGHTS["india_relevance"]
        + stakeholder_coverage * WEIGHTS["stakeholder_coverage"]
        + trigger_coverage * WEIGHTS["trigger_coverage"]
    )
    return ScoreCard(
        evidence_coverage=coverage,
        offering_fit=offering_fit,
        india_relevance=india,
        stakeholder_coverage=stakeholder_coverage,
        trigger_coverage=min(trigger_coverage, 100),
        account_priority=priority,
        weights=WEIGHTS,
        notes=[
            "Missing public evidence lowers coverage. It is not treated as a negative fit penalty.",
            "Industry match alone does not increase offering fit.",
            "Scores are computed in Python from retrieved evidence, not from model opinion.",
        ],
    )
