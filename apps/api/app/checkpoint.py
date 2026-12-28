from app.agents.state import ResearchState
from app.metrics import PerformanceTracker
from app.schemas import (
    AgentStep,
    CompanyCandidate,
    CompanyIntelligence,
    Finding,
    OfferingFit,
    OutreachDrafts,
    ResolvedCompany,
    ScoreCard,
    SourceDocument,
    StadiumPitch,
    Stakeholder,
)


def dump_state(state: ResearchState) -> dict:
    return {
        "query": state.query,
        "selected_website": state.selected_website,
        "company": state.company.model_dump() if state.company else None,
        "candidates": [item.model_dump() for item in state.candidates],
        "documents": [item.model_dump() for item in state.documents],
        "dropped_count": state.dropped_count,
        "limitations": list(state.limitations),
        "intelligence": state.intelligence.model_dump() if state.intelligence else None,
        "findings": [item.model_dump() for item in state.findings],
        "offerings": [item.model_dump() for item in state.offerings],
        "stakeholders": [item.model_dump() for item in state.stakeholders],
        "pitch": state.pitch.model_dump() if state.pitch else None,
        "pitches": [item.model_dump() for item in getattr(state, "pitches", [])],
        "scores": state.scores.model_dump() if state.scores else None,
        "outreach": state.outreach.model_dump() if state.outreach else None,
        "outreach_drafts": [item.model_dump() for item in state.outreach_drafts],
        "extraction_ok": state.extraction_ok,
        "extract_limitations": list(state.extract_limitations),
        "specialist_industry": state.specialist_industry,
        "specialist_employees": state.specialist_employees,
        "agent_steps": [item.model_dump() for item in state.agent_steps],
        "research_rounds": getattr(state, "research_rounds", 0),
        "research_loop_notes": list(getattr(state, "research_loop_notes", [])),
    }


def load_state(job_id: str, payload: dict, tracker: PerformanceTracker) -> ResearchState:
    state = ResearchState(
        job_id=job_id,
        query=payload.get("query") or "",
        selected_website=payload.get("selected_website"),
        tracker=tracker,
    )
    if payload.get("company"):
        state.company = ResolvedCompany.model_validate(payload["company"])
    state.candidates = [CompanyCandidate.model_validate(item) for item in payload.get("candidates") or []]
    state.documents = [SourceDocument.model_validate(item) for item in payload.get("documents") or []]
    state.dropped_count = int(payload.get("dropped_count") or 0)
    state.limitations = list(payload.get("limitations") or [])
    if payload.get("intelligence"):
        state.intelligence = CompanyIntelligence.model_validate(payload["intelligence"])
    state.findings = [Finding.model_validate(item) for item in payload.get("findings") or []]
    state.offerings = [OfferingFit.model_validate(item) for item in payload.get("offerings") or []]
    state.stakeholders = [Stakeholder.model_validate(item) for item in payload.get("stakeholders") or []]
    if payload.get("pitch"):
        state.pitch = StadiumPitch.model_validate(payload["pitch"])
    state.pitches = [StadiumPitch.model_validate(item) for item in payload.get("pitches") or []]
    if payload.get("scores"):
        state.scores = ScoreCard.model_validate(payload["scores"])
    if payload.get("outreach"):
        state.outreach = OutreachDrafts.model_validate(payload["outreach"])
    state.outreach_drafts = [OutreachDrafts.model_validate(item) for item in payload.get("outreach_drafts") or []]
    state.extraction_ok = bool(payload.get("extraction_ok"))
    state.extract_limitations = list(payload.get("extract_limitations") or [])
    state.specialist_industry = payload.get("specialist_industry")
    state.specialist_employees = payload.get("specialist_employees")
    state.agent_steps = [AgentStep.model_validate(item) for item in payload.get("agent_steps") or []]
    state.research_rounds = int(payload.get("research_rounds") or 0)
    state.research_loop_notes = list(payload.get("research_loop_notes") or [])
    return state
