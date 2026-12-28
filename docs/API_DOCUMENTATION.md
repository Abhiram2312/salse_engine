# API

Base URL: `http://127.0.0.1:8000`

## `GET /health`

Returns service status and the configured local model.

## `POST /accounts/research`

```json
{
  "query": "qapitol ai",
  "selected_website": null,
  "job_id": null
}
```

Starts a research job. If `job_id` and `selected_website` are both set, the existing clarification job continues.

## `GET /accounts/research/{job_id}`

Returns job status, candidates, performance, and the report when ready.

## `POST /accounts/research/{job_id}/cancel`

Marks an in-flight job as cancelled.

## `GET /accounts/research/{job_id}/events`

Server-sent events for job progress. The stream ends when the job reaches a terminal status.

## `GET /accounts/research/{job_id}/export`

Downloads a markdown summary of the completed report.

## `POST /accounts/research/{job_id}/approve?draft_id=&role=`

Two-step local approval. `role=sdr` marks the draft as SDR-reviewed. `role=sales_lead` can approve only after SDR review. Nothing is sent.

## Report contents

A completed report includes company intelligence, findings, sources, five offering fits, named stakeholders, scores, Stadium Pitch, per-prospect drafts, conflicts, agent steps, limitations, and prompt/model/score versions. Outreach remains draft-only.
