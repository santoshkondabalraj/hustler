"""The two logical retrieval tools the agent is allowed to see.

These are the *only* retrieval surface exposed to the model. Their names, docstrings, and
signatures describe intent — never the vector DB, index, or namespaces behind them
(those live in the adapter).
"""

from __future__ import annotations

from langchain.tools import tool

from .adapter import ICP_AND_GTM, PRODUCT_KNOWLEDGE, Corpus, RetrievedChunk
from .hybrid import get_hybrid


def retrieve(corpus: Corpus, query: str, top_k: int | None = None) -> list[RetrievedChunk]:
    """Structured retrieval for graph nodes (hybrid: dense+BM25 -> RRF -> rerank -> freshness).

    ``top_k`` is accepted for backward compatibility but the hybrid pipeline uses the
    configured DENSE_TOP_K / SPARSE_TOP_K / RERANK_TOP_N instead.
    """
    return get_hybrid().retrieve(corpus, query)


def _format(chunks: list[RetrievedChunk], empty_hint: str) -> str:
    if not chunks:
        return f"No results. {empty_hint}"
    lines = []
    for c in chunks:
        head = c.title or c.doc_id
        lines.append(f"[{c.doc_id}] {head}\n{c.text.strip()}")
    return "\n\n".join(lines)


@tool
def search_product_knowledge(query: str) -> str:
    """Search product knowledge — Plantrix (Moxie's product) docs, capabilities, and specs.

    Use this to ground claims about what the product does. Returns relevant passages with
    source ids you can cite. Never invent product claims not supported by these results.
    """
    chunks = retrieve(PRODUCT_KNOWLEDGE, query)
    return _format(chunks, "Rely only on the provided grounding; do not invent product claims.")


@tool
def search_icp_and_gtm_context(query: str) -> str:
    """Search ICPs, personas, GTM guidance, and approved example content.

    Use this to target the right persona and match approved voice/messaging. Returns
    relevant passages with source ids you can cite.
    """
    chunks = retrieve(ICP_AND_GTM, query)
    return _format(chunks, "Rely only on the provided grounding and brief.")


RETRIEVAL_TOOLS = [search_product_knowledge, search_icp_and_gtm_context]
