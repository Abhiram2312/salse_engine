export type JobStatus =
  | "queued"
  | "resolving"
  | "needs_clarification"
  | "researching"
  | "extracting"
  | "cancelling"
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
  evidence_id?: string | null;
  classification?: string | null;
};

export type SourceDocument = {
  url: string;
  title: string;
  text: string;
  source_type: string;
  retrieved_at: string;
  source_id?: string | null;
  authority?: string | null;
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
  fit:
    | "possible"
    | "insufficient_evidence"
    | "strong_hypothesis"
    | "possible_hypothesis"
    | "disqualified";
  reason: string;
  evidence: string;
  source_url: string | null;
  suggested_roles: string[];
  discovery_question?: string;
  knowledge_version?: string;
  rank_score?: number;
};

export type Stakeholder = {
  name: string;
  title: string;
  source_url: string;
  evidence: string;
  current_role_confidence?: string;
  verification_notes?: string;
  prospect_score?: number;
  offering_match?: string | null;
  offering_scores?: Record<string, number>;
  verified?: boolean;
};

export type StadiumPitch = {
  observation: string;
  insight: string;
  opportunity: string;
  capability: string;
  discovery_question: string;
  main_pitch: string;
  draft_only: boolean;
  prospect_name?: string | null;
  offering_id?: string | null;
};

export type ConflictRecord = {
  field: string;
  claims: string[];
  source_urls: string[];
};

export type AuditEvent = {
  event: string;
  detail: string;
  created_at: string;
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
  problem_alignment?: number;
  buying_intent?: number;
  business_impact?: number;
  technology_relevance?: number;
  timing?: number;
  tier?: string;
};

export type OutreachDrafts = {
  email_subject: string;
  email_body: string;
  linkedin_message: string;
  cold_call_script: string;
  audience: string;
  draft_only: boolean;
  prospect_name?: string | null;
  offering_id?: string | null;
  approval_status?: string;
  draft_id?: string | null;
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
  outreach_drafts?: OutreachDrafts[];
  pitches?: StadiumPitch[];
  conflicts?: ConflictRecord[];
  agent_steps?: AgentStep[];
  knowledge_version?: string;
  prompt_version?: string;
  model_version?: string;
  score_version?: string;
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
  audit_events?: AuditEvent[];
};
