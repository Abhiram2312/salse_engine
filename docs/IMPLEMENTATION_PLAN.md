# Qapitol SDR Research Engine — Implementation Plan

**Date:** 2026-12-23  
**Depends on:** `docs/ARCHITECTURE_AUDIT.md`  
**Rule:** Preserve Phase 1 identification, clarification, public research, and the current intelligence report. Do not delete `data/jobs/*.json` or `knowledge/**/*.yaml`. Do not introduce paid APIs, Redis, Postgres, Hatchet, or a second concurrent local model without a later approval.

This plan is sequenced so each phase is independently testable. Application code is unchanged until a phase is approved.

---

## Phase 0 — Baseline observability

**Goal:** Measure the current pipeline before changing fetch or extraction behaviour.

**Create**
- `apps/api/app/metrics.py` — stage timers and counters
- `apps/api/tests/test_metrics.py`

**Modify**
- `apps/api/app/pipeline.py` — record stage start/end
- `apps/api/app/schemas.py` — optional `metrics` on the job
- `apps/web/lib/types.ts` — accept optional metrics without requiring UI changes yet

**Preserve**
- Current crawl, search, identity, and extraction logic
- Existing job JSON files

**Database changes:** none  
**API changes:** job payload may include `metrics`; existing fields stay  
**Frontend changes:** none required in this phase  
**Dependencies:** none  
**Tests:** timer records non-negative durations; missing metrics do not break `ResearchJob` validation  
**Acceptance:** a completed job JSON contains stage durations; Phase 1 report still renders  
**Rollback:** remove metrics fields; old jobs remain readable because the field is optional

---

## Phase 1 — Shared fetch, SSRF, cache, duplicate elimination

**Goal:** One fetch path for identity, crawl, search pages, and news. No duplicate homepage download inside a job.

**Create**
- `apps/api/app/research/ssrf.py`
- `apps/api/app/research/cache.py`
- `apps/api/app/research/urls.py` — canonical URL keys
- `apps/api/tests/test_ssrf.py`
- `apps/api/tests/test_cache.py`
- `apps/api/tests/test_urls.py`

**Modify**
- `apps/api/app/research/fetch.py` — pooled client, redirect re-validation, cache lookup
- `apps/api/app/identity.py` — reuse fetched homepage
- `apps/api/app/research/crawl.py` — reuse identity homepage; stop second homepage HTML fetch when cached HTML exists
- `apps/api/app/config.py` — cache TTL and concurrency settings
- `.env.example` — document the new settings

**Preserve**
- `normalize_url()` public behaviour for valid http(s) URLs
- Current identity success/failure messages where possible

**Database changes:** none; cache files under `data/cache/`  
**API changes:** none required  
**Frontend changes:** none  
**Dependencies:** none beyond current `httpx`  
**Tests:** localhost and private IPs blocked; cache hit skips network; same homepage fetched once per job; failed fetches are not cached as success  
**Acceptance:** zero duplicate homepage fetches within one job; blocked SSRF targets never requested  
**Rollback:** disable cache via config; keep SSRF checks

Initial cache TTL, all configurable:

| Data | TTL |
|---|---|
| Homepage / about / services | 24 hours |
| Careers | 12–24 hours |
| News | 1–3 hours |
| Temporary failures | short retry window, not a success cache |

---

## Phase 2 — Concurrent, relevance-based research

**Goal:** Independent internal, external, and news work can overlap, with a hard concurrency cap.

**Create**
- `apps/api/app/research/classify.py` — URL/page-type scoring
- `apps/api/tests/test_classify.py`
- `apps/api/tests/test_crawl_budget.py`

**Modify**
- `apps/api/app/research/crawl.py` — bounded concurrency, page budget, content-aware keep/drop
- `apps/api/app/research/search.py` — provider interface; no repeated identical fallback query unless the first provider failed
- `apps/api/app/config.py` — `research_concurrency` default 5; internal 5–8, external 3–5, news 3–4

**Preserve**
- Public-source-only collection
- Blocked social hosts
- Clarification behaviour

**Database changes:** none  
**API changes:** job message may include pages collected  
**Frontend changes:** optional later  
**Dependencies:** Phase 1 fetch service  
**Tests:** concurrency never exceeds the configured cap; privacy/terms pages rank below about/services; duplicate URLs are not fetched; one failed page does not abort the job  
**Acceptance:** crawl remains polite; source attribution preserved; Zype-style city landing pages no longer crowd out about/careers when those pages exist  
**Rollback:** set concurrency to 1 to restore sequential behaviour

Do not raise timeouts as a substitute for this work.

---

## Phase 3 — Identity quality

**Goal:** Separate URL and name flows; keep domain guessing as a last fallback; continue a clarification job instead of starting over.

**Create**
- `apps/api/tests/test_identity.py`

**Modify**
- `apps/api/app/identity.py` — reuse search/candidate data; prefer official domains over preview hosts when evidence supports it
- `apps/api/app/main.py` — allow clarification to continue an existing job
- `apps/api/app/schemas.py` — clarification continuation payload if needed
- `apps/web/app/page.tsx` — select candidate on the same job

**Preserve**
- Ambiguous-name clarification
- Direct URL input
- Existing completed reports

**Database changes:** none  
**API changes:** additive continuation of a clarification job; old POST body still works  
**Frontend changes:** candidate click continues the current job  
**Dependencies:** Phase 1 cache  
**Tests:** URL input; ambiguous `zype`; `qapitol ai` vs vercel preview; selected website continues without repeating Wikidata/search when candidates are already stored  
**Acceptance:** existing clarification UI still works if the new continuation path is unavailable  
**Rollback:** keep creating a new job on selection

Official-domain preference is a ranking change, not a silent rewrite of stored jobs.

---

## Phase 4 — Extraction quality and evidence

**Goal:** Compact evidence-first extraction, deterministic consolidation, and citation checks that the model cannot invent.

**Create**
- `apps/api/app/evidence.py`
- `apps/api/app/schemas_intelligence.py` or extend `schemas.py` with a versioned intelligence schema
- `apps/api/tests/test_evidence.py`
- `apps/api/tests/test_intelligence.py`

**Modify**
- `apps/api/app/intelligence.py` — smaller prompt, facts with source quotes, consolidation in Python
- `apps/api/app/llm.py` — usage metrics, bounded malformed-JSON retry, untrusted-source delimiters
- `apps/api/app/pipeline.py` — extraction failure becomes `partially_completed` or `failed`, not a silent empty completed report
- `apps/web/app/page.tsx` — keep current report fields working; show evidence links

**Preserve**
- Fact vs inference distinction already present on findings
- Limitation messages for missing HQ/industry/employees

**Database changes:** none  
**API changes:** additive evidence fields; old report fields remain until the UI is updated  
**Frontend changes:** show evidence status and clickable sources  
**Dependencies:** Phase 1–2 source quality  
**Tests:** invented citation rejected; quote must exist in the cited source; missing field stays unknown; conflicting locations remain visible; malformed JSON retries then fails closed  
**Acceptance:** every factual finding references a retrieved URL; Dubai is not stored as an Indian location unless a source says so; Zype-style LLM outage does not look like a successful empty profile  
**Rollback:** feature-flag the new extractor and keep the current Phase 1 extractor available

Do not increase context window until token counts from Phase 0/4 show it is required.

---

## Phase 5 — Job reliability

**Goal:** Stage persistence, recovery, cancellation, and honest status.

**Create**
- `apps/api/tests/test_jobs.py`

**Modify**
- `apps/api/app/jobs.py` — atomic writes; reload-from-disk updates; stage snapshots
- `apps/api/app/pipeline.py` — persist after identity, research, and extraction
- `apps/api/app/main.py` — cancel endpoint; non-daemon or recoverable worker
- `apps/api/app/schemas.py` — `cancelled`, `partially_completed`
- `apps/web/app/page.tsx` — stage progress from real job fields

**Preserve**
- Existing job JSON readability
- GET job endpoint

**Database changes:** still JSON in this phase  
**API changes:** `POST /accounts/research/{job_id}/cancel`; job includes stages  
**Frontend changes:** show stages, elapsed time, failed stage  
**Dependencies:** Phase 0 metrics  
**Tests:** restart recovery; cancel stops further fetches; retry is bounded  
**Acceptance:** a failed extraction does not discard collected sources  
**Rollback:** cancel endpoint can remain unused; JSON files stay

SQLite is deferred until this JSON lifecycle is reliable.

---

## Phase 6 — Offering knowledge and qualification

**Goal:** Load the five actual YAML files and evaluate a company against each offering.

**Create**
- `apps/api/app/knowledge.py`
- `apps/api/app/qualification.py`
- `apps/api/tests/test_knowledge.py`
- `apps/api/tests/test_qualification.py`
- `docs/QUALIFICATION_ENGINE.md` after the engine exists, not before

**Modify**
- `apps/api/app/pipeline.py` — qualification after validated intelligence
- `apps/api/app/schemas.py` — qualification results
- `apps/web/app/page.tsx` — five offering cards

**Preserve**
- Original YAML text and IDs: `sdm`, `ai_evaluation`, `voice_ai`, `ai_compliance`, `devrev_computer`
- Disqualifiers from the files, including “industry match alone is not evidence of fit”
- DevRev `approved_material_only` and messaging claim rules

**Database changes:** none  
**API changes:** report includes five qualification objects  
**Frontend changes:** qualification workspace  
**Dependencies:** Phase 4 intelligence/evidence  
**Tests:** all five files parse; missing evidence yields insufficient information, not automatic disqualification; industry-only match is not strong fit; one bounded LLM pass after deterministic matching  
**Acceptance:** pipeline consumes the knowledge files; no invented offering  
**Rollback:** qualification stage can be skipped; Phase 1 report remains

Do not make five independent large LLM calls.

---

## Phase 7 — Stakeholders and scoring

**Goal:** Role-based people discovery and two separate scores.

**Create**
- `apps/api/app/stakeholders.py`
- `apps/api/app/scoring.py`
- `apps/api/tests/test_stakeholders.py`
- `apps/api/tests/test_scoring.py`

**Modify**
- pipeline, schemas, frontend

**Preserve**
- No invented names, titles, emails, or profile URLs
- Shared stakeholder roles across offerings are searched once

**Database changes:** none yet  
**API changes:** stakeholders and scores on the report  
**Frontend changes:** stakeholder and score sections  
**Dependencies:** Phase 6  
**Tests:** duplicate people; unverified snippets are not recommended as current employees; missing public data is not a negative fit penalty; evidence coverage stored separately from fit score  
**Acceptance:** scores are computed in Python from documented rules  
**Rollback:** hide later sections; keep qualification

Scoring weights stay configurable and documented. They are not hardcoded as unexplained constants.

---

## Phase 8 — Recommendation, Stadium Pitch, outreach drafts

**Goal:** SDR-facing recommendation and unsent drafts.

**Create**
- `apps/api/app/recommend.py`
- `apps/api/app/pitch.py`
- `apps/api/app/outreach.py`
- tests for each

**Modify**
- pipeline, schemas, frontend

**Preserve**
- `knowledge/messaging/pitch-rules.yaml` and `claims.yaml`
- Human approval; no send path

**Database changes:** none  
**API changes:** recommendation, pitch, call script, email, LinkedIn drafts  
**Frontend changes:** edit and copy drafts  
**Dependencies:** Phases 6–7  
**Tests:** inferred problems labelled as hypotheses; DevRev claims stay within approved BRD text; drafts contain no fabricated relationships  
**Acceptance:** nothing is emailed or posted  
**Rollback:** omit generation stages

---

## Phase 9 — Storage migration, frontend workspace, Windows

**Goal:** Optional SQLite after JSON is stable; SDR workspace; Windows runbook.

**Create**
- migration scripts that import existing `data/jobs/*.json`
- `docs/ARCHITECTURE.md`
- `docs/PERFORMANCE_REPORT.md`
- `docs/DEPLOYMENT_WINDOWS.md`
- `docs/API_DOCUMENTATION.md`

**Modify**
- jobs persistence
- frontend layout if needed
- README

**Preserve**
- All existing job files
- Localhost bind

**Database changes:** SQLite only after approval of the migration plan  
**API changes:** none required if job JSON shape is preserved  
**Frontend changes:** full SDR workspace  
**Dependencies:** Phases 0–8 as applicable  
**Tests:** migration round-trip; Windows path handling  
**Acceptance:** old jobs still open; app runs without a dedicated GPU  
**Rollback:** keep JSON reader

Hatchet is not part of this plan unless durable independent workers become necessary.

---

## File inventory

### Preserve throughout

- `knowledge/offerings/*.yaml`
- `knowledge/messaging/*.yaml`
- `data/jobs/*.json`
- Current Phase 1 report contract until a compatible replacement is verified

### Likely modifications

- `apps/api/app/{main,config,schemas,jobs,identity,pipeline,intelligence,llm}.py`
- `apps/api/app/research/{fetch,search,crawl}.py`
- `apps/web/app/page.tsx`
- `apps/web/lib/types.ts`
- `.env.example`
- `README.md`

### Do not create empty placeholders

Documentation listed in the original specification is written when the corresponding capability exists and has been verified.

---

## Test strategy

No project tests exist today. Add `apps/api/tests/` first. Frontend tests follow once progress and later workspaces exist.

**Unit, no live web or LLM**
- URL canonicalisation and SSRF blocking
- Cache hit/miss and TTL
- Search relevance filter
- Page classification and budget
- Offering YAML parse of all five files
- Citation validation
- Malformed LLM JSON
- Scoring arithmetic
- Job JSON reload

**Fixture integration**
- Direct URL identity
- Ambiguous name → clarification
- Phase 1 report still produced

**Live benchmarks, after servers are running and approved**
- `https://qapitol.ai`
- `qapitol ai`
- one external company URL
- record median and later p95 duration, cache hits, pages fetched, LLM time

**Regression**
- Company identification
- Clarification selection
- Public research
- Current intelligence report

A phase is complete only when its tests have been run and the result recorded.

---

## Approval gates

Safe, isolated work after this plan: Phase 0 timers, unit tests with fixtures, SSRF checks, cache.

Requires explicit approval before starting:
- Clarification API change
- Extraction schema change that alters the current report
- SQLite migration
- Next.js upgrade
- Any paid search or hosted model
- Windows-only packaging that changes local Mac defaults

Next recommended action: Phase 0 baseline timers, then Phase 1 fetch/cache/SSRF.
