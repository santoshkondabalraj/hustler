"""Repo persistence tests on in-memory SQLite, incl. the dual-tracking regression."""

from __future__ import annotations

from contextlib import contextmanager

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from hustler.db.base import Base
from hustler.db.models import ContentAsset, ContentTrackingLink, ContentVersion
from hustler.db.repo import Repo


@pytest.fixture
def repo():
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, expire_on_commit=False, future=True)

    @contextmanager
    def factory():
        s = Session()
        try:
            yield s
            s.commit()
        except Exception:
            s.rollback()
            raise
        finally:
            s.close()

    return Repo(factory), Session


def _state(**kw):
    base = {
        "channel": "linkedin",
        "workspace_id": "ws1",
        "persona": "VP Finance",
        "brief": {"brief_hash": "abc123"},
        "draft": {"body": "hello", "meta": {"cta": "demo"}},
        "tracking": {"lens": "campaign", "campaign_id": "C1"},
    }
    base.update(kw)
    return base


def test_save_version_creates_asset_then_appends(repo):
    r, Session = repo
    s1 = _state()
    asset_id = r.save_content_version(s1)
    assert asset_id

    # Same group + channel -> same asset, new version.
    r.save_content_version(s1)
    with Session() as s:
        assets = s.scalars(select(ContentAsset)).all()
        versions = s.scalars(select(ContentVersion)).all()
        assert len(assets) == 1
        assert len(versions) == 2
        assert {v.version_no for v in versions} == {1, 2}


def test_approval_is_per_channel_variant(repo):
    r, Session = repo
    li = _state(channel="linkedin", approved=True)
    blog = _state(channel="blog", approved=False)
    li_id = r.save_content_version(li)
    blog_id = r.save_content_version(blog)
    assert li_id != blog_id  # same brief group, different channel -> separate variants
    with Session() as s:
        by_id = {a.id: a for a in s.scalars(select(ContentAsset)).all()}
        assert by_id[li_id].status == "approved"
        assert by_id[blog_id].status == "in_review"


def test_same_asset_in_campaign_and_deal_views(repo):
    r, Session = repo
    state = _state(tracking={"lens": "mixed", "campaign_id": "C1", "opportunity_id": "O1"})
    asset_id = r.save_content_version(state)
    state["content_asset_id"] = asset_id
    r.save_tracking_links(state)

    with Session() as s:
        links = s.scalars(
            select(ContentTrackingLink).where(ContentTrackingLink.content_asset_id == asset_id)
        ).all()
        # one row carries both associations -> visible in campaign view AND deal view
        assert len(links) == 1
        assert links[0].campaign_id == "C1"
        assert links[0].opportunity_id == "O1"
