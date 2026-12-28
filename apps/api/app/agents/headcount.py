from app.agents.state import ResearchState, merge_documents
from app.facts import extract_employee_strength
from app.jobs import update_job
from app.research.gaps import collect_gap_sources
from app.research.relevance import filter_gap_sources
from app.research.wikidata import lookup_company_profile
from app.schemas import AgentStep, Finding


HEADCOUNT_QUERIES = (
    "{name} employees headcount workforce",
    "{name} number of employees India",
    "{name} team size company profile",
)


class HeadcountAgent:
    name = "headcount"
    task = "Extract employee size from sources, then broaden search if nothing relevant is found."
    job_status = "researching"

    def run(self, state: ResearchState) -> ResearchState:
        if state.company is None:
            return state
        employees = extract_employee_strength(state.documents)
        broadened = False
        finding = None
        value = employees[0] if employees else None
        if employees:
            _, document, evidence = employees
            finding = Finding(
                claim=f"A source states employee strength as {value}.",
                category="profile",
                source_url=document.url,
                evidence=evidence,
                confidence="high",
                kind="fact",
            )
        broadened = True
        update_job(
            state.job_id,
            status="researching",
            message="Researching public sources.",
            performance=state.tracker.snapshot(),
        )
        wiki = lookup_company_profile(state.company)
        if wiki:
            facts, document = wiki
            state.documents = merge_documents(state.documents, [document])
            if not value and facts.get("employee_strength"):
                value = facts["employee_strength"]
                finding = Finding(
                    claim=f"Wikidata lists employee strength as {value}.",
                    category="profile",
                    source_url=document.url,
                    evidence=document.text[:240],
                    confidence="medium",
                    kind="fact",
                )
        extra = collect_gap_sources(
            state.company,
            [query.format(name=state.company.name) for query in HEADCOUNT_QUERIES],
            {document.url for document in state.documents},
            keywords=("employee", "employees", "headcount", "workforce", "team", "people", "staff"),
            agent="headcount",
        )
        extra, dropped = filter_gap_sources(state.company, extra)
        state.dropped_count += len(dropped)
        state.documents = merge_documents(state.documents, extra)
        employees = extract_employee_strength(state.documents)
        if employees:
            value, document, evidence = employees
            finding = Finding(
                claim=f"A source states employee strength as {value}.",
                category="profile",
                source_url=document.url,
                evidence=evidence,
                confidence="high",
                kind="fact",
            )
        state.specialist_employees = value
        if finding:
            state.findings.append(finding)
        state.tracker.pages_fetched = len(state.documents) + state.dropped_count
        state.tracker.sources_retained = len(state.documents)
        if value:
            outcome = f"Employee strength recorded as {value}."
            if broadened:
                outcome = f"Broadened search and recorded employee strength as {value}."
        else:
            outcome = "Employee size was not confirmed after the first pass and broadened search."
            state.limitations.append("Employee strength was not confirmed from the retrieved sources.")
        state.agent_steps.append(AgentStep(agent=self.name, task=self.task, outcome=outcome))
        return state
