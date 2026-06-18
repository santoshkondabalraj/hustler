"""Tracking-scope model.

Hustler supports dual tracking: a content asset may belong to one campaign and also be
associated with one company or one opportunity (doc §2 "Tracking model"). The scope is
resolved deterministically (see ``hustler.tracking.resolver``) into this structured object
rather than being inferred from free text.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

# Which operating lens drives the work.
TrackingLens = Literal["campaign", "company", "opportunity", "mixed", "marketplace"]

# Channels, mapped to their natural tracking level (doc §2 "V1 channel and tracking scope").
Channel = Literal["linkedin", "blog", "email", "marketplace"]

CHANNEL_LEVEL: dict[str, str] = {
    "linkedin": "campaign",
    "blog": "campaign",
    "email": "opportunity",
    "marketplace": "marketplace",
}


class TrackingScope(BaseModel):
    """Normalized association layer for a content asset."""

    model_config = ConfigDict(extra="forbid")

    lens: TrackingLens
    campaign_id: str | None = None
    company_id: str | None = None
    opportunity_id: str | None = None
    # Marketplace surface (e.g. "microsoft", "aws", "gcp") for marketplace assets.
    marketplace_id: str | None = None

    # 0..1 confidence from the deterministic resolver; below the configured threshold
    # the workflow must require explicit user confirmation before final save.
    confidence: float = 1.0
    # Human-readable rule outcomes for observability.
    rationale: list[str] = []
    requires_confirmation: bool = False
