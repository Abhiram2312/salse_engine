from typing import Literal

from pydantic import BaseModel, Field


Confidence = Literal["high", "medium", "low"]
FindingKind = Literal["fact", "inference"]
FindingCategory = Literal["profile", "technology", "ai", "trigger"]
EvidenceClass = Literal[
    "verified_fact",
    "reported_fact",
    "inference",
    "unknown",
    "conflicting",
]
OfferingFitStatus = Literal[
    "possible",
    "insufficient_evidence",
    "strong_hypothesis",
    "possible_hypothesis",
    "disqualified",
]
JobStatus = Literal[
    "queued",
    "resolving",
    "needs_clarification",
    "researching",
    "extracting",
    "cancelling",
    "completed",
    "partially_completed",
    "failed",
    "cancelled",
]


class ResearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=300)
    selected_website: str | None = None
    job_id: str | None = None


class CompanyCandidate(BaseModel):
    name: str
    website: str | None = None
    snippet: str = ""
    source_url: str
    score: float = 0


class ResolvedCompany(BaseModel):
    name: str
    website: str
    input_query: str
    identity_source_url: str
    india_relevance: str


class SourceDocument(BaseModel):
    url: str
    title: str = ""
    text: str
    source_type: str
    retrieved_at: str
    source_id: str | None = None
    canonical_url: str | None = None
    content_hash: str | None = None
    authority: str | None = None


class Finding(BaseModel):
    claim: str
    category: FindingCategory
    source_url: str
    observed_at: str | None = None
    evidence: str
    confidence: Confidence
    kind: FindingKind
    evidence_id: str | None = None
    source_id: str | None = None
    classification: EvidenceClass | None = None
    validation_status: str | None = None


class CompanyIntelligence(BaseModel):
    company_name: str
    website: str
    headquarters: str | None = None
    indian_locations: list[str] = Field(default_factory=list)
    industry: str | None = None
    sub_industry: str | None = None
    business_model: str | None = None
    products_services: list[str] = Field(default_factory=list)
    employee_strength: str | None = None
    business_segments: list[str] = Field(default_factory=list)
    customers_or_markets: list[str] = Field(default_factory=list)
    technology_notes: list[str] = Field(default_factory=list)
    ai_notes: list[str] = Field(default_factory=list)
    trigger_notes: list[str] = Field(default_factory=list)


class OfferingFit(BaseModel):
    offering_id: str
    name: str
    fit: OfferingFitStatus
    reason: str
    evidence: str = ""
    source_url: str | None = None
    suggested_roles: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    observed_activity: str = ""
    pain_hypothesis: str = ""
    buying_signals: list[str] = Field(default_factory=list)
    disqualifiers: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    discovery_question: str = ""
    knowledge_version: str = ""
    rank_score: int = 0


class Stakeholder(BaseModel):
    name: str
    title: str
    source_url: str
    evidence: str
    current_role_confidence: Confidence = "medium"
    offering_match: str | None = None
    rank_score: int = 0
    verification_notes: str = ""
    prospect_score: int = 0
    offering_scores: dict[str, int] = Field(default_factory=dict)
    verified: bool = False


class StadiumPitch(BaseModel):
    observation: str
    insight: str
    opportunity: str
    capability: str
    discovery_question: str
    main_pitch: str
    draft_only: bool = True
    prospect_name: str | None = None
    offering_id: str | None = None


class ConflictRecord(BaseModel):
    field: str
    claims: list[str] = Field(default_factory=list)
    source_urls: list[str] = Field(default_factory=list)


class AuditEvent(BaseModel):
    event: str
    detail: str = ""
    created_at: str


class ScoreCard(BaseModel):
    evidence_coverage: int
    offering_fit: int
    india_relevance: int
    stakeholder_coverage: int
    trigger_coverage: int
    account_priority: int
    weights: dict[str, float] = Field(default_factory=dict)
    notes: list[str] = Field(default_factory=list)
    problem_alignment: int = 0
    buying_intent: int = 0
    business_impact: int = 0
    technology_relevance: int = 0
    timing: int = 0
    tier: str = ""


class OutreachDrafts(BaseModel):
    email_subject: str
    email_body: str
    linkedin_message: str
    cold_call_script: str
    audience: str
    draft_only: bool = True
    prospect_name: str | None = None
    offering_id: str | None = None
    approval_status: str = "draft_only"
    draft_id: str | None = None


class AgentStep(BaseModel):
    agent: str
    task: str
    outcome: str


class ResearchReport(BaseModel):
    company: ResolvedCompany
    intelligence: CompanyIntelligence
    findings: list[Finding]
    sources: list[SourceDocument]
    limitations: list[str] = Field(default_factory=list)
    offerings: list[OfferingFit] = Field(default_factory=list)
    stakeholders: list[Stakeholder] = Field(default_factory=list)
    pitch: StadiumPitch | None = None
    scores: ScoreCard | None = None
    outreach: OutreachDrafts | None = None
    outreach_drafts: list[OutreachDrafts] = Field(default_factory=list)
    pitches: list[StadiumPitch] = Field(default_factory=list)
    conflicts: list[ConflictRecord] = Field(default_factory=list)
    agent_steps: list[AgentStep] = Field(default_factory=list)
    knowledge_version: str = ""
    prompt_version: str = ""
    model_version: str = ""
    score_version: str = ""


class StageTiming(BaseModel):
    duration_ms: int = 0


class JobPerformance(BaseModel):
    started_at: str
    completed_at: str | None = None
    stages: dict[str, StageTiming] = Field(default_factory=dict)
    pages_fetched: int = 0
    sources_retained: int = 0
    llm_calls: int = 0
    total_duration_ms: int = 0


class ResearchJob(BaseModel):
    job_id: str
    status: JobStatus
    query: str
    selected_website: str | None = None
    message: str = ""
    candidates: list[CompanyCandidate] = Field(default_factory=list)
    report: ResearchReport | None = None
    error: str | None = None
    performance: JobPerformance | None = None
    audit_events: list[AuditEvent] = Field(default_factory=list)


class HealthResponse(BaseModel):
    status: str
    service: str
    llm_provider: str
    llm_model: str
    llm_base_url: str
