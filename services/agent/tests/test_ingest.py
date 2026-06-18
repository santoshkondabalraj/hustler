"""Tests for CSV parsing, ingest pipeline, and the /ingest upload endpoint (no network)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

import hustler.api.app as appmod
import hustler.retrieval.ingest as ingestmod
from hustler.retrieval.bm25 import BM25Store
from hustler.retrieval.ingest import _csv_records, chunks_for, ingest_text
from hustler.retrieval.ingestion_meta import IngestionMetaStore

CSV = "persona,pain,goal\nVP Finance,manual close,faster close\nController,reconciliation,accuracy\n"


def test_csv_records_titles_and_body():
    recs = _csv_records(CSV)
    assert len(recs) == 2
    assert recs[0][0] == "VP Finance"
    assert "pain: manual close" in recs[0][1]


def test_chunks_for_csv_are_meta_kind():
    chunks = chunks_for("icp.csv", CSV)
    assert len(chunks) == 2
    assert all(c.metadata["kind"] == "meta" for c in chunks)
    assert chunks[0].doc_id.startswith("icp.csv#m")


class FakeAdapter:
    available = True

    def __init__(self):
        self.upserted = []

    def upsert(self, corpus, chunks):
        self.upserted.append((corpus, list(chunks)))
        return len(chunks)

    def query(self, corpus, text, top_k):
        return []

    def rerank(self, query, chunks, top_n):
        return list(chunks)[:top_n]


def test_ingest_text_idempotent(tmp_path):
    fake = FakeAdapter()
    bm25 = BM25Store(str(tmp_path / "bm25"))
    meta = IngestionMetaStore(str(tmp_path / "meta"))
    common = dict(adapter=fake, bm25=bm25, meta=meta)

    r1 = ingest_text("icp.csv", CSV, "icp_and_gtm", **common)
    assert r1["chunks"] == 2 and r1["skipped"] is False
    # Same content again -> skipped (hash match).
    r2 = ingest_text("icp.csv", CSV, "icp_and_gtm", **common)
    assert r2["skipped"] is True
    # BM25 index has the two rows.
    assert len(bm25.search("icp_and_gtm", "reconciliation", 5)) >= 1


@pytest.fixture
def client():
    return TestClient(appmod.app)


def test_ingest_rejects_unknown_corpus(client):
    r = client.post("/ingest", data={"corpus": "nope"},
                    files=[("files", ("a.md", b"# Hi", "text/markdown"))])
    assert r.status_code == 400


def test_ingest_503_when_vector_store_unavailable(client):
    r = client.post("/ingest", data={"corpus": "product_knowledge"},
                    files=[("files", ("a.md", b"# Hi", "text/markdown"))])
    assert r.status_code == 503


def test_ingest_success_with_fake_adapter(client, monkeypatch, tmp_path):
    fake = FakeAdapter()
    monkeypatch.setattr(appmod, "get_adapter", lambda: fake)
    monkeypatch.setattr(ingestmod, "get_adapter", lambda: fake)
    monkeypatch.setenv("BM25_INDEX_DIR", str(tmp_path / "bm25"))
    monkeypatch.setenv("INGESTION_META_DIR", str(tmp_path / "meta"))
    from hustler.config import get_settings
    get_settings.cache_clear()

    r = client.post("/ingest", data={"corpus": "icp_and_gtm"},
                    files=[("files", ("icp.csv", CSV.encode(), "text/csv"))])
    assert r.status_code == 200
    body = r.json()
    assert body["total_chunks"] == 2
    assert body["results"][0]["chunks"] == 2
    assert fake.upserted
