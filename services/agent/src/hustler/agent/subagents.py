"""Specialist subagent definitions (Deep Agents format).

Division of labour mirrors the doc's model roles: a researcher (retrieval only), one writer
per channel (its own linter + the channel skills), and a critic (all linters + skills) that
checks brand/skill/factual/channel/tracking. Each is a dict the orchestrator reads to decide
when to delegate.
"""

from __future__ import annotations

from ..retrieval.tools import RETRIEVAL_TOOLS
from ..sterling.tools import STERLING_TOOLS
from .linters import (
    blog_linter,
    email_linter,
    linkedin_post_linter,
    marketplace_listing_linter,
)
from .prompts import CRITIC_PROMPT, RESEARCHER_PROMPT, writer_prompt

SKILLS = ["/skills/"]  # loaded from disk via the FilesystemBackend


def build_subagents() -> list[dict]:
    researcher = {
        "name": "researcher",
        "description": "Gathers grounded context via retrieval and writes a short brief. Use first.",
        "system_prompt": RESEARCHER_PROMPT,
        "tools": [*RETRIEVAL_TOOLS, *STERLING_TOOLS],  # Include Sterling tools for CRM context
    }

    linkedin_writer = {
        "name": "linkedin-writer",
        "description": "Drafts ONE campaign-level LinkedIn post (Plantrix) in Moxie's brand voice.",
        "system_prompt": writer_prompt("linkedin", "linkedin-style", "post", "linkedin_post_linter"),
        "tools": [linkedin_post_linter, *RETRIEVAL_TOOLS],
        "skills": SKILLS,
    }

    blog_writer = {
        "name": "blog-writer",
        "description": "Drafts ONE campaign-level blog post (Plantrix) in Moxie's brand voice.",
        "system_prompt": writer_prompt("blog", "blog-style", "post", "blog_linter"),
        "tools": [blog_linter, *RETRIEVAL_TOOLS],
        "skills": SKILLS,
    }

    email_writer = {
        "name": "email-writer",
        "description": "Drafts ONE opportunity-level email grounded in deal context.",
        "system_prompt": writer_prompt("email", "email-style", "email (subject + body)", "email_linter"),
        "tools": [email_linter, *RETRIEVAL_TOOLS],
        "skills": SKILLS,
    }

    marketplace_writer = {
        "name": "marketplace-writer",
        "description": "Drafts ONE one-time marketplace listing (Microsoft/AWS/GCP).",
        "system_prompt": writer_prompt(
            "marketplace", "marketplace-style", "listing", "marketplace_listing_linter"
        ),
        "tools": [marketplace_listing_linter, *RETRIEVAL_TOOLS],
        "skills": SKILLS,
    }

    critic = {
        "name": "critic",
        "description": (
            "Reviews the draft for brand voice, skill compliance, factual grounding, channel "
            "correctness, and tracking completeness; runs the linters; suggests fixes."
        ),
        "system_prompt": CRITIC_PROMPT,
        "tools": [
            linkedin_post_linter,
            blog_linter,
            email_linter,
            marketplace_listing_linter,
            *RETRIEVAL_TOOLS,
        ],
        "skills": SKILLS,
    }

    return [researcher, linkedin_writer, blog_writer, email_writer, marketplace_writer, critic]


# Channel -> the writer subagent name the orchestrator should delegate to.
WRITER_FOR_CHANNEL = {
    "linkedin": "linkedin-writer",
    "blog": "blog-writer",
    "email": "email-writer",
    "marketplace": "marketplace-writer",
}
