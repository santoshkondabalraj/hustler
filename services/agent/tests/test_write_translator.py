"""Contract tests for the Sterling WRITE translator (doc §4 template + truncation + notes)."""

from __future__ import annotations

from hustler.models.opportunity_context import (
    Buyer,
    Deal,
    OpportunityContentContext,
    Outreach,
)
from hustler.sterling import xml as X
from hustler.sterling.write_translator import build_manage_opportunity_xml


def _ctx(**overrides) -> OpportunityContentContext:
    base = OpportunityContentContext(
        opportunityId="OPP-1001",
        enterpriseCode="Aurora",
        action="MODIFY",
        ownerUserId="rep-77",
        buyerOrg="BUYER-ACME",
        deal=Deal(
            painPoint="pain",
            valueProposition="value",
            incumbent="Acme Legacy ERP",
            ctaType="book_demo",
            currencyValue=120000.0,
            probability=60.0,
            expectedCloseDate="2026-09-30",
        ),
        buyer=Buyer(firstName="Dana", lastName="Lopez", persona="VP Finance",
                    email="dana@acme.example"),
        outreach=Outreach(successCriteria="sc", objections="ob", meetingSummary="ms",
                          lastMeetingDate="2026-06-10", emailIntent="discovery",
                          nextStep="ns", nextMeetingDate="2026-06-20", proofPoints="pp"),
    )
    return base.model_copy(update=overrides)


def test_required_header_and_document_type():
    xml_text, _ = build_manage_opportunity_xml(_ctx())
    opp = X.parse(xml_text)
    assert opp.get("DocumentType") == "0020"
    assert opp.get("Action") == "MODIFY"
    assert opp.get("OpportunityID") == "OPP-1001"


def test_lead_origin_and_team_code_prefixes():
    xml_text, _ = build_manage_opportunity_xml(_ctx())
    opp = X.parse(xml_text)
    assert opp.get("LeadOrigin") == "INCUMBENT:Acme Legacy ERP"
    assert opp.get("TeamCode") == "CTA:book_demo"


def test_no_incumbent_omits_lead_origin():
    ctx = _ctx()
    ctx.deal.incumbent = None
    xml_text, _ = build_manage_opportunity_xml(ctx)
    opp = X.parse(xml_text)
    assert opp.get("LeadOrigin") is None


def test_blank_attributes_omitted():
    ctx = _ctx()
    ctx.buyer.email = None
    xml_text, _ = build_manage_opportunity_xml(ctx)
    bca = X.parse(xml_text).find(".//BuyerContactAddress")
    assert "EMailID" not in bca.attrib


def test_truncation_description_200():
    ctx = _ctx()
    ctx.deal.painPoint = "x" * 250
    xml_text, events = build_manage_opportunity_xml(ctx)
    opp = X.parse(xml_text)
    assert len(opp.get("Description")) <= 200
    assert any(e.field == "pain_point" and e.original_length == 250 for e in events)


def test_truncation_value_prop_100_and_persona_40():
    ctx = _ctx()
    ctx.deal.valueProposition = "v" * 150
    ctx.buyer.persona = "p" * 60
    xml_text, events = build_manage_opportunity_xml(ctx)
    opp = X.parse(xml_text)
    assert len(opp.get("OpportunityName")) <= 100
    assert len(opp.find(".//BuyerContactAddress").get("JobTitle")) <= 40
    fields = {e.field for e in events}
    assert {"value_proposition", "buyer_persona"} <= fields


def test_lead_origin_truncated_to_40_including_prefix():
    ctx = _ctx()
    ctx.deal.incumbent = "A" * 60
    xml_text, events = build_manage_opportunity_xml(ctx)
    opp = X.parse(xml_text)
    assert len(opp.get("LeadOrigin")) <= 40
    assert any(e.field == "incumbent_lead_origin" for e in events)


def test_note_upsert_sequences_and_attrs():
    xml_text, _ = build_manage_opportunity_xml(_ctx())
    notes = X.parse(xml_text).findall(".//Notes/Note")
    by_reason = {n.get("ReasonCode"): n for n in notes}
    assert by_reason["SUCCESS_CRITERIA"].get("SequenceNo") == "1"
    assert by_reason["OBJECTION"].get("SequenceNo") == "2"
    assert by_reason["MEETING_SUMMARY"].get("SequenceNo") == "3"
    assert by_reason["NEXT_STEP"].get("SequenceNo") == "4"
    assert by_reason["PROOF_POINT"].get("SequenceNo") == "5"
    # All notes visible to all + attributed to owner
    for n in notes:
        assert n.get("VisibleToAll") == "Y"
        assert n.get("ContactUser") == "rep-77"
    # Meeting summary carries contact time + type
    assert by_reason["MEETING_SUMMARY"].get("ContactTime") == "2026-06-10"
    assert by_reason["MEETING_SUMMARY"].get("ContactType") == "discovery"


def test_blank_note_omitted():
    ctx = _ctx()
    ctx.outreach.objections = None
    xml_text, _ = build_manage_opportunity_xml(ctx)
    reasons = {n.get("ReasonCode") for n in X.parse(xml_text).findall(".//Notes/Note")}
    assert "OBJECTION" not in reasons
    assert "SUCCESS_CRITERIA" in reasons
