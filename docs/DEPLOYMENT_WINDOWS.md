# Windows deployment

This is the end environment: Windows 11, Lenovo ThinkBook 14 G7 ARP, Ryzen 3 7335U, 16 GB RAM, CPU inference.

## Install

1. Install Node.js 20+ and Python 3.12 (3.11+ is supported).
2. Install Ollama or LM Studio.
3. Copy `.env.example` to `.env`.
4. For LM Studio, set:

```env
LLM_PROVIDER=lmstudio
LLM_BASE_URL=http://127.0.0.1:1234/v1
LLM_MODEL=qwen2.5-7b-instruct
MCP_TRANSPORT=stdio
```

## Start

API:

```powershell
cd apps\api
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

UI:

```powershell
cd apps\web
npm install
npm run dev
```

Keep one local model loaded. Do not start a second model server at the same time.

## Notes

- Bind stays on localhost.
- Job files remain under `data\jobs`.
- Page cache is written under `data\cache`.
- If 7B is too slow, switch to a smaller Qwen 2.5 model and update `LLM_MODEL`.
