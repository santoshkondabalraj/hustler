"""add_opportunity_campaign_to_cached_briefs

Revision ID: 20862a35e259
Revises: a7a97f86ecbf
Create Date: 2026-06-18 15:17:59.201973
"""
from __future__ import annotations

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = '20862a35e259'
down_revision: str | None = 'a7a97f86ecbf'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Add opportunity_id and campaign_id to cached_briefs for better cache isolation
    op.add_column('cached_briefs', sa.Column('opportunity_id', sa.String(length=128), nullable=True))
    op.add_column('cached_briefs', sa.Column('campaign_id', sa.String(length=128), nullable=True))
    op.create_index(op.f('ix_cached_briefs_campaign_id'), 'cached_briefs', ['campaign_id'], unique=False)
    op.create_index(op.f('ix_cached_briefs_opportunity_id'), 'cached_briefs', ['opportunity_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_cached_briefs_opportunity_id'), table_name='cached_briefs')
    op.drop_index(op.f('ix_cached_briefs_campaign_id'), table_name='cached_briefs')
    op.drop_column('cached_briefs', 'campaign_id')
    op.drop_column('cached_briefs', 'opportunity_id')
