"""Deterministic tracking-scope resolver tests (doc §3 step 2)."""

from __future__ import annotations

from hustler.tracking.resolver import resolve_tracking_scope


def test_campaign_only_linkedin():
    scope = resolve_tracking_scope("linkedin", campaign_id="C1")
    assert scope.lens == "campaign"
    assert scope.campaign_id == "C1"
    assert scope.requires_confirmation is False


def test_email_requires_opportunity():
    scope = resolve_tracking_scope("email", company_id="CO1")
    assert scope.lens == "opportunity"
    assert scope.requires_confirmation is True
    assert scope.confidence < 0.6


def test_opportunity_derives_company():
    scope = resolve_tracking_scope(
        "email", opportunity_id="O1", derived_company_id="CO1"
    )
    assert scope.lens == "opportunity"
    assert scope.opportunity_id == "O1"
    assert scope.company_id == "CO1"
    assert scope.requires_confirmation is False


def test_mixed_when_campaign_plus_opportunity():
    scope = resolve_tracking_scope("linkedin", campaign_id="C1", opportunity_id="O1")
    assert scope.lens == "mixed"
    assert scope.campaign_id == "C1"
    assert scope.opportunity_id == "O1"


def test_marketplace_standalone():
    scope = resolve_tracking_scope("marketplace", marketplace_id="azure")
    assert scope.lens == "marketplace"
    assert scope.marketplace_id == "azure"
    assert scope.requires_confirmation is False


def test_ambiguous_requires_confirmation():
    scope = resolve_tracking_scope("blog")
    assert scope.requires_confirmation is True
    assert scope.confidence < 0.6


def test_company_only_fallback():
    scope = resolve_tracking_scope("linkedin", company_id="CO1")
    assert scope.lens == "company"
    assert scope.company_id == "CO1"
