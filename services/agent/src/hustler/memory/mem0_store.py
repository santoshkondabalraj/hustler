"""Store wiring for the Deep Agent's ``/memories/`` filesystem route.

The durable memory layer is mem0 via :class:`hustler.memory.service.MemoryService`, which
the graph nodes use directly for session + long-term recall/record. The Deep Agent's
``/memories/`` route uses a LangGraph ``Store`` for in-run scratch memory; v1 uses an
in-memory store here (swap point documented below). Keeping the durable layer in
MemoryService avoids a fragile BaseStore reimplementation while still honoring "memory is
mem0, not Postgres".
"""

from __future__ import annotations


def build_memory_store():
    """Return the LangGraph Store used by the Deep Agent's /memories route.

    Swap point: replace with a mem0-backed ``BaseStore`` if you want the agent's
    /memories scratchpad to persist via mem0 too. Durable preferences/examples already go
    through ``MemoryService``.
    """
    from langgraph.store.memory import InMemoryStore

    return InMemoryStore()
