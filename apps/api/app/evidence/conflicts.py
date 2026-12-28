import re

from app.schemas import ConflictRecord, Finding, SourceDocument


EMPLOYEE_RE = re.compile(r"(\d[\d,]*)\+?\s+(?:total\s+)?employees", re.IGNORECASE)


def detect_conflicts(findings: list[Finding], documents: list[SourceDocument]) -> tuple[list[Finding], list[ConflictRecord]]:
    conflicts: list[ConflictRecord] = []
    employee_claims: dict[str, list[Finding]] = {}
    for finding in findings:
        match = EMPLOYEE_RE.search(finding.evidence or finding.claim)
        if not match:
            continue
        employee_claims.setdefault(match.group(1).replace(",", ""), []).append(finding)
    if len(employee_claims) > 1:
        claims = []
        urls = []
        for finding in findings:
            if EMPLOYEE_RE.search(finding.evidence or finding.claim):
                claims.append(finding.claim)
                urls.append(finding.source_url)
                finding.classification = "conflicting"
                finding.validation_status = "conflict_preserved"
        conflicts.append(
            ConflictRecord(
                field="employee_strength",
                claims=claims,
                source_urls=urls,
            )
        )
    headquarters = [
        finding
        for finding in findings
        if "headquarter" in finding.claim.lower() or "based in" in finding.claim.lower()
    ]
    locations = {finding.claim.lower() for finding in headquarters}
    if len(locations) > 1:
        for finding in headquarters:
            finding.classification = "conflicting"
            finding.validation_status = "conflict_preserved"
        conflicts.append(
            ConflictRecord(
                field="headquarters",
                claims=[finding.claim for finding in headquarters],
                source_urls=[finding.source_url for finding in headquarters],
            )
        )
    return findings, conflicts
