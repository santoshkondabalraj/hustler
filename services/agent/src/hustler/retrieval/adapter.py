"""Vector-store adapter interface + embeddings factory.

The retrieval *tools* the agent sees (``search_product_knowledge`` /
``search_icp_and_gtm_context``) are logical boundaries. The concrete vector DB (Pinecone),
its index, and its namespaces live behind this adapter and must never leak into agent
logic (doc: "underlying vector DB(s), namespaces, and vendor choices are implementation
details and must not leak into agent logic").
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict

# Logical corpora. These map to physical namespaces inside the adapter only.
Corpus = str
PRODUCT_KNOWLEDGE: Corpus = "product_knowledge"
ICP_AND_GTM: Corpus = "icp_and_gtm"


class RetrievedChunk(BaseModel):
    model_config = ConfigDict(extra="forbid")

    doc_id: str
    text: str
    score: float | None = None
    title: str | None = None
    metadata: dict = {}


class DocumentChunk(BaseModel):
    """A chunk to ingest into a corpus."""

    model_config = ConfigDict(extra="forbid")

    doc_id: str
    text: str
    title: str | None = None
    metadata: dict = {}


class Embeddings(ABC):
    @abstractmethod
    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]: ...

    @abstractmethod
    def embed_query(self, text: str) -> list[float]: ...


class VectorStoreAdapter(ABC):
    """Abstract retrieval backend. Implementations map ``Corpus`` -> physical namespace."""

    @abstractmethod
    def query(self, corpus: Corpus, text: str, top_k: int) -> list[RetrievedChunk]: ...

    @abstractmethod
    def upsert(self, corpus: Corpus, chunks: Sequence[DocumentChunk]) -> int: ...

    def rerank(
        self, query: str, chunks: Sequence[RetrievedChunk], top_n: int
    ) -> list[RetrievedChunk]:
        """Rerank candidates against the query. Default: identity (truncate to top_n).

        Implementations may override with a hosted/cross-encoder reranker. Returned chunks
        carry the reranker's score in ``.score`` when available.
        """
        return list(chunks)[:top_n]

    @property
    @abstractmethod
    def available(self) -> bool:
        """Whether the backend is configured/reachable (keys present)."""


class _LangChainEmbeddings(Embeddings):
    """Adapts any LangChain embeddings object to our minimal interface."""

    def __init__(self, inner) -> None:
        self._inner = inner

    def embed_documents(self, texts):
        return self._inner.embed_documents(list(texts))

    def embed_query(self, text):
        return self._inner.embed_query(text)


def build_embeddings(spec: str) -> Embeddings:
    """Build an embeddings client from a ``provider:model`` spec.

    Supported providers (the vector store stays vendor-agnostic; only the embedding model
    differs): ``openai:text-embedding-3-small``, ``google:models/gemini-embedding-001``
    (aliases: ``gemini:``). The model after the first ``:`` may itself contain ``:``-free
    paths like ``models/...``.
    """
    provider, _, model = spec.partition(":")
    if provider == "openai":
        from langchain_openai import OpenAIEmbeddings

        return _LangChainEmbeddings(OpenAIEmbeddings(model=model or "text-embedding-3-small"))
    if provider in ("google", "gemini"):
        from langchain_google_genai import GoogleGenerativeAIEmbeddings

        # Reads GOOGLE_API_KEY from the environment.
        return _LangChainEmbeddings(
            GoogleGenerativeAIEmbeddings(model=model or "models/gemini-embedding-001")
        )
    raise ValueError(f"Unsupported embedding provider: {provider!r}")
