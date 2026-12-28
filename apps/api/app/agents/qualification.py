from app.agents.state import ResearchState, merge_documents
from app.mcp.client import McpUnavailable, call_tool
from app.outreach import build_outreach_drafts
from app.prospects import verify_prospects
from app.qualify import POSITIVE_FITS, build_pitch, build_pitches, extract_stakeholders, qualify_offerings
from app.research.gaps import collect_gap_sources
from app.research.relevance import filter_gap_sources
from app.schemas import AgentStep
from app.scoring import score_account


class QualificationAgent:
    name = "qualification"
    task = "Qualify offerings, find stakeholders, score the account, and draft unsent outreach."
    job_status = "extracting"

    def run(self, state: ResearchState) -> ResearchState:
        if state.company is None or state.intelligence is None:
            return state
        try:
            call_tool("qualification", "list_offerings")
        except McpUnavailable:
            state.limitations.append("The Qapitol knowledge tools were unavailable. Qualification used the local offering files.")
        state.stakeholders = extract_stakeholders(state.documents, state.company.name)
        if not state.stakeholders:
            extra = collect_gap_sources(
                state.company,
                [
                    f"{state.company.name} founder CEO leadership team",
                    f"{state.company.name} co-founder CTO COO",
                ],
                {document.url for document in state.documents},
                keywords=("ceo", "founder", "cto", "coo", "leadership"),
                agent="qualification",
            )
            extra, dropped = filter_gap_sources(state.company, extra)
            state.dropped_count += len(dropped)
            state.documents = merge_documents(state.documents, extra)
            state.stakeholders = extract_stakeholders(state.documents, state.company.name)
        state.offerings = qualify_offerings(
            state.documents,
            state.company.name,
            state.company.website,
        )
        state.stakeholders = verify_prospects(
            state.stakeholders,
            state.documents,
            state.offerings,
            state.company.name,
        )
        state.pitches = build_pitches(
            state.company,
            state.intelligence,
            state.findings,
            state.offerings,
            state.stakeholders,
        )
        state.pitch = state.pitches[0] if state.pitches else build_pitch(
            state.company, state.intelligence, state.findings, state.offerings
        )
        state.scores = score_account(
            state.intelligence,
            state.offerings,
            state.stakeholders,
            state.documents,
            state.company.india_relevance,
        )
        state.outreach_drafts = build_outreach_drafts(
            state.company,
            state.intelligence,
            state.offerings,
            state.stakeholders,
            state.pitch,
            state.pitches,
        )
        state.outreach = state.outreach_drafts[0] if state.outreach_drafts else None
        if not state.stakeholders:
            state.limitations.append("No named stakeholders were confirmed from the retrieved public sources.")
        possible = sum(1 for item in state.offerings if item.fit in POSITIVE_FITS)
        state.agent_steps.append(
            AgentStep(
                agent=self.name,
                task=self.task,
                outcome=(
                    f"{possible} offering(s) have a discovery hypothesis; "
                    f"{len(state.stakeholders)} named stakeholder(s) found. "
                    f"Priority score {state.scores.account_priority}. Outreach is draft only."
                ),
            )
        )
        return state
