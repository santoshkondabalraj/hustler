"""Deterministic per-channel validators.

Teaching point from the reference: the LLM *drafts*, but plain code *validates* what models
are unreliable at (counting characters, enforcing hard limits, checking completeness). Each
linter has a plain function (``*_issues``) used by graph nodes and a ``@tool`` wrapper the
writer/critic subagents can call.
"""

from __future__ import annotations

import re

from langchain.tools import tool

_SPAM = ["free", "guarantee", "act now", "limited time", "!!!", "100%"]
_CTA_WORDS = ["http", "comment", "dm", "join", "link", "register", "apply", "sign up",
              "book", "demo", "contact", "get it", "start", "trial", "schedule", "confirm"]


def _normalize_text(text: str | list) -> str:
    """Normalize text input - handle both strings and lists from Deep Agent."""
    if isinstance(text, list):
        return "\n\n".join(str(item) for item in text if item)
    return str(text or "")


def _report(issues: list[str]) -> str:
    return "PASS" if not issues else "ISSUES:\n- " + "\n- ".join(issues)


# --- LinkedIn ---------------------------------------------------------------

def linkedin_issues(text: str | list) -> list[str]:
    text = _normalize_text(text)
    issues: list[str] = []
    if len(text) > 3000:
        issues.append(f"Too long: {len(text)}/3000 chars")
    hook = (text.strip().splitlines() or [""])[0]
    if len(hook) > 250:
        issues.append(f"Hook is {len(hook)} chars; keep < 250 so it shows before 'see more'")
    hashtags = [w for w in text.split() if w.startswith("#")]
    if len(hashtags) > 5:
        issues.append(f"Too many hashtags: {len(hashtags)} (use 3-5)")
    if not any(w in text.lower() for w in _CTA_WORDS):
        issues.append("No clear call-to-action detected")
    return issues


# --- Email ------------------------------------------------------------------

def email_issues(subject: str | list, body: str | list) -> list[str]:
    subject = _normalize_text(subject)
    body = _normalize_text(body)
    issues: list[str] = []
    if not subject.strip():
        issues.append("Missing subject line")
    elif len(subject) > 60:
        issues.append(f"Subject too long: {len(subject)}/60 chars (mobile clips ~50)")
    spam = [w for w in _SPAM if w in (subject + " " + body).lower()]
    if spam:
        issues.append(f"Spam-trigger words: {', '.join(spam)}")
    ctas = sum(body.lower().count(k) for k in ["sign up", "register", "apply", "book", "join",
                                               "demo", "schedule", "confirm"])
    if ctas == 0:
        issues.append("No call-to-action found")
    elif ctas > 2:
        issues.append(f"Multiple CTAs ({ctas}); one clear CTA converts better")
    return issues


# --- Blog -------------------------------------------------------------------

def blog_issues(text: str | list) -> list[str]:
    text = _normalize_text(text)
    issues: list[str] = []
    words = len(text.split())
    if words < 300:
        issues.append(f"Too short for a blog: {words} words (aim 400-1200)")
    if words > 2000:
        issues.append(f"Long for v1 blog: {words} words (aim 400-1200)")
    headings = re.findall(r"^#{2,3}\s+\S", text, flags=re.MULTILINE)
    if len(headings) < 2:
        issues.append("Fewer than 2 section headings (use H2/H3 to structure)")
    if not any(w in text.lower() for w in _CTA_WORDS):
        issues.append("No clear call-to-action detected")
    return issues


# --- Marketplace (listing completeness) -------------------------------------

_MARKETPLACE_SECTIONS = {
    "title": ["title", "offer name", "# "],
    "short description": ["short description", "summary"],
    "long description": ["long description", "overview", "about"],
    "key benefits": ["benefit", "- ", "* "],
    "categories / use cases": ["categor", "use case"],
    "cta": _CTA_WORDS,
}


def marketplace_issues(text: str | list) -> list[str]:
    text = _normalize_text(text)
    issues: list[str] = []
    low = text.lower()
    for section, markers in _MARKETPLACE_SECTIONS.items():
        if not any(m in low for m in markers):
            issues.append(f"Missing or unclear section: {section}")
    return issues


# --- @tool wrappers ---------------------------------------------------------

@tool
def linkedin_post_linter(text: str) -> str:
    """Validate a LinkedIn post (length, hook, hashtags, CTA). Returns a pass/fail report."""
    return _report(linkedin_issues(text))


@tool
def email_linter(subject: str, body: str) -> str:
    """Validate a marketing/opportunity email (subject, single CTA, spam words). Returns a report."""
    return _report(email_issues(subject, body))


@tool
def blog_linter(text: str) -> str:
    """Validate a blog draft (length, section headings, CTA). Returns a report."""
    return _report(blog_issues(text))


@tool
def marketplace_listing_linter(text: str) -> str:
    """Validate a marketplace listing for required-section completeness. Returns a report."""
    return _report(marketplace_issues(text))
