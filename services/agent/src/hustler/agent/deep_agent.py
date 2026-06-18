"""Assemble the Deep Agent core (the creative engine behind the graph's draft/critic nodes).

The hybrid orchestration keeps deterministic stages (tracking, Sterling I/O, save, CRM sync)
in the LangGraph spine; this Deep Agent powers retrieve -> brief -> draft -> critic. It is
configured, not hand-built: planning, the filesystem tools, and delegation come from the
framework. HITL gates are applied by the graph, not here.
"""

from __future__ import annotations

from pathlib import Path

from ..config import Settings, get_settings
from .prompts import load_grounding, orchestrator_prompt
from .subagents import SKILLS, build_subagents

# services/agent — holds skills/ and grounding/ (skills must resolve regardless of workdir).
AGENT_ROOT = Path(__file__).resolve().parents[3]


def resolve_chat_model(spec: str):
    """Build a LangChain chat model from a ``provider:model`` spec."""
    from langchain.chat_models import init_chat_model

    return init_chat_model(spec)


def build_backend(root_dir: str = "."):
    """Composite backend: per-run disk for artifacts (/research,/drafts,/final), Store for
    /memories, and the project's skills/ for /skills/ (so channel skills resolve regardless
    of the per-run workdir)."""
    from deepagents.backends import CompositeBackend, FilesystemBackend, StoreBackend

    return CompositeBackend(
        default=FilesystemBackend(root_dir=root_dir, virtual_mode=True),
        routes={
            "/memories/": StoreBackend(namespace=lambda ctx: ("hustler",)),
            "/skills/": FilesystemBackend(root_dir=str(AGENT_ROOT), virtual_mode=True),
        },
    )


def build_deep_agent(
    *,
    settings: Settings | None = None,
    store=None,
    checkpointer=None,
    backend=None,
    interrupt_on: dict | None = None,
    root_dir: str = ".",
):
    """Create the configured deep agent.

    ``store`` and ``checkpointer`` are injected so the caller controls memory (mem0-backed
    Store) and HITL thread state. Defaults to in-memory implementations for tests/dev.
    """
    from deepagents import create_deep_agent

    settings = settings or get_settings()

    if store is None:
        from langgraph.store.memory import InMemoryStore

        store = InMemoryStore()
    if checkpointer is None:
        from langgraph.checkpoint.memory import MemorySaver

        checkpointer = MemorySaver()
    if backend is None:
        backend = build_backend(root_dir)

    return create_deep_agent(
        model=resolve_chat_model(settings.models.generator),
        system_prompt=orchestrator_prompt(load_grounding()),
        tools=[],
        subagents=build_subagents(),
        backend=backend,
        store=store,
        skills=SKILLS,
        checkpointer=checkpointer,
        interrupt_on=interrupt_on or {},
    )
