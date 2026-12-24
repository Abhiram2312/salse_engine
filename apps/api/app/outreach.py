from app.schemas import (
    CompanyIntelligence,
    OfferingFit,
    OutreachDrafts,
    ResolvedCompany,
    StadiumPitch,
    Stakeholder,
)


def _audience(stakeholders: list[Stakeholder]) -> str:
    if not stakeholders:
        return "the team"
    person = stakeholders[0]
    return f"{person.name}, {person.title}"


def _offering_name(offerings: list[OfferingFit]) -> str:
    possible = next((item for item in offerings if item.fit == "possible"), None)
    if possible:
        return possible.name
    return "Qapitol discovery, limited to approved offering descriptions"


def build_outreach(
    company: ResolvedCompany,
    intelligence: CompanyIntelligence,
    offerings: list[OfferingFit],
    stakeholders: list[Stakeholder],
    pitch: StadiumPitch | None,
) -> OutreachDrafts | None:
    if pitch is None:
        return None
    audience = _audience(stakeholders)
    offering = _offering_name(offerings)
    observation = intelligence.business_model or pitch.observation
    subject = f"{company.name}: a short discovery conversation on {offering}"
    email = " ".join(
        [
            f"Hello {audience},",
            observation,
            pitch.opportunity,
            f"Qapitol can discuss {offering} using only the public evidence already collected.",
            "This note does not assume a confirmed problem.",
            pitch.discovery_question,
            "If useful, I can share a short discovery agenda. No materials will be sent unless you ask.",
        ]
    )
    linkedin = (
        f"Hello {audience}. I reviewed public information about {company.name}. "
        f"{pitch.observation} {pitch.discovery_question} "
        "Open to a short discovery conversation?"
    )[:580]
    call_script = " ".join(
        [
            f"Opener: I was reading public material about {company.name}.",
            pitch.main_pitch,
            f"Value: {offering}, limited to approved Qapitol descriptions.",
            f"Question: {pitch.discovery_question}",
            "CTA: Would a 20-minute discovery meeting be useful?",
        ]
    )
    return OutreachDrafts(
        email_subject=subject,
        email_body=email,
        linkedin_message=linkedin,
        cold_call_script=call_script,
        audience=audience,
        draft_only=True,
    )
