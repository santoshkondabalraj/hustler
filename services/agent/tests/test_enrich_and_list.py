"""Contract tests for getOrderDetails enrichment and getOpportunityList parsing."""

from __future__ import annotations

from hustler.sterling.enrich import parse_order_details
from hustler.sterling.list_view import parse_opportunity_list


def test_enrich_dedupes_and_names_modules(sterling_fixture):
    modules, item_ids = parse_order_details(sterling_fixture("order_details.xml"))
    # PLX-RECON appears twice -> deduped; friendly ItemDesc preferred over ItemID
    assert modules == ["Plantrix Core Platform", "Automated Reconciliation Module"]
    # item ids preserved (incl. duplicates) for logs
    assert item_ids == ["PLX-CORE", "PLX-RECON", "PLX-RECON"]


def test_enrich_empty_when_no_items():
    modules, item_ids = parse_order_details("<OrderList/>")
    assert modules == []
    assert item_ids == []


def test_opportunity_list_owner_scoped(sterling_fixture):
    summaries = parse_opportunity_list(sterling_fixture("opportunity_list.xml"))
    assert [s.opportunityId for s in summaries] == ["OPP-1001", "OPP-1002"]
    assert summaries[0].ownerUserId == "rep-77"
    assert summaries[0].currencyValue == 120000.0
    assert summaries[1].status == "Qualified"
