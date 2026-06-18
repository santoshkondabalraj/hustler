"""Sterling as LangChain tools for Deep Agent context aggregation.

Wraps Sterling client operations as @tool decorated functions so they're visible
in LangSmith traces and can be aggregated by the Deep Agent's context pipeline.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from langchain_core.tools import tool

if TYPE_CHECKING:
    from ..config import Settings

_sterling_client = None


def get_sterling_client():
    """Lazy singleton for Sterling client."""
    global _sterling_client
    if _sterling_client is None:
        from .client import SterlingClient
        _sterling_client = SterlingClient()
    return _sterling_client


@tool
def get_opportunity_context(opportunity_id: str, enterprise_code: str | None = None) -> dict:
    """Fetch opportunity details from Sterling CRM by opportunity ID.

    Returns painPoint, valueProposition, nextStep, and other context for personalizing
    content generation. Use this when drafting emails or content for a specific deal.

    Args:
        opportunity_id: The Sterling opportunity ID (e.g., "OPP-BPS-2025-002")
        enterprise_code: Optional enterprise code (defaults to config value)

    Returns:
        Dictionary with opportunityId, deal (painPoint, valueProposition), outreach (nextStep)
    """
    client = get_sterling_client()
    ctx, call = client.get_opportunity_details(opportunity_id, enterprise_code)

    if ctx is None:
        return {
            "error": f"Failed to retrieve opportunity {opportunity_id}",
            "status": call.status,
            "error_code": call.error_code,
        }

    return {
        "opportunityId": ctx.opportunityId,
        "enterpriseCode": ctx.enterpriseCode,
        "deal": {
            "painPoint": ctx.deal.painPoint if ctx.deal else None,
            "valueProposition": ctx.deal.valueProposition if ctx.deal else None,
            "successCriteria": ctx.deal.successCriteria if ctx.deal else None,
        },
        "outreach": {
            "nextStep": ctx.outreach.nextStep if ctx.outreach else None,
            "jobTitle": ctx.outreach.jobTitle if ctx.outreach else None,
        },
        "account": {
            "companyName": ctx.account.companyName if ctx.account else None,
        },
    }


# Tool list for registration with Deep Agent
STERLING_TOOLS = [get_opportunity_context]
