from app.agents.state import ResearchState, merge_documents
from app.facts import classify_industry
from app.jobs import update_job
from app.research.gaps import collect_gap_sources
from app.research.relevance import filter_gap_sources
from app.research.wikidata import lookup_company_profile
from app.schemas import AgentStep, Finding


INDUSTRY_QUERIES = (
    "{name} industry sector company profile",
    "{name} about company business",
    "{name} company overview India",
)


class IndustryAgent:
    name = "industry"
    task = "Classify industry from sources, then broaden search if nothing relevant is found."
    job_status = "researching"

    def run(self, state: ResearchState) -> ResearchState:
        if state.company is None:
            return state
        industry, finding = classify_industry(state.documents)
        broadened = False
        if not industry:
            broadened = True
            update_job(
                state.job_id,
                status="researching",
                message="Researching public sources.",
                performance=state.tracker.snapshot(),
            )
            wiki = lookup_company_profile(state.company)
            wiki_industry = None
            wiki_document = None
            if wiki:
                facts, wiki_document = wiki
                state.documents = merge_documents(state.documents, [wiki_document])
                wiki_industry = facts.get("industry")
                industry, finding = classify_industry(state.documents)
            if not industry:
                extra = collect_gap_sources(
                    state.company,
                    [query.format(name=state.company.name) for query in INDUSTRY_QUERIES],
                    {document.url for document in state.documents},
                    keywords=("industry", "sector", "retail", "company", "business"),
                    agent="industry",
                )
                extra, dropped = filter_gap_sources(state.company, extra)
                state.dropped_count += len(dropped)
                state.documents = merge_documents(state.documents, extra)
                industry, finding = classify_industry(state.documents)
            if not industry and wiki_industry and wiki_document:
                industry = wiki_industry
                finding = Finding(
                    claim=f"Wikidata lists the industry as {industry}.",
                    category="profile",
                    source_url=wiki_document.url,
                    evidence=wiki_document.text[:240],
                    confidence="medium",
                    kind="fact",
                )
        state.specialist_industry = industry
        if finding and finding not in state.findings:
            state.findings.append(finding)
        state.tracker.pages_fetched = len(state.documents) + state.dropped_count
        state.tracker.sources_retained = len(state.documents)
        if industry:
            outcome = f"Classified industry as {industry}."
            if broadened:
                outcome = f"Broadened search and classified industry as {industry}."
        else:
            outcome = "Industry was not confirmed after the first pass and broadened search."
            state.limitations.append("Industry was not confirmed from the retrieved sources.")
        state.agent_steps.append(AgentStep(agent=self.name, task=self.task, outcome=outcome))
        return state
