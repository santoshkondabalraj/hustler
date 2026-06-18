"""Structured content brief.

The ``build_brief`` node normalizes a request into this shape: objective, audience,
key messages, channel constraints, supporting sources, tracking associations, and
(when applicable) opportunity context. It is the typed contract handed to the drafting
step (doc §3 step 3).
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from .opportunity_context import OpportunityContentContext
from .tracking import Channel, TrackingScope


class SourceRef(BaseModel):
    """A citation to retrieved source material (keeps drafts grounded)."""

    model_config = ConfigDict(extra="forbid")

    tool: str  # "search_product_knowledge" | "search_icp_and_gtm_context"
    doc_id: str
    title: str | None = None
    snippet: str | None = None
    score: float | None = None


class ContentBrief(BaseModel):
    model_config = ConfigDict(extra="forbid")

    channel: Channel
    persona: str | None = None
    funnel_stage: str | None = None
    objective: str
    audience: str | None = None
    key_messages: list[str] = []
    channel_constraints: list[str] = []
    sources: list[SourceRef] = []
    tracking: TrackingScope
    # Present only for opportunity-level email.
    opportunity_context: OpportunityContentContext | None = None
    # Stable hash of the brief inputs; stored on content_assets.source_brief_hash.
    brief_hash: str | None = None
