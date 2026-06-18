"""Backfill opportunity names from Sterling for existing opportunities.

Run this once to populate opportunity.name with actual OpportunityName from Sterling
instead of the stub opportunity_id.
"""

from hustler.config import get_settings
from hustler.db.models import Opportunity
from hustler.db.session import session_scope
from hustler.sterling.client import SterlingClient
from sqlalchemy import select


def backfill_opportunity_names():
    settings = get_settings()
    sterling = SterlingClient(settings)

    with session_scope() as s:
        opps = list(s.scalars(select(Opportunity)))
        print(f"Found {len(opps)} opportunities")

        for opp in opps:
            # Skip if we already have a proper name (not the stub ID)
            if opp.name and opp.name != opp.id:
                print(f"  [OK] {opp.id} already has name: {opp.name}")
                continue

            # Try to fetch from Sterling
            print(f"  [->] Fetching Sterling data for {opp.id}...")
            try:
                ctx, call = sterling.get_opportunity_details(
                    opp.sterling_opportunity_id or opp.id,
                    opp.enterprise_code
                )

                if ctx and ctx.deal and ctx.deal.valueProposition:
                    opp.name = ctx.deal.valueProposition
                    opp.sterling_opportunity_id = ctx.opportunityId
                    opp.enterprise_code = ctx.enterpriseCode
                    opp.owner_user_id = ctx.ownerUserId
                    if ctx.deal.currencyValue:
                        opp.currency_value = ctx.deal.currencyValue
                    print(f"  [OK] Updated {opp.id} -> {opp.name}")
                else:
                    print(f"  [FAIL] No context returned for {opp.id} (status: {call.status})")
            except Exception as e:
                print(f"  [FAIL] Error fetching {opp.id}: {e}")


if __name__ == "__main__":
    backfill_opportunity_names()
