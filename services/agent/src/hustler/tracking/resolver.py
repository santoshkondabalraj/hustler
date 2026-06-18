"""Deterministic tracking-scope resolution (doc §3 step 2).

Rules-first: decide whether work is tracked at the campaign, company, opportunity, mixed,
or marketplace level from explicit signals — never inferred from prompt history. Channels
carry a natural level (LinkedIn/blog = campaign, email = opportunity, marketplace =
standalone). When signals are ambiguous or below the confidence threshold, the scope is
flagged ``requires_confirmation`` so the workflow forces explicit user confirmation before
final save.
"""

from __future__ import annotations

from ..config import get_settings
from ..models.tracking import CHANNEL_LEVEL, Channel, TrackingScope


def resolve_tracking_scope(
    channel: Channel,
    *,
    campaign_id: str | None = None,
    company_id: str | None = None,
    opportunity_id: str | None = None,
    marketplace_id: str | None = None,
    derived_company_id: str | None = None,
    threshold: float | None = None,
) -> TrackingScope:
    """Resolve the tracking scope for a content request."""
    threshold = threshold if threshold is not None else get_settings().tracking_confidence_threshold
    rationale: list[str] = []
    natural_level = CHANNEL_LEVEL[channel]

    # Marketplace is always a standalone one-time asset (not the recurring pipeline).
    if channel == "marketplace":
        rationale.append("Marketplace channel → standalone marketplace asset (one-time).")
        return TrackingScope(
            lens="marketplace",
            marketplace_id=marketplace_id,
            confidence=1.0 if marketplace_id else 0.7,
            rationale=rationale,
            requires_confirmation=marketplace_id is None,
        )

    # Derive company from opportunity when available (doc: "derive related company").
    if opportunity_id and not company_id and derived_company_id:
        company_id = derived_company_id
        rationale.append("Derived company from opportunity context.")

    has_campaign = bool(campaign_id)
    has_company = bool(company_id)
    has_opportunity = bool(opportunity_id)

    # Email is opportunity-level: it needs a deal to be meaningful.
    if channel == "email" and not has_opportunity:
        rationale.append("Email is opportunity-level but no opportunity was provided.")
        return TrackingScope(
            lens="opportunity",
            campaign_id=campaign_id,
            company_id=company_id,
            confidence=0.3,
            rationale=rationale,
            requires_confirmation=True,
        )

    # Mixed: a campaign plus a company/opportunity association.
    if has_campaign and (has_opportunity or has_company):
        rationale.append("Campaign present alongside company/opportunity → mixed tracking.")
        return TrackingScope(
            lens="mixed",
            campaign_id=campaign_id,
            company_id=company_id or None,
            opportunity_id=opportunity_id or None,
            confidence=0.85,
            rationale=rationale,
            requires_confirmation=0.85 < threshold,
        )

    if has_opportunity:
        rationale.append("Opportunity is the primary lens.")
        return TrackingScope(
            lens="opportunity",
            opportunity_id=opportunity_id,
            company_id=company_id or None,
            confidence=1.0,
            rationale=rationale,
            requires_confirmation=False,
        )

    if has_campaign:
        rationale.append(f"Campaign is the primary lens (natural level for {channel}).")
        return TrackingScope(
            lens="campaign",
            campaign_id=campaign_id,
            confidence=1.0,
            rationale=rationale,
            requires_confirmation=False,
        )

    if has_company:
        rationale.append("No campaign; falling back to company-level tracking.")
        return TrackingScope(
            lens="company",
            company_id=company_id,
            confidence=0.7,
            rationale=rationale,
            requires_confirmation=0.7 < threshold,
        )

    # Nothing explicit — ambiguous; require confirmation before save.
    rationale.append(
        f"No campaign/company/opportunity provided for a {natural_level}-level channel."
    )
    return TrackingScope(
        lens=natural_level,  # type: ignore[arg-type]
        confidence=0.2,
        rationale=rationale,
        requires_confirmation=True,
    )
