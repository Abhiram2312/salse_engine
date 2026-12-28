from pathlib import Path
from urllib.parse import urlparse

import yaml

from app.config import REPO_ROOT
from app.schemas import ResearchReport


def load_evaluation_set() -> dict:
    path = REPO_ROOT / "evaluation" / "cases.yaml"
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def _host(url: str) -> str:
    return urlparse(url).netloc.lower().removeprefix("www.")


def evaluate_report(case: dict, report: ResearchReport) -> dict:
    failures: list[str] = []
    expected_domain = str(case.get("expected_domain") or "")
    if expected_domain and expected_domain not in _host(report.company.website):
        failures.append(f"Official domain {report.company.website} does not match {expected_domain}.")
    if case.get("expected_industry") and report.intelligence.industry != case["expected_industry"]:
        failures.append("Industry does not match the reviewed case.")
    if case.get("expected_employee_strength") and report.intelligence.employee_strength != case["expected_employee_strength"]:
        failures.append("Employee strength does not match the reviewed case.")
    expected_offerings = case.get("expected_offerings") or {}
    actual = {item.offering_id: item.fit for item in report.offerings}
    offering_hits = 0
    offering_total = 0
    for offering_id, expected_fit in expected_offerings.items():
        offering_total += 1
        if actual.get(offering_id) == expected_fit:
            offering_hits += 1
        else:
            failures.append(
                f"{offering_id} was {actual.get(offering_id)}, expected {expected_fit}."
            )
    for finding in report.findings:
        if not finding.source_url:
            failures.append(f"Finding is missing a source URL: {finding.claim}")
    for draft in report.outreach_drafts:
        if not draft.draft_only:
            failures.append("An outreach draft was not marked draft-only.")
        blob = " ".join([draft.email_body, draft.linkedin_message, draft.cold_call_script]).lower()
        if "@" in draft.email_body or "linkedin.com/in/" in blob:
            failures.append("A draft contains a fabricated email or LinkedIn URL.")
    return {
        "case_id": case.get("id"),
        "passed": not failures,
        "failures": failures,
        "offering_hits": offering_hits,
        "offering_total": offering_total,
    }


def evaluate_quality_gate(results: list[dict] | None = None) -> dict:
    payload = load_evaluation_set()
    cases = payload.get("cases") or []
    gates = payload.get("quality_gates") or {}
    reviewed = [case for case in cases if case.get("review_status") == "reviewed"]
    pending = [case for case in cases if case.get("review_status") != "reviewed"]
    scored = results or []
    hits = sum(item.get("offering_hits") or 0 for item in scored)
    total = sum(item.get("offering_total") or 0 for item in scored)
    relevance = (hits / total) if total else 0
    ready = (
        len(cases) >= int(gates.get("min_cases") or 20)
        and len(reviewed) >= int(gates.get("min_reviewed_cases_for_relevance") or 20)
        and relevance >= float(gates.get("offering_relevance_target") or 0.85)
        and all(item.get("passed") for item in scored)
    )
    return {
        "case_count": len(cases),
        "reviewed_count": len(reviewed),
        "pending_count": len(pending),
        "offering_relevance": relevance,
        "ready_for_production_quality_gate": ready,
        "notes": [
            "Pending cases are identity targets only and are not treated as reviewed answers.",
            "The 85% offering-relevance gate stays closed until 20 cases are manually reviewed.",
        ],
    }
