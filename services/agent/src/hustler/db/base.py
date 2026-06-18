"""SQLAlchemy declarative base + shared column helpers.

Postgres holds **transactional state only** (content/tracking/Sterling). Memory lives in
mem0, not here.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


def new_id() -> str:
    return uuid.uuid4().hex


def pk() -> Mapped[str]:
    return mapped_column(String(32), primary_key=True, default=new_id)


def created_ts() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


def updated_ts() -> Mapped[datetime]:
    return mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
