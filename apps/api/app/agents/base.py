from typing import Protocol

from app.agents.state import ResearchState


class ResearchAgent(Protocol):
    name: str
    task: str
    job_status: str

    def run(self, state: ResearchState) -> ResearchState:
        ...
