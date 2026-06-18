"""Round-trip: READ a getOpportunityDetails response, WRITE it back, READ again.

Verifies the mapping contract is stable — opportunity email context remains recoverable
from getOpportunityDetails after a write (doc §6 hard constraint).
"""

from __future__ import annotations

from hustler.sterling.read_translator import read_opportunity_details
from hustler.sterling.write_translator import build_manage_opportunity_xml


def test_read_write_read_is_stable(sterling_fixture):
    ctx1, _ = read_opportunity_details(sterling_fixture("opportunity_details.xml"))
    write_xml, events = build_manage_opportunity_xml(ctx1)

    # No truncation expected for the realistic fixture.
    assert events == []

    # The manageOpportunity payload re-reads into the same semantic context. Re-reading
    # requires Notes/BuyerContactAddress, which the write template includes.
    ctx2, issues = read_opportunity_details(write_xml)

    assert ctx2.opportunityId == ctx1.opportunityId
    assert ctx2.enterpriseCode == ctx1.enterpriseCode
    assert ctx2.deal.incumbent == ctx1.deal.incumbent  # prefix re-stripped
    assert ctx2.deal.ctaType == ctx1.deal.ctaType
    assert ctx2.deal.painPoint == ctx1.deal.painPoint
    assert ctx2.deal.valueProposition == ctx1.deal.valueProposition
    assert ctx2.buyer.persona == ctx1.buyer.persona
    assert ctx2.buyer.email == ctx1.buyer.email
    assert ctx2.outreach.successCriteria == ctx1.outreach.successCriteria
    assert ctx2.outreach.objections == ctx1.outreach.objections
    assert ctx2.outreach.meetingSummary == ctx1.outreach.meetingSummary
    assert ctx2.outreach.nextStep == ctx1.outreach.nextStep
    assert ctx2.outreach.proofPoints == ctx1.outreach.proofPoints
