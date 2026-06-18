"""Assemble the explicit LangGraph StateGraph (the deterministic spine).

Named nodes + explicit edges satisfy the doc's hard constraint of a "single, explicit
workflow graph ... deterministic and observable". Channel branching:
- linkedin / blog  -> campaign path (no Sterling read/write)
- email            -> opportunity path (Sterling read -> enrich -> ... -> CRM write)
- marketplace      -> one-time path (no campaign/opportunity pipeline, no CRM sync)

HITL interrupts live at ``present_for_review`` and ``write_opportunity_context``. A
checkpointer is required for those interrupts to suspend/resume.
"""

from __future__ import annotations

from functools import partial

from langgraph.graph import END, START, StateGraph

from . import nodes as N
from .nodes import MAX_REGEN, GraphDeps
from .state import HustlerState


def _route_after_tracking(state: HustlerState) -> str:
    channel = state["channel"]
    if channel == "email":
        return "read_opportunity_context"
    return "retrieve_context"


def _route_after_critic(state: HustlerState) -> str:
    if state.get("lint_issues") and state.get("regen_count", 0) < MAX_REGEN:
        return "regenerate"
    return "present_for_review"


def _route_after_review(state: HustlerState) -> str:
    decision = (state.get("review_decision") or {}).get("type", "approve")
    if decision in ("regenerate", "refine") and state.get("regen_count", 0) < MAX_REGEN:
        return "regenerate"  # Loop back to draft, don't save yet
    if decision in ("approve", "reject"):
        return "save_or_approve"  # Save approved or rejected content
    # Exhausted regenerations or other decision -> save what we have
    return "save_or_approve"


def _route_after_save(state: HustlerState) -> str:
    if (
        state["channel"] == "email"
        and state.get("approved")
        and state.get("confirm_crm_sync")
        and state.get("opportunity_context")
    ):
        return "prepare_crm_sync"
    return "update_tracking_state"


def _bump_regen(state: HustlerState, deps: GraphDeps) -> dict:
    return {"regen_count": state.get("regen_count", 0) + 1}


def build_graph(deps: GraphDeps | None = None, *, checkpointer=None):
    """Build and compile the workflow graph.

    A checkpointer is required for the HITL interrupts. If not provided, an in-memory one
    is used (fine for dev/tests; use a persistent saver in production).
    """
    deps = deps or GraphDeps()
    if checkpointer is None:
        checkpointer = deps.checkpointer
    if checkpointer is None:
        from langgraph.checkpoint.memory import MemorySaver

        checkpointer = MemorySaver()

    g: StateGraph = StateGraph(HustlerState)

    def add(name: str, fn):
        g.add_node(name, partial(fn, deps=deps))

    add("collect_inputs", N.collect_inputs)
    add("resolve_tracking_scope", N.resolve_tracking)
    add("read_opportunity_context", N.read_opportunity_context)
    add("enrich_solution_scope", N.enrich_solution_scope)
    add("retrieve_context", N.retrieve_context)
    add("build_brief", N.build_brief)
    add("draft_content", N.draft_content)
    add("critic_check", N.critic_check)
    add("regen_bump", _bump_regen)
    add("present_for_review", N.present_for_review)
    add("save_or_approve", N.save_or_approve)
    add("prepare_crm_sync", N.prepare_crm_sync)
    add("write_opportunity_context", N.write_opportunity_context)
    add("update_tracking_state", N.update_tracking_state)

    g.add_edge(START, "collect_inputs")
    g.add_edge("collect_inputs", "resolve_tracking_scope")
    g.add_conditional_edges(
        "resolve_tracking_scope",
        _route_after_tracking,
        {"read_opportunity_context": "read_opportunity_context", "retrieve_context": "retrieve_context"},
    )
    g.add_edge("read_opportunity_context", "enrich_solution_scope")
    g.add_edge("enrich_solution_scope", "retrieve_context")
    g.add_edge("retrieve_context", "build_brief")
    g.add_edge("build_brief", "draft_content")
    g.add_edge("draft_content", "critic_check")
    g.add_conditional_edges(
        "critic_check",
        _route_after_critic,
        {"regenerate": "regen_bump", "present_for_review": "present_for_review"},
    )
    g.add_edge("regen_bump", "draft_content")
    g.add_conditional_edges(
        "present_for_review",
        _route_after_review,
        {
            "regenerate": "regen_bump",
            "save_or_approve": "save_or_approve",
            "update_tracking_state": "update_tracking_state",
        },
    )
    g.add_conditional_edges(
        "save_or_approve",
        _route_after_save,
        {"prepare_crm_sync": "prepare_crm_sync", "update_tracking_state": "update_tracking_state"},
    )
    g.add_edge("prepare_crm_sync", "write_opportunity_context")
    g.add_edge("write_opportunity_context", "update_tracking_state")
    g.add_edge("update_tracking_state", END)

    return g.compile(checkpointer=checkpointer)
