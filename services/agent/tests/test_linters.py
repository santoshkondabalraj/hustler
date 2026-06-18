"""Deterministic linter tests."""

from __future__ import annotations

from hustler.agent.linters import (
    blog_issues,
    email_issues,
    linkedin_issues,
    marketplace_issues,
)


def test_linkedin_flags_long_hook_and_missing_cta():
    text = "H" * 300 + "\n\nbody with no call to action here."
    issues = linkedin_issues(text)
    assert any("Hook" in i for i in issues)
    assert any("call-to-action" in i for i in issues)


def test_linkedin_passes_good_post():
    text = "Close your books in 3 days, not 9.\n\nPlantrix automates reconciliation. Comment 'demo'.\n\n#finance #close"
    assert linkedin_issues(text) == []


def test_email_flags_spam_and_long_subject():
    issues = email_issues("FREE!!! act now 100%", "no cta body")
    assert any("Spam" in i for i in issues)


def test_email_flags_missing_and_multiple_cta():
    assert any("No call-to-action" in i for i in email_issues("Quick question", "Just info."))
    multi = email_issues("Hi", "book a demo, register now, and apply and schedule and join")
    assert any("Multiple CTAs" in i for i in multi)


def test_blog_requires_headings_and_length():
    issues = blog_issues("short text, no headings, book a demo")
    assert any("Too short" in i for i in issues)
    assert any("heading" in i for i in issues)


def test_marketplace_completeness():
    incomplete = "# Plantrix\nA tool."
    issues = marketplace_issues(incomplete)
    assert any("short description" in i for i in issues)
    assert any("benefits" in i.lower() for i in issues)
