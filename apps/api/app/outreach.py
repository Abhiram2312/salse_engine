from app.qualify import POSITIVE_FITS
from app.schemas import (
    CompanyIntelligence,
    OfferingFit,
    OutreachDrafts,
    ResolvedCompany,
    StadiumPitch,
    Stakeholder,
)


def _ranked_offering(offerings: list[OfferingFit]) -> OfferingFit | None:
    ranked = sorted(
        [item for item in offerings if item.fit in POSITIVE_FITS],
        key=lambda item: (-item.rank_score, item.name),
    )
    return ranked[0] if ranked else None


def _audience(person: Stakeholder | None) -> str:
    if person is None:
        return "the team"
    return f"{person.name}, {person.title}"


def build_outreach(
    company: ResolvedCompany,
    intelligence: CompanyIntelligence,
    offerings: list[OfferingFit],
    stakeholders: list[Stakeholder],
    pitch: StadiumPitch | None,
    prospect: Stakeholder | None = None,
    offering: OfferingFit | None = None,
) -> OutreachDrafts | None:
    if pitch is None:
        return None
    person = prospect or (stakeholders[0] if stakeholders else None)
    selected = offering or _ranked_offering(offerings)
    audience = _audience(person)
    offering_name = (
        selected.name if selected else "Qapitol discovery, limited to approved offering descriptions"
    )
    observation = intelligence.business_model or pitch.observation
    subject = f"{company.name}: a short discovery conversation on {offering_name}"
    email = " ".join(
        [
            f"Hello {audience},",
            observation,
            pitch.opportunity,
            f"Qapitol can discuss {offering_name} using only the public evidence already collected.",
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
            f"Value: {offering_name}, limited to approved Qapitol descriptions.",
            f"Question: {pitch.discovery_question}",
            "CTA: Would a 20-minute discovery meeting be useful?",
        ]
    )
    draft_id = f"{(person.name if person else 'team').lower().replace(' ', '-')}-{(selected.offering_id if selected else 'discovery')}"
    return OutreachDrafts(
        email_subject=subject,
        email_body=email,
        linkedin_message=linkedin,
        cold_call_script=call_script,
        audience=audience,
        draft_only=True,
        prospect_name=person.name if person else None,
        offering_id=selected.offering_id if selected else None,
        approval_status="draft_only",
        draft_id=draft_id,
    )


def build_outreach_drafts(
    company: ResolvedCompany,
    intelligence: CompanyIntelligence,
    offerings: list[OfferingFit],
    stakeholders: list[Stakeholder],
    pitch: StadiumPitch | None,
    pitches: list[StadiumPitch] | None = None,
) -> list[OutreachDrafts]:
    selected_pitches = pitches or ([pitch] if pitch else [])
    if not selected_pitches:
        return []
    by_name = {person.name: person for person in stakeholders}
    by_offering = {item.offering_id: item for item in offerings}
    drafts: list[OutreachDrafts] = []
    for item in selected_pitches:
        person = by_name.get(item.prospect_name or "")
        offering = by_offering.get(item.offering_id or "")
        draft = build_outreach(
            company,
            intelligence,
            offerings,
            stakeholders,
            item,
            prospect=person,
            offering=offering,
        )
        if draft:
            drafts.append(draft)
    return drafts
