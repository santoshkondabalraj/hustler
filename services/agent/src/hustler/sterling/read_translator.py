"""READ translator: ``getOpportunityDetails`` XML -> ``OpportunityContentContext``.

Implements the deterministic mapping in the architecture doc §4 ("XML response parsing
rules") exactly. Absent values normalize to ``None`` (never ``""``). Malformed
``LeadOrigin``/``TeamCode`` prefixes and unparseable numerics are treated as recoverable
parsing issues and returned for logging — never raised.
"""

from __future__ import annotations

from lxml import etree

from ..models.opportunity_context import (
    Buyer,
    Deal,
    OpportunityContentContext,
    Outreach,
    SyncMeta,
)
from . import xml as X

# ReasonCode -> the outreach fields it populates.
_NOTE_TEXT_FIELDS = {
    "SUCCESS_CRITERIA": "successCriteria",
    "OBJECTION": "objections",
    "MEETING_SUMMARY": "meetingSummary",
    "NEXT_STEP": "nextStep",
    "PROOF_POINT": "proofPoints",
}


def _latest_notes_by_reason(opp: etree._Element) -> dict[str, etree._Element]:
    """Return the latest ``Note`` element per ``ReasonCode`` by descending ``SequenceNo``.

    If Sterling stores historical rows rather than true updates, the newest row (highest
    SequenceNo) is canonical on read (doc §4 "Note upsert strategy").
    """
    latest: dict[str, etree._Element] = {}
    best_seq: dict[str, float] = {}
    for note in opp.findall(".//Notes/Note"):
        reason = X.attr(note, "ReasonCode")
        if not reason:
            continue
        seq, _ = X.to_float(X.attr(note, "SequenceNo"))
        seq_val = seq if seq is not None else -1.0
        if reason not in best_seq or seq_val >= best_seq[reason]:
            best_seq[reason] = seq_val
            latest[reason] = note
    return latest


def read_opportunity_details(
    xml_text: str,
) -> tuple[OpportunityContentContext, list[str]]:
    """Parse ``getOpportunityDetails`` XML into the normalized context.

    Returns ``(context, issues)``; ``issues`` is a list of recoverable parsing notes for
    observability. Raises ``lxml.etree.XMLSyntaxError`` only on truly malformed XML (the
    caller preserves the raw XML in the sync log on that failure).
    """
    issues: list[str] = []
    root = X.parse(xml_text)
    opp = X.find_first(root, "Opportunity")
    if opp is None:
        raise ValueError("No <Opportunity> element found in getOpportunityDetails response")

    # --- Header ---
    opportunity_id = X.attr(opp, "OpportunityID") or ""
    enterprise_code = X.attr(opp, "EnterpriseCode") or ""

    # --- Deal ---
    currency_value, cv_ok = X.to_float(X.attr(opp, "CurrencyValue"))
    if not cv_ok:
        issues.append("CurrencyValue is not numeric; left unset")
    probability, prob_ok = X.to_float(X.attr(opp, "ProbableSuccessRate"))
    if not prob_ok:
        issues.append("ProbableSuccessRate is not numeric; left unset")

    incumbent, inc_ok = X.strip_prefix(X.attr(opp, "LeadOrigin"), "INCUMBENT:")
    if X.attr(opp, "LeadOrigin") and not inc_ok:
        issues.append("LeadOrigin present without INCUMBENT: prefix; using raw value")
    cta_type, cta_ok = X.strip_prefix(X.attr(opp, "TeamCode"), "CTA:")
    if X.attr(opp, "TeamCode") and not cta_ok:
        issues.append("TeamCode present without CTA: prefix; using raw value")

    primary_quote = opp.find(".//PrimaryQuote")
    solution_scope_quote_id = X.attr(primary_quote, "OrderNo")

    deal = Deal(
        painPoint=X.attr(opp, "Description"),
        valueProposition=X.attr(opp, "OpportunityName"),
        incumbent=incumbent,
        ctaType=cta_type,
        currencyValue=currency_value,
        probability=probability,
        expectedCloseDate=X.attr(opp, "ExpectedCloseDate"),
        solutionScopeQuoteId=solution_scope_quote_id,
        productModules=None,  # filled later by getOrderDetails enrichment if needed
    )

    # --- Buyer ---
    bca = opp.find(".//BuyerContactAddress")
    first = X.attr(bca, "FirstName")
    last = X.attr(bca, "LastName")
    full = " ".join(p for p in (first, last) if p) or None
    buyer = Buyer(
        firstName=first,
        lastName=last,
        fullName=full,
        email=X.attr(bca, "EMailID"),
        phone=X.attr(bca, "DayPhone"),
        persona=X.attr(bca, "JobTitle"),
        addressLine1=X.attr(bca, "AddressLine1"),
        city=X.attr(bca, "City"),
        state=X.attr(bca, "State"),
        zipCode=X.attr(bca, "ZipCode"),
    )

    # --- Outreach (from latest Note per ReasonCode) ---
    notes = _latest_notes_by_reason(opp)
    outreach = Outreach()
    for reason, field in _NOTE_TEXT_FIELDS.items():
        note = notes.get(reason)
        if note is not None:
            setattr(outreach, field, X.attr(note, "NoteText"))
    if (ms := notes.get("MEETING_SUMMARY")) is not None:
        outreach.lastMeetingDate = X.attr(ms, "ContactTime")
        outreach.emailIntent = X.attr(ms, "ContactType")
    if (ns := notes.get("NEXT_STEP")) is not None:
        outreach.nextMeetingDate = X.attr(ns, "ContactTime")

    ctx = OpportunityContentContext(
        opportunityId=opportunity_id,
        enterpriseCode=enterprise_code,
        action="MODIFY",
        ownerUserId=X.attr(opp, "OwnerUserID"),
        buyerOrg=X.attr(opp, "BuyerOrganizationCode"),
        buyer=buyer,
        deal=deal,
        outreach=outreach,
        sync=SyncMeta(source="sterling", lastSyncStatus="read_ok"),
    )
    return ctx, issues
