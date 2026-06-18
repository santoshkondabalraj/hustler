# Hustler Agent (Backend)

Python backend for **Hustler**, a SaaS GTM content agent. Built on LangChain **Deep Agents** (orchestrator + subagents + skills) wrapped in an explicit **LangGraph** workflow with named, deterministic nodes and human-in-the-loop gates.

**Tech Stack:** Python 3.12, FastAPI, LangGraph, Deep Agents, SQLAlchemy, Alembic, Pinecone, mem0, Sterling OMS

See [ARCHITECTURE.md](../../ARCHITECTURE.md) for comprehensive technical design and data flows.

## 📁 Project Layout

| Path | What it is |
|---|---|
| `src/hustler/config.py` | All tunables (models-by-role, retries, top-k, thresholds, Sterling endpoint, allowlists) |
| `src/hustler/models/` | Pydantic domain objects (`OpportunityContentContext`, `ContentBrief`, `TrackingScope`) |
| `src/hustler/db/` | SQLAlchemy models + Alembic (Postgres — **transactional state only**) |
| `src/hustler/sterling/` | **Deterministic** READ/WRITE/list/enrich translators + Interop client (**NO LLM**) |
| `src/hustler/retrieval/` | Vector-store adapter (Pinecone) + the two logical retrieval tools |
| `src/hustler/tracking/` | Deterministic tracking-scope resolver |
| `src/hustler/agent/` | Deep Agent core, subagents, channel skills, deterministic linters |
| `src/hustler/memory/` | mem0 session + long-term memory (**NOT Postgres**) |
| `src/hustler/graph/` | LangGraph StateGraph: named nodes + edges + HITL interrupts |
| `src/hustler/guardrails/` | Policy enforcement (no auto-publish/send, no LLM-authored XML, allowlists) |
| `src/hustler/obs/` | LangSmith tracing + KPI hooks |
| `src/hustler/api/` | FastAPI endpoints (`/run`, `/resume`, `/review`, `/tracking`, `/analytics`, `/stop`) |
| `src/hustler/cli.py` | Headless run + HITL resume |
| `skills/` | `SKILL.md` channel style guides (linkedin, blog, email, marketplace) |
| `grounding/` | Whitelisted product/brand grounding (initial RAG corpus) |
| `migrations/` | Alembic database migrations |

## ⚡ Setup (uv)

```bash
# Install dependencies (creates .venv with Python 3.12)
uv sync --extra dev

# Configure environment
cp .env.example .env
# Edit .env with your credentials:
#   DATABASE_URL, PINECONE_API_KEY, PINECONE_INDEX,
#   MEM0_API_KEY (optional, gracefully degrades),
#   STERLING_INTEROP_URL, STERLING_USER, STERLING_PASSWORD,
#   LANGSMITH_API_KEY, LANGSMITH_PROJECT

# Apply database schema
uv run alembic upgrade head

# Run contract tests (Sterling translators, tracking, guardrails)
uv run pytest

# Start backend
uv run uvicorn hustler.api.app:app --reload --port 8000
```

Backend will be available at `http://localhost:8000` with interactive API docs at `/docs`.

---

## 🔌 API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/run` | POST | Start a content generation run (SSE stream) |
| `/resume` | POST | Resume paused run with user decision (SSE stream) |
| `/review/{thread_id}` | GET | Fetch review bundle (draft + brief + sources + tracking) |
| `/tracking` | GET | List content assets with filtering |
| `/analytics` | GET | Cache performance, pipeline stats, Sterling health |
| `/stop/{thread_id}` | POST | Cancel active generation |
| `/pipeline` | GET | Owner-scoped opportunity pipeline via Sterling |
| `/ingest` | POST | Upload documents to vector store |
| `/opportunities/{opportunity_id}` | GET | Fetch Sterling opportunity details |

---

## 🎯 Key Features

### 1. Brief Caching
- **SHA256-based deduplication** with 7-day TTL
- Cache key: `(request + persona + channel + opportunity_id + campaign_id + sources)`
- Saves ~2-3 LLM calls per cache hit
- **Isolation per opportunity** to prevent context bleed

### 2. Sterling Integration
- **Deterministic XML translation** (NO LLM in CRM layer)
- **Read**: `getOpportunityDetails`, `getOpportunityList`
- **Enrich**: `getOrderDetails` for solution context
- **Write**: `manageOpportunity` with HITL confirmation
- **Truncation**: Hard limits (Description≤200, OpportunityName≤100) with sentence-safe fallback

### 3. Memory & Learning (mem0)
- **Session memory**: Thread-scoped (current opportunity, persona, channel)
- **Long-term memory**: Workspace-scoped (approved examples, preferences)
- **PII redaction**: Emails/phones stripped before storage
- **Graceful degradation**: Falls back to no-op if mem0 unavailable

### 4. Content Lifecycle
- **Version control**: Full history per asset
- **Status tracking**: draft → in_review → approved/rejected
- **Dual tracking**: Normalized links (content ↔ campaigns/opportunities)
- **Audit trail**: All reviews recorded with decisions + timestamps

### 5. Channel-Specific Validation
- **Deterministic linters**: Length, format, CTA checks
- **LLM skills**: Style guides loaded per channel
- **Auto-regenerate**: On lint failures (up to 2 retries)

---

## 🧪 Testing

```bash
# Run all tests
uv run pytest

# Run specific test file
uv run pytest tests/test_sterling_translators.py

# Run with coverage
uv run pytest --cov=src/hustler --cov-report=html
```

**Contract tests cover:**
- Sterling XML ↔ Pydantic translation (every mapping rule)
- Truncation boundaries (sentence-safe fallback)
- Note upsert logic (by ReasonCode)
- Tracking resolution (campaign/opportunity/company/marketplace)
- Brief cache key computation
- Guardrails enforcement

---

## 📊 Observability

### LangSmith Tracing
Every run traces:
- Node execution (latency, tokens)
- Tool calls (retrieval, Sterling API)
- Subagent planning + task delegation
- Cache hits/misses
- Truncation events
- Failure codes + retry attempts

Set `LANGSMITH_API_KEY` and `LANGSMITH_PROJECT` in `.env` to enable.

### Analytics Endpoint
`GET /analytics?workspace_id=default&days=30`

Returns:
- **Cache performance**: Hit rate, time saved
- **Pipeline stats**: Approval rate, status breakdown
- **Channel distribution**: Content by channel
- **Sterling health**: API success rate, avg latency
- **Top personas**: Most-used personas

---

## 🔒 Security

- ✅ **No secrets in code**: All credentials in `.env` (gitignored)
- ✅ **PII redaction**: Email/phone stripped before mem0 storage
- ✅ **HITL gates**: No autonomous actions
- ✅ **Audit trail**: Full version history + review log
- ✅ **Source allowlists**: Only whitelisted repos/drives
- ✅ **SQL injection protection**: SQLAlchemy ORM + parameterized queries

**⚠️ IMPORTANT**: Rotate any credentials that were accidentally committed.

---

## 🐛 Troubleshooting

### Empty draft generated
- **Symptom**: Draft body is empty after generation
- **Root cause**: LLM/API failure or rate limit
- **Fix**: Check logs for errors, retry generation
- **Prevention**: Validation added to fail fast on empty drafts

### Brief cache hit returns wrong context
- **Symptom**: Company context from different opportunity
- **Root cause**: Cache key missing `opportunity_id`
- **Fix**: Already patched — cache key now includes full isolation

### Sterling returns wrong opportunity
- **Symptom**: Request for OPP-A returns OPP-B
- **Root cause**: Case sensitivity (`Opportunity_id` vs `OpportunityID`)
- **Fix**: Already patched — XML uses correct case

### mem0 connection errors
- **Symptom**: Memory operations fail
- **Impact**: Graceful degradation — app works but doesn't learn
- **Fix**: Check `MEM0_API_KEY` in `.env`, verify network access

---

## 📚 Further Reading

- [ARCHITECTURE.md](../../ARCHITECTURE.md) - Comprehensive design doc
- [LangGraph Docs](https://langchain-ai.github.io/langgraph/) - Workflow framework
- [Deep Agents Docs](https://github.com/langchain-ai/deep-agents) - Agent orchestration
- [mem0 Docs](https://docs.mem0.ai/) - Memory service

---

**Questions?** See [ARCHITECTURE.md](../../ARCHITECTURE.md) or open an issue.
