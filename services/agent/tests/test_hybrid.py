"""Unit tests for the hybrid retrieval building blocks (all offline)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from hustler.retrieval.adapter import DocumentChunk, RetrievedChunk
from hustler.retrieval.bm25 import BM25Store
from hustler.retrieval.chunking import chunk_body, chunk_meta, count_tokens, token_windows
from hustler.retrieval.hybrid import HybridRetriever, annotate_freshness, rrf_fuse

# --- token chunking ---------------------------------------------------------

def test_token_windows_respect_size_and_overlap():
    text = " ".join(f"word{i}" for i in range(1000))
    windows = token_windows(text, size=600, overlap=150)
    assert len(windows) >= 2
    assert all(count_tokens(w) <= 600 for w in windows)


def test_chunk_body_titles_from_headings():
    md = "# Intro\n" + "alpha " * 700 + "\n\n## Details\nbravo charlie"
    chunks = chunk_body(md, source="doc.md", size=600, overlap=150)
    assert all(c.metadata["kind"] == "body" for c in chunks)
    # The long intro section spills into >1 window; details is its own section.
    titles = {c.title for c in chunks}
    assert "Intro" in titles and "Details" in titles


def test_chunk_meta_small():
    chunks = chunk_meta([("VP Finance", "pain: x\ngoal: y")], source="icp.csv", size=192)
    assert len(chunks) == 1
    assert chunks[0].metadata["kind"] == "meta"
    assert chunks[0].title == "VP Finance"


# --- BM25 -------------------------------------------------------------------

def test_bm25_persists_and_searches(tmp_path):
    store = BM25Store(str(tmp_path))
    store.add("product_knowledge", [
        DocumentChunk(doc_id="d1", text="plantrix automates reconciliation", metadata={"source": "a.md"}),
        DocumentChunk(doc_id="d2", text="monthly close reporting dashboards", metadata={"source": "a.md"}),
    ])
    # New store instance reads the persisted index from disk.
    reloaded = BM25Store(str(tmp_path))
    hits = reloaded.search("product_knowledge", "reconciliation", 5)
    assert hits and hits[0].doc_id == "d1"


def test_bm25_delete_source(tmp_path):
    store = BM25Store(str(tmp_path))
    store.add("c", [DocumentChunk(doc_id="d1", text="x", metadata={"source": "a.md"})])
    assert store.delete_source("c", "a.md") == 1
    assert store.search("c", "x", 5) == []


# --- RRF + freshness --------------------------------------------------------

def test_rrf_fusion_rewards_agreement():
    dense = [RetrievedChunk(doc_id="a", text="a"), RetrievedChunk(doc_id="b", text="b")]
    sparse = [RetrievedChunk(doc_id="b", text="b"), RetrievedChunk(doc_id="c", text="c")]
    fused = rrf_fuse([dense, sparse])
    # 'b' appears in both lists near the top -> should rank first.
    assert fused[0].doc_id == "b"
    assert {c.doc_id for c in fused} == {"a", "b", "c"}


def test_freshness_flags_stale():
    now = datetime(2026, 6, 18, tzinfo=UTC)
    fresh = (now - timedelta(days=5)).isoformat()
    old = (now - timedelta(days=90)).isoformat()
    chunks = [
        RetrievedChunk(doc_id="f", text="f", metadata={"ingested_at": fresh}),
        RetrievedChunk(doc_id="s", text="s", metadata={"ingested_at": old}),
    ]
    out = annotate_freshness(chunks, staleness_days=30, now=now)
    by_id = {c.doc_id: c for c in out}
    assert by_id["f"].metadata["stale"] is False
    assert by_id["s"].metadata["stale"] is True


# --- HybridRetriever end-to-end with fakes ---------------------------------

class FakeAdapter:
    available = True

    def query(self, corpus, text, top_k):
        return [RetrievedChunk(doc_id="dense1", text="plantrix close automation", score=0.9)]

    def rerank(self, query, chunks, top_n):
        # Pretend the reranker scores by text length; assign explicit scores.
        ranked = sorted(chunks, key=lambda c: len(c.text), reverse=True)[:top_n]
        return [c.model_copy(update={"score": 5.0}) for c in ranked]


def test_hybrid_retriever_pipeline(tmp_path):
    bm25 = BM25Store(str(tmp_path))
    bm25.add("product_knowledge", [
        DocumentChunk(doc_id="sparse1", text="reconciliation module details", metadata={}),
    ])
    hr = HybridRetriever(adapter=FakeAdapter(), bm25=bm25)
    results = hr.retrieve("product_knowledge", "reconciliation")
    ids = {r.doc_id for r in results}
    assert "dense1" in ids and "sparse1" in ids  # fused from both sources
    assert all(r.score == 5.0 for r in results)  # rerank applied


def test_hybrid_min_rerank_score_filters(tmp_path):
    class LowScoreAdapter(FakeAdapter):
        def rerank(self, query, chunks, top_n):
            return [c.model_copy(update={"score": -999.0}) for c in chunks][:top_n]

    hr = HybridRetriever(adapter=LowScoreAdapter(), bm25=BM25Store(str(tmp_path)))
    # All candidates score below MIN_RERANK_SCORE (-10) -> filtered out.
    assert hr.retrieve("product_knowledge", "anything") == []
