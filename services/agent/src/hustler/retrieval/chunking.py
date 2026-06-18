"""Token-based chunking (doc params: BODY_CHUNK_SIZE/OVERLAP, META_CHUNK_SIZE).

Body text (Markdown product docs) is split heading-aware, then each section is windowed
into ``body_size``-token chunks with ``body_overlap`` token overlap; the nearest heading
becomes the chunk title. Structured/metadata records (e.g. ICP CSV rows) are emitted as
small ``meta_size``-token chunks. Token counts use a stable tiktoken encoding as a proxy
(the embedding vendor can differ; chunk sizing only needs a consistent tokenizer).
"""

from __future__ import annotations

import re
from functools import lru_cache

from .adapter import DocumentChunk


@lru_cache
def _enc():
    import tiktoken

    return tiktoken.get_encoding("cl100k_base")


def count_tokens(text: str) -> int:
    return len(_enc().encode(text))


def token_windows(text: str, size: int, overlap: int) -> list[str]:
    """Split text into token windows of ``size`` with ``overlap`` (decoded back to text)."""
    enc = _enc()
    ids = enc.encode(text)
    if len(ids) <= size:
        return [text] if text.strip() else []
    step = max(1, size - overlap)
    out: list[str] = []
    for start in range(0, len(ids), step):
        window = ids[start : start + size]
        if not window:
            break
        out.append(enc.decode(window).strip())
        if start + size >= len(ids):
            break
    return [w for w in out if w]


def _sections(markdown: str) -> list[tuple[str | None, str]]:
    """Split Markdown into (heading, section_text) by top-level-ish headings."""
    blocks = re.split(r"\n(?=#{1,6}\s)", markdown)
    sections: list[tuple[str | None, str]] = []
    for block in blocks:
        block = block.strip()
        if not block:
            continue
        m = re.match(r"^#{1,6}\s+(.+)", block)
        title = m.group(1).strip() if m else None
        sections.append((title, block))
    return sections


def chunk_body(text: str, *, source: str, size: int, overlap: int) -> list[DocumentChunk]:
    """Heading-aware + token-windowed chunks for body documents (Markdown)."""
    chunks: list[DocumentChunk] = []
    idx = 0
    for title, section in _sections(text):
        for window in token_windows(section, size, overlap):
            chunks.append(
                DocumentChunk(
                    doc_id=f"{source}#b{idx}",
                    text=window,
                    title=title,
                    metadata={"source": source, "kind": "body"},
                )
            )
            idx += 1
    return chunks


def chunk_meta(records: list[tuple[str | None, str]], *, source: str, size: int) -> list[DocumentChunk]:
    """Small metadata chunks for structured records like ICP rows ``(title, text)``."""
    chunks: list[DocumentChunk] = []
    idx = 0
    for title, text in records:
        if not text.strip():
            continue
        for window in token_windows(text, size, max(0, size // 6)):
            chunks.append(
                DocumentChunk(
                    doc_id=f"{source}#m{idx}",
                    text=window,
                    title=title,
                    metadata={"source": source, "kind": "meta"},
                )
            )
            idx += 1
    return chunks
