from __future__ import annotations

from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures" / "sterling"

# Keys that, if present in a real .env, would make tests hit external services.
_ISOLATED_ENV = [
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
    "GOOGLE_API_KEY",
    "PINECONE_API_KEY",
    "MEM0_API_KEY",
    "DATABASE_URL",
    "LANGSMITH_API_KEY",
    "LANGSMITH_TRACING",
    "LANGCHAIN_API_KEY",
    "LANGCHAIN_TRACING_V2",
    "HUSTLER_GITHUB_ALLOWLIST",
    "HUSTLER_DRIVE_ALLOWLIST",
]


@pytest.fixture(autouse=True)
def _isolate_settings(monkeypatch, tmp_path):
    """Keep tests deterministic and offline regardless of a developer's real .env.

    Empties external-service keys (env vars outrank the .env file), points the BM25 /
    ingestion-metadata dirs at an empty per-test tmp dir (so real ingested indexes don't
    leak in), clears cached Settings, and resets the retrieval singleton.
    """
    from hustler.config import get_settings

    for key in _ISOLATED_ENV:
        # Bool-typed settings must parse; empty string is invalid for them.
        monkeypatch.setenv(key, "false" if key in ("LANGSMITH_TRACING", "LANGCHAIN_TRACING_V2") else "")
    monkeypatch.setenv("BM25_INDEX_DIR", str(tmp_path / "bm25"))
    monkeypatch.setenv("INGESTION_META_DIR", str(tmp_path / "meta"))
    get_settings.cache_clear()

    # Reset cached retrieval singletons so they rebuild with the isolated config.
    import hustler.retrieval.hybrid as hybridmod
    import hustler.retrieval.pinecone_adapter as pcmod
    hybridmod._default = None
    pcmod._default = None

    yield
    get_settings.cache_clear()
    hybridmod._default = None
    pcmod._default = None


@pytest.fixture
def sterling_fixture():
    def _load(name: str) -> str:
        return (FIXTURES / name).read_text(encoding="utf-8")

    return _load
