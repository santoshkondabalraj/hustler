"""Typed schema for opportunity-level email context.

This is the normalized internal object that the agent consumes and produces — never
raw Sterling XML. The READ translator builds it from ``getOpportunityDetails`` and the
WRITE translator converts it into ``manageOpportunity`` XML. Mirrors the TypeScript
``OpportunityContentContext`` in the architecture doc (§4).

Convention: absent values are ``None``, never empty strings (see READ translator).
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

SyncStatus = Literal["not_synced", "read_ok", "write_ok", "write_failed", "partial"]


class Buyer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    firstName: str | None = None
    lastName: str | None = None
    fullName: str | None = None
    email: str | None = None
    phone: str | None = None
    persona: str | None = None
    addressLine1: str | None = None
    city: str | None = None
    state: str | None = None
    zipCode: str | None = None


class Deal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    painPoint: str | None = None
    valueProposition: str | None = None
    incumbent: str | None = None
    ctaType: str | None = None
    currencyValue: float | None = None
    probability: float | None = None
    expectedCloseDate: str | None = None
    solutionScopeQuoteId: str | None = None
    productModules: list[str] | None = None


class Outreach(BaseModel):
    model_config = ConfigDict(extra="forbid")

    successCriteria: str | None = None
    objections: str | None = None
    meetingSummary: str | None = None
    lastMeetingDate: str | None = None
    emailIntent: str | None = None
    nextStep: str | None = None
    nextMeetingDate: str | None = None
    proofPoints: str | None = None


class SyncMeta(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source: Literal["sterling"] = "sterling"
    lastReadAt: str | None = None
    lastWriteAt: str | None = None
    lastSyncStatus: SyncStatus | None = None


class OpportunityContentContext(BaseModel):
    """Normalized Hustler-side representation of opportunity email context."""

    model_config = ConfigDict(extra="forbid")

    opportunityId: str
    enterpriseCode: str
    documentType: Literal["0020"] = "0020"
    action: Literal["CREATE", "MODIFY"] | None = None
    ownerUserId: str | None = None
    buyerOrg: str | None = None

    buyer: Buyer = None  # type: ignore[assignment]
    deal: Deal = None  # type: ignore[assignment]
    outreach: Outreach = None  # type: ignore[assignment]
    sync: SyncMeta = None  # type: ignore[assignment]

    def model_post_init(self, __context: object) -> None:
        # Default the nested sub-objects so callers can always do ctx.buyer.email etc.
        if self.buyer is None:
            self.buyer = Buyer()
        if self.deal is None:
            self.deal = Deal()
        if self.outreach is None:
            self.outreach = Outreach()
        if self.sync is None:
            self.sync = SyncMeta()
