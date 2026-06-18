"""Tests for retrieval that don't require network/keys."""

from __future__ import annotations

from pathlib import Path

from hustler.retrieval.adapter import ICP_AND_GTM, PRODUCT_KNOWLEDGE
from hustler.retrieval.chunking import chunk_body
from hustler.retrieval.pinecone_adapter import PineconeAdapter
from hustler.retrieval.tools import RETRIEVAL_TOOLS, search_product_knowledge

GROUNDING = Path(__file__).resolve().parents[1] / "grounding"


def test_chunker_produces_titled_chunks():
    text = GROUNDING.joinpath("plantrix_product.md").read_text(encoding="utf-8")
    chunks = chunk_body(text, source="plantrix_product.md", size=600, overlap=150)
    assert chunks, "expected at least one chunk"
    assert all(c.doc_id.startswith("plantrix_product.md#b") for c in chunks)
    assert any(c.title for c in chunks)
    assert all(c.metadata["source"] == "plantrix_product.md" for c in chunks)


def test_tools_are_the_two_logical_tools():
    names = {t.name for t in RETRIEVAL_TOOLS}
    assert names == {"search_product_knowledge", "search_icp_and_gtm_context"}


def test_tool_degrades_gracefully_without_keys():
    # No Pinecone key configured in tests -> tool returns a no-results hint, never errors.
    out = search_product_knowledge.invoke({"query": "what does plantrix do"})
    assert "No results" in out


def test_corpus_namespaces_hidden_in_adapter():
    adapter = PineconeAdapter()
    # Logical corpora map to physical namespaces only inside the adapter.
    assert adapter._ns(PRODUCT_KNOWLEDGE)
    assert adapter._ns(ICP_AND_GTM)
    assert adapter.available is False  # no key in test env
