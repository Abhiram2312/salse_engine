# Qapitol SDR Research Engine — Architecture Audit

This file is the 2026-12-23 baseline audit. Later work added agentic research, qualification, scoring, and draft outreach. See `docs/ARCHITECTURE.md` for the current system.

**Date:** 2026-12-23  
**Scope:** Repository `/Users/abhiram/Desktop/slse_eng`  
**Method:** Read-only inspection of source, configuration, knowledge files, and persisted job JSON. No application code was changed for this audit.  
**Status of claims:** Confirmed issues were traced in code or observed in stored job records. Potential issues are labelled as such. Performance numbers below are from stored `retrieved_at` timestamps, not instrumented stage timers. The current code records no durations.

---

## 1. Existing architecture

The repository is a Phase 1 research prototype. It identifies a company, collects public pages, and asks a local LLM for a company-intelligence report. Offering qualification, stakeholders, scoring, Stadium Pitch, and outreach drafts are not implemented.

| Layer | Actual implementation |
|---|---|
| Frontend | Next.js 15.1.3, React 19, single client page `apps/web/app/page.tsx` |
| Backend | FastAPI 0.115.6, `apps/api/app/main.py` |
| Jobs | In-memory dict plus JSON files under `data/jobs/`; one daemon thread per job |
| HTTP fetch | Synchronous `httpx.Client` created per request in `fetch.py` and `search.py` |
| Search | `ddgs`, DuckDuckGo HTML fallback, Wikidata, Google News RSS |
| Extraction | `trafilatura`, BeautifulSoup fallback |
| LLM | OpenAI-compatible chat completions; current `.env` uses LM Studio `http://127.0.0.1:1234/v1` and `qwen2.5-7b-instruct` |
| Storage | JSON job files; no SQLite |
| Knowledge | Five offering YAML files and two messaging YAML files exist; the live pipeline does not load them |
| Tests | No project tests |
| Docs | This audit and the implementation plan are the first `docs/` files |

### 1.1 Repository structure

```text
slse_eng/
  README.md
  .env / .env.example
  .gitignore
  knowledge/
    offerings/{sdm,ai-evaluation,voice-ai,ai-compliance,devrev-computer}.yaml
    messaging/{claims,pitch-rules}.yaml
  apps/api/
    requirements.txt
    app/{main,config,schemas,jobs,identity,pipeline,intelligence,llm}.py
    app/research/{fetch,search,crawl,__init__}.py
  apps/web/
    package.json
    app/{layout.tsx,page.tsx,globals.css}
    lib/types.ts
  data/jobs/*.json
```

Not present: `docs/` before this audit, tests, cache, asyncio crawler, evidence store, offering loader, qualification, scoring, stakeholders, pitch, outreach, SQLite, cancellation, or stage metrics.

### 1.2 Dependency map

```text
apps/web/app/page.tsx
  -> POST /accounts/research
  -> GET  /accounts/research/{job_id}   (poll every 2s, max 180 attempts)

apps/api/app/main.py
  -> jobs.create_job
  -> Thread(run_research_job, daemon=True)

apps/api/app/pipeline.py
  -> identity.resolve_company
       -> research.search.search_web
       -> research.fetch.fetch_page / fetch_json
  -> research.crawl.collect_research
       -> crawl_company_site -> fetch_page + fetch_html
       -> collect_public_mentions -> search_web / search_news / fetch_page
  -> intelligence.extract_intelligence
       -> llm.chat_json
  -> jobs.update_job
```

`config.settings.knowledge_path` is defined and unused. `PyYAML` is listed in `requirements.txt` and unused by application modules.

### 1.3 Current API

| Method | Path | Behaviour |
|---|---|---|
| GET | `/health` | Returns status and LLM provider/model/base URL |
| POST | `/accounts/research` | Creates a job and starts a daemon thread |
| GET | `/accounts/research/{job_id}` | Returns the current job, including full source text |

There is no cancel endpoint, no SSE endpoint, and no list-jobs endpoint.

### 1.4 Current job statuses

`queued`, `resolving`, `needs_clarification`, `researching`, `extracting`, `completed`, `failed`.

The specification’s later stages (`qualifying`, `discovering_stakeholders`, `scoring`, `generating_pitch`, `generating_outreach`, `cancelled`, `partially_completed`) do not exist.

---

## 2. Current execution flow

### 2.1 User input to report

1. The SDR submits `query` and optional `selected_website` from `apps/web/app/page.tsx`.
2. `start_research()` in `main.py` creates a job and starts `run_research_job` on a daemon thread.
3. Status becomes `resolving`.
4. `resolve_company()`:
   - URL input, or clarification `selected_website`, calls `resolve_from_url()` and `fetch_page(homepage)`.
   - Name input calls Wikidata, two web searches, optional `.com/.in/.ai` guesses if no candidates exist, then homepage verification for each candidate, then homepage fetch again for the winner.
   - If several close candidates remain, the job becomes `needs_clarification`. The UI starts a **new** job with `selected_website`.
5. Status becomes `researching`.
6. `crawl_company_site()` fetches the homepage with `fetch_page`, then fetches the homepage again with `fetch_html` to discover links, then sequentially fetches up to 7 internal pages, sleeping 0.6s after each successful fetch.
7. `collect_public_mentions()` runs four sequential web searches, sequentially fetches up to 8 external pages, then searches news and fetches or keeps RSS snippets.
8. `pipeline.py` marks India relevance if retrieved text contains `india`, `bengaluru`, or `bangalore`.
9. Status becomes `extracting`.
10. `extract_intelligence()` packs source excerpts and makes one blocking `chat_json()` call.
11. Findings whose `source_url` loosely matches a retrieved URL are kept.
12. The report is written to the job JSON. The UI renders intelligence, findings, limitations, and sources.

### 2.2 Direct website flow versus company-name flow

These flows already exist, but they share the same fetch helpers and do not reuse the identity homepage during crawl.

**Direct website / selected website**

- `looks_like_url()` or `selected_website` → `normalize_url()` → `fetch_page()`.
- If `expected_name` is present, the homepage must mention the first query token.
- Crawl then downloads the homepage again.

**Company name**

- `find_candidates()` searches Wikidata and the web.
- Domain guessing runs only when no candidates were found.
- Each candidate homepage is fetched for verification.
- The chosen homepage is fetched again.
- Crawl fetches it a third time, then a fourth time for HTML link discovery.

### 2.3 Observed job records

| Job ID | Query | Status | Observation |
|---|---|---|---|
| `c4760b29003a451bb6cdc6995195e97e` | HDFC Bank | `needs_clarification` | Historical record from before the relevance filter. Candidates were unrelated satta sites. Current `search.py` now filters on the first query token. This file was not rewritten. |
| `2ca0ffafecb74ed0b6f9eaf87d053a7a` | qapitol ai | `needs_clarification` | Candidates: `https://qapitol.ai` and `https://qapitol-website.vercel.app`, both score 0.82 |
| `18748fdbe10548eab3c3c6c377ae5e1b` | qapitol ai | `completed` | Company pages `07:00:12`–`07:00:17`; duplicate homepage as `web_search` at `07:00:19`; news snippets at `07:00:25`–`07:00:26`. Two findings. HQ, industry, and employees unconfirmed. `indian_locations` includes Dubai. |
| `aa432eab879044e9b156747b730a7618` | qapitol ai | `completed` | Earlier CLI run. Sources `06:54:44`–`06:55:06`. Company name stored as `Qapitol QA`. One finding. External sources included Tracxn and AmbitionBox. |
| `be013695c47e464c8c7ea1600c1f7b2f` | zype | `needs_clarification` | Three distinct companies: zypedigital.com, zype.com, getzype.com |
| `5b0034ce0d804dbca5102833caf43d9c` | zype | `completed` | Selected `https://www.getzype.com`. Sources `07:03:08`–`07:03:33`. Crawl collected city loan landing pages and product terms. External search also retrieved `https://www.zype.com/`, a different company. LLM call failed; intelligence fields empty; job still marked `completed`. |

Crawl duration from first to last company-page timestamp is about 5–7 seconds for these Qapitol/Zype records, plus later search/news time. Total job duration is not stored. The UI previously remained on extraction for more than a minute after crawl. That observation is from the live session, not from persisted timers.

---

## 3. Existing components

| File | Responsibility |
|---|---|
| `apps/api/app/main.py` | FastAPI app, CORS, job start/read |
| `apps/api/app/config.py` | Settings from `.env`; research limits; unused `knowledge_path` |
| `apps/api/app/schemas.py` | Pydantic request/job/report models |
| `apps/api/app/jobs.py` | In-memory jobs and JSON persistence |
| `apps/api/app/identity.py` | URL vs name resolution, Wikidata, domain guessing, clarification |
| `apps/api/app/research/fetch.py` | URL normalize, HTML/JSON fetch, text extraction |
| `apps/api/app/research/search.py` | Web/news search, host filters, query-token matching |
| `apps/api/app/research/crawl.py` | Internal crawl, external mentions, news |
| `apps/api/app/intelligence.py` | Source packing, one LLM extraction, finding filter |
| `apps/api/app/llm.py` | Chat completions and JSON parse from free text |
| `apps/api/app/pipeline.py` | Sequential Phase 1 orchestration |
| `apps/web/app/page.tsx` | Form, polling, clarification, Phase 1 report |
| `apps/web/lib/types.ts` | Frontend types matching current API |

### 3.1 Offering knowledge files

All five files were read in full. Format is YAML. They are BRD stubs, not the richer schema in the later specification.

| File | `id` | Actual contents |
|---|---|---|
| `knowledge/offerings/sdm.yaml` | `sdm` | Masking, PII, synthetic test data. Disqualifier: data volume alone is not SDM need. Industry match alone is not fit. |
| `knowledge/offerings/ai-evaluation.yaml` | `ai_evaluation` | Independent AI evaluation, RAG, agents. Disqualifier: AI adoption is not evaluation need. |
| `knowledge/offerings/voice-ai.yaml` | `voice_ai` | Voice agent evaluation. Disqualifier: generic chatbot/IVR is not enough. |
| `knowledge/offerings/ai-compliance.yaml` | `ai_compliance` | `frameworks.currently_supported`: EU AI Act, India DPDP, ISO/IEC 42001, NIST AI RMF. `upcoming_or_unconfirmed` is empty. |
| `knowledge/offerings/devrev-computer.yaml` | `devrev_computer` | `claims_policy: approved_material_only`. AirSync and Computer Memory are listed. |

Also present and unused:

- `knowledge/messaging/claims.yaml` — claims limited to BRD; no invented integrations or ROI.
- `knowledge/messaging/pitch-rules.yaml` — Stadium Pitch structure, email 110–130 words, LinkedIn max 580 characters, drafts unsent.

Common offering fields: `id`, `name`, `status`, `what_we_offer`, `ideal_prospects` or frameworks, `buying_signals`, `primary_stakeholders`, `disqualifiers`.

---

## 4. Confirmed performance bottlenecks

These are confirmed from source. They are not yet quantified with stage timers.

| Issue ID | Bottleneck | Evidence |
|---|---|---|
| PERF-01 | Sequential page fetching | `crawl.py` fetches one URL, then `time.sleep(0.6)` |
| PERF-02 | Duplicate homepage downloads | Identity `fetch_page`; crawl `fetch_page`; crawl `fetch_html` of the same homepage |
| PERF-03 | New HTTP client per request | `fetch.py` and `search.py` construct `httpx.Client` on every call |
| PERF-04 | No page cache | No cache module. `.gitignore` mentions `data/cache/`, but nothing writes it |
| PERF-05 | Sequential independent research | Internal crawl, then four web searches, then news. No overlap |
| PERF-06 | Search fallback repeats work | `search_web()` tries `ddgs`, then HTML search if filtered results are empty |
| PERF-07 | Domain guessing can fan out | Up to 12 homepage URLs when search and Wikidata return nothing |
| PERF-08 | One large local LLM call | `intelligence.py` + `llm.py`; 7B model; 4096 context; long JSON output |
| PERF-09 | No LLM or stage metrics | No token counts, prompt duration, or generation duration |
| PERF-10 | Duplicate homepage retained as a second source | Job `18748fdb...` stores both `https://qapitol.ai` and `https://qapitol.ai/` |
| PERF-11 | Low-value pages consume the page budget | Zype job stored city loan pages and product terms instead of higher-value company pages |
| PERF-12 | UI hides the wait | Single status string; no elapsed time, page count, or stage list |

The specification’s 30–45 second Phase 1 target is **not yet measured**. Current evidence shows crawl/search can finish in tens of seconds, while local extraction is the longer observed wait. Windows CPU inference is expected to be slower than this Mac; that has not been benchmarked on the ThinkBook.

`llm_context_tokens * 3` is used as a character budget in `_source_pack()`. That is not a token count. Whether the current prompt actually exceeds 4096 tokens has not been measured.

---

## 5. Confirmed architectural problems

| Issue ID | Priority | Component | File | Function | Current behaviour | Root cause | Proposed fix | Dependencies | Risk | Expected benefit | Verification |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ARCH-01 | Critical | Knowledge | `config.py`, pipeline | `knowledge_path` | Offering YAML is never loaded | No loader or qualification stage | Parse the five files as-is and validate all five load | None | Low if read-only | Enables later qualification | Unit test that all five files parse |
| ARCH-02 | High | Jobs | `main.py` | `start_research` | Daemon thread per job | In-flight work dies on process exit | Persist stage state; recover incomplete jobs after restart | Job schema | Medium | Jobs survive API restart | Kill API mid-job and reload |
| ARCH-03 | High | Jobs | `jobs.py` | `update_job` | `_jobs[job_id]` KeyError if the process restarted and the job was never reloaded into memory | Update path does not load from disk | Load-or-fail explicitly | ARCH-02 | Low | Restart-safe updates | Restart then update a stored job |
| ARCH-04 | High | Identity | `identity.py`, `page.tsx` | `resolve_company`, `runResearch` | Clarification starts a new job and repeats search | Candidates are not reused | Continue the original job after selection | API + UI | Medium | Faster clarification path | Select a candidate and confirm search is not repeated |
| ARCH-05 | High | Crawl | `crawl.py` | `collect_research` | Internal, external, and news research run strictly in sequence | Single-threaded orchestration | Bounded concurrent research after identity | Fetch service | Medium | Lower wall-clock research time | Fixture crawl with concurrency=5 |
| ARCH-06 | Medium | Search | `search.py` | `search_web` | One free provider plus HTML fallback | No provider interface | Provider abstraction with recorded metadata | None | Low | Swap providers without rewriting crawl | Provider failure test |
| ARCH-07 | Medium | Config | `config.py`, `.env` | `Settings` | Code defaults are Ollama/`qwen2.5:7b`; `.env` is LM Studio/`qwen2.5-7b-instruct` | Defaults were not updated with the live machine | Align documented defaults with supported providers | README | Low | Fewer setup mistakes | Health endpoint vs `.env` |
| ARCH-08 | Medium | Docs | `README.md` | n/a | README still says research is unimplemented | Stale after Phase 1 | Update after the next approved code change | None | Low | Accurate runbook | Manual review |

---

## 6. Data-flow problems

| Issue ID | Priority | File | Function | Current behaviour | Root cause | Proposed fix |
|---|---|---|---|---|---|---|
| DATA-01 | High | `schemas.py`, `intelligence.py` | `CompanyIntelligence` | Fields are bare values with no evidence, status, or date | Schema was built for a short Phase 1 report | Versioned intelligence schema with value, status, and evidence references |
| DATA-02 | High | `intelligence.py` | `_match_source_url` | Prefix matching can accept a near-match URL | Loose normalisation | Exact match against retrieved URLs after canonicalisation |
| DATA-03 | High | `pipeline.py` | `run_research_job` | Job `5b0034ce...` completed with empty intelligence after LLM failure | Extraction errors become limitations, not job failure or partial completion | Mark `partially_completed` or `failed` when extraction cannot run |
| DATA-04 | High | `crawl.py` | `collect_public_mentions` | Zype job included `https://www.zype.com/`, a different company | External results are filtered by the token `zype` only | Require host/company consistency after identity is confirmed |
| DATA-05 | Medium | `crawl.py` | `_append_unique` | `https://qapitol.ai` and `https://qapitol.ai/` are treated as different | Dedup uses raw URL equality | Canonical URL key |
| DATA-06 | Medium | `crawl.py` | `_news_document_from_result` | News documents store Google RSS HTML | Snippet is kept as-is when the article cannot be fetched | Strip HTML; keep title, snippet, and original URL |
| DATA-07 | Medium | `pipeline.py` | India relevance check | Substring match on combined text | No evidence record | Derive India relevance from extracted locations with sources |
| DATA-08 | Medium | `intelligence.py` | finding filter | Evidence text is not checked against the cited source | LLM output is trusted after URL match | Require the supporting quote to appear in the cited source, or mark unconfirmed |
| DATA-09 | Medium | job `18748fdb...` | extraction | Dubai listed under `indian_locations`; HQ/industry/employees empty despite careers and about pages | Model output is not consolidated against sources | Deterministic field extraction plus evidence consolidation |
| DATA-10 | Low | `jobs.py` | `_persist` | Full page text is stored inside each job JSON | No document store split | Keep raw/extracted text on disk; store references in the job record |

---

## 7. LLM-related problems

| Issue ID | Priority | File | Function | Current behaviour | Root cause | Proposed fix |
|---|---|---|---|---|---|---|
| LLM-01 | Critical | `intelligence.py` | `extract_intelligence` | One large reading pack asks for a full profile plus 8–12 findings | Extraction and consolidation are one call | Evidence-first compact extraction, then deterministic consolidation |
| LLM-02 | High | `llm.py` | `chat_json` | Free-text JSON parse; no schema-constrained decoding; no retry | Minimal client | Bounded retry on malformed JSON; Pydantic validation |
| LLM-03 | High | `llm.py` | `chat_json` | No `max_tokens`; no usage metrics | Client ignores response usage | Record prompt/completion tokens and durations |
| LLM-04 | High | `intelligence.py` | prompts | Source text is inserted as untrusted content with only a short system instruction | No prompt-injection boundary | Delimit untrusted sources; never follow instructions found in pages |
| LLM-05 | Medium | `config.py` | `llm_timeout_seconds=180` | A slow 7B call can occupy the only worker for three minutes | No stage timeout distinct from HTTP timeout | Stage timeout and visible failure |
| LLM-06 | Medium | `llm.py` | provider | Business logic calls LM Studio/Ollama URL directly | No provider interface | Configurable OpenAI-compatible provider |
| LLM-07 | Medium | target hardware | n/a | 7B on 16 GB CPU is the current default | Not yet benchmarked on Windows | Benchmark 7B/3B/1.5B before changing the default |

Potential, not measured: the current prompt may or may not fit in 4096 tokens. Do not raise context until token counts are recorded.

---

## 8. Frontend limitations

| Issue ID | Priority | File | Current behaviour | Proposed fix |
|---|---|---|---|---|
| UI-01 | High | `page.tsx` | One status message while the model runs | Stage list, elapsed time, pages collected, current operation |
| UI-02 | Medium | `page.tsx` | Polling only; 180 × 2s timeout | Keep polling as fallback; add SSE later |
| UI-03 | Medium | `page.tsx` | Clarification starts a new job | Continue the original job |
| UI-04 | Medium | `page.tsx` | Phase 1 report only | Add qualification, stakeholders, pitch, and draft workspaces after those backends exist |
| UI-05 | Low | `page.tsx` | Default query is hardcoded to `qapitol ai` | Empty default or last query |
| UI-06 | Low | `page.tsx` | No copy/edit controls | Needed only when outreach drafts exist |

Preserve the current form, clarification cards, and Phase 1 report until replacements are verified.

---

## 9. Storage limitations

| Issue ID | Priority | File | Current behaviour | Proposed fix |
|---|---|---|---|---|
| STOR-01 | Medium | `jobs.py` | JSON files plus process memory | Keep JSON until Phase 1 is stable; then SQLite with migration |
| STOR-02 | Medium | `jobs.py` | `write_text` is not atomic | Write temp file then replace |
| STOR-03 | Medium | job JSON | Full extracted text is embedded | Store large text beside the job; keep references |
| STOR-04 | Low | `data/jobs/` | No backup procedure | Document copy-before-migrate |

Do not delete existing job files.

---

## 10. Security concerns

| Issue ID | Priority | File | Function | Current behaviour | Root cause | Proposed fix |
|---|---|---|---|---|---|---|
| SEC-01 | Critical | `fetch.py` | `fetch_html`, `fetch_json` | User-supplied URLs are fetched; redirects are followed; no private-IP check | No SSRF guard | Block localhost, loopback, private, link-local, and metadata addresses; re-validate every redirect |
| SEC-02 | High | `intelligence.py` | prompt assembly | Page text can contain instructions | Untrusted content is not isolated | Treat all retrieved text as data |
| SEC-03 | Medium | `main.py` | `/health` | Exposes LLM base URL | Convenience health payload | Acceptable for local-only bind; do not expose beyond localhost |
| SEC-04 | Medium | `main.py` | CORS | Localhost origins only; API binds `127.0.0.1` | Current local setup | Keep local bind; add auth only if the app is exposed |
| SEC-05 | Low | outreach | n/a | No send path exists | Feature not built | Keep drafts unsent when outreach is added |

Potential: `next@15.1.3` previously produced an npm advisory during setup. That advisory was not re-checked in this audit pass.

---

## 11. Missing features

Confirmed absent from the live pipeline:

1. Qapitol offering qualification
2. Stakeholder identification
3. Account attractiveness scoring
4. Offering fit scoring
5. Offering recommendation
6. Stadium Pitch generation
7. Call script generation
8. Email draft generation
9. LinkedIn outreach draft generation
10. Complete SDR intelligence report covering the later stages

Also absent: evidence IDs, conflict handling, job cancellation, stage persistence, Windows deployment document, and project tests.

---

## 12. Technical debt

- `README.md` still describes a scaffold.
- `knowledge_path` and PyYAML are unused.
- `max_site_pages` and `max_internal_pages` overlap; crawl stops at `max_site_pages`.
- Identity uses `looks_like_company_site()`; research fetch uses only `is_blocked_host()`. AmbitionBox was stored in job `aa432eab...`.
- `PRIORITY_HINTS` includes short tokens such as `ai` and `job`, which match many URLs.
- Crawl prefers URL keywords and does not validate page content after extraction.
- `extract_text()` falls back to full-page BeautifulSoup text, which can include navigation.
- Job `aa432eab...` stored the company name `Qapitol QA`; later identity cleaning improved this, but historical files remain.
- No logging configuration beyond whatever Uvicorn prints.
- No `max_tokens` on the LLM request.

---

## 13. Proposed architecture

Evolve the current FastAPI + Next.js application. Do not replace it.

```text
SDR input
  -> identity (URL flow or name flow)
  -> shared fetch service + page cache + SSRF checks
  -> concurrent internal / external / news research
  -> deduplication
  -> evidence store
  -> compact intelligence extraction
  -> evidence validation
  -> offering knowledge load
  -> deterministic qualification, then one bounded LLM pass
  -> stakeholder discovery for recommended roles
  -> deterministic scoring
  -> recommendation
  -> Stadium Pitch and outreach drafts
  -> SDR review; nothing is sent
```

Constraints:

- One local model at a time on the Windows laptop.
- Concurrency starts at 5 HTTP fetches and remains configurable.
- JSON jobs remain until a planned SQLite migration.
- No Redis, Postgres, Hatchet, vector database, or paid search API unless later evidence requires it.
- Offering content comes only from the five YAML files and the messaging rules.

---

## 14. Recommended implementation order

1. Baseline timers and this documentation.
2. Shared fetch, SSRF checks, cache, duplicate-homepage elimination.
3. Relevance-based crawl and search-provider cleanup.
4. Evidence-first extraction and citation validation.
5. Job-state persistence, recovery, cancellation, observability.
6. Offering knowledge load and qualification.
7. Stakeholders and scoring.
8. Recommendation, Stadium Pitch, outreach drafts, frontend workspaces.
9. Windows benchmarks and deployment notes.

SQLite should follow a stable Phase 1 path and a migration that preserves `data/jobs/*.json`.

---

## 15. Differences from the specification

The specification describes a full SDR platform. The repository currently implements Phase 1 only. Offering files exist but are unused. There is no evidence store, scoring, stakeholders, pitch, outreach, SQLite, tests, or prior `docs/`. Current job statuses are a smaller set than the specification’s target lifecycle. Current intelligence schema is a short Phase 1 object, not the versioned evidence-backed schema.

These differences are expected. Implementation should extend the current application rather than replace it.
