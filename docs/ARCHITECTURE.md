# Qapitol SDR Research Engine — Current Architecture

The SDR enters a company name or website. The engine identifies the company, researches public sources, and returns a source-backed report. Outreach is draft-only.

## Runtime

- UI: Next.js on `http://127.0.0.1:3000`
- API: FastAPI on `http://127.0.0.1:8000`
- Jobs: JSON files under `data/jobs/`, recovered on API startup if unfinished
- Durable local tasks, checkpoints, and audit events: SQLite at `data/sdr.sqlite`
- Cache: JSON files under `data/cache/`
- Knowledge: versioned `knowledge/offerings/*.yaml` and `knowledge/scoring/account.yaml`
- Model: one local OpenAI-compatible server, Ollama or LM Studio, queued one inference at a time
- Tools: official MCP SDK servers for Research and Qapitol Knowledge, used over stdio by default

## Agent sequence

A supervisor runs the agents, retries a failed agent once, and resumes from the last SQLite checkpoint. Industry and headcount run in parallel. Page retrieval is bounded and parallel. Local model inference stays queued one call at a time.

1. `identity` — resolve the company and official website
2. `site_research` — crawl the site and collect public mentions
3. `industry` and `headcount` — classify, then broaden search if needed
4. bounded follow-up — search again only for remaining gaps, and record why the loop ran or stopped
5. `deep_analysis` — extract source-backed company intelligence
6. `review` — keep only source-supported claims
7. `qualification` — offerings, verified prospects, scores, per-prospect pitches, outreach drafts

If industry, headcount, or stakeholders are missing, the relevant agent broadens public search and may use Wikidata.

## Report

A completed report includes:

- company intelligence
- findings with source URLs
- five offering fits
- named stakeholders when public sources state them
- scores computed in Python
- Stadium Pitch, including per-prospect and per-offering drafts
- editable email, LinkedIn, and cold-call drafts
- conflicts, agent steps, limitations, sources, and version stamps
- SSE job progress, markdown export, and a two-step local approval audit log
- Evaluation cases under `evaluation/cases.yaml`; the production quality gate stays closed until 20 cases are manually reviewed

Missing public evidence lowers coverage. It is not treated as a negative fit penalty. Names, emails, and LinkedIn URLs are never invented.

## Safety

- Public HTTP(S) sources only
- Localhost and private addresses are blocked
- Product claims stay limited to the BRD until approved material is added
- Nothing is emailed, posted, or dialled
