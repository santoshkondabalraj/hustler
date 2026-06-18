"""FastAPI surface for Hustler.

Endpoints:
- ``POST /run``     — start a campaign/opportunity/marketplace brief; SSE-streams the
                      agent's node-by-node progress and pauses at HITL gates.
- ``POST /resume``  — resume a paused run with a human decision (approve/reject/regenerate/
                      refine/confirm CRM sync); SSE-streams the continuation.
- ``GET  /review/{thread_id}`` — fetch the current review bundle (draft/brief/sources/
                      tracking/opportunity context) for a run.
- ``GET  /pipeline`` — owner-scoped pipeline view via getOpportunityList.

A single graph instance (with checkpointer) is reused so thread state persists in-process.
Nothing is published/sent/CRM-written without explicit confirmation through the gates.
"""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from langgraph.types import Command
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse
import threading

from ..config import get_settings
from ..graph.build import build_graph
from ..graph.runtime import make_default_deps
from ..retrieval.adapter import ICP_AND_GTM, PRODUCT_KNOWLEDGE
from ..retrieval.ingest import ingest_text
from ..retrieval.pinecone_adapter import get_adapter
from ..sterling.client import SterlingClient

# Logical corpora the ingest screen can target.
_CORPUS_MAP = {"product_knowledge": PRODUCT_KNOWLEDGE, "icp_and_gtm": ICP_AND_GTM}

# Track active runs for cancellation
_active_runs: dict[str, threading.Event] = {}
_active_runs_lock = threading.Lock()

app = FastAPI(title="Hustler Agent API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@lru_cache
def get_graph():
    settings = get_settings()
    deps = make_default_deps(settings, with_db=bool(settings.database_url))
    return build_graph(deps, checkpointer=deps.checkpointer)


class RunRequest(BaseModel):
    request: str
    channel: str
    thread_id: str
    workspace_id: str = "default"
    user_id: str | None = None
    persona: str | None = None
    funnel_stage: str | None = None
    campaign_id: str | None = None
    company_id: str | None = None
    opportunity_id: str | None = None
    marketplace_id: str | None = None
    owner_user_id: str | None = None
    enterprise_code: str | None = None


class ResumeRequest(BaseModel):
    thread_id: str
    decision: dict[str, Any]


def _config(thread_id: str) -> dict:
    return {
        "configurable": {"thread_id": thread_id},
        "recursion_limit": get_settings().recursion_limit,
    }


def _stream(graph_input, config):
    """Yield SSE events for each graph update; emit a final interrupt/done event."""
    thread_id = config["configurable"]["thread_id"]
    stop_event = threading.Event()

    # Register this run
    with _active_runs_lock:
        _active_runs[thread_id] = stop_event

    try:
        graph = get_graph()
        for chunk in graph.stream(graph_input, config=config, stream_mode="updates"):
            # Check if user requested stop
            if stop_event.is_set():
                yield {"event": "stopped", "data": json.dumps({"message": "Generation stopped by user"})}
                return

            if "__interrupt__" in chunk:
                payload = chunk["__interrupt__"]
                value = payload[0].value if isinstance(payload, (list, tuple)) else payload
                yield {"event": "interrupt", "data": json.dumps(value, default=str)}
                return
            for node, update in chunk.items():
                # Include current state for key nodes
                snapshot = graph.get_state(config)
                state_excerpt = {}
                if node == "draft_content":
                    state_excerpt = {
                        "brief": snapshot.values.get("brief"),
                        "brief_cache_hit": snapshot.values.get("brief_cache_hit"),
                    }
                yield {"event": "node", "data": json.dumps({"node": node, "update": update, "state": state_excerpt}, default=str)}

        snapshot = graph.get_state(config)
        yield {"event": "done", "data": json.dumps(snapshot.values, default=str)}
    finally:
        # Unregister this run
        with _active_runs_lock:
            _active_runs.pop(thread_id, None)


@app.post("/run")
def run(req: RunRequest):
    state = req.model_dump()
    return EventSourceResponse(_stream(state, _config(req.thread_id)))


@app.post("/resume")
def resume(req: ResumeRequest):
    return EventSourceResponse(_stream(Command(resume=req.decision), _config(req.thread_id)))


@app.post("/stop/{thread_id}")
def stop(thread_id: str):
    """Stop an active generation run."""
    with _active_runs_lock:
        stop_event = _active_runs.get(thread_id)
        if stop_event:
            stop_event.set()
            return {"status": "stopped", "thread_id": thread_id}
        else:
            raise HTTPException(status_code=404, detail=f"No active run found for thread {thread_id}")


@app.get("/review/{thread_id}")
def review(thread_id: str):
    graph = get_graph()
    snapshot = graph.get_state(_config(thread_id))
    v = snapshot.values
    return {
        "thread_id": thread_id,
        "channel": v.get("channel"),
        "draft": v.get("draft"),
        "brief": v.get("brief"),
        "brief_cache_hit": v.get("brief_cache_hit"),
        "sources": v.get("sources"),
        "tracking": v.get("tracking"),
        "opportunity_context": v.get("opportunity_context"),
        "critic_review": v.get("critic_review"),
        "lint_issues": v.get("lint_issues"),
        "crm_preview": v.get("crm_preview"),
        "crm_sync_status": v.get("crm_sync_status"),
        "approved": v.get("approved"),
        "next": list(snapshot.next),
    }


@app.get("/pipeline")
def pipeline(owner_user_id: str, enterprise_code: str | None = None):
    client = SterlingClient()
    summaries, call = client.get_opportunity_list(owner_user_id, enterprise_code)
    return {
        "owner_user_id": owner_user_id,
        "status": call.status,
        "opportunities": [s.model_dump() for s in summaries],
    }


@app.get("/analytics")
def analytics(workspace_id: str = "default", days: int = 30):
    """Analytics dashboard: cache performance, generation metrics, pipeline stats."""
    from datetime import datetime as dt, timedelta, UTC
    from sqlalchemy import func, select

    from ..db.models import (
        CachedBrief,
        ContentAsset,
        ContentReview,
        SterlingSyncLog,
        WorkflowRun,
    )
    from ..db.session import session_scope

    with session_scope() as s:
        cutoff = dt.now(UTC) - timedelta(days=days)

        # Cache performance
        total_briefs = s.scalar(select(func.count(CachedBrief.id)).where(
            CachedBrief.workspace_id == workspace_id
        ))
        total_hits = s.scalar(select(func.sum(CachedBrief.hit_count)).where(
            CachedBrief.workspace_id == workspace_id
        )) or 0
        cache_hit_rate = (total_hits / (total_briefs + total_hits) * 100) if (total_briefs + total_hits) > 0 else 0

        # Content pipeline stats
        total_content = s.scalar(select(func.count(ContentAsset.id)).where(
            ContentAsset.workspace_id == workspace_id,
            ContentAsset.created_at >= cutoff
        ))
        approved = s.scalar(select(func.count(ContentAsset.id)).where(
            ContentAsset.workspace_id == workspace_id,
            ContentAsset.status == "approved",
            ContentAsset.created_at >= cutoff
        ))
        rejected = s.scalar(select(func.count(ContentAsset.id)).where(
            ContentAsset.workspace_id == workspace_id,
            ContentAsset.status == "rejected",
            ContentAsset.created_at >= cutoff
        ))
        in_review = s.scalar(select(func.count(ContentAsset.id)).where(
            ContentAsset.workspace_id == workspace_id,
            ContentAsset.status == "in_review",
            ContentAsset.created_at >= cutoff
        ))

        # Content by channel
        by_channel = s.execute(
            select(ContentAsset.channel, func.count(ContentAsset.id))
            .where(ContentAsset.workspace_id == workspace_id, ContentAsset.created_at >= cutoff)
            .group_by(ContentAsset.channel)
        ).all()

        # Sterling health
        sterling_calls = s.scalar(select(func.count(SterlingSyncLog.id)).where(
            SterlingSyncLog.created_at >= cutoff
        )) or 0
        sterling_errors = s.scalar(select(func.count(SterlingSyncLog.id)).where(
            SterlingSyncLog.status == "failed",
            SterlingSyncLog.created_at >= cutoff
        )) or 0
        sterling_success_rate = ((sterling_calls - sterling_errors) / sterling_calls * 100) if sterling_calls > 0 else 100

        avg_sterling_latency = s.scalar(select(func.avg(SterlingSyncLog.latency_ms)).where(
            SterlingSyncLog.created_at >= cutoff,
            SterlingSyncLog.latency_ms.isnot(None)
        ))

        # Top personas
        top_personas = s.execute(
            select(ContentAsset.persona, func.count(ContentAsset.id))
            .where(ContentAsset.workspace_id == workspace_id, ContentAsset.created_at >= cutoff)
            .group_by(ContentAsset.persona)
            .order_by(func.count(ContentAsset.id).desc())
            .limit(5)
        ).all()

        # Workflow runs
        total_runs = s.scalar(select(func.count(WorkflowRun.id)).where(
            WorkflowRun.workspace_id == workspace_id,
            WorkflowRun.created_at >= cutoff
        )) or 0

        return {
            "workspace_id": workspace_id,
            "period_days": days,
            "cache": {
                "total_briefs": total_briefs,
                "total_hits": total_hits,
                "hit_rate_pct": round(cache_hit_rate, 1),
                "time_saved_estimate": f"{total_hits * 15}s",  # Est 15s per researcher call
            },
            "pipeline": {
                "total": total_content,
                "approved": approved,
                "rejected": rejected,
                "in_review": in_review,
                "approval_rate_pct": round((approved / total_content * 100) if total_content > 0 else 0, 1),
            },
            "by_channel": [{"channel": ch, "count": cnt} for ch, cnt in by_channel],
            "sterling": {
                "total_calls": sterling_calls,
                "errors": sterling_errors,
                "success_rate_pct": round(sterling_success_rate, 1),
                "avg_latency_ms": round(avg_sterling_latency) if avg_sterling_latency else None,
            },
            "top_personas": [{"persona": p or "(none)", "count": cnt} for p, cnt in top_personas],
            "workflow_runs": total_runs,
        }


@app.get("/tracking")
def tracking(
    workspace_id: str = "default",
    channel: str | None = None,
    status: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
):
    """List content assets + cached briefs for observability.

    Returns content_assets joined with tracking_links + latest version + campaign/opp metadata.
    Filter by channel/status/date_range if provided.
    """
    from datetime import datetime as dt

    from sqlalchemy import select

    from ..db.models import (
        CachedBrief,
        Campaign,
        ContentAsset,
        ContentTrackingLink,
        ContentVersion,
        Opportunity,
    )
    from ..db.session import session_scope

    with session_scope() as s:
        # Fetch all content assets for the workspace
        q = select(ContentAsset).where(ContentAsset.workspace_id == workspace_id)
        if channel:
            q = q.where(ContentAsset.channel == channel)
        if status:
            q = q.where(ContentAsset.status == status)
        if start_date:
            q = q.where(ContentAsset.created_at >= dt.fromisoformat(start_date))
        if end_date:
            q = q.where(ContentAsset.created_at <= dt.fromisoformat(end_date))
        assets = list(s.scalars(q.order_by(ContentAsset.created_at.desc())))

        # Fetch tracking links for these assets
        asset_ids = [a.id for a in assets]
        links_q = select(ContentTrackingLink).where(
            ContentTrackingLink.content_asset_id.in_(asset_ids)
        )
        links = {link.content_asset_id: link for link in s.scalars(links_q)}

        # Fetch campaigns
        campaign_ids = [
            link.campaign_id for link in links.values() if link.campaign_id
        ]
        campaigns = {}
        if campaign_ids:
            campaigns = {
                c.id: c for c in s.scalars(select(Campaign).where(Campaign.id.in_(campaign_ids)))
            }

        # Fetch opportunities
        opp_ids = [link.opportunity_id for link in links.values() if link.opportunity_id]
        opportunities = {}
        if opp_ids:
            opportunities = {
                o.id: o
                for o in s.scalars(select(Opportunity).where(Opportunity.id.in_(opp_ids)))
            }

        # Fetch latest versions for each asset
        versions_q = (
            select(ContentVersion)
            .where(ContentVersion.content_asset_id.in_(asset_ids))
            .order_by(ContentVersion.version_no.desc())
        )
        latest_versions = {}
        for v in s.scalars(versions_q):
            if v.content_asset_id not in latest_versions:
                latest_versions[v.content_asset_id] = v

        # Fetch cached briefs for the workspace
        briefs_q = select(CachedBrief).where(CachedBrief.workspace_id == workspace_id)
        if channel:
            briefs_q = briefs_q.where(CachedBrief.channel == channel)
        briefs = list(s.scalars(briefs_q.order_by(CachedBrief.created_at.desc()).limit(50)))

        return {
            "workspace_id": workspace_id,
            "content_assets": [
                {
                    "id": a.id,
                    "channel": a.channel,
                    "persona": a.persona,
                    "status": a.status,
                    "created_at": a.created_at.isoformat() if a.created_at else None,
                    "updated_at": a.updated_at.isoformat() if a.updated_at else None,
                    "tracking": {
                        "campaign_id": links[a.id].campaign_id if a.id in links else None,
                        "campaign_name": (
                            campaigns[links[a.id].campaign_id].name
                            if a.id in links
                            and links[a.id].campaign_id
                            and links[a.id].campaign_id in campaigns
                            else None
                        ),
                        "campaign_description": (
                            campaigns[links[a.id].campaign_id].description
                            if a.id in links
                            and links[a.id].campaign_id
                            and links[a.id].campaign_id in campaigns
                            else None
                        ),
                        "opportunity_id": links[a.id].opportunity_id if a.id in links else None,
                        "opportunity_name": (
                            opportunities[links[a.id].opportunity_id].name
                            if a.id in links
                            and links[a.id].opportunity_id
                            and links[a.id].opportunity_id in opportunities
                            else None
                        ),
                        "company_id": links[a.id].company_id if a.id in links else None,
                        "marketplace_id": links[a.id].marketplace_id if a.id in links else None,
                    }
                    if a.id in links
                    else {},
                    "latest_version": (
                        {
                            "id": latest_versions[a.id].id,
                            "version_no": latest_versions[a.id].version_no,
                            "subject": latest_versions[a.id].subject,
                            "body": latest_versions[a.id].body,
                            "is_approved": latest_versions[a.id].is_approved,
                            "created_at": latest_versions[a.id].created_at.isoformat(),
                        }
                        if a.id in latest_versions
                        else None
                    ),
                }
                for a in assets
            ],
            "cached_briefs": [
                {
                    "id": str(b.id),
                    "cache_key": b.cache_key[:16],
                    "request": b.request[:100],
                    "persona": b.persona,
                    "channel": b.channel,
                    "hit_count": b.hit_count,
                    "created_at": b.created_at.isoformat() if b.created_at else None,
                    "last_hit_at": b.last_hit_at.isoformat() if b.last_hit_at else None,
                }
                for b in briefs
            ],
        }


@app.get("/ingest/status")
def ingest_status():
    """Report whether the vector store is reachable + which corpora are available."""
    s = get_settings()
    return {
        "available": get_adapter().available,
        "index": s.pinecone_index,
        "corpora": list(_CORPUS_MAP.keys()),
    }


@app.post("/ingest")
async def ingest(corpus: str = Form(...), files: list[UploadFile] = File(...)):
    """Chunk + embed + upsert uploaded docs into a corpus.

    ``product_knowledge`` expects Markdown (.md); ``icp_and_gtm`` expects CSV (.csv), one
    row per record. Pinecone stays hidden behind the retrieval adapter.
    """
    if corpus not in _CORPUS_MAP:
        return JSONResponse(
            status_code=400,
            content={"error": f"Unknown corpus '{corpus}'. Use one of {list(_CORPUS_MAP)}."},
        )
    adapter = get_adapter()
    if not adapter.available:
        return JSONResponse(
            status_code=503,
            content={"error": "Vector store not configured (set PINECONE_API_KEY + embeddings)."},
        )

    results: list[dict] = []
    total = 0
    for f in files:
        raw = await f.read()
        text = raw.decode("utf-8-sig", errors="replace")
        try:
            r = ingest_text(f.filename or "upload", text, _CORPUS_MAP[corpus])
            results.append(r)
            total += r.get("chunks", 0)
        except Exception as exc:  # noqa: BLE001 — surface per-file failures to the UI
            results.append({"filename": f.filename, "error": str(exc)})
    return {"corpus": corpus, "total_chunks": total, "results": results}


@app.get("/healthz")
def healthz():
    return {"ok": True}
