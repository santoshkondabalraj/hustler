"""Ingestion metadata store (doc param: INGESTION_META_DIR).

Records what was ingested per ``(corpus, source)``: content hash, emitted doc ids, chunk
count, and ingest timestamp. Powers two things:
- **Idempotent ingest**: re-uploading an unchanged file (same content hash) is skipped.
- **Freshness**: ``ingested_at`` lets the retriever flag stale results (STALENESS_DAYS).
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from ..config import get_settings


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _safe(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]", "_", name)


class IngestionMetaStore:
    def __init__(self, meta_dir: str | None = None) -> None:
        self.meta_dir = Path(meta_dir or get_settings().ingestion_meta_dir)

    def _path(self, corpus: str, source: str) -> Path:
        return self.meta_dir / f"{corpus}__{_safe(source)}.json"

    def get(self, corpus: str, source: str) -> dict | None:
        path = self._path(corpus, source)
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def is_unchanged(self, corpus: str, source: str, hash_: str) -> bool:
        prev = self.get(corpus, source)
        return bool(prev and prev.get("content_hash") == hash_)

    def record(
        self,
        corpus: str,
        source: str,
        *,
        hash_: str,
        doc_ids: list[str],
        ingested_at: str,
    ) -> dict:
        self.meta_dir.mkdir(parents=True, exist_ok=True)
        meta = {
            "corpus": corpus,
            "source": source,
            "content_hash": hash_,
            "doc_ids": doc_ids,
            "chunk_count": len(doc_ids),
            "ingested_at": ingested_at,
        }
        self._path(corpus, source).write_text(
            json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return meta
