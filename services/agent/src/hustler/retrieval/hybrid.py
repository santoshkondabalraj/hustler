"""Hybrid retrieval: dense + sparse(BM25) -> RRF fusion -> rerank -> freshness.

Pipeline (all tunable via config / .env):
1. Dense candidates from the vector store (``DENSE_TOP_K``).
2. Sparse candidates from the persisted BM25 index (``SPARSE_TOP_K``).
3. Reciprocal-Rank-Fusion of the two ranked lists.
4. Rerank the fused set (Pinecone hosted reranker, ``RERANK_TOP_N``), dropping anything
   below ``MIN_RERANK_SCORE``.
5. Annotate freshness against ``STALENESS_DAYS`` (flag, don't silently drop).

This lives entirely behind the two logical retrieval tools — the agent never sees it.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime

from ..config import Settings, get_settings
from .adapter import Corpus, RetrievedChunk, VectorStoreAdapter
from .bm25 import BM25Store
from .pinecone_adapter import get_adapter

_RRF_K = 60


def rrf_fuse(ranked_lists: Sequence[Sequence[RetrievedChunk]], k: int = _RRF_K) -> list[RetrievedChunk]:
    """Reciprocal Rank Fusion across ranked candidate lists (keyed by doc_id)."""
    scores: dict[str, float] = {}
    chosen: dict[str, RetrievedChunk] = {}
    for lst in ranked_lists:
        for rank, ch in enumerate(lst):
            scores[ch.doc_id] = scores.get(ch.doc_id, 0.0) + 1.0 / (k + rank + 1)
            # Keep a representative chunk, preferring one that actually carries text.
            if ch.doc_id not in chosen or (not chosen[ch.doc_id].text and ch.text):
                chosen[ch.doc_id] = ch
    fused = []
    for doc_id, sc in sorted(scores.items(), key=lambda kv: kv[1], reverse=True):
        fused.append(chosen[doc_id].model_copy(update={"score": sc}))
    return fused


def annotate_freshness(
    chunks: Sequence[RetrievedChunk], staleness_days: int, *, now: datetime | None = None
) -> list[RetrievedChunk]:
    """Add ``age_days`` + ``stale`` flags from each chunk's ``ingested_at`` metadata."""
    now = now or datetime.now(UTC)
    out = []
    for ch in chunks:
        meta = dict(ch.metadata or {})
        ing = meta.get("ingested_at")
        if ing:
            try:
                ts = datetime.fromisoformat(ing)
                if ts.tzinfo is None:
                    ts = ts.replace(tzinfo=UTC)
                age = (now - ts).days
                meta["age_days"] = age
                meta["stale"] = age > staleness_days
            except ValueError:
                meta["stale"] = None
        out.append(ch.model_copy(update={"metadata": meta}))
    return out


class HybridRetriever:
    def __init__(
        self,
        adapter: VectorStoreAdapter | None = None,
        bm25: BM25Store | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.adapter = adapter or get_adapter()
        self.bm25 = bm25 or BM25Store(self.settings.bm25_index_dir)

    def retrieve(self, corpus: Corpus, query: str) -> list[RetrievedChunk]:
        s = self.settings
        dense = self.adapter.query(corpus, query, s.dense_top_k)
        sparse = self.bm25.search(corpus, query, s.sparse_top_k)
        fused = rrf_fuse([dense, sparse])
        if not fused:
            return []
        reranked = self.adapter.rerank(query, fused, s.rerank_top_n)
        reranked = [c for c in reranked if c.score is None or c.score >= s.min_rerank_score]
        return annotate_freshness(reranked, s.staleness_days)


_default: HybridRetriever | None = None


def get_hybrid() -> HybridRetriever:
    global _default
    if _default is None:
        _default = HybridRetriever()
    return _default
