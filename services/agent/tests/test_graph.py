"""Graph topology + branching + HITL interrupt/resume, using fake deps (no LLM/network)."""

from __future__ import annotations

from dataclasses import dataclass, field

from langgraph.types import Command

from hustler.graph.build import build_graph
from hustler.graph.nodes import GraphDeps
from hustler.models.opportunity_context import Buyer, Deal, OpportunityContentContext, Outreach


@dataclass
class FakeCall:
    api_name: str
    direction: str
    status: str = "ok"
    trace_id: str = "trace-1"
    error_code: str | None = None
    issues: list = field(default_factory=list)
    request_payload: str | None = None
    response_payload: str | None = None
    template_data: str | None = None


class FakeSterling:
    def __init__(self):
        self.wrote = False

    def get_opportunity_details(self, opp_id, ec=None):
        ctx = OpportunityContentContext(
            opportunityId=opp_id,
            enterpriseCode=ec or "Aurora",
            ownerUserId="rep-77",
            deal=Deal(painPoint="manual close pain", valueProposition="faster close",
                      solutionScopeQuoteId="QUOTE-555"),
            buyer=Buyer(firstName="Dana", persona="VP Finance"),
            outreach=Outreach(nextStep="schedule demo"),
        )
        return ctx, FakeCall("getOpportunityDetails", "read")

    def get_order_details(self, quote_id, ec=None):
        return ["Plantrix Core", "Reconciliation"], FakeCall("getOrderDetails", "enrichment")

    def manage_opportunity(self, ctx):
        self.wrote = True
        return FakeCall("manageOpportunity", "write", status="ok")


def good_draft(state):
    ch = state["channel"]
    if ch == "linkedin":
        return {"body": "Close books in 3 days, not 9.\n\nPlantrix automates it. Comment 'demo'.\n\n#finance #close", "meta": {}}
    if ch == "blog":
        body = "# Faster close\n\nIntro about pain.\n\n## Why it matters\nText.\n\n## How Plantrix helps\nApply now for a demo. " + "word " * 320
        return {"body": body, "meta": {}}
    if ch == "email":
        return {"subject": "Quick idea on your close", "body": "Hi Dana,\n\nBased on our last call, book a demo?\n\n— Team", "meta": {}}
    if ch == "marketplace":
        return {"body": "# Plantrix\nshort description: close faster.\noverview: about it.\nKey benefits:\n- save time\nuse cases: finance.\nContact us.", "meta": {}}
    return {"body": "x", "meta": {}}


def _cfg(tid):
    return {"configurable": {"thread_id": tid}, "recursion_limit": 50}


def test_linkedin_campaign_path_with_review_approval():
    deps = GraphDeps(draft_fn=good_draft)
    graph = build_graph(deps)
    state = {"channel": "linkedin", "request": "enrollment push", "campaign_id": "C1",
             "thread_id": "li-1", "persona": "VP Finance"}
    res = graph.invoke(state, _cfg("li-1"))
    assert "__interrupt__" in res  # paused at present_for_review

    final = graph.invoke(Command(resume={"type": "approve"}), _cfg("li-1"))
    assert final["approved"] is True
    assert final["tracking"]["lens"] == "campaign"
    # no Sterling calls on the campaign path
    assert final.get("sterling_calls") == []
    assert final.get("crm_sync_status") is None


def test_email_opportunity_path_with_crm_sync():
    fake = FakeSterling()
    deps = GraphDeps(draft_fn=good_draft, sterling=fake)
    graph = build_graph(deps)
    state = {"channel": "email", "request": "follow up", "opportunity_id": "OPP-1001",
             "enterprise_code": "Aurora", "thread_id": "em-1"}

    res = graph.invoke(state, _cfg("em-1"))
    assert "__interrupt__" in res
    # opportunity context was read + enriched before review
    assert res["opportunity_context"]["opportunityId"] == "OPP-1001"
    assert res["product_modules"] == ["Plantrix Core", "Reconciliation"]

    # approve content + confirm CRM sync -> second interrupt for the write gate
    res2 = graph.invoke(Command(resume={"type": "approve", "confirm_crm_sync": True}), _cfg("em-1"))
    assert "__interrupt__" in res2  # paused at write_opportunity_context

    final = graph.invoke(Command(resume={"type": "approve"}), _cfg("em-1"))
    assert final["crm_sync_status"] == "write_ok"
    assert fake.wrote is True


def test_email_crm_sync_blocked_without_confirmation():
    fake = FakeSterling()
    deps = GraphDeps(draft_fn=good_draft, sterling=fake)
    graph = build_graph(deps)
    state = {"channel": "email", "request": "follow up", "opportunity_id": "OPP-1001",
             "thread_id": "em-2"}
    graph.invoke(state, _cfg("em-2"))
    # approve content but DO NOT confirm CRM sync
    final = graph.invoke(Command(resume={"type": "approve", "confirm_crm_sync": False}), _cfg("em-2"))
    assert fake.wrote is False
    assert final.get("crm_sync_status") in (None, "not_synced", "skipped")


def test_regeneration_loop_caps():
    calls = {"n": 0}

    def bad_then_count(state):
        calls["n"] += 1
        return {"body": "no cta, too short", "meta": {}}  # always lints with issues

    deps = GraphDeps(draft_fn=bad_then_count)
    graph = build_graph(deps)
    state = {"channel": "linkedin", "request": "x", "campaign_id": "C1", "thread_id": "rg-1"}
    res = graph.invoke(state, _cfg("rg-1"))
    # drafted once + MAX_REGEN regenerations, then proceeds to review despite issues
    assert "__interrupt__" in res
    assert calls["n"] == 1 + 2  # MAX_REGEN == 2


def test_marketplace_one_time_path():
    deps = GraphDeps(draft_fn=good_draft)
    graph = build_graph(deps)
    state = {"channel": "marketplace", "request": "azure listing", "marketplace_id": "azure",
             "thread_id": "mp-1"}
    res = graph.invoke(state, _cfg("mp-1"))
    assert "__interrupt__" in res
    final = graph.invoke(Command(resume={"type": "approve"}), _cfg("mp-1"))
    assert final["tracking"]["lens"] == "marketplace"
    assert final.get("sterling_calls") == []
