"""Central configuration for Hustler.

Everything the doc (§7 "Configuration requirements") says must be tunable without
code changes lives here, sourced from environment / .env via pydantic-settings:
model assignments by role, retry counts, top-k, context caps, guardrail/approval/
tracking thresholds, source allowlists, pipeline status vocabulary, Sterling
endpoint config, and XML omission rules.

Secrets (DB connection string, API keys, Sterling credentials) are read from the
environment only and are never hardcoded or logged.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Annotated

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# Normalized v1 workflow states (doc §2 "Workflow states").
CONTENT_STATUSES: tuple[str, ...] = ("draft", "in_review", "approved", "cancelled")

# Canonical Sterling note reason codes + fixed write sequence numbers (doc §4).
NOTE_SEQUENCES: dict[str, int] = {
    "SUCCESS_CRITERIA": 1,
    "OBJECTION": 2,
    "MEETING_SUMMARY": 3,
    "NEXT_STEP": 4,
    "PROOF_POINT": 5,
}

# Deterministic Sterling truncation limits (doc §4 "Truncation rules").
TRUNCATION_LIMITS: dict[str, int] = {
    "pain_point": 200,        # Opportunity@Description
    "value_proposition": 100,  # Opportunity@OpportunityName
    "incumbent_lead_origin": 40,  # Opportunity@LeadOrigin (after INCUMBENT: prefix)
    "buyer_persona": 40,      # BuyerContactAddress@JobTitle
}


class ModelRoles(BaseSettings):
    """Per-role model assignments (doc §4 "Models and roles").

    Values are provider-qualified strings like ``openai:gpt-4.1`` or
    ``anthropic:claude-sonnet-4-6`` so models can be swapped without touching
    workflow logic.
    """

    model_config = SettingsConfigDict(env_prefix="HUSTLER_MODEL_", extra="ignore")

    router: str = "openai:gpt-4.1-mini"
    tracking: str = "openai:gpt-4.1-mini"
    generator: str = "openai:gpt-4.1"
    critic: str = "openai:gpt-4.1"


class Settings(BaseSettings):
    """Top-level application settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Models ---
    models: ModelRoles = Field(default_factory=ModelRoles)
    embedding_model: str = Field("openai:text-embedding-3-small", alias="HUSTLER_EMBEDDING_MODEL")

    # --- Relational DB (transactional state only) ---
    database_url: str = Field("", alias="DATABASE_URL")
    # Dedicated schema so Hustler never collides with other apps sharing the database
    # (e.g. Airflow in public). Empty string disables schema isolation (used in tests).
    db_schema: str = Field("hustler", alias="DB_SCHEMA")

    # --- Vector store (Pinecone, behind the retrieval adapter) ---
    pinecone_api_key: str = Field("", alias="PINECONE_API_KEY")
    pinecone_index: str = Field("hustler", alias="PINECONE_INDEX")
    pinecone_namespace_product: str = Field(
        "product-knowledge", alias="PINECONE_NAMESPACE_PRODUCT"
    )
    pinecone_namespace_icp_gtm: str = Field("icp-gtm", alias="PINECONE_NAMESPACE_ICP_GTM")
    # Index auto-create settings (dimension must match the embedding model's output).
    pinecone_dimension: int = Field(3072, alias="PINECONE_DIMENSION")
    pinecone_metric: str = Field("cosine", alias="PINECONE_METRIC")
    pinecone_cloud: str = Field("aws", alias="PINECONE_CLOUD")
    pinecone_region: str = Field("us-east-1", alias="PINECONE_REGION")
    # Convenience: a combined "<region>-<cloud>" string (e.g. "us-east-1-aws"). When set it
    # overrides cloud/region above for serverless index creation.
    pinecone_environment: str = Field("", alias="PINECONE_ENVIRONMENT")

    def serverless_cloud_region(self) -> tuple[str, str]:
        """Return (cloud, region) for serverless index creation, honoring PINECONE_ENVIRONMENT."""
        env = self.pinecone_environment.strip()
        if env:
            # "us-east-1-aws" -> region="us-east-1", cloud="aws" (cloud is the last segment).
            region, _, cloud = env.rpartition("-")
            if region and cloud:
                return cloud, region
        return self.pinecone_cloud, self.pinecone_region

    # --- Memory (mem0, NOT Postgres) ---
    mem0_api_key: str = Field("", alias="MEM0_API_KEY")
    mem0_config_path: str = Field("", alias="MEM0_CONFIG_PATH")

    # --- Sterling Interop ---
    sterling_interop_url: str = Field(
        "http://localhost:7001/smcfs/interop/InteropHttpServlet",
        alias="STERLING_INTEROP_URL",
    )
    sterling_user: str = Field("admin", alias="STERLING_USER")
    sterling_password: str = Field("password", alias="STERLING_PASSWORD")
    sterling_prog_id: str = Field("SterlingHttpTester", alias="STERLING_PROG_ID")
    sterling_enterprise_code: str = Field("Aurora", alias="STERLING_ENTERPRISE_CODE")

    # --- Hybrid retrieval (dense + sparse BM25 -> RRF -> rerank -> freshness) ---
    dense_top_k: int = Field(20, alias="DENSE_TOP_K")
    sparse_top_k: int = Field(20, alias="SPARSE_TOP_K")
    rerank_top_n: int = Field(10, alias="RERANK_TOP_N")
    min_rerank_score: float = Field(-10.0, alias="MIN_RERANK_SCORE")
    rerank_model: str = Field("bge-reranker-v2-m3", alias="RERANK_MODEL")
    # Chunking (tokens)
    body_chunk_size: int = Field(600, alias="BODY_CHUNK_SIZE")
    body_chunk_overlap: int = Field(150, alias="BODY_CHUNK_OVERLAP")
    meta_chunk_size: int = Field(192, alias="META_CHUNK_SIZE")
    # Freshness
    staleness_days: int = Field(30, alias="STALENESS_DAYS")
    # Persistence dirs
    bm25_index_dir: str = Field("data/bm25_indexes", alias="BM25_INDEX_DIR")
    ingestion_meta_dir: str = Field("data/ingestion_meta", alias="INGESTION_META_DIR")

    # --- Workflow / guardrail tunables ---
    retry_count: int = Field(1, alias="HUSTLER_RETRY_COUNT")
    top_k: int = Field(5, alias="HUSTLER_TOP_K")
    max_context_tokens: int = Field(8000, alias="HUSTLER_MAX_CONTEXT_TOKENS")
    recursion_limit: int = Field(60, alias="HUSTLER_RECURSION_LIMIT")
    tracking_confidence_threshold: float = Field(
        0.6, alias="HUSTLER_TRACKING_CONFIDENCE_THRESHOLD"
    )

    # --- Source allowlists (only whitelisted repos/folders are valid sources) ---
    # NoDecode: take the raw env string (comma-separated) and let the validator split it,
    # rather than pydantic-settings trying to JSON-decode it.
    github_allowlist: Annotated[list[str], NoDecode] = Field(
        default_factory=list, alias="HUSTLER_GITHUB_ALLOWLIST"
    )
    drive_allowlist: Annotated[list[str], NoDecode] = Field(
        default_factory=list, alias="HUSTLER_DRIVE_ALLOWLIST"
    )

    # --- Observability ---
    langsmith_api_key: str = Field("", alias="LANGSMITH_API_KEY")
    langsmith_tracing: bool = Field(False, alias="LANGSMITH_TRACING")
    langsmith_project: str = Field("hustler", alias="LANGSMITH_PROJECT")
    langsmith_endpoint: str = Field(
        "https://api.smith.langchain.com", alias="LANGSMITH_ENDPOINT"
    )

    # --- Fixed vocabularies / rules (not env-tunable, but centralized here) ---
    content_statuses: tuple[str, ...] = CONTENT_STATUSES
    note_sequences: dict[str, int] = Field(default_factory=lambda: dict(NOTE_SEQUENCES))
    truncation_limits: dict[str, int] = Field(default_factory=lambda: dict(TRUNCATION_LIMITS))
    omit_blank_xml_attributes: bool = Field(True, alias="HUSTLER_OMIT_BLANK_XML")

    @field_validator("github_allowlist", "drive_allowlist", mode="before")
    @classmethod
    def _split_csv(cls, v: object) -> object:
        if isinstance(v, str):
            return [s.strip() for s in v.split(",") if s.strip()]
        return v


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide cached settings instance.

    Also loads ``.env`` into ``os.environ`` (without overriding already-set vars) so that
    provider SDKs that read the environment directly — LangChain's OpenAI/Google/Anthropic
    clients, etc. — and the nested ``ModelRoles`` settings see the same values as our typed
    config. ``override=False`` keeps test isolation (conftest pre-sets keys) intact.
    """
    from dotenv import load_dotenv

    load_dotenv(override=False)
    return Settings()
