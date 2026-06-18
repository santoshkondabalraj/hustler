"""Ingest grounding/whitelisted sources into the retrieval corpora.

Markdown is body-chunked (token windows); CSV becomes small metadata chunks (one per row).
Each ingest writes to BOTH the dense vector store and the persisted BM25 index, stamps
freshness (``ingested_at``), and is idempotent: re-uploading an unchanged file (same
content hash) is skipped. Only whitelisted sources are valid (guardrail).
"""

from __future__ import annotations

import csv
import io
from datetime import UTC, datetime
from pathlib import Path

from ..config import Settings, get_settings
from .adapter import Corpus, DocumentChunk
from .bm25 import BM25Store
from .chunking import chunk_body, chunk_meta
from .ingestion_meta import IngestionMetaStore, content_hash
from .pinecone_adapter import get_adapter

# Column names we prefer as a row's title when present in an ICP CSV.
_TITLE_COLUMNS = ("persona", "name", "title", "segment", "icp", "role")


def _csv_records(text: str) -> list[tuple[str | None, str]]:
    """Parse a CSV into ``(title, "Col: value\\n...")`` records, one per non-empty row."""
    reader = csv.DictReader(io.StringIO(text))
    fieldnames = [f for f in (reader.fieldnames or []) if f]
    title_col = next((c for c in fieldnames if c.strip().lower() in _TITLE_COLUMNS), None)
    records: list[tuple[str | None, str]] = []
    for row in reader:
        pairs = [f"{k.strip()}: {str(v).strip()}" for k, v in row.items() if k and str(v).strip()]
        if not pairs:
            continue
        title = (row.get(title_col) or "").strip() if title_col else None
        if not title and fieldnames:
            title = (row.get(fieldnames[0]) or "").strip() or None
        records.append((title, "\n".join(pairs)))
    return records


def chunks_for(filename: str, text: str, settings: Settings | None = None) -> list[DocumentChunk]:
    """Pick the right chunker by file extension (token-based)."""
    s = settings or get_settings()
    if filename.lower().endswith(".csv"):
        return chunk_meta(_csv_records(text), source=filename, size=s.meta_chunk_size)
    return chunk_body(
        text, source=filename, size=s.body_chunk_size, overlap=s.body_chunk_overlap
    )


def ingest_text(
    filename: str,
    text: str,
    corpus: Corpus,
    *,
    settings: Settings | None = None,
    adapter=None,
    bm25: BM25Store | None = None,
    meta: IngestionMetaStore | None = None,
    now_iso: str | None = None,
) -> dict:
    """Chunk + embed (dense) + index (BM25) one file into ``corpus``. Idempotent by hash.

    Returns a summary dict: ``{filename, chunks, skipped, ...}``.
    """
    s = settings or get_settings()
    adapter = adapter or get_adapter()
    bm25 = bm25 or BM25Store(s.bm25_index_dir)
    meta = meta or IngestionMetaStore(s.ingestion_meta_dir)

    h = content_hash(text)
    if meta.is_unchanged(corpus, filename, h):
        return {"filename": filename, "chunks": 0, "skipped": True, "reason": "unchanged"}

    chunks = chunks_for(filename, text, s)
    ingested_at = now_iso or datetime.now(UTC).isoformat()
    for c in chunks:
        c.metadata["ingested_at"] = ingested_at
        c.metadata["content_hash"] = h

    # Replace any prior rows for this source before re-indexing (handles edits/removals).
    bm25.delete_source(corpus, filename)
    dense_n = adapter.upsert(corpus, chunks)
    bm25.add(corpus, chunks)
    meta.record(corpus, filename, hash_=h, doc_ids=[c.doc_id for c in chunks], ingested_at=ingested_at)
    return {"filename": filename, "chunks": len(chunks), "dense_upserted": dense_n, "skipped": False}


def ingest_directory(directory: str | Path, corpus: Corpus) -> int:
    """Ingest all ``*.md`` / ``*.csv`` files under ``directory``. Returns total chunk count."""
    directory = Path(directory)
    total = 0
    for path in sorted([*directory.rglob("*.md"), *directory.rglob("*.csv")]):
        result = ingest_text(path.name, path.read_text(encoding="utf-8"), corpus)
        total += result.get("chunks", 0)
    return total
