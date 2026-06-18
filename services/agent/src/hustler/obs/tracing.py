"""LangSmith tracing configuration (doc §4 "Observability and cost controls").

Enables run traces when LANGSMITH_API_KEY is set, mirroring the reference's env wiring.
When enabled, the orchestrator + each subagent ``task`` call + tool calls form a nested
trace tree in LangSmith — i.e. exactly which node/agent ran which tool.
"""

from __future__ import annotations

import os

from ..config import Settings, get_settings


def configure_langsmith(settings: Settings | None = None) -> bool:
    """Set LangSmith env vars from config. Returns whether tracing is enabled."""
    settings = settings or get_settings()
    if settings.langsmith_api_key and settings.langsmith_tracing:
        os.environ["LANGSMITH_TRACING"] = "true"
        os.environ["LANGSMITH_API_KEY"] = settings.langsmith_api_key
        os.environ.setdefault("LANGSMITH_PROJECT", settings.langsmith_project)
        os.environ.setdefault("LANGSMITH_ENDPOINT", settings.langsmith_endpoint)
        return True
    os.environ["LANGSMITH_TRACING"] = "false"
    return False
