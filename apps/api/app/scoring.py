from pathlib import Path

import yaml

from app.config import settings
from app.qualify import POSITIVE_FITS
from app.schemas import CompanyIntelligence, OfferingFit, ScoreCard, SourceDocument, Stakeholder


def _load_scoring() -> dict:
    path = Path(settings.knowledge_path) / "scoring" / "account.yaml"
    if not path.exists():
        return {}
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


SCORING = _load_scoring()
WEIGHTS = SCORING.get("weights") or {
    "problem_alignment": 0.25,
    "buying_intent": 0.20,
    "business_impact": 0.15,
    "technology_relevance": 0.10,
    "timing": 0.10,
    "evidence_coverage": 0.15,
    "india_relevance": 0.05,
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


def _best_offering(offerings: list[OfferingFit]) -> OfferingFit | None:
    ranked = sorted(
        [item for item in offerings if item.fit in POSITIVE_FITS],
        key=lambda item: (-item.rank_score, item.name),
    )
    return ranked[0] if ranked else None


def _tier(priority: int) -> str:
    tiers = SCORING.get("tiers") or {"A": 80, "B": 65, "C": 50}
    if priority >= int(tiers.get("A", 80)):
        return "A"
    if priority >= int(tiers.get("B", 65)):
        return "B"
    if priority >= int(tiers.get("C", 50)):
        return "C"
    return "D"


def score_account(
    intelligence: CompanyIntelligence,
    offerings: list[OfferingFit],
    stakeholders: list[Stakeholder],
    sources: list[SourceDocument],
    india_relevance: str,
) -> ScoreCard:
    coverage = _coverage(intelligence, sources)
    best = _best_offering(offerings)
    if best and best.fit == "strong_hypothesis":
        problem_alignment = 80
        buying_intent = 70 if best.buying_signals else 45
    elif best:
        problem_alignment = 55
        buying_intent = 35
    else:
        problem_alignment = 0
        buying_intent = 0
    business_impact = 70 if intelligence.employee_strength or intelligence.business_segments else 35
    technology_relevance = 70 if intelligence.technology_notes or intelligence.ai_notes else 30
    timing = min(len(intelligence.trigger_notes), 3) * 33
    india = 100 if "supported" in india_relevance.lower() or intelligence.indian_locations else 40
    stakeholder_coverage = min(len(stakeholders), 5) * 20
    offering_fit = problem_alignment
    priority = round(
        problem_alignment * WEIGHTS["problem_alignment"]
        + buying_intent * WEIGHTS["buying_intent"]
        + business_impact * WEIGHTS["business_impact"]
        + technology_relevance * WEIGHTS["technology_relevance"]
        + min(timing, 100) * WEIGHTS["timing"]
        + coverage * WEIGHTS["evidence_coverage"]
        + india * WEIGHTS["india_relevance"]
    )
    if any(item.fit == "disqualified" for item in offerings) and not best:
        priority = min(priority, 49)
    return ScoreCard(
        evidence_coverage=coverage,
        offering_fit=offering_fit,
        india_relevance=india,
        stakeholder_coverage=stakeholder_coverage,
        trigger_coverage=min(timing, 100),
        account_priority=priority,
        weights=WEIGHTS,
        problem_alignment=problem_alignment,
        buying_intent=buying_intent,
        business_impact=business_impact,
        technology_relevance=technology_relevance,
        timing=min(timing, 100),
        tier=_tier(priority),
        notes=[
            "Missing public evidence lowers coverage. It is not treated as a negative fit penalty.",
            "Offering fit uses the strongest single offering hypothesis, not the count of keyword matches.",
            "Scores are computed in Python from retrieved evidence, not from model opinion.",
            "Priority tiers are provisional and still need calibration against sales outcomes.",
            f"Score version {SCORING.get('version') or settings.score_version}.",
        ],
    )
