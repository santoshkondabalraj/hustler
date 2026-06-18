"""initial schema — create all transactional-state tables

Baseline migration: creates the full schema from the SQLAlchemy model metadata so the
migration never drifts from ``hustler.db.models``. Subsequent migrations should be
generated with ``alembic revision --autogenerate``.

Revision ID: 0001_initial
Revises:
Create Date: 2026-06-17
"""
from __future__ import annotations

from collections.abc import Sequence

from alembic import op

from hustler.db.base import Base
import hustler.db.models  # noqa: F401  (register tables on Base.metadata)

revision: str = "0001_initial"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind)
