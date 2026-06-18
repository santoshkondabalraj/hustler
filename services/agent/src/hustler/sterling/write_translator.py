"""WRITE translator: ``OpportunityContentContext`` -> ``manageOpportunity`` XML.

Builds the fixed ``<Opportunity>`` payload from the architecture doc §4 ("XML request
template") using deterministic mapping, truncation, and replace-by-reason-code note
upsert. The LLM never authors this XML.

Rules enforced here:
- ``DocumentType`` is always ``0020``; ``Action`` is ``CREATE`` or ``MODIFY`` only.
- Blank attributes are omitted (Sterling rejects blank values).
- ``LeadOrigin`` is prefixed ``INCUMBENT:<name>`` only when an incumbent exists; the whole
  value is truncated to 40 chars.
- ``TeamCode`` is prefixed ``CTA:<type>`` only when a CTA exists.
- Notes use one canonical ReasonCode per field with fixed sequence numbers, all with
  ``VisibleToAll="Y"`` and ``ContactUser=ownerUserId``; blank fields emit no note.
"""

from __future__ import annotations

from ..config import NOTE_SEQUENCES, TRUNCATION_LIMITS
from ..models.opportunity_context import OpportunityContentContext
from . import xml as X
from .truncation import TruncationEvent, truncate


def _num(value: float | None) -> str | None:
    """Format a number for an XML attribute, trimming a trailing ``.0``."""
    if value is None:
        return None
    if value == int(value):
        return str(int(value))
    return repr(value)


def build_manage_opportunity_xml(
    ctx: OpportunityContentContext,
    *,
    omit_blank: bool = True,
) -> tuple[str, list[TruncationEvent]]:
    """Return ``(xml_text, truncation_events)`` for a ``manageOpportunity`` call."""
    events: list[TruncationEvent] = []

    def trunc(value: str | None, key: str) -> str | None:
        out, ev = truncate(value, TRUNCATION_LIMITS[key], key)
        if ev is not None:
            events.append(ev)
        return out

    action = ctx.action or "MODIFY"
    if action not in ("CREATE", "MODIFY"):
        raise ValueError(f"Action must be CREATE or MODIFY, got {action!r}")

    description = trunc(ctx.deal.painPoint, "pain_point")
    opportunity_name = trunc(ctx.deal.valueProposition, "value_proposition")

    lead_origin: str | None = None
    if ctx.deal.incumbent:
        lead_origin = trunc(f"INCUMBENT:{ctx.deal.incumbent}", "incumbent_lead_origin")

    team_code: str | None = None
    if ctx.deal.ctaType:
        team_code = f"CTA:{ctx.deal.ctaType}"

    persona = trunc(ctx.buyer.persona, "buyer_persona")

    opp = X.make_element(
        "Opportunity",
        {
            "Action": action,
            "OpportunityID": ctx.opportunityId,
            "EnterpriseCode": ctx.enterpriseCode,
            "DocumentType": "0020",
            "Description": description,
            "OpportunityName": opportunity_name,
            "LeadOrigin": lead_origin,
            "TeamCode": team_code,
            "CurrencyValue": _num(ctx.deal.currencyValue),
            "ProbableSuccessRate": _num(ctx.deal.probability),
            "ExpectedCloseDate": ctx.deal.expectedCloseDate,
            "OwnerUserID": ctx.ownerUserId,
            "BuyerOrganizationCode": ctx.buyerOrg,
        },
        omit_blank=omit_blank,
    )

    bca = X.make_element(
        "BuyerContactAddress",
        {
            "FirstName": ctx.buyer.firstName,
            "LastName": ctx.buyer.lastName,
            "JobTitle": persona,
            "EMailID": ctx.buyer.email,
            "DayPhone": ctx.buyer.phone,
            "AddressLine1": ctx.buyer.addressLine1,
            "City": ctx.buyer.city,
            "State": ctx.buyer.state,
            "ZipCode": ctx.buyer.zipCode,
        },
        omit_blank=omit_blank,
    )
    if len(bca.attrib):
        opp.append(bca)

    # --- Notes (replace-by-reason-code; omit blanks) ---
    owner = ctx.ownerUserId
    note_specs: list[tuple[str, str | None, dict[str, str | None]]] = [
        ("SUCCESS_CRITERIA", ctx.outreach.successCriteria, {}),
        ("OBJECTION", ctx.outreach.objections, {}),
        (
            "MEETING_SUMMARY",
            ctx.outreach.meetingSummary,
            {"ContactTime": ctx.outreach.lastMeetingDate, "ContactType": ctx.outreach.emailIntent},
        ),
        ("NEXT_STEP", ctx.outreach.nextStep, {"ContactTime": ctx.outreach.nextMeetingDate}),
        ("PROOF_POINT", ctx.outreach.proofPoints, {}),
    ]

    notes_el = X.make_element("Notes", {})
    for reason, text, extra in note_specs:
        if not text:  # omit blank notes
            continue
        note_attrs: dict[str, str | None] = {
            "ReasonCode": reason,
            "SequenceNo": str(NOTE_SEQUENCES[reason]),
            "NoteText": text,
            "VisibleToAll": "Y",
            "ContactUser": owner,
            **extra,
        }
        notes_el.append(X.make_element("Note", note_attrs, omit_blank=omit_blank))

    if len(notes_el):
        opp.append(notes_el)

    return X.serialize(opp), events
