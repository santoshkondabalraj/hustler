"""Manually expire a cached brief for testing."""

from datetime import datetime, timedelta, UTC
from hustler.db.session import session_scope
from hustler.db.models import CachedBrief
from sqlalchemy import select

with session_scope() as s:
    # Get first brief
    brief = s.scalar(select(CachedBrief).limit(1))

    if brief:
        print(f"Expiring brief: {brief.cache_key[:16]}...")
        print(f"  Original created_at: {brief.created_at}")

        # Set created_at to 8 days ago
        brief.created_at = datetime.now(UTC) - timedelta(days=8)

        print(f"  New created_at: {brief.created_at}")
        print()
        print("Brief is now older than 7 days and will be ignored by cache lookup!")
    else:
        print("No briefs found to expire")
