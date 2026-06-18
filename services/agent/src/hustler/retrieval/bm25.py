"""Persisted BM25 sparse retriever (doc param: BM25_INDEX_DIR).

One newline-delimited JSON file per corpus holds ``{id, text, title, metadata}`` rows. The
BM25 model is rebuilt from those rows on load (cheap for v1 corpus sizes), so we avoid
pickling model internals. ``add`` is idempotent by ``doc_id`` (re-ingesting a file
overwrites its chunks). Sparse search complements dense retrieval in the hybrid pipeline.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from ..config import get_settings
from .adapter import Corpus, DocumentChunk, RetrievedChunk

_WORD = re.compile(r"[a-z0-9]+")


def _tokenize(text: str) -> list[str]:
    return _WORD.findall(text.lower())


class BM25Store:
    def __init__(self, index_dir: str | None = None) -> None:
        self.index_dir = Path(index_dir or get_settings().bm25_index_dir)

    def _path(self, corpus: Corpus) -> Path:
        return self.index_dir / f"{corpus}.jsonl"

    def _load(self, corpus: Corpus) -> list[dict]:
        path = self._path(corpus)
        if not path.exists():
            return []
        rows = []
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                rows.append(json.loads(line))
        return rows

    def _save(self, corpus: Corpus, rows: list[dict]) -> None:
        self.index_dir.mkdir(parents=True, exist_ok=True)
        self._path(corpus).write_text(
            "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
            encoding="utf-8",
        )

    def add(self, corpus: Corpus, chunks: list[DocumentChunk]) -> int:
        """Upsert chunks into the corpus index (idempotent by doc_id)."""
        rows = self._load(corpus)
        by_id = {r["id"]: r for r in rows}
        for c in chunks:
            by_id[c.doc_id] = {
                "id": c.doc_id,
                "text": c.text,
                "title": c.title,
                "metadata": c.metadata,
            }
        self._save(corpus, list(by_id.values()))
        return len(chunks)

    def delete_source(self, corpus: Corpus, source: str) -> int:
        """Remove all rows for a given source file (used before re-ingesting it)."""
        rows = self._load(corpus)
        kept = [r for r in rows if (r.get("metadata") or {}).get("source") != source]
        removed = len(rows) - len(kept)
        if removed:
            self._save(corpus, kept)
        return removed

    def search(self, corpus: Corpus, query: str, k: int) -> list[RetrievedChunk]:
        rows = self._load(corpus)
        if not rows:
            return []
        from rank_bm25 import BM25Okapi

        tokenized = [_tokenize(r["text"]) for r in rows]
        bm25 = BM25Okapi(tokenized)
        scores = bm25.get_scores(_tokenize(query))
        ranked = sorted(zip(rows, scores, strict=True), key=lambda rs: rs[1], reverse=True)
        out: list[RetrievedChunk] = []
        for row, score in ranked[:k]:
            out.append(
                RetrievedChunk(
                    doc_id=row["id"],
                    text=row["text"],
                    title=row.get("title"),
                    score=float(score),
                    metadata=row.get("metadata") or {},
                )
            )
        return out
