from app.agents.state import ResearchState, merge_documents
from app.research.crawl import collect_research
from app.research.gaps import collect_gap_sources
from app.research.relevance import filter_company_sources, filter_gap_sources
from app.schemas import AgentStep


class SiteResearchAgent:
    name = "site_research"
    task = "Crawl the company site and collect public mentions."
    job_status = "researching"

    def run(self, state: ResearchState) -> ResearchState:
        if state.company is None:
            return state
        documents, limitations = collect_research(state.company)
        documents, dropped = filter_company_sources(state.company, documents)
        broad_queries = [
            f"{state.company.name} company profile",
            f"{state.company.name} news",
            f"{state.company.name} leadership",
            f"{state.company.name} products and services",
            f"{state.company.name} India offices",
        ]
        extra = collect_gap_sources(
            state.company,
            broad_queries,
            {document.url for document in documents},
            keywords=("company", "about", "news", "product", "service", "india", "office"),
            agent="site_research",
        )
        extra, extra_dropped = filter_gap_sources(state.company, extra)
        documents = merge_documents(documents, extra)
        dropped.extend(extra_dropped)
        state.documents = merge_documents([], documents)
        state.dropped_count = len(dropped)
        state.limitations.extend(limitations)
        if dropped:
            state.limitations.append(
                f"{len(dropped)} retrieved page(s) were dropped because they did not match the confirmed company."
            )
        state.tracker.pages_fetched = len(state.documents) + len(dropped)
        state.tracker.sources_retained = len(state.documents)
        combined_text = " ".join(document.text.lower() for document in state.documents)
        if "india" in combined_text or "bengaluru" in combined_text or "bangalore" in combined_text:
            state.company.india_relevance = "India presence is supported by retrieved public sources."
        state.agent_steps.append(
            AgentStep(
                agent=self.name,
                task=self.task,
                outcome=f"Retained {len(state.documents)} public source(s).",
            )
        )
        return state
