"""``getOpportunityList`` -> normalized opportunity summaries for pipeline views.

Used for owner-scoped pipeline lists with ``OwnerUserID`` filtering (doc §4). No separate
semantic translation beyond reusing a normalized summary shape.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from . import xml as X


class OpportunitySummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    opportunityId: str
    enterpriseCode: str | None = None
    opportunityName: str | None = None
    ownerUserId: str | None = None
    buyerOrg: str | None = None
    currencyValue: float | None = None
    probability: float | None = None
    expectedCloseDate: str | None = None
    status: str | None = None


def parse_opportunity_list(xml_text: str) -> list[OpportunitySummary]:
    """Parse a ``getOpportunityList`` response into normalized summaries."""
    root = X.parse(xml_text)
    summaries: list[OpportunitySummary] = []
    for opp in root.findall(".//Opportunity"):
        cv, _ = X.to_float(X.attr(opp, "CurrencyValue"))
        prob, _ = X.to_float(X.attr(opp, "ProbableSuccessRate"))
        summaries.append(
            OpportunitySummary(
                opportunityId=X.attr(opp, "OpportunityID") or "",
                enterpriseCode=X.attr(opp, "EnterpriseCode"),
                opportunityName=X.attr(opp, "OpportunityName"),
                ownerUserId=X.attr(opp, "OwnerUserID"),
                buyerOrg=X.attr(opp, "BuyerOrganizationCode"),
                currencyValue=cv,
                probability=prob,
                expectedCloseDate=X.attr(opp, "ExpectedCloseDate"),
                status=X.attr(opp, "Status"),
            )
        )
    return summaries
