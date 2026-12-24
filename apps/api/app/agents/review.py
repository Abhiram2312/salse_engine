from app.agents.state import ResearchState
from app.review import review_intelligence
from app.schemas import AgentStep


class ReviewAgent:
    name = "review"
    task = "Check the extracted answers against the retrieved sources and keep only supported claims."
    job_status = "extracting"

    def run(self, state: ResearchState) -> ResearchState:
        if state.company is None or state.intelligence is None:
            return state
        intelligence, findings, limitations = review_intelligence(
            state.company,
            state.intelligence,
            state.findings,
            state.documents,
        )
        state.intelligence = intelligence
        state.findings = findings
        state.limitations.extend(limitations)
        state.agent_steps.append(
            AgentStep(
                agent=self.name,
                task=self.task,
                outcome=f"Checked {len(findings)} finding(s) against {len(state.documents)} source(s).",
            )
        )
        return state
