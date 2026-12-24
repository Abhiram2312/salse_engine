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

## Report contents

A completed report includes company intelligence, findings, sources, five offering fits, named stakeholders, scores, Stadium Pitch, outreach drafts, agent steps, and limitations. Outreach remains draft-only.
