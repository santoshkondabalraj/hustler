"""API tests: SSE /run -> interrupt -> /resume -> done, with fake deps (no LLM/network)."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

import hustler.api.app as appmod
from hustler.graph.build import build_graph
from hustler.graph.nodes import GraphDeps


def _good_draft(state):
    return {
        "body": "Close books in 3 days, not 9.\n\nPlantrix automates it. Comment 'demo'.\n\n#finance #close",
        "meta": {},
    }


@pytest.fixture
def client(monkeypatch):
    graph = build_graph(GraphDeps(draft_fn=_good_draft))
    monkeypatch.setattr(appmod, "get_graph", lambda: graph)
    return TestClient(appmod.app)


def _events(text: str):
    out = []
    for rec in text.replace("\r\n", "\n").strip().split("\n\n"):
        ev, data = "message", []
        for line in rec.splitlines():
            if line.startswith("event:"):
                ev = line.split(":", 1)[1].strip()
            elif line.startswith("data:"):
                data.append(line.split(":", 1)[1].strip())
        if data:
            try:
                payload = json.loads("\n".join(data))
            except json.JSONDecodeError:
                payload = "\n".join(data)
            out.append((ev, payload))
    return out


def test_run_streams_nodes_then_interrupts(client):
    r = client.post("/run", json={
        "request": "Q3 enrollment push", "channel": "linkedin",
        "thread_id": "api-1", "campaign_id": "C1", "persona": "VP Finance",
    })
    assert r.status_code == 200
    events = _events(r.text)
    kinds = [e for e, _ in events]
    assert "node" in kinds
    assert "interrupt" in kinds
    interrupt = next(d for e, d in events if e == "interrupt")
    assert interrupt["kind"] == "content_review"
    assert interrupt["channel"] == "linkedin"


def test_resume_approve_completes(client):
    client.post("/run", json={
        "request": "Q3 enrollment push", "channel": "linkedin",
        "thread_id": "api-2", "campaign_id": "C1",
    })
    r = client.post("/resume", json={"thread_id": "api-2", "decision": {"type": "approve"}})
    events = _events(r.text)
    assert any(e == "done" for e, _ in events)
    done = next(d for e, d in events if e == "done")
    assert done["approved"] is True


def test_review_endpoint_returns_bundle(client):
    client.post("/run", json={
        "request": "x", "channel": "linkedin", "thread_id": "api-3", "campaign_id": "C1",
    })
    r = client.get("/review/api-3")
    body = r.json()
    assert body["channel"] == "linkedin"
    assert body["draft"]["body"]
    assert body["tracking"]["lens"] == "campaign"
