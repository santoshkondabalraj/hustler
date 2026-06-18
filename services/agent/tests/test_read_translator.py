"""Contract tests for the Sterling READ translator (doc §4 mapping table)."""

from __future__ import annotations

import pytest

from hustler.sterling.read_translator import read_opportunity_details


@pytest.fixture
def ctx(sterling_fixture):
    context, issues = read_opportunity_details(sterling_fixture("opportunity_details.xml"))
    return context


def test_header_fields(ctx):
    assert ctx.opportunityId == "OPP-1001"
    assert ctx.enterpriseCode == "Aurora"
    assert ctx.ownerUserId == "rep-77"
    assert ctx.buyerOrg == "BUYER-ACME"


def test_deal_mapping(ctx):
    assert ctx.deal.painPoint.startswith("Manual reconciliation")
    assert ctx.deal.valueProposition == "Cut monthly close time in half with Plantrix"
    # INCUMBENT: prefix stripped
    assert ctx.deal.incumbent == "Acme Legacy ERP"
    # CTA: prefix stripped
    assert ctx.deal.ctaType == "book_demo"
    assert ctx.deal.currencyValue == 120000.0
    assert ctx.deal.probability == 60.0
    assert ctx.deal.expectedCloseDate == "2026-09-30"
    # PrimaryQuote@OrderNo -> solutionScopeQuoteId
    assert ctx.deal.solutionScopeQuoteId == "QUOTE-555"


def test_buyer_mapping(ctx):
    assert ctx.buyer.fullName == "Dana Lopez"
    assert ctx.buyer.email == "dana.lopez@acme.example"
    assert ctx.buyer.persona == "VP Finance"
    assert ctx.buyer.city == "San Francisco"


def test_notes_latest_by_sequence(ctx):
    # SUCCESS_CRITERIA has SequenceNo 1 and 7; the highest (7) is canonical.
    assert ctx.outreach.successCriteria == "Close books in 3 days with one source of truth"
    assert ctx.outreach.objections.startswith("Worried about migration risk")
    assert ctx.outreach.meetingSummary.startswith("Discovery call")
    assert ctx.outreach.lastMeetingDate == "2026-06-10T15:00:00"
    assert ctx.outreach.emailIntent == "discovery"
    assert ctx.outreach.nextStep.startswith("Send tailored ROI")
    assert ctx.outreach.nextMeetingDate == "2026-06-20T17:00:00"
    assert ctx.outreach.proofPoints.startswith("Northwind cut close time")


def test_absent_normalizes_to_none(sterling_fixture):
    xml = '<Opportunity OpportunityID="X" EnterpriseCode="Aurora" Description=""/>'
    context, issues = read_opportunity_details(xml)
    # empty attribute -> None, not ""
    assert context.deal.painPoint is None
    assert context.buyer.email is None


def test_malformed_prefix_is_recoverable(sterling_fixture):
    xml = '<Opportunity OpportunityID="X" EnterpriseCode="Aurora" LeadOrigin="Acme" TeamCode="demo"/>'
    context, issues = read_opportunity_details(xml)
    # value kept as-is, issue logged (not raised)
    assert context.deal.incumbent == "Acme"
    assert any("LeadOrigin" in i for i in issues)
    assert any("TeamCode" in i for i in issues)


def test_bad_numeric_logged(sterling_fixture):
    xml = '<Opportunity OpportunityID="X" EnterpriseCode="Aurora" CurrencyValue="lots"/>'
    context, issues = read_opportunity_details(xml)
    assert context.deal.currencyValue is None
    assert any("CurrencyValue" in i for i in issues)
