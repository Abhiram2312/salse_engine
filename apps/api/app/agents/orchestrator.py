from app.agents.analysis import DeepAnalysisAgent
from app.agents.headcount import HeadcountAgent
from app.agents.identity import IdentityAgent
from app.agents.industry import IndustryAgent
from app.agents.qualification import QualificationAgent
from app.agents.review import ReviewAgent
from app.agents.site import SiteResearchAgent
from app.orchestration.supervisor import run_supervised_research


AGENTS = (
    IdentityAgent(),
    SiteResearchAgent(),
    IndustryAgent(),
    HeadcountAgent(),
    DeepAnalysisAgent(),
    ReviewAgent(),
    QualificationAgent(),
)


def run_agentic_research(job_id: str, query: str, selected_website: str | None = None) -> None:
    run_supervised_research(job_id, query, selected_website)
