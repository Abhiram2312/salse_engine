from app.agents.state import ResearchState
from app.outreach import build_outreach
from app.qualify import build_pitch, extract_stakeholders, qualify_offerings
from app.research.gaps import collect_gap_sources
from app.research.relevance import filter_gap_sources
from app.schemas import AgentStep
from app.scoring import score_account
from app.agents.state import merge_documents


class QualificationAgent:
    name = "qualification"
    task = "Qualify offerings, find stakeholders, score the account, and draft unsent outreach."
    job_status = "extracting"

    def run(self, state: ResearchState) -> ResearchState:
        if state.company is None or state.intelligence is None:
            return state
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
            )
            extra, dropped = filter_gap_sources(state.company, extra)
            state.dropped_count += len(dropped)
            state.documents = merge_documents(state.documents, extra)
            state.stakeholders = extract_stakeholders(state.documents, state.company.name)
        state.offerings = qualify_offerings(state.documents, state.company.name)
        state.pitch = build_pitch(state.company, state.intelligence, state.findings, state.offerings)
        state.scores = score_account(
            state.intelligence,
            state.offerings,
            state.stakeholders,
            state.documents,
            state.company.india_relevance,
        )
        state.outreach = build_outreach(
            state.company,
            state.intelligence,
            state.offerings,
            state.stakeholders,
            state.pitch,
        )
        if not state.stakeholders:
            state.limitations.append("No named stakeholders were confirmed from the retrieved public sources.")
        possible = sum(1 for item in state.offerings if item.fit == "possible")
        state.agent_steps.append(
            AgentStep(
                agent=self.name,
                task=self.task,
                outcome=(
                    f"{possible} offering(s) have possible fit; "
                    f"{len(state.stakeholders)} named stakeholder(s) found. "
                    f"Priority score {state.scores.account_priority}. Outreach is draft only."
                ),
            )
        )
        return state
