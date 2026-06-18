"""Named workflow nodes for the Hustler LangGraph spine.

Deterministic stages (tracking resolution, Sterling read/write, save, CRM sync, tracking
state) are plain code here; only ``draft_content`` delegates to the Deep Agent. External
dependencies (Sterling client, Deep Agent factory, retrieval, persistence, memory) are
injected via :class:`GraphDeps` so the graph is fully testable without network/LLM.
"""

from __future__ import annotations

import hashlib
import json
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from langgraph.types import interrupt

from ..agent.linters import (
    blog_issues,
    email_issues,
    linkedin_issues,
    marketplace_issues,
)
from ..config import get_settings
from ..models.brief import ContentBrief, SourceRef
from ..models.opportunity_context import OpportunityContentContext
from ..models.tracking import TrackingScope
from ..retrieval.adapter import ICP_AND_GTM, PRODUCT_KNOWLEDGE
from ..tracking.resolver import resolve_tracking_scope
from .state import HustlerState

MAX_REGEN = 2


class PersistHooks(Protocol):
    def save_content_version(self, state: HustlerState) -> str | None: ...
    def record_review(self, state: HustlerState) -> None: ...
    def save_tracking_links(self, state: HustlerState) -> None: ...
    def upsert_opportunity_context(self, state: HustlerState) -> None: ...
    def log_sterling_call(self, call: dict) -> None: ...
    def update_workflow_run(self, state: HustlerState) -> None: ...


class MemoryHooks(Protocol):
    def recall(self, state: HustlerState) -> dict: ...
    def record_session(self, state: HustlerState) -> None: ...
    def record_longterm(self, state: HustlerState) -> None: ...


@dataclass
class GraphDeps:
    """Injected collaborators. Any may be ``None`` to no-op (dev/test)."""

    sterling: Any = None  # SterlingClient
    agent_factory: Callable[..., Any] | None = None  # build_deep_agent
    retrieve: Callable[[str, str, int | None], list] | None = None
    persist: PersistHooks | None = None
    memory: MemoryHooks | None = None
    draft_fn: Callable[[HustlerState], dict] | None = None  # override LLM drafting in tests
    store: Any = None
    checkpointer: Any = None


def _lint(channel: str, draft: dict) -> list[str]:
    body = draft.get("body", "")
    if channel == "linkedin":
        return linkedin_issues(body)
    if channel == "blog":
        return blog_issues(body)
    if channel == "email":
        return email_issues(draft.get("subject", ""), body)
    if channel == "marketplace":
        return marketplace_issues(body)
    return []


# --- nodes ------------------------------------------------------------------


def collect_inputs(state: HustlerState, deps: GraphDeps) -> dict:
    update: dict = {
        "persona": state.get("persona"),
        "funnel_stage": state.get("funnel_stage"),
        "regen_count": state.get("regen_count", 0),
        "sterling_calls": state.get("sterling_calls", []),
        "issues": state.get("issues", []),
        "product_modules": state.get("product_modules", []),
    }
    if not state.get("workdir"):
        update["workdir"] = tempfile.mkdtemp(prefix="hustler_run_")
    if deps.memory is not None:
        update["memory"] = deps.memory.recall(state)
    else:
        update["memory"] = state.get("memory", {})
    return update


def resolve_tracking(state: HustlerState, deps: GraphDeps) -> dict:
    scope = resolve_tracking_scope(
        state["channel"],
        campaign_id=state.get("campaign_id"),
        company_id=state.get("company_id"),
        opportunity_id=state.get("opportunity_id"),
        marketplace_id=state.get("marketplace_id"),
    )
    issues = list(state.get("issues", []))
    if scope.requires_confirmation:
        issues.append("Tracking scope ambiguous — requires explicit user confirmation.")
    return {"tracking": scope.model_dump(), "issues": issues}


def read_opportunity_context(state: HustlerState, deps: GraphDeps) -> dict:
    # Opportunity ID comes from either top-level state or resolved tracking scope
    opp_id = state.get("opportunity_id") or (state.get("tracking") or {}).get("opportunity_id")
    if not opp_id or deps.sterling is None:
        return {}

    # Wrap Sterling call with LangSmith tracing for observability
    try:
        from langsmith import traceable
        @traceable(name="sterling_get_opportunity_details", run_type="tool")
        def _traced_call():
            return deps.sterling.get_opportunity_details(opp_id, state.get("enterprise_code"))
        ctx, call = _traced_call()
    except ImportError:
        ctx, call = deps.sterling.get_opportunity_details(opp_id, state.get("enterprise_code"))
    calls = list(state.get("sterling_calls", []))
    calls.append(_call_dict(call))
    if deps.persist:
        deps.persist.log_sterling_call(_call_dict(call))
    update: dict = {"sterling_calls": calls}
    if ctx is not None:
        update["opportunity_context"] = ctx.model_dump()
        if deps.persist:
            deps.persist.upsert_opportunity_context({**state, **update})
    else:
        issues = list(state.get("issues", []))
        issues.append(f"Opportunity context partial/unavailable ({call.status}).")
        update["issues"] = issues
    return update


def enrich_solution_scope(state: HustlerState, deps: GraphDeps) -> dict:
    ctx = state.get("opportunity_context")
    if not ctx or deps.sterling is None:
        return {}
    quote_id = (ctx.get("deal") or {}).get("solutionScopeQuoteId")
    if not quote_id:
        return {}
    modules, call = deps.sterling.get_order_details(quote_id, state.get("enterprise_code"))
    calls = list(state.get("sterling_calls", []))
    calls.append(_call_dict(call))
    update: dict = {"sterling_calls": calls, "product_modules": modules}
    if modules:
        ctx = {**ctx, "deal": {**ctx["deal"], "productModules": modules}}
        update["opportunity_context"] = ctx
    return update


def retrieve_context(state: HustlerState, deps: GraphDeps) -> dict:
    if deps.retrieve is None:
        return {"sources": state.get("sources", [])}
    query = " ".join(p for p in [state.get("request", ""), state.get("persona") or ""] if p)
    k = get_settings().top_k
    sources: list[dict] = []
    for tool_name, corpus in (
        ("search_product_knowledge", PRODUCT_KNOWLEDGE),
        ("search_icp_and_gtm_context", ICP_AND_GTM),
    ):
        for ch in deps.retrieve(corpus, query, k) or []:
            sources.append(
                SourceRef(
                    tool=tool_name,
                    doc_id=getattr(ch, "doc_id", ""),
                    title=getattr(ch, "title", None),
                    snippet=(getattr(ch, "text", "") or "")[:300],
                    score=getattr(ch, "score", None),
                ).model_dump()
            )
    return {"sources": sources}


def build_brief(state: HustlerState, deps: GraphDeps) -> dict:
    """Build or retrieve a cached content brief.

    Cache key = hash(request + persona + channel + sorted source doc_ids). If a fresh cached
    brief exists (< 7 days old), reuse it and skip the researcher LLM calls. Otherwise,
    synthesize a new brief (happens inside the deep agent during draft_content) and cache it.
    """
    tracking = TrackingScope(**state["tracking"])
    opp = state.get("opportunity_context")
    sources = [SourceRef(**s) for s in state.get("sources", [])]

    # Compute cache key: MUST include opportunity_id/campaign_id to avoid cross-contamination
    # Bug fix: Different opportunities with similar requests were sharing briefs with wrong company context
    source_ids = sorted(s.doc_id for s in sources)
    cache_payload = json.dumps(
        {
            "request": state.get("request", ""),
            "persona": state.get("persona"),
            "channel": state["channel"],
            "opportunity_id": state.get("opportunity_id") or (state.get("tracking") or {}).get("opportunity_id"),
            "campaign_id": state.get("campaign_id") or (state.get("tracking") or {}).get("campaign_id"),
            "sources": source_ids,
        },
        sort_keys=True,
    )
    cache_key = hashlib.sha256(cache_payload.encode()).hexdigest()

    # Check cache
    if deps.persist:
        cached = deps.persist.get_cached_brief(cache_key, max_age_days=7)
        if cached:
            brief_dict, cached_sources = cached
            # Merge cached brief with current tracking/opp context (those can change per run)
            brief = ContentBrief(**brief_dict)
            brief.tracking = tracking
            brief.opportunity_context = (
                OpportunityContentContext(**opp) if opp else None
            )
            return {"brief": brief.model_dump(), "brief_cache_hit": True}

    # Cache miss → assemble a stub brief (researcher will enrich it during draft_content)
    brief = ContentBrief(
        channel=state["channel"],
        persona=state.get("persona"),
        funnel_stage=state.get("funnel_stage"),
        objective=state.get("request", ""),
        audience=state.get("persona"),
        key_messages=[],
        channel_constraints=[],
        sources=sources,
        tracking=tracking,
        opportunity_context=OpportunityContentContext(**opp) if opp else None,
    )
    payload = json.dumps(
        {"c": brief.channel, "o": brief.objective, "p": brief.persona, "t": tracking.lens},
        sort_keys=True,
    )
    brief.brief_hash = hashlib.sha256(payload.encode()).hexdigest()[:16]
    return {"brief": brief.model_dump(), "brief_cache_key": cache_key, "brief_cache_hit": False}


def draft_content(state: HustlerState, deps: GraphDeps) -> dict:
    if deps.draft_fn is not None:
        draft = deps.draft_fn(state)
    else:
        draft = _deep_agent_draft(state, deps)

    # Validate draft body is not empty (catch LLM/API failures early)
    body = draft.get("body", "").strip()
    if not body:
        raise ValueError(
            f"Draft generation returned empty body for channel={state['channel']}. "
            f"This indicates an LLM/API failure. Check logs for errors."
        )

    return {"draft": draft, "regen_count": state.get("regen_count", 0)}


def critic_check(state: HustlerState, deps: GraphDeps) -> dict:
    issues = _lint(state["channel"], state.get("draft", {}))
    review = "PASS" if not issues else "ISSUES:\n- " + "\n- ".join(issues)
    return {"lint_issues": issues, "critic_review": review}


def present_for_review(state: HustlerState, deps: GraphDeps) -> dict:
    """HITL gate: surface the review bundle and wait for a human decision."""
    decision = interrupt(
        {
            "kind": "content_review",
            "channel": state["channel"],
            "draft": state.get("draft"),
            "brief": state.get("brief"),
            "sources": state.get("sources"),
            "tracking": state.get("tracking"),
            "opportunity_context": state.get("opportunity_context"),
            "critic_review": state.get("critic_review"),
            "lint_issues": state.get("lint_issues"),
            "issues": state.get("issues"),
        }
    )
    decision = decision or {"type": "approve"}
    return {
        "review_decision": decision,
        "approved": decision.get("type") == "approve",
        "confirm_crm_sync": bool(decision.get("confirm_crm_sync")),
    }


def save_or_approve(state: HustlerState, deps: GraphDeps) -> dict:
    update: dict = {}
    asset_id = None
    if deps.persist:
        asset_id = deps.persist.save_content_version(state)
        # Record review needs content_asset_id, so merge it into state first
        state_with_asset = {**state, "content_asset_id": asset_id}
        # Always record the review decision (approve/reject/regenerate)
        deps.persist.record_review(state_with_asset)
    update["content_asset_id"] = asset_id
    if state.get("approved") and deps.memory:
        deps.memory.record_longterm(state)

    # Cache the brief if this was a cache miss (so future similar requests reuse it)
    if (
        deps.persist
        and not state.get("brief_cache_hit")
        and state.get("brief_cache_key")
        and state.get("brief")
    ):
        tracking = state.get("tracking") or {}
        deps.persist.save_cached_brief(
            cache_key=state["brief_cache_key"],
            workspace_id=state.get("workspace_id", "default"),
            request=state.get("request", ""),
            persona=state.get("persona"),
            channel=state["channel"],
            brief=state["brief"],
            sources=state.get("sources", []),
            opportunity_id=state.get("opportunity_id") or tracking.get("opportunity_id"),
            campaign_id=state.get("campaign_id") or tracking.get("campaign_id"),
        )
    return update


def prepare_crm_sync(state: HustlerState, deps: GraphDeps) -> dict:
    """Build the manageOpportunity preview deterministically (no send)."""
    opp = state.get("opportunity_context")
    if not opp:
        return {}
    from ..sterling.write_translator import build_manage_opportunity_xml

    xml_text, events = build_manage_opportunity_xml(OpportunityContentContext(**opp))
    return {
        "crm_preview": {
            "xml": xml_text,
            "truncations": [e.__dict__ for e in events],
        }
    }


def write_opportunity_context(state: HustlerState, deps: GraphDeps) -> dict:
    """HITL gate + deterministic WRITE. Never sends without explicit confirmation."""
    opp = state.get("opportunity_context")
    if not opp:
        return {"crm_sync_status": "skipped"}

    confirm = interrupt(
        {
            "kind": "crm_sync_confirm",
            "opportunity_id": state.get("opportunity_id"),
            "preview": state.get("crm_preview"),
        }
    )
    confirm = confirm or {"type": "reject"}
    if confirm.get("type") != "approve":
        return {"crm_sync_status": "not_synced"}

    if deps.sterling is None:
        return {"crm_sync_status": "not_synced"}

    call = deps.sterling.manage_opportunity(OpportunityContentContext(**opp))
    calls = list(state.get("sterling_calls", []))
    calls.append(_call_dict(call))
    if deps.persist:
        deps.persist.log_sterling_call(_call_dict(call))
    status = "write_ok" if call.status == "ok" else "write_failed"
    return {"crm_sync_status": status, "sterling_calls": calls}


def update_tracking_state(state: HustlerState, deps: GraphDeps) -> dict:
    if deps.persist:
        deps.persist.save_tracking_links(state)
        deps.persist.update_workflow_run(state)
    if deps.memory:
        deps.memory.record_session(state)
    return {}


# --- helpers ----------------------------------------------------------------


def _call_dict(call) -> dict:
    return {
        "api_name": getattr(call, "api_name", None),
        "direction": getattr(call, "direction", None),
        "trace_id": getattr(call, "trace_id", None),
        "status": getattr(call, "status", None),
        "error_code": getattr(call, "error_code", None),
        "issues": getattr(call, "issues", []),
        "request_payload": getattr(call, "request_payload", None),
        "response_payload": getattr(call, "response_payload", None),
        "template_data": getattr(call, "template_data", None),
    }


def _deep_agent_draft(state: HustlerState, deps: GraphDeps) -> dict:
    """Default drafting: invoke the Deep Agent, then extract the produced draft."""
    if deps.agent_factory is None:
        from ..agent.deep_agent import build_deep_agent as _factory
    else:
        _factory = deps.agent_factory

    workdir = state.get("workdir", ".")
    agent = _factory(
        store=deps.store, checkpointer=deps.checkpointer, root_dir=workdir
    )
    channel = state["channel"]
    instruction = _draft_instruction(state)
    config = {
        "configurable": {"thread_id": f"{state.get('thread_id', 'run')}-draft"},
        "recursion_limit": get_settings().recursion_limit,
    }
    result = agent.invoke({"messages": [{"role": "user", "content": instruction}]}, config=config)

    # Prefer the file the writer subagent saved; fall back to the final AI message.
    body = _read_artifact(workdir, channel) or _last_text(result)

    # Ensure body is a string (Deep Agent sometimes returns lists)
    if isinstance(body, list):
        body = "\n\n".join(str(item) for item in body if item)
    body = str(body or "")

    draft: dict = {"body": body, "meta": {}}
    if channel == "email":
        draft["subject"], draft["body"] = _split_email(body)
    return draft


def _draft_instruction(state: HustlerState) -> str:
    parts = [f"Channel: {state['channel']}", f"Request: {state.get('request', '')}"]
    if state.get("persona"):
        parts.append(f"Persona: {state['persona']}")

    # Highlight opportunity context explicitly if present
    if state.get("opportunity_context"):
        ctx = state["opportunity_context"]
        ctx_summary = ["Opportunity Context (from Sterling CRM):"]
        if ctx.get("deal"):
            deal = ctx["deal"]
            if deal.get("painPoint"):
                ctx_summary.append(f"  Pain Point: {deal['painPoint']}")
            if deal.get("valueProposition"):
                ctx_summary.append(f"  Value Proposition: {deal['valueProposition']}")
        if ctx.get("outreach") and ctx["outreach"].get("nextStep"):
            ctx_summary.append(f"  Next Step: {ctx['outreach']['nextStep']}")
        parts.append("\n".join(ctx_summary))
        parts.append("\nIMPORTANT: Use the pain point and value proposition above to personalize the email.")

    if state.get("brief"):
        parts.append("Brief:\n" + json.dumps(state["brief"], indent=2))

    return "\n\n".join(parts)


def _read_artifact(workdir: str, channel: str) -> str | None:
    for sub in ("final", "drafts"):
        p = Path(workdir) / sub / f"{channel}.md"
        if p.exists():
            return p.read_text(encoding="utf-8")
    return None


def _last_text(result: dict) -> str:
    msgs = result.get("messages", []) if isinstance(result, dict) else []
    if not msgs:
        return ""
    last = msgs[-1]
    return getattr(last, "content", None) or (last.get("content") if isinstance(last, dict) else "")


def _split_email(text: str | list) -> tuple[str, str]:
    """Split email into subject and body, handling both string and list inputs."""
    # Ensure text is a string
    if isinstance(text, list):
        text = "\n\n".join(str(item) for item in text if item)
    text = str(text or "")

    lines = text.splitlines()
    subject = ""
    body_start = 0
    for i, line in enumerate(lines):
        if line.lower().startswith("subject:"):
            subject = line.split(":", 1)[1].strip()
            body_start = i + 1
            break
    body = "\n".join(lines[body_start:]).strip() if subject else text
    return subject, body
