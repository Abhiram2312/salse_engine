# Qapitol SDR Research Engine

Internal AI research and lead-qualification engine for Qapitol SDRs.

**End environment:** Windows 11 laptop (Lenovo ThinkBook, Ryzen 3, 16 GB RAM).  
**Development and testing:** macOS.

The SDR enters a company name or website URL. The system identifies the company, researches public sources, classifies industry and employee size, qualifies all five Qapitol offerings, extracts named stakeholders when they appear, scores the account, and drafts a Stadium Pitch plus outreach. Nothing is sent automatically.

## What the engine does

1. Resolve a company name or URL, and ask for clarification when several sites match.
2. Crawl the company site and collect public mentions, news, and gap-fill pages.
3. Run a supervisor over specialist agents for identity, site research, industry, headcount, deep analysis, review, and qualification.
4. Broaden search when industry, employee size, or stakeholders are missing, then run one bounded follow-up if gaps remain.
5. Produce a source-backed report with scores, verified prospects, and draft-only outreach.
6. Let the SDR review tabs, export the report, and mark drafts as SDR-reviewed. A sales lead must approve after that. Nothing is sent automatically.

Current architecture: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Defaults for the Windows laptop

- Model: `qwen2.5:7b` or the LM Studio equivalent `qwen2.5-7b-instruct`
- Inference: CPU
- Context: 4096 tokens
- One local model at a time
- LLM servers:
  - Ollama: `http://127.0.0.1:11434/v1`
  - LM Studio: `http://127.0.0.1:1234/v1`

Copy `.env.example` to `.env` and set `LLM_PROVIDER`, `LLM_BASE_URL`, and `LLM_MODEL`.

## Prerequisites

- Node.js 20+
- Python 3.12 recommended; 3.11+ supported
- Ollama **or** LM Studio
- A local Qwen 2.5 model

## macOS development

```bash
cp .env.example .env

cd apps/api
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

In a second terminal:

```bash
cd apps/web
npm install
npm run dev
```

Open [http://127.0.0.1:3000](http://127.0.0.1:3000).  
API health: [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health).

Run API tests:

```bash
cd apps/api
.venv/bin/python -m unittest discover -s tests -v
```

## Windows end environment (PowerShell)

```powershell
Copy-Item .env.example .env

cd apps\api
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

In a second PowerShell window:

```powershell
cd apps\web
npm install
npm run dev
```

If script execution is blocked:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

## LLM setup

Ollama:

```bash
ollama pull qwen2.5:7b
```

LM Studio: load the local Qwen model, start the server on port `1234`, then set:

```env
LLM_PROVIDER=lmstudio
LLM_BASE_URL=http://127.0.0.1:1234/v1
LLM_MODEL=qwen2.5-7b-instruct
```

Use the exact model name shown by Ollama or LM Studio. If the local model is unavailable, the report still uses facts extracted directly from public sources.

## Guardrails

- Public sources only
- No fabricated companies, people, emails, or LinkedIn URLs
- Facts separated from assumptions
- Missing evidence lowers confidence and coverage
- Product claims stay limited to the BRD until approved Qapitol/DevRev material is added
- Outreach drafts only; nothing is emailed, posted, or dialled
- Private and localhost URLs are blocked
- An offering is treated as a fit only when a buying signal is present
- Drafts need SDR review, then sales-lead approval
- Research and knowledge tools run through the official MCP SDK over stdio
- Evaluation cases live in `evaluation/cases.yaml`; the 85% relevance gate stays closed until 20 cases are manually reviewed
