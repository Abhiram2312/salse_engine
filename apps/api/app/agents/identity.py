from app.agents.state import ResearchState
from app.identity import resolve_company
from app.schemas import AgentStep


class IdentityAgent:
    name = "identity"
    task = "Identify the company and official website from public sources."
    job_status = "resolving"

    def run(self, state: ResearchState) -> ResearchState:
        company, candidates = resolve_company(state.query, state.selected_website)
        if company is None:
            state.candidates = candidates
            state.stop = True
            state.stop_status = "needs_clarification"
            state.stop_message = "Multiple companies matched this name. Select the correct website."
            state.agent_steps.append(
                AgentStep(
                    agent=self.name,
                    task=self.task,
                    outcome="Multiple candidate companies were found.",
                )
            )
            return state
        state.company = company
        state.agent_steps.append(
            AgentStep(
                agent=self.name,
                task=self.task,
                outcome=f"Identified {company.name} at {company.website}.",
            )
        )
        return state
