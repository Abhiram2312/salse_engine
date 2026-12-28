"use client";

import { FormEvent, useEffect, useMemo, useState } from "react";
import type { OutreachDrafts, ResearchJob } from "../lib/types";

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://127.0.0.1:8000";

const TERMINAL = new Set([
  "needs_clarification",
  "completed",
  "partially_completed",
  "failed",
  "cancelled",
]);

const TABS = [
  "overview",
  "evidence",
  "offerings",
  "prospects",
  "drafts",
  "audit",
] as const;

type Tab = (typeof TABS)[number];

async function startResearch(
  query: string,
  selectedWebsite?: string,
  jobId?: string,
) {
  const response = await fetch(`${API_BASE}/accounts/research`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      query,
      selected_website: selectedWebsite || null,
      job_id: jobId || null,
    }),
  });
  if (!response.ok) {
    throw new Error("Could not start research.");
  }
  return (await response.json()) as ResearchJob;
}

async function readResearch(jobId: string) {
  const response = await fetch(`${API_BASE}/accounts/research/${jobId}`);
  if (!response.ok) {
    throw new Error("Could not read research job.");
  }
  return (await response.json()) as ResearchJob;
}

function ListBlock({ title, items }: { title: string; items: string[] }) {
  if (!items.length) {
    return null;
  }
  return (
    <div className="block">
      <h3>{title}</h3>
      <ul>
        {items.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </div>
  );
}

export default function HomePage() {
  const [query, setQuery] = useState("qapitol ai");
  const [job, setJob] = useState<ResearchJob | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [tab, setTab] = useState<Tab>("overview");
  const [selectedDraftId, setSelectedDraftId] = useState<string>("");
  const [emailSubject, setEmailSubject] = useState("");
  const [emailBody, setEmailBody] = useState("");
  const [linkedinMessage, setLinkedinMessage] = useState("");
  const [callScript, setCallScript] = useState("");

  const report = job?.report;
  const drafts = report?.outreach_drafts?.length
    ? report.outreach_drafts
    : report?.outreach
      ? [report.outreach]
      : [];
  const selectedDraft: OutreachDrafts | undefined =
    drafts.find((item) => item.draft_id === selectedDraftId) || drafts[0];

  useEffect(() => {
    setEmailSubject(selectedDraft?.email_subject || "");
    setEmailBody(selectedDraft?.email_body || "");
    setLinkedinMessage(selectedDraft?.linkedin_message || "");
    setCallScript(selectedDraft?.cold_call_script || "");
  }, [selectedDraft]);

  useEffect(() => {
    const jobId = new URLSearchParams(window.location.search).get("job");
    if (!jobId) {
      return;
    }
    void readResearch(jobId)
      .then((next) => {
        setJob(next);
        setQuery(next.query);
      })
      .catch(() => {
        setError("Could not load that research job.");
      });
  }, []);

  const statusLabel = useMemo(() => {
    if (!job) return "";
    if (job.status === "needs_clarification") {
      return "Select the correct company to continue.";
    }
    if (job.status === "completed") {
      return "Research complete.";
    }
    if (job.status === "partially_completed") {
      return "Research finished with incomplete stages. Review the limitations.";
    }
    if (job.status === "failed") {
      return job.error || "Research failed.";
    }
    if (job.status === "cancelling") {
      return "Cancellation requested.";
    }
    if (job.status === "cancelled") {
      return "Research cancelled.";
    }
    return job.message || "Researching public sources.";
  }, [job]);

  async function poll(jobId: string) {
    for (let attempt = 0; attempt < 180; attempt += 1) {
      const next = await readResearch(jobId);
      setJob(next);
      if (TERMINAL.has(next.status)) {
        return next;
      }
      await new Promise((resolve) => setTimeout(resolve, 2000));
    }
    throw new Error("Research timed out.");
  }

  async function watch(jobId: string) {
    return new Promise<ResearchJob>((resolve, reject) => {
      const source = new EventSource(
        `${API_BASE}/accounts/research/${jobId}/events`,
      );
      const finish = async () => {
        source.close();
        try {
          const next = await readResearch(jobId);
          setJob(next);
          resolve(next);
        } catch (err) {
          reject(err);
        }
      };
      source.addEventListener("task_completed", () => {
        void readResearch(jobId).then(setJob).catch(() => undefined);
      });
      source.addEventListener("job_completed", () => {
        void finish();
      });
      source.onerror = () => {
        source.close();
        void poll(jobId).then(resolve).catch(reject);
      };
    });
  }

  async function runResearch(selectedWebsite?: string) {
    const trimmed = query.trim();
    if (trimmed.length < 2) {
      setError("Enter a company name or website URL.");
      return;
    }
    setBusy(true);
    setError("");
    setTab("overview");
    try {
      const started = await startResearch(
        trimmed,
        selectedWebsite,
        selectedWebsite ? job?.job_id : undefined,
      );
      setJob(started);
      await watch(started.job_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Research failed.");
    } finally {
      setBusy(false);
    }
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    void runResearch();
  }

  return (
    <main>
      <h1>Qapitol SDR Research Engine</h1>
      <p>
        Enter a company name or website URL. The report uses public sources for
        company intelligence, offering fit, named stakeholders when they appear,
        and a draft Stadium Pitch. Nothing is sent to prospects.
      </p>

      <form className="card" onSubmit={onSubmit}>
        <label htmlFor="company">Company name or website URL</label>
        <input
          id="company"
          name="company"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="Example: qapitol ai or https://qapitol.ai"
        />
        <button type="submit" disabled={busy}>
          {busy ? "Researching..." : "Research account"}
        </button>
        <p className="note">
          Uses public sources and the local LM Studio model. Nothing is sent to
          prospects.
        </p>
      </form>

      {error ? <p className="error">{error}</p> : null}

      {job ? (
        <section className="card">
          <h2>Job status</h2>
          <p className="note">{statusLabel}</p>
          {job.error && job.status === "failed" ? (
            <p className="error">{job.error}</p>
          ) : null}
          {busy && job.status !== "needs_clarification" ? (
            <button
              type="button"
              onClick={() => {
                void fetch(`${API_BASE}/accounts/research/${job.job_id}/cancel`, {
                  method: "POST",
                });
              }}
            >
              Cancel research
            </button>
          ) : null}
        </section>
      ) : null}

      {job?.status === "needs_clarification" ? (
        <section className="card">
          <h2>Select the correct company</h2>
          <div className="candidates">
            {job.candidates.map((candidate) => (
              <button
                key={`${candidate.website}-${candidate.source_url}`}
                type="button"
                className="candidate"
                disabled={busy}
                onClick={() => void runResearch(candidate.website || undefined)}
              >
                <strong>{candidate.name}</strong>
                <span>{candidate.website}</span>
                <span>{candidate.snippet}</span>
              </button>
            ))}
          </div>
        </section>
      ) : null}

      {report ? (
        <>
          <section className="card">
            <div className="tabs">
              {TABS.map((item) => (
                <button
                  key={item}
                  type="button"
                  className={tab === item ? "tab active" : "tab"}
                  onClick={() => setTab(item)}
                >
                  {item}
                </button>
              ))}
            </div>
            <button
              type="button"
              onClick={() => {
                if (!job) return;
                void fetch(
                  `${API_BASE}/accounts/research/${job.job_id}/export`,
                ).then(async (response) => {
                  if (!response.ok) return;
                  const text = await response.text();
                  const blob = new Blob([text], { type: "text/markdown" });
                  const url = URL.createObjectURL(blob);
                  const link = document.createElement("a");
                  link.href = url;
                  link.download = `${report.company.name}-research.md`;
                  link.click();
                  URL.revokeObjectURL(url);
                  setJob(await readResearch(job.job_id));
                });
              }}
            >
              Export report
            </button>
            <p className="note">
              Knowledge {report.knowledge_version || "unversioned"} · Prompt{" "}
              {report.prompt_version || "unversioned"} · Model{" "}
              {report.model_version || "unspecified"} · Score{" "}
              {report.score_version || "unversioned"}
            </p>
          </section>

          {tab === "overview" ? (
            <>
              <section className="card">
                <h2>Company intelligence</h2>
                <p>
                  <strong>
                    {report.intelligence.company_name || report.company.name}
                  </strong>
                  {" · "}
                  <a
                    href={report.company.website}
                    target="_blank"
                    rel="noreferrer"
                  >
                    {report.company.website}
                  </a>
                </p>
                <p className="note">{report.company.india_relevance}</p>
                <dl className="facts">
                  <div>
                    <dt>Headquarters</dt>
                    <dd>{report.intelligence.headquarters || "Not confirmed"}</dd>
                  </div>
                  <div>
                    <dt>Industry</dt>
                    <dd>{report.intelligence.industry || "Not confirmed"}</dd>
                  </div>
                  <div>
                    <dt>Business model</dt>
                    <dd>
                      {report.intelligence.business_model || "Not confirmed"}
                    </dd>
                  </div>
                  <div>
                    <dt>Employees</dt>
                    <dd>
                      {report.intelligence.employee_strength || "Not confirmed"}
                    </dd>
                  </div>
                </dl>
                <ListBlock
                  title="Indian locations"
                  items={report.intelligence.indian_locations}
                />
                <ListBlock
                  title="Products and services"
                  items={report.intelligence.products_services}
                />
                <ListBlock
                  title="Technology notes"
                  items={report.intelligence.technology_notes}
                />
                <ListBlock title="AI notes" items={report.intelligence.ai_notes} />
                <ListBlock
                  title="Business triggers"
                  items={report.intelligence.trigger_notes}
                />
                <ListBlock
                  title="Customers or markets"
                  items={report.intelligence.customers_or_markets}
                />
              </section>

              {report.scores ? (
                <section className="card">
                  <h2>Account scores</h2>
                  <p className="note">
                    Scores are computed from retrieved evidence. Missing public
                    data lowers coverage and is not treated as a negative fit
                    penalty.
                  </p>
                  <dl className="facts">
                    <div>
                      <dt>Account priority</dt>
                      <dd>
                        {report.scores.account_priority}
                        {report.scores.tier ? ` · Tier ${report.scores.tier}` : ""}
                      </dd>
                    </div>
                    <div>
                      <dt>Evidence coverage</dt>
                      <dd>{report.scores.evidence_coverage}</dd>
                    </div>
                    <div>
                      <dt>Offering fit</dt>
                      <dd>{report.scores.offering_fit}</dd>
                    </div>
                    <div>
                      <dt>India relevance</dt>
                      <dd>{report.scores.india_relevance}</dd>
                    </div>
                    <div>
                      <dt>Stakeholder coverage</dt>
                      <dd>{report.scores.stakeholder_coverage}</dd>
                    </div>
                    <div>
                      <dt>Trigger coverage</dt>
                      <dd>{report.scores.trigger_coverage}</dd>
                    </div>
                  </dl>
                </section>
              ) : null}

              {report.pitch ? (
                <section className="card">
                  <h2>Draft Stadium Pitch</h2>
                  <p className="note">Draft only. Nothing is sent to prospects.</p>
                  <p>{report.pitch.main_pitch}</p>
                  <p>
                    <strong>Discovery question:</strong>{" "}
                    {report.pitch.discovery_question}
                  </p>
                </section>
              ) : null}

              <section className="card">
                <h2>Limitations</h2>
                {report.limitations.filter(
                  (item) =>
                    !item.includes("retrieved page") &&
                    !item.includes("not sent to the model") &&
                    !item.includes("Model enrichment"),
                ).length ? (
                  <ul>
                    {report.limitations
                      .filter(
                        (item) =>
                          !item.includes("retrieved page") &&
                          !item.includes("not sent to the model") &&
                          !item.includes("Model enrichment"),
                      )
                      .map((item) => (
                        <li key={item}>{item}</li>
                      ))}
                  </ul>
                ) : (
                  <p className="note">No limitations were recorded.</p>
                )}
              </section>
            </>
          ) : null}

          {tab === "evidence" ? (
            <>
              <section className="card">
                <h2>Findings</h2>
                {report.findings.length ? (
                  <div className="findings">
                    {report.findings.map((finding) => (
                      <article key={`${finding.claim}-${finding.source_url}`}>
                        <p>
                          <strong>{finding.claim}</strong>
                        </p>
                        <p className="note">
                          {finding.category} · {finding.kind} ·{" "}
                          {finding.confidence}
                          {finding.classification
                            ? ` · ${finding.classification}`
                            : ""}
                        </p>
                        <p>{finding.evidence}</p>
                        <a
                          href={finding.source_url}
                          target="_blank"
                          rel="noreferrer"
                        >
                          {finding.source_url}
                        </a>
                      </article>
                    ))}
                  </div>
                ) : (
                  <p className="note">No source-backed findings were extracted.</p>
                )}
              </section>
              {report.conflicts?.length ? (
                <section className="card">
                  <h2>Conflicts</h2>
                  {report.conflicts.map((conflict) => (
                    <article key={conflict.field}>
                      <p>
                        <strong>{conflict.field}</strong>
                      </p>
                      <ul>
                        {conflict.claims.map((claim) => (
                          <li key={claim}>{claim}</li>
                        ))}
                      </ul>
                    </article>
                  ))}
                </section>
              ) : null}
              <section className="card">
                <h2>Sources</h2>
                <ul className="sources">
                  {report.sources.map((source) => (
                    <li key={source.url}>
                      <a href={source.url} target="_blank" rel="noreferrer">
                        {source.title || source.url}
                      </a>
                      <span className="note">
                        {source.source_type}
                        {source.authority ? ` · ${source.authority}` : ""} ·{" "}
                        {source.retrieved_at}
                      </span>
                    </li>
                  ))}
                </ul>
              </section>
            </>
          ) : null}

          {tab === "offerings" ? (
            <section className="card">
              <h2>Offering fit</h2>
              <p className="note">
                Fit is based only on retrieved public evidence and the versioned
                offering knowledge base. A hypothesis is not a confirmed need.
              </p>
              <div className="findings">
                {(report.offerings || []).map((offering) => (
                  <article key={offering.offering_id}>
                    <p>
                      <strong>
                        {offering.name} · {offering.fit.replaceAll("_", " ")}
                      </strong>
                    </p>
                    <p>{offering.reason}</p>
                    {offering.evidence ? <p>{offering.evidence}</p> : null}
                    {offering.source_url ? (
                      <a
                        href={offering.source_url}
                        target="_blank"
                        rel="noreferrer"
                      >
                        {offering.source_url}
                      </a>
                    ) : null}
                    {offering.suggested_roles.length ? (
                      <p className="note">
                        Roles to look for: {offering.suggested_roles.join(", ")}
                      </p>
                    ) : null}
                  </article>
                ))}
              </div>
            </section>
          ) : null}

          {tab === "prospects" ? (
            <section className="card">
              <h2>Named stakeholders</h2>
              {report.stakeholders?.length ? (
                <div className="findings">
                  {report.stakeholders.map((person) => (
                    <article key={`${person.name}-${person.source_url}`}>
                      <p>
                        <strong>
                          {person.name} · {person.title}
                        </strong>
                      </p>
                      <p className="note">
                        {person.verified ? "Verified from a retrieved source" : "Not fully verified"}
                        {typeof person.prospect_score === "number"
                          ? ` · score ${person.prospect_score}`
                          : ""}
                        {person.offering_match
                          ? ` · ${person.offering_match}`
                          : ""}
                      </p>
                      <p>{person.evidence}</p>
                      {person.verification_notes ? (
                        <p className="note">{person.verification_notes}</p>
                      ) : null}
                      <a href={person.source_url} target="_blank" rel="noreferrer">
                        {person.source_url}
                      </a>
                    </article>
                  ))}
                </div>
              ) : (
                <p className="note">
                  No named stakeholders were confirmed from the retrieved public
                  sources. Roles to look for are listed with each offering.
                </p>
              )}
            </section>
          ) : null}

          {tab === "drafts" ? (
            <section className="card">
              <h2>Outreach drafts</h2>
              <p className="note">
                Draft only. Nothing is emailed, posted, or dialled. Copy a draft
                if you want to use it.
              </p>
              {drafts.length ? (
                <>
                  <label htmlFor="draft-select">Draft</label>
                  <select
                    id="draft-select"
                    value={selectedDraft?.draft_id || ""}
                    onChange={(event) => setSelectedDraftId(event.target.value)}
                  >
                    {drafts.map((draft) => (
                      <option
                        key={draft.draft_id || draft.audience}
                        value={draft.draft_id || ""}
                      >
                        {draft.audience}
                        {draft.offering_id ? ` · ${draft.offering_id}` : ""}
                      </option>
                    ))}
                  </select>
                  {selectedDraft ? (
                    <>
                      <p>
                        <strong>Audience:</strong> {selectedDraft.audience}
                      </p>
                      <p className="note">
                        Status: {selectedDraft.approval_status || "draft_only"}. Approval
                        stays local and does not send anything.
                      </p>
                      {selectedDraft.draft_id &&
                      (selectedDraft.approval_status || "draft_only") ===
                        "draft_only" ? (
                        <button
                          type="button"
                          onClick={() => {
                            if (!job || !selectedDraft.draft_id) return;
                            void fetch(
                              `${API_BASE}/accounts/research/${job.job_id}/approve?draft_id=${encodeURIComponent(selectedDraft.draft_id)}&role=sdr`,
                              { method: "POST" },
                            ).then(async (response) => {
                              if (response.ok) {
                                setJob((await response.json()) as ResearchJob);
                              }
                            });
                          }}
                        >
                          SDR review draft
                        </button>
                      ) : null}
                      {selectedDraft.draft_id &&
                      selectedDraft.approval_status === "sdr_reviewed" ? (
                        <button
                          type="button"
                          onClick={() => {
                            if (!job || !selectedDraft.draft_id) return;
                            void fetch(
                              `${API_BASE}/accounts/research/${job.job_id}/approve?draft_id=${encodeURIComponent(selectedDraft.draft_id)}&role=sales_lead`,
                              { method: "POST" },
                            ).then(async (response) => {
                              if (response.ok) {
                                setJob((await response.json()) as ResearchJob);
                              }
                            });
                          }}
                        >
                          Sales lead approve
                        </button>
                      ) : null}
                      <h3>Email</h3>
                      <label htmlFor="email-subject">Subject</label>
                      <input
                        id="email-subject"
                        value={emailSubject}
                        onChange={(event) => setEmailSubject(event.target.value)}
                      />
                      <label htmlFor="email-body">Body</label>
                      <textarea
                        id="email-body"
                        value={emailBody}
                        onChange={(event) => setEmailBody(event.target.value)}
                      />
                      <button
                        type="button"
                        onClick={() =>
                          void navigator.clipboard.writeText(
                            `${emailSubject}\n\n${emailBody}`,
                          )
                        }
                      >
                        Copy email draft
                      </button>
                      <h3>LinkedIn</h3>
                      <textarea
                        value={linkedinMessage}
                        onChange={(event) =>
                          setLinkedinMessage(event.target.value)
                        }
                      />
                      <p className="note">
                        {linkedinMessage.length} / 580 characters
                      </p>
                      <button
                        type="button"
                        onClick={() =>
                          void navigator.clipboard.writeText(linkedinMessage)
                        }
                      >
                        Copy LinkedIn draft
                      </button>
                      <h3>Cold call</h3>
                      <textarea
                        value={callScript}
                        onChange={(event) => setCallScript(event.target.value)}
                      />
                      <button
                        type="button"
                        onClick={() =>
                          void navigator.clipboard.writeText(callScript)
                        }
                      >
                        Copy call script
                      </button>
                    </>
                  ) : null}
                </>
              ) : (
                <p className="note">No outreach drafts were generated.</p>
              )}
              {report.pitches?.length ? (
                <div className="findings">
                  <h3>Per-prospect pitches</h3>
                  {report.pitches.map((pitch) => (
                    <article
                      key={`${pitch.prospect_name}-${pitch.offering_id}-${pitch.main_pitch.slice(0, 24)}`}
                    >
                      <p className="note">
                        {pitch.prospect_name || "Team"}
                        {pitch.offering_id ? ` · ${pitch.offering_id}` : ""}
                      </p>
                      <p>{pitch.main_pitch}</p>
                    </article>
                  ))}
                </div>
              ) : null}
            </section>
          ) : null}

          {tab === "audit" ? (
            <section className="card">
              <h2>Audit log</h2>
              {job?.audit_events?.length ? (
                <ul>
                  {job.audit_events.map((event) => (
                    <li key={`${event.created_at}-${event.event}-${event.detail}`}>
                      {event.created_at} · {event.event}
                      {event.detail ? ` · ${event.detail}` : ""}
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="note">No audit events were recorded yet.</p>
              )}
              {report.agent_steps?.length ? (
                <>
                  <h3>Agent steps</h3>
                  <ul>
                    {report.agent_steps.map((step) => (
                      <li key={`${step.agent}-${step.outcome}`}>
                        {step.agent}: {step.outcome}
                      </li>
                    ))}
                  </ul>
                </>
              ) : null}
            </section>
          ) : null}
        </>
      ) : null}
    </main>
  );
}
