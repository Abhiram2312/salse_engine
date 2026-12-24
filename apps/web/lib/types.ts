export type JobStatus =
  | "queued"
  | "resolving"
  | "needs_clarification"
  | "researching"
  | "extracting"
  | "completed"
  | "partially_completed"
  | "failed"
  | "cancelled";

export type CompanyCandidate = {
  name: string;
  website: string | null;
  snippet: string;
  source_url: string;
  score: number;
};

export type Finding = {
  claim: string;
  category: string;
  source_url: string;
  observed_at: string | null;
  evidence: string;
  confidence: string;
  kind: string;
};

export type SourceDocument = {
  url: string;
  title: string;
  text: string;
  source_type: string;
  retrieved_at: string;
};

export type CompanyIntelligence = {
  company_name: string;
  website: string;
  headquarters: string | null;
  indian_locations: string[];
  industry: string | null;
  sub_industry: string | null;
  business_model: string | null;
  products_services: string[];
  employee_strength: string | null;
  business_segments: string[];
  customers_or_markets: string[];
  technology_notes: string[];
  ai_notes: string[];
  trigger_notes: string[];
};

export type OfferingFit = {
  offering_id: string;
  name: string;
  fit: "possible" | "insufficient_evidence";
  reason: string;
  evidence: string;
  source_url: string | null;
  suggested_roles: string[];
};

export type Stakeholder = {
  name: string;
  title: string;
  source_url: string;
  evidence: string;
};

export type StadiumPitch = {
  observation: string;
  insight: string;
  opportunity: string;
  capability: string;
  discovery_question: string;
  main_pitch: string;
  draft_only: boolean;
};

export type AgentStep = {
  agent: string;
  task: string;
  outcome: string;
};

export type ScoreCard = {
  evidence_coverage: number;
  offering_fit: number;
  india_relevance: number;
  stakeholder_coverage: number;
  trigger_coverage: number;
  account_priority: number;
  weights: Record<string, number>;
  notes: string[];
};

export type OutreachDrafts = {
  email_subject: string;
  email_body: string;
  linkedin_message: string;
  cold_call_script: string;
  audience: string;
  draft_only: boolean;
};

export type ResearchReport = {
  company: {
    name: string;
    website: string;
    input_query: string;
    identity_source_url: string;
    india_relevance: string;
  };
  intelligence: CompanyIntelligence;
  findings: Finding[];
  sources: SourceDocument[];
  limitations: string[];
  offerings?: OfferingFit[];
  stakeholders?: Stakeholder[];
  pitch?: StadiumPitch | null;
  scores?: ScoreCard | null;
  outreach?: OutreachDrafts | null;
  agent_steps?: AgentStep[];
};

export type StageTiming = {
  duration_ms: number;
};

export type JobPerformance = {
  started_at: string;
  completed_at: string | null;
  stages: Record<string, StageTiming>;
  pages_fetched: number;
  sources_retained: number;
  llm_calls: number;
  total_duration_ms: number;
};

export type ResearchJob = {
  job_id: string;
  status: JobStatus;
  query: string;
  selected_website: string | null;
  message: string;
  candidates: CompanyCandidate[];
  report: ResearchReport | null;
  error: string | null;
  performance?: JobPerformance | null;
};
