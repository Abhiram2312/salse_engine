from typing import Literal

from pydantic import BaseModel, Field


Confidence = Literal["high", "medium", "low"]
FindingKind = Literal["fact", "inference"]
FindingCategory = Literal["profile", "technology", "ai", "trigger"]
JobStatus = Literal[
    "queued",
    "resolving",
    "needs_clarification",
    "researching",
    "extracting",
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


class Finding(BaseModel):
    claim: str
    category: FindingCategory
    source_url: str
    observed_at: str | None = None
    evidence: str
    confidence: Confidence
    kind: FindingKind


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
    fit: Literal["possible", "insufficient_evidence"]
    reason: str
    evidence: str = ""
    source_url: str | None = None
    suggested_roles: list[str] = Field(default_factory=list)


class Stakeholder(BaseModel):
    name: str
    title: str
    source_url: str
    evidence: str


class StadiumPitch(BaseModel):
    observation: str
    insight: str
    opportunity: str
    capability: str
    discovery_question: str
    main_pitch: str
    draft_only: bool = True


class ScoreCard(BaseModel):
    evidence_coverage: int
    offering_fit: int
    india_relevance: int
    stakeholder_coverage: int
    trigger_coverage: int
    account_priority: int
    weights: dict[str, float] = Field(default_factory=dict)
    notes: list[str] = Field(default_factory=list)


class OutreachDrafts(BaseModel):
    email_subject: str
    email_body: str
    linkedin_message: str
    cold_call_script: str
    audience: str
    draft_only: bool = True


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
    agent_steps: list[AgentStep] = Field(default_factory=list)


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


class HealthResponse(BaseModel):
    status: str
    service: str
    llm_provider: str
    llm_model: str
    llm_base_url: str
