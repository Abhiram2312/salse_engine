from app.agents.state import ResearchState, merge_documents
from app.config import settings
from app.facts import classify_industry, extract_employee_strength
from app.research.gaps import collect_gap_sources
from app.research.relevance import filter_gap_sources
from app.schemas import Finding


def plan_research(state: ResearchState) -> list[str]:
    missing: list[str] = []
    if not state.specialist_industry:
        missing.append("industry")
    if not state.specialist_employees:
        missing.append("employee_strength")
    if state.company and "india" not in (state.company.india_relevance or "").lower():
        missing.append("india_presence")
    return missing


def run_bounded_follow_up(state: ResearchState) -> ResearchState:
    if state.company is None:
        return state
    missing = plan_research(state)
    if not missing:
        state.research_loop_notes.append(
            "Follow-up research was not needed because industry, employee size, and India presence were already supported."
        )
        return state
    if state.research_rounds >= settings.max_research_rounds:
        state.research_loop_notes.append(
            "Follow-up research stopped because the round limit was reached. Remaining gaps: "
            + ", ".join(missing)
            + "."
        )
        return state

    state.research_rounds += 1
    queries = [f"{state.company.name} {item.replace('_', ' ')} India" for item in missing]
    extra = collect_gap_sources(
        state.company,
        queries,
        {document.url for document in state.documents},
        keywords=tuple(item.replace("_", " ") for item in missing) + ("india", "company"),
        agent="industry",
    )
    extra, dropped = filter_gap_sources(state.company, extra)
    state.dropped_count += len(dropped)
    state.documents = merge_documents(state.documents, extra)

    if "industry" in missing:
        industry, finding = classify_industry(state.documents)
        if industry:
            state.specialist_industry = industry
            if finding and finding not in state.findings:
                state.findings.append(finding)
    if "employee_strength" in missing:
        employees = extract_employee_strength(state.documents)
        if employees:
            value, document, evidence = employees
            state.specialist_employees = value
            state.findings.append(
                Finding(
                    claim=f"A source states employee strength as {value}.",
                    category="profile",
                    source_url=document.url,
                    evidence=evidence,
                    confidence="high",
                    kind="fact",
                )
            )
    if "india_presence" in missing:
        combined = " ".join(document.text.lower() for document in state.documents)
        if "india" in combined or "bengaluru" in combined or "bangalore" in combined:
            state.company.india_relevance = "India presence is supported by retrieved public sources."

    remaining = plan_research(state)
    if remaining:
        state.research_loop_notes.append(
            f"Follow-up round {state.research_rounds} searched for {', '.join(missing)}. "
            f"Still unconfirmed: {', '.join(remaining)}."
        )
    else:
        state.research_loop_notes.append(
            f"Follow-up round {state.research_rounds} searched for {', '.join(missing)} and closed those gaps."
        )
    return state
