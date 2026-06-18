"""Relational schema for Hustler (Postgres, transactional state only).

Implements the doc's minimum entity set (§2) plus the suggested operational tables (§4):
campaigns, companies, opportunities, content_assets, content_versions, content_reviews,
content_tracking_links, workflow_runs, sterling_sync_logs, and
opportunity_content_context_snapshots (the normalized sterling_opportunity_context store).

Design intent (doc §2 "Canonical data model direction"):
- One canonical ``content_asset`` body; tracking lives in the normalized
  ``content_tracking_links`` layer, never collapsed into free text.
- ``approved`` is tracked **per channel variant**: each channel variant is its own
  ``content_asset`` row (asset_type + channel + status), and variants produced from the
  same brief are related via ``content_group_id``.
- Durable preferences / approved examples / brand voice are NOT stored here — they live in
  mem0 (see ``hustler.memory``).
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    JSON,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, created_ts, pk, updated_ts

# JSONB on Postgres (indexable), plain JSON elsewhere (e.g. SQLite in tests).
JSONType = JSON().with_variant(JSONB, "postgresql")


class Campaign(Base):
    __tablename__ = "campaigns"

    id: Mapped[str] = pk()
    workspace_id: Mapped[str] = mapped_column(String(64), index=True)
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = created_ts()


class Company(Base):
    __tablename__ = "companies"

    id: Mapped[str] = pk()
    workspace_id: Mapped[str] = mapped_column(String(64), index=True)
    name: Mapped[str] = mapped_column(String(255))
    crm_external_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    created_at: Mapped[datetime] = created_ts()


class Opportunity(Base):
    __tablename__ = "opportunities"

    id: Mapped[str] = pk()
    workspace_id: Mapped[str] = mapped_column(String(64), index=True)
    company_id: Mapped[str | None] = mapped_column(
        ForeignKey("companies.id"), nullable=True, index=True
    )
    sterling_opportunity_id: Mapped[str | None] = mapped_column(
        String(128), nullable=True, index=True
    )
    enterprise_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    owner_user_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    stage: Mapped[str | None] = mapped_column(String(64), nullable=True)
    currency_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = created_ts()


class ContentAsset(Base):
    """Canonical content record. One row per channel variant."""

    __tablename__ = "content_assets"

    id: Mapped[str] = pk()
    workspace_id: Mapped[str] = mapped_column(String(64), index=True)
    # Groups channel variants produced from the same brief so approval is per-variant
    # while variants remain relatable.
    content_group_id: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    asset_type: Mapped[str] = mapped_column(String(32))  # campaign | opportunity | marketplace
    channel: Mapped[str] = mapped_column(String(32))  # linkedin | blog | email | marketplace
    persona: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="draft", index=True)
    source_brief_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    latest_version_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    created_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = created_ts()
    updated_at: Mapped[datetime] = updated_ts()

    versions: Mapped[list[ContentVersion]] = relationship(
        back_populates="asset", cascade="all, delete-orphan"
    )
    tracking_links: Mapped[list[ContentTrackingLink]] = relationship(
        back_populates="asset", cascade="all, delete-orphan"
    )


class ContentVersion(Base):
    __tablename__ = "content_versions"

    id: Mapped[str] = pk()
    content_asset_id: Mapped[str] = mapped_column(
        ForeignKey("content_assets.id"), index=True
    )
    version_no: Mapped[int] = mapped_column(Integer)
    subject: Mapped[str | None] = mapped_column(Text, nullable=True)  # email subject line
    body: Mapped[str] = mapped_column(Text)
    meta: Mapped[dict | None] = mapped_column(JSONType, nullable=True)  # CTAs, titles, rationale
    is_approved: Mapped[bool] = mapped_column(default=False)
    created_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = created_ts()

    asset: Mapped[ContentAsset] = relationship(back_populates="versions")


class ContentReview(Base):
    __tablename__ = "content_reviews"

    id: Mapped[str] = pk()
    content_asset_id: Mapped[str] = mapped_column(
        ForeignKey("content_assets.id"), index=True
    )
    version_id: Mapped[str | None] = mapped_column(
        ForeignKey("content_versions.id"), nullable=True
    )
    reviewer: Mapped[str | None] = mapped_column(String(64), nullable=True)
    decision: Mapped[str] = mapped_column(String(24))  # approve|reject|regenerate|refine
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    edit_distance: Mapped[float | None] = mapped_column(Float, nullable=True)
    reason_codes: Mapped[list | None] = mapped_column(JSONType, nullable=True)
    comments: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = created_ts()


class ContentTrackingLink(Base):
    """Normalized association layer (asset ↔ campaign / company / opportunity).

    A single asset may have multiple rows so it appears in both a campaign view and an
    account/deal view without duplicating the body.
    """

    __tablename__ = "content_tracking_links"

    id: Mapped[str] = pk()
    content_asset_id: Mapped[str] = mapped_column(
        ForeignKey("content_assets.id"), index=True
    )
    campaign_id: Mapped[str | None] = mapped_column(
        ForeignKey("campaigns.id"), nullable=True, index=True
    )
    company_id: Mapped[str | None] = mapped_column(
        ForeignKey("companies.id"), nullable=True, index=True
    )
    opportunity_id: Mapped[str | None] = mapped_column(
        ForeignKey("opportunities.id"), nullable=True, index=True
    )
    marketplace_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = created_ts()

    asset: Mapped[ContentAsset] = relationship(back_populates="tracking_links")


class WorkflowRun(Base):
    __tablename__ = "workflow_runs"

    id: Mapped[str] = pk()
    workspace_id: Mapped[str] = mapped_column(String(64), index=True)
    thread_id: Mapped[str] = mapped_column(String(128), index=True)
    channel: Mapped[str | None] = mapped_column(String(32), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="running")
    brief_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    tracking_scope: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    created_at: Mapped[datetime] = created_ts()
    updated_at: Mapped[datetime] = updated_ts()


class SterlingSyncLog(Base):
    __tablename__ = "sterling_sync_logs"

    id: Mapped[str] = pk()
    opportunity_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    direction: Mapped[str] = mapped_column(String(16))  # read|write|enrichment|list
    api_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    request_payload: Mapped[str | None] = mapped_column(Text, nullable=True)
    template_data: Mapped[str | None] = mapped_column(Text, nullable=True)
    response_payload: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(16))
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    trace_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    issues: Mapped[list | None] = mapped_column(JSONType, nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = created_ts()


class OpportunityContentContextSnapshot(Base):
    """Normalized Hustler-side opportunity context (the sterling_opportunity_context store).

    Holds the READ-translated context before WRITE translation, plus sync metadata.
    """

    __tablename__ = "opportunity_content_context_snapshots"

    id: Mapped[str] = pk()
    opportunity_id: Mapped[str] = mapped_column(String(128), index=True)
    enterprise_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    context: Mapped[dict] = mapped_column(JSONType)  # serialized OpportunityContentContext
    last_sync_status: Mapped[str | None] = mapped_column(String(16), nullable=True)
    last_read_at: Mapped[datetime | None] = mapped_column(nullable=True)
    last_write_at: Mapped[datetime | None] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = created_ts()


class CachedBrief(Base):
    """Cached researcher-synthesized briefs to avoid redundant LLM calls.

    Cache key = hash(request + persona + channel + opportunity_id + campaign_id + sorted source doc_ids).
    Briefs older than STALENESS_DAYS are ignored. Tracks hit_count for observability.
    """

    __tablename__ = "cached_briefs"

    id: Mapped[uuid.UUID] = pk()
    cache_key: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    workspace_id: Mapped[str] = mapped_column(String(255), index=True)
    request: Mapped[str] = mapped_column(Text)
    persona: Mapped[str | None] = mapped_column(String(255))
    channel: Mapped[str] = mapped_column(String(50))
    opportunity_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    campaign_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    brief: Mapped[dict] = mapped_column(JSONType)
    sources: Mapped[list] = mapped_column(JSONType)
    hit_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = created_ts()
    last_hit_at: Mapped[datetime | None]


Index(
    "ix_tracking_campaign_asset",
    ContentTrackingLink.campaign_id,
    ContentTrackingLink.content_asset_id,
)
Index(
    "ix_tracking_opportunity_asset",
    ContentTrackingLink.opportunity_id,
    ContentTrackingLink.content_asset_id,
)
