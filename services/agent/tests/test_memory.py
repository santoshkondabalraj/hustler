"""Memory service tests (PII hygiene, session vs long-term scoping) with a fake backend."""

from __future__ import annotations

from hustler.memory.service import MemoryService, NullMemoryBackend, redact_pii


class RecordingBackend(NullMemoryBackend):
    def __init__(self):
        self.added = []

    def add(self, text, *, user_id, run_id, metadata):
        self.added.append({"text": text, "user_id": user_id, "run_id": run_id, "metadata": metadata})

    def search(self, query, *, user_id, run_id, limit):
        return [f"mem for {query[:10]}"]


def test_redact_pii():
    out = redact_pii("Reach dana@acme.com or +1 (555) 010-2020 today")
    assert "dana@acme.com" not in out
    assert "[email]" in out
    assert "[phone]" in out


def test_longterm_is_pii_redacted_and_unscoped_to_run():
    backend = RecordingBackend()
    svc = MemoryService(backend)
    svc.record_longterm({
        "channel": "email", "persona": "VP Finance", "workspace_id": "ws1",
        "thread_id": "t1", "draft": {"body": "Hi dana@acme.com, call 555-010-2020"},
    })
    rec = backend.added[-1]
    assert rec["run_id"] is None  # long-term not scoped to the run/thread
    assert "dana@acme.com" not in rec["text"]
    assert rec["metadata"]["type"] == "approved_example"


def test_session_is_run_scoped():
    backend = RecordingBackend()
    svc = MemoryService(backend)
    svc.record_session({"channel": "linkedin", "workspace_id": "ws1", "thread_id": "t1",
                        "tracking": {"lens": "campaign"}})
    rec = backend.added[-1]
    assert rec["run_id"] == "t1"
    assert rec["metadata"]["type"] == "session"


def test_recall_queries_both_scopes():
    svc = MemoryService(RecordingBackend())
    out = svc.recall({"request": "enrollment push", "workspace_id": "ws1", "thread_id": "t1",
                      "persona": "VP", "channel": "email"})
    assert "longterm" in out and "session" in out
