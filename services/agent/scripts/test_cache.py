"""Test script to verify cached briefs are working."""

from hustler.db.session import session_scope
from hustler.db.models import CachedBrief
from sqlalchemy import select

with session_scope() as s:
    briefs = list(s.scalars(select(CachedBrief).order_by(CachedBrief.created_at.desc())))

    print("=== CACHED BRIEFS ===")
    print(f"Total: {len(briefs)}")
    print()

    for brief in briefs:
        print(f"Cache Key: {brief.cache_key}")
        print(f"  Request: {brief.request[:80]}...")
        print(f"  Persona: {brief.persona}")
        print(f"  Channel: {brief.channel}")
        print(f"  Opportunity: {brief.opportunity_id}")
        print(f"  Campaign: {brief.campaign_id}")
        print(f"  Hit Count: {brief.hit_count}")
        print(f"  Created: {brief.created_at}")
        print(f"  Last Hit: {brief.last_hit_at}")
        print()
