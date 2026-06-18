"""Typed workflow state for the Hustler LangGraph spine.

Node inputs/outputs are typed (doc §7 "Make workflow node inputs and outputs typed").
Nodes return partial dicts that LangGraph merges into this state.
"""

from __future__ import annotations

from typing import Any, TypedDict


class HustlerState(TypedDict, total=False):
    # --- identity / run ---
    thread_id: str
    workspace_id: str
    user_id: str
    workdir: str  # per-run dir for Deep Agents filesystem artifacts

    # --- request ---
    request: str  # raw user brief
    channel: str  # linkedin | blog | email | marketplace
    persona: str | None
    funnel_stage: str | None

    # --- explicit tracking signals ---
    campaign_id: str | None
    company_id: str | None
    opportunity_id: str | None
    marketplace_id: str | None
    owner_user_id: str | None
    enterprise_code: str | None

    # --- resolved / derived ---
    tracking: dict          # TrackingScope (serialized)
    opportunity_context: dict | None  # OpportunityContentContext (serialized)
    product_modules: list[str]
    sources: list[dict]     # SourceRef (serialized)
    brief: dict             # ContentBrief (serialized)
    brief_cache_key: str    # SHA256 hash for brief caching
    brief_cache_hit: bool   # True if brief was retrieved from cache

    # --- generation / review ---
    draft: dict             # {subject?, body, meta?}
    critic_review: str
    lint_issues: list[str]
    regen_count: int

    # --- human decisions (from HITL resume) ---
    review_decision: dict   # {type: approve|reject|regenerate|refine, edits?, message?}
    approved: bool
    confirm_crm_sync: bool

    # --- persistence / outcomes ---
    content_asset_id: str | None
    crm_preview: dict | None
    crm_sync_status: str | None
    sterling_calls: list[dict]
    issues: list[str]

    # --- session memory (hydrated at collect_inputs) ---
    memory: dict[str, Any]
