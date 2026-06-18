"""mem0-backed memory (session/working + long-term). NOT Postgres.

Two scopes (doc §2 "What it needs to remember"):
- **Session/working** — thread/run-scoped: current company/opportunity/campaign, persona,
  channel, latest draft summary. Hydrated at ``collect_inputs`` and updated through the run.
- **Long-term** — user/workspace-scoped: tone/structure preferences, approved/"gold"
  examples, brand voice. Recorded on approval.

Only distilled state is stored (never raw conversation logs), and long-term writes are
PII-redacted (doc "What it should never do"). The backend is swappable; without a mem0 key
it degrades to a no-op so dev/tests run offline.
"""

from __future__ import annotations

import re
from typing import Any, Protocol

from ..config import Settings, get_settings

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_PHONE = re.compile(r"\+?\d[\d\s().-]{7,}\d")


def redact_pii(text: str) -> str:
    text = _EMAIL.sub("[email]", text)
    text = _PHONE.sub("[phone]", text)
    return text


class MemoryBackend(Protocol):
    def add(self, text: str, *, user_id: str, run_id: str | None, metadata: dict) -> None: ...
    def search(self, query: str, *, user_id: str, run_id: str | None, limit: int) -> list[str]: ...


class NullMemoryBackend:
    """No-op backend used when mem0 is not configured."""

    def add(self, text: str, *, user_id: str, run_id: str | None, metadata: dict) -> None:
        return None

    def search(self, query: str, *, user_id: str, run_id: str | None, limit: int) -> list[str]:
        return []


class Mem0Backend:
    """Wraps mem0's MemoryClient. Imported lazily so the package loads without mem0/keys."""

    def __init__(self, api_key: str) -> None:
        from mem0 import MemoryClient

        self._client = MemoryClient(api_key=api_key)

    def add(self, text: str, *, user_id: str, run_id: str | None, metadata: dict) -> None:
        kwargs: dict[str, Any] = {"user_id": user_id, "metadata": metadata}
        if run_id:
            kwargs["run_id"] = run_id
        try:
            self._client.add([{"role": "user", "content": text}], **kwargs)
        except Exception:  # noqa: BLE001 — memory is best-effort, never block the workflow
            return None

    def search(self, query: str, *, user_id: str, run_id: str | None, limit: int) -> list[str]:
        # mem0 v2 requires entity scoping via filters, not top-level kwargs.
        if run_id:
            filters: dict[str, Any] = {"AND": [{"user_id": user_id}, {"run_id": run_id}]}
        else:
            filters = {"user_id": user_id}
        try:
            results = self._client.search(query, version="v2", filters=filters, limit=limit) or []
        except Exception:  # noqa: BLE001 — degrade to no recalled memory rather than failing
            return []
        out = []
        for r in results:
            if isinstance(r, dict):
                out.append(r.get("memory") or r.get("text") or str(r))
            else:
                out.append(str(r))
        return out


class MemoryService:
    def __init__(self, backend: MemoryBackend, settings: Settings | None = None) -> None:
        self.backend = backend
        self.settings = settings or get_settings()

    # The graph's MemoryHooks protocol -------------------------------------

    def recall(self, state: dict) -> dict:
        user = state.get("workspace_id", "default")
        query = " ".join(
            p for p in [state.get("request", ""), state.get("persona") or "", state.get("channel", "")] if p
        )
        if not query:
            return {"longterm": [], "session": []}
        longterm = self.backend.search(query, user_id=user, run_id=None, limit=5)
        session = self.backend.search(
            query, user_id=user, run_id=state.get("thread_id"), limit=5
        )
        return {"longterm": longterm, "session": session}

    def record_session(self, state: dict) -> None:
        user = state.get("workspace_id", "default")
        tracking = state.get("tracking") or {}
        summary = (
            f"channel={state.get('channel')} lens={tracking.get('lens')} "
            f"persona={state.get('persona')} status={'approved' if state.get('approved') else 'draft'}"
        )
        self.backend.add(
            summary, user_id=user, run_id=state.get("thread_id"),
            metadata={"type": "session"},
        )

    def record_longterm(self, state: dict) -> None:
        """On approval, distill a durable, PII-redacted preference/example."""
        user = state.get("workspace_id", "default")
        draft = state.get("draft") or {}
        body = redact_pii((draft.get("body") or "")[:1500])
        text = f"Approved {state.get('channel')} example (persona={state.get('persona')}):\n{body}"
        self.backend.add(
            text, user_id=user, run_id=None,
            metadata={"type": "approved_example", "channel": state.get("channel")},
        )


def build_memory_service(settings: Settings | None = None) -> MemoryService:
    settings = settings or get_settings()
    if settings.mem0_api_key:
        return MemoryService(Mem0Backend(settings.mem0_api_key), settings)
    return MemoryService(NullMemoryBackend(), settings)
