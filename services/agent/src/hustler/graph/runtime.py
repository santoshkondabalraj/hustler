"""Wire production dependencies for the workflow graph.

Composes the real collaborators (Postgres repo, mem0 memory, Sterling client, Pinecone
retrieval, Deep Agent factory) into a :class:`GraphDeps`. The API and CLI build the graph
from this. Tests inject fakes instead.
"""

from __future__ import annotations

from ..agent.deep_agent import build_deep_agent
from ..config import Settings, get_settings
from ..db.repo import Repo
from ..memory.mem0_store import build_memory_store
from ..memory.service import build_memory_service
from ..obs.tracing import configure_langsmith
from ..retrieval.tools import retrieve
from ..sterling.client import SterlingClient
from .nodes import GraphDeps


def make_default_deps(settings: Settings | None = None, *, with_db: bool = True) -> GraphDeps:
    settings = settings or get_settings()
    configure_langsmith(settings)

    # Create checkpointer for HITL interrupts
    from langgraph.checkpoint.memory import MemorySaver
    checkpointer = MemorySaver()

    return GraphDeps(
        sterling=SterlingClient(settings),
        agent_factory=build_deep_agent,
        retrieve=retrieve,
        persist=Repo() if with_db else None,
        memory=build_memory_service(settings),
        store=build_memory_store(),
        checkpointer=checkpointer,
    )
