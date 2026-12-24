from app.agents.state import ResearchState
from app.facts import extract_source_facts
from app.intelligence import _missing_field_limitations, extract_intelligence
from app.schemas import AgentStep, Finding


class DeepAnalysisAgent:
    name = "deep_analysis"
    task = "Analyze the collected sources and extract source-backed intelligence."
    job_status = "extracting"

    def run(self, state: ResearchState) -> ResearchState:
        if state.company is None:
            return state
        try:
            intelligence, findings, extract_limitations, extraction_ok = extract_intelligence(
                state.company, state.documents
            )
        except Exception as exc:
            intelligence, findings = extract_source_facts(state.company, state.documents)
            extract_limitations = [
                f"Model enrichment failed: {exc}",
                "The report uses facts extracted directly from the retrieved sources.",
            ]
            extraction_ok = bool(findings)
        state.tracker.llm_calls = 1

        if state.specialist_industry:
            intelligence.industry = state.specialist_industry
        if state.specialist_employees:
            intelligence.employee_strength = state.specialist_employees

        merged_findings: list[Finding] = []
        seen: set[str] = set()
        for finding in list(state.findings) + list(findings):
            key = finding.claim.lower()
            if key in seen:
                continue
            seen.add(key)
            merged_findings.append(finding)

        cleaned_limitations = [
            item
            for item in extract_limitations
            if not (
                (intelligence.industry and item.startswith("Industry was not confirmed"))
                or (intelligence.employee_strength and item.startswith("Employee strength was not confirmed"))
            )
        ]
        if not intelligence.industry or not intelligence.employee_strength:
            for item in _missing_field_limitations(intelligence):
                if item not in cleaned_limitations and item not in state.limitations:
                    cleaned_limitations.append(item)

        state.intelligence = intelligence
        state.findings = merged_findings
        state.extract_limitations = cleaned_limitations
        state.extraction_ok = extraction_ok
        state.limitations.extend(cleaned_limitations)
        state.agent_steps.append(
            AgentStep(
                agent=self.name,
                task=self.task,
                outcome=(
                    f"Extracted {len(merged_findings)} finding(s) from {len(state.documents)} source(s)."
                    if extraction_ok
                    else "Source collection finished, but model enrichment did not complete."
                ),
            )
        )
        return state
