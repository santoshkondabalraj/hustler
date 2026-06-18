"""Pinecone implementation of :class:`VectorStoreAdapter`.

The only place Pinecone (index + namespaces) is referenced. Lazily initializes the client
so the rest of the system imports cleanly without keys, and reports ``available`` so the
retrieval tools can degrade to grounding-only when unconfigured.
"""

from __future__ import annotations

import hashlib
from collections.abc import Sequence

from ..config import Settings, get_settings
from .adapter import (
    ICP_AND_GTM,
    PRODUCT_KNOWLEDGE,
    Corpus,
    DocumentChunk,
    RetrievedChunk,
    VectorStoreAdapter,
    build_embeddings,
)


class PineconeAdapter(VectorStoreAdapter):
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._index = None
        self._pc = None
        self._embeddings = None
        # Map logical corpora -> physical namespaces (hidden from the agent).
        self._namespaces = {
            PRODUCT_KNOWLEDGE: self.settings.pinecone_namespace_product,
            ICP_AND_GTM: self.settings.pinecone_namespace_icp_gtm,
        }

    @property
    def available(self) -> bool:
        return bool(self.settings.pinecone_api_key)

    def _ns(self, corpus: Corpus) -> str:
        try:
            return self._namespaces[corpus]
        except KeyError:
            raise ValueError(f"Unknown corpus: {corpus!r}") from None

    def _ensure_index(self, pc) -> None:
        """Create the index (serverless, configured dimension/metric) if it doesn't exist."""
        import time

        from pinecone import ServerlessSpec

        name = self.settings.pinecone_index
        if name in pc.list_indexes().names():
            return
        cloud, region = self.settings.serverless_cloud_region()
        pc.create_index(
            name=name,
            dimension=self.settings.pinecone_dimension,
            metric=self.settings.pinecone_metric,
            spec=ServerlessSpec(cloud=cloud, region=region),
        )
        # Wait until the new index reports ready (bounded poll).
        for _ in range(60):
            if pc.describe_index(name).status.get("ready"):
                break
            time.sleep(1)

    def _get_pc(self):
        if self._pc is None:
            from pinecone import Pinecone

            self._pc = Pinecone(api_key=self.settings.pinecone_api_key)
        return self._pc

    def _get_index(self):
        if self._index is None:
            pc = self._get_pc()
            self._ensure_index(pc)
            self._index = pc.Index(self.settings.pinecone_index)
        return self._index

    def _get_embeddings(self):
        if self._embeddings is None:
            self._embeddings = build_embeddings(self.settings.embedding_model)
        return self._embeddings

    def query(self, corpus: Corpus, text: str, top_k: int) -> list[RetrievedChunk]:
        if not self.available:
            return []
        vector = self._get_embeddings().embed_query(text)
        res = self._get_index().query(
            namespace=self._ns(corpus),
            vector=vector,
            top_k=top_k,
            include_metadata=True,
        )
        chunks: list[RetrievedChunk] = []
        for match in res.get("matches", []):
            md = match.get("metadata", {}) or {}
            chunks.append(
                RetrievedChunk(
                    doc_id=match.get("id", ""),
                    text=md.get("text", ""),
                    title=md.get("title"),
                    score=match.get("score"),
                    metadata={k: v for k, v in md.items() if k != "text"},
                )
            )
        return chunks

    def upsert(self, corpus: Corpus, chunks: Sequence[DocumentChunk]) -> int:
        if not self.available:
            return 0
        embeddings = self._get_embeddings()
        vectors = []
        texts = [c.text for c in chunks]
        embedded = embeddings.embed_documents(texts)
        for chunk, vec in zip(chunks, embedded, strict=True):
            vectors.append(
                {
                    "id": chunk.doc_id or hashlib.sha1(chunk.text.encode()).hexdigest(),
                    "values": vec,
                    "metadata": {"text": chunk.text, "title": chunk.title, **chunk.metadata},
                }
            )
        self._get_index().upsert(vectors=vectors, namespace=self._ns(corpus))
        return len(vectors)

    def rerank(self, query, chunks, top_n):
        """Rerank with Pinecone's hosted reranker (e.g. bge-reranker-v2-m3).

        Falls back to identity (truncate) if Pinecone is unavailable or rerank errors, so
        retrieval degrades gracefully rather than failing.
        """
        chunks = list(chunks)
        if not self.available or not chunks:
            return chunks[:top_n]
        try:
            res = self._get_pc().inference.rerank(
                model=self.settings.rerank_model,
                query=query,
                documents=[{"text": c.text} for c in chunks],
                top_n=min(top_n, len(chunks)),
                return_documents=False,
            )
        except Exception:  # noqa: BLE001 — degrade to fused order on rerank failure
            return chunks[:top_n]
        out = []
        for row in res.data:
            idx = row["index"] if isinstance(row, dict) else row.index
            score = row["score"] if isinstance(row, dict) else row.score
            chunk = chunks[idx]
            out.append(chunk.model_copy(update={"score": float(score)}))
        return out


_default: PineconeAdapter | None = None


def get_adapter() -> VectorStoreAdapter:
    """Return the process-wide adapter. Swap here to change vendor."""
    global _default
    if _default is None:
        _default = PineconeAdapter()
    return _default
