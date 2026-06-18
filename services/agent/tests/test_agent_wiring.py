"""Smoke tests that the agent wires up without invoking any LLM/network."""

from __future__ import annotations

from hustler.agent.prompts import load_grounding, orchestrator_prompt
from hustler.agent.subagents import WRITER_FOR_CHANNEL, build_subagents


def test_subagents_complete_set():
    names = {s["name"] for s in build_subagents()}
    assert names == {
        "researcher",
        "linkedin-writer",
        "blog-writer",
        "email-writer",
        "marketplace-writer",
        "critic",
    }


def test_each_writer_has_skills_and_a_linter():
    by_name = {s["name"]: s for s in build_subagents()}
    for writer in ("linkedin-writer", "blog-writer", "email-writer", "marketplace-writer"):
        sub = by_name[writer]
        assert sub.get("skills") == ["/skills/"]
        assert len(sub["tools"]) >= 1


def test_channel_to_writer_map_covers_all_channels():
    assert set(WRITER_FOR_CHANNEL) == {"linkedin", "blog", "email", "marketplace"}


def test_grounding_injected_into_orchestrator_prompt():
    grounding = load_grounding()
    assert "Plantrix" in grounding
    prompt = orchestrator_prompt(grounding)
    assert "never invent" in prompt.lower()
    assert "Never author Sterling XML" in prompt
