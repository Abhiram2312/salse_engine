from dataclasses import dataclass, field

from app.metrics import PerformanceTracker
from app.schemas import (
    AgentStep,
    CompanyCandidate,
    CompanyIntelligence,
    Finding,
    OfferingFit,
    ResolvedCompany,
    SourceDocument,
    OutreachDrafts,
    ScoreCard,
    StadiumPitch,
    Stakeholder,
)


@dataclass
class ResearchState:
    job_id: str
    query: str
    selected_website: str | None
    tracker: PerformanceTracker
    company: ResolvedCompany | None = None
    candidates: list[CompanyCandidate] = field(default_factory=list)
    documents: list[SourceDocument] = field(default_factory=list)
    dropped_count: int = 0
    limitations: list[str] = field(default_factory=list)
    intelligence: CompanyIntelligence | None = None
    findings: list[Finding] = field(default_factory=list)
    offerings: list[OfferingFit] = field(default_factory=list)
    stakeholders: list[Stakeholder] = field(default_factory=list)
    pitch: StadiumPitch | None = None
    scores: ScoreCard | None = None
    outreach: OutreachDrafts | None = None
    outreach_drafts: list[OutreachDrafts] = field(default_factory=list)
    extraction_ok: bool = False
    extract_limitations: list[str] = field(default_factory=list)
    specialist_industry: str | None = None
    specialist_employees: str | None = None
    agent_steps: list[AgentStep] = field(default_factory=list)
    stop: bool = False
    stop_status: str | None = None
    stop_message: str = ""
    pitches: list[StadiumPitch] = field(default_factory=list)
    research_rounds: int = 0
    research_loop_notes: list[str] = field(default_factory=list)


def merge_documents(existing: list[SourceDocument], extra: list[SourceDocument]) -> list[SourceDocument]:
    merged = list(existing)
    seen = {document.url.rstrip("/").lower() for document in existing}
    for document in extra:
        key = document.url.rstrip("/").lower()
        if key in seen:
            continue
        seen.add(key)
        merged.append(document)
    return merged
