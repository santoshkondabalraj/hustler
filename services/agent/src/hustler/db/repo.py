"""Persistence helpers (implements the graph's ``PersistHooks``).

Keeps content canonical: one ``ContentAsset`` per (content group, channel) variant, with
versions appended and approval tracked per variant. Tracking lives in the normalized
``ContentTrackingLink`` layer. Sterling calls and the normalized opportunity context are
logged for observability/resumption.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import (
    CachedBrief,
    Campaign,
    Company,
    ContentAsset,
    ContentReview,
    ContentTrackingLink,
    ContentVersion,
    Opportunity,
    OpportunityContentContextSnapshot,
    SterlingSyncLog,
    WorkflowRun,
)
from .session import session_scope

SessionFactory = Callable[[], Iterator[Session]]

_LENS_TO_ASSET_TYPE = {
    "campaign": "campaign",
    "company": "campaign",
    "opportunity": "opportunity",
    "mixed": "opportunity",
    "marketplace": "marketplace",
}


class Repo:
    def __init__(self, session_factory: SessionFactory | None = None) -> None:
        self._sf = session_factory or session_scope

    @contextmanager
    def _session(self) -> Iterator[Session]:
        with self._sf() as s:  # type: ignore[misc]
            yield s

    # --- PersistHooks --------------------------------------------------------

    def save_content_version(self, state: dict[str, Any]) -> str | None:
        tracking = state.get("tracking") or {}
        brief = state.get("brief") or {}
        draft = state.get("draft") or {}
        channel = state["channel"]
        workspace = state.get("workspace_id", "default")
        group_id = brief.get("brief_hash")
        approved = bool(state.get("approved"))

        with self._session() as s:
            asset = None
            if group_id:
                asset = s.scalar(
                    select(ContentAsset).where(
                        ContentAsset.workspace_id == workspace,
                        ContentAsset.content_group_id == group_id,
                        ContentAsset.channel == channel,
                    )
                )
            if asset is None:
                asset = ContentAsset(
                    workspace_id=workspace,
                    content_group_id=group_id,
                    asset_type=_LENS_TO_ASSET_TYPE.get(tracking.get("lens", ""), "campaign"),
                    channel=channel,
                    persona=state.get("persona"),
                    status="draft",
                    source_brief_hash=group_id,
                    created_by=state.get("user_id"),
                )
                s.add(asset)
                s.flush()

            next_no = (
                s.scalar(
                    select(func.count(ContentVersion.id)).where(
                        ContentVersion.content_asset_id == asset.id
                    )
                )
                or 0
            ) + 1
            version = ContentVersion(
                content_asset_id=asset.id,
                version_no=next_no,
                subject=draft.get("subject"),
                body=draft.get("body", ""),
                meta=draft.get("meta"),
                is_approved=approved,
                created_by=state.get("user_id"),
            )
            s.add(version)
            s.flush()

            asset.latest_version_id = version.id

            # Set status based on decision
            decision = (state.get("review_decision") or {}).get("type", "approve")
            if approved:
                asset.status = "approved"
            elif decision == "reject":
                asset.status = "rejected"
            else:
                asset.status = "in_review"

            return asset.id

    def record_review(self, state: dict[str, Any]) -> None:
        decision = state.get("review_decision") or {}
        asset_id = state.get("content_asset_id")
        if not asset_id:
            return
        with self._session() as s:
            s.add(
                ContentReview(
                    content_asset_id=asset_id,
                    reviewer=state.get("user_id"),
                    decision=decision.get("type", "approve"),
                    score=decision.get("score"),
                    edit_distance=decision.get("edit_distance"),
                    reason_codes=decision.get("reason_codes"),
                    comments=decision.get("message"),
                )
            )

    def _ensure_campaign(self, s, campaign_id: str, workspace_id: str, request: str) -> None:
        """Upsert a minimal campaign row if it doesn't exist (to satisfy FK constraint)."""
        existing = s.scalar(select(Campaign).where(Campaign.id == campaign_id))
        if not existing:
            # Use campaign_id as name, full request as description
            s.add(
                Campaign(
                    id=campaign_id,
                    workspace_id=workspace_id,
                    name=campaign_id,
                    description=request if request else None,
                )
            )
        elif request and not existing.description:
            # Backfill description if campaign exists but has no description
            existing.description = request

    def _ensure_company(self, s, company_id: str, workspace_id: str) -> None:
        """Upsert a minimal company row if it doesn't exist."""
        if not s.scalar(select(Company.id).where(Company.id == company_id)):
            s.add(Company(id=company_id, workspace_id=workspace_id, name=company_id))

    def _ensure_opportunity(
        self, s, opportunity_id: str, company_id: str | None, workspace_id: str
    ) -> None:
        """Upsert a minimal opportunity row if it doesn't exist."""
        existing = s.scalar(select(Opportunity.id).where(Opportunity.id == opportunity_id))
        if not existing:
            import logging
            logger = logging.getLogger(__name__)
            logger.info(f"Creating missing opportunity: {opportunity_id}")
            s.add(
                Opportunity(
                    id=opportunity_id,
                    company_id=company_id,
                    workspace_id=workspace_id,
                    name=opportunity_id,
                )
            )
        else:
            import logging
            logger = logging.getLogger(__name__)
            logger.info(f"Opportunity {opportunity_id} already exists")

    def save_tracking_links(self, state: dict[str, Any]) -> None:
        asset_id = state.get("content_asset_id")
        tracking = state.get("tracking") or {}
        if not asset_id:
            return
        workspace_id = state.get("workspace_id", "default")
        with self._session() as s:
            # Ensure parent entities exist to satisfy FK constraints.
            # Flush after each upsert so the FK constraint sees them.
            if tracking.get("campaign_id"):
                self._ensure_campaign(s, tracking["campaign_id"], workspace_id, state.get("request", ""))
                s.flush()
            if tracking.get("company_id"):
                self._ensure_company(s, tracking["company_id"], workspace_id)
                s.flush()
            if tracking.get("opportunity_id"):
                self._ensure_opportunity(
                    s, tracking["opportunity_id"], tracking.get("company_id"), workspace_id
                )
                s.flush()
            s.add(
                ContentTrackingLink(
                    content_asset_id=asset_id,
                    campaign_id=tracking.get("campaign_id"),
                    company_id=tracking.get("company_id"),
                    opportunity_id=tracking.get("opportunity_id"),
                    marketplace_id=tracking.get("marketplace_id"),
                )
            )

    def upsert_opportunity_context(self, state: dict[str, Any]) -> None:
        ctx = state.get("opportunity_context")
        if not ctx:
            return
        opp_id = ctx.get("opportunityId")
        workspace_id = state.get("workspace_id", "default")

        with self._session() as s:
            # Update Opportunity table with Sterling metadata
            opp = s.scalar(select(Opportunity).where(Opportunity.id == opp_id))
            deal = ctx.get("deal") or {}
            if opp:
                # Update existing opportunity with Sterling data
                opp.name = deal.get("valueProposition")  # OpportunityName from Sterling
                opp.sterling_opportunity_id = opp_id
                opp.enterprise_code = ctx.get("enterpriseCode")
                opp.owner_user_id = ctx.get("ownerUserId")
                opp.stage = None  # Not in our current Sterling mapping
                opp.currency_value = deal.get("currencyValue")
            else:
                # Create new opportunity with Sterling data
                opp = Opportunity(
                    id=opp_id,
                    workspace_id=workspace_id,
                    name=deal.get("valueProposition"),  # OpportunityName from Sterling
                    sterling_opportunity_id=opp_id,
                    enterprise_code=ctx.get("enterpriseCode"),
                    owner_user_id=ctx.get("ownerUserId"),
                    currency_value=deal.get("currencyValue"),
                )
                s.add(opp)
            s.flush()

            # Update context snapshot
            row = s.scalar(
                select(OpportunityContentContextSnapshot).where(
                    OpportunityContentContextSnapshot.opportunity_id == opp_id
                )
            )
            sync = ctx.get("sync") or {}
            if row is None:
                row = OpportunityContentContextSnapshot(
                    opportunity_id=opp_id,
                    enterprise_code=ctx.get("enterpriseCode"),
                    context=ctx,
                    last_sync_status=sync.get("lastSyncStatus"),
                )
                s.add(row)
            else:
                row.context = ctx
                row.last_sync_status = sync.get("lastSyncStatus")

    def log_sterling_call(self, call: dict[str, Any]) -> None:
        with self._session() as s:
            s.add(
                SterlingSyncLog(
                    opportunity_id=call.get("opportunity_id"),
                    direction=call.get("direction", "read"),
                    api_name=call.get("api_name"),
                    request_payload=call.get("request_payload"),
                    template_data=call.get("template_data"),
                    response_payload=call.get("response_payload"),
                    status=call.get("status", "unknown"),
                    error_code=call.get("error_code"),
                    trace_id=call.get("trace_id"),
                    issues=call.get("issues"),
                    latency_ms=call.get("latency_ms"),
                )
            )

    def update_workflow_run(self, state: dict[str, Any]) -> None:
        thread_id = state.get("thread_id")
        if not thread_id:
            return
        with self._session() as s:
            row = s.scalar(select(WorkflowRun).where(WorkflowRun.thread_id == thread_id))
            brief = state.get("brief") or {}
            if row is None:
                row = WorkflowRun(
                    workspace_id=state.get("workspace_id", "default"),
                    thread_id=thread_id,
                    channel=state.get("channel"),
                    status="completed",
                    brief_hash=brief.get("brief_hash"),
                    tracking_scope=state.get("tracking"),
                )
                s.add(row)
            else:
                row.status = "completed"
                row.tracking_scope = state.get("tracking")

    # Brief caching --------------------------------------------------------

    def get_cached_brief(
        self, cache_key: str, max_age_days: int = 7
    ) -> tuple[dict, list] | None:
        """Return (brief, sources) if a fresh cached brief exists, else None."""
        from datetime import UTC, datetime, timedelta

        cutoff = datetime.now(UTC) - timedelta(days=max_age_days)
        with self._session() as s:
            row = s.scalar(
                select(CachedBrief).where(
                    CachedBrief.cache_key == cache_key, CachedBrief.created_at >= cutoff
                )
            )
            if row:
                row.hit_count += 1
                row.last_hit_at = datetime.now(UTC)
                return dict(row.brief), list(row.sources)
            return None

    def save_cached_brief(
        self,
        cache_key: str,
        workspace_id: str,
        request: str,
        persona: str | None,
        channel: str,
        brief: dict,
        sources: list,
        opportunity_id: str | None = None,
        campaign_id: str | None = None,
    ) -> None:
        """Upsert a cached brief (replace if key exists)."""
        from datetime import UTC, datetime

        with self._session() as s:
            row = s.scalar(select(CachedBrief).where(CachedBrief.cache_key == cache_key))
            if row:
                row.brief = brief
                row.sources = sources
                row.opportunity_id = opportunity_id
                row.campaign_id = campaign_id
                row.created_at = datetime.now(UTC)
                row.hit_count = 0
                row.last_hit_at = None
            else:
                s.add(
                    CachedBrief(
                        cache_key=cache_key,
                        workspace_id=workspace_id,
                        request=request,
                        persona=persona,
                        channel=channel,
                        opportunity_id=opportunity_id,
                        campaign_id=campaign_id,
                        brief=brief,
                        sources=sources,
                    )
                )
