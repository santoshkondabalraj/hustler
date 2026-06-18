# Hustler

> **Ship Content. Skip the Grind.**

A SaaS GTM content agent that drafts persona-targeted, campaign-ready content (LinkedIn posts, blog articles, opportunity emails, marketplace listings) by synthesizing CRM context (Sterling OMS), product knowledge, and GTM guidance — with human-in-the-loop approval before anything is published or written back to CRM.

[![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)](https://www.python.org/downloads/)
[![Next.js 14](https://img.shields.io/badge/Next.js-14-black.svg)](https://nextjs.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

---

## 🚀 Features

- **Multi-Channel Content Generation** - LinkedIn posts, blog articles, opportunity emails, marketplace listings
- **CRM Integration** - Read/write Sterling OMS via deterministic XML translators (no LLM in CRM layer)
- **Intelligent Brief Caching** - Deduplicate research with SHA256-based caching (7-day TTL, ~2-3 LLM calls saved per hit)
- **Human-in-the-Loop Gates** - Content review + CRM sync confirmation before any action
- **Memory & Learning** - Session + long-term memory via mem0 (learns from approved examples)
- **Enterprise UI** - Analytics dashboard, toast notifications, loading skeletons, dark/light mode, download as MD/HTML
- **Full Audit Trail** - Version control, review history, Sterling sync logs

See [ARCHITECTURE.md](./ARCHITECTURE.md) for detailed technical design and capabilities.

---

## 📁 Monorepo Structure

| Path | What it is |
|---|---|
| `services/agent/` | Python backend — FastAPI + LangGraph + Deep Agents + Sterling translators + retrieval + memory |
| `apps/web/` | Next.js (App Router) frontend — chat interface + review surface + analytics dashboard |
| `ARCHITECTURE.md` | Comprehensive architecture diagram and design decisions |

---

## ⚡ Quickstart

### Prerequisites
- Python 3.12+
- Node.js 18+
- PostgreSQL (Azure or local)
- Pinecone API key
- mem0 API key (optional, gracefully degrades)
- Sterling OMS access (optional for testing)

### 1. Backend Setup

```bash
cd services/agent

# Install dependencies (creates .venv with Python 3.12)
uv sync --extra dev

# Configure environment
cp .env.example .env
# Edit .env with your credentials:
#   DATABASE_URL, PINECONE_API_KEY, MEM0_API_KEY,
#   STERLING_INTEROP_URL, STERLING_USER, STERLING_PASSWORD

# Apply database schema
uv run alembic upgrade head

# Run tests (Sterling translators, tracking resolver, etc.)
uv run pytest

# Start backend
uv run uvicorn hustler.api.app:app --reload --port 8000
```

Backend will be available at `http://localhost:8000` with interactive docs at `/docs`.

### 2. Frontend Setup

```bash
cd apps/web

# Install dependencies
npm install

# Configure environment
cp .env.local.example .env.local
# Edit .env.local:
#   NEXT_PUBLIC_API_URL=http://localhost:8000

# Start frontend
npm run dev
```

Frontend will be available at `http://localhost:3000`.

---

## 📊 Architecture Highlights

**Hybrid Orchestration:**
- **LangGraph** for deterministic workflow (tracking, Sterling I/O, approval gates)
- **Deep Agents** for creative tasks (research, drafting, critique)

**Data Separation:**
- **PostgreSQL** - Transactional state (content, campaigns, sync logs)
- **Pinecone** - Vector embeddings (product knowledge, ICP/GTM context)
- **mem0** - Session + long-term memory (learns from approved examples)

**Sterling Integration:**
- **Deterministic translators** (XML ↔ Pydantic, NO LLM)
- **Two HITL gates** (content review + CRM sync confirmation)
- **Audit trail** for every API call

See full architecture diagram and data flows in [ARCHITECTURE.md](./ARCHITECTURE.md).

---

## 🎯 Example Workflows

### Campaign Content (LinkedIn/Blog)
1. User: "LinkedIn post about our new Azure ATP feature for e-commerce IT leaders"
2. Agent: Retrieves product knowledge + ICP guidance → builds brief → drafts post
3. **HITL Gate**: User reviews draft + brief + sources
4. User: Approves
5. Agent: Saves to database, records to mem0 for future learning

### Opportunity Email (Sterling Integration)
1. User: "Follow-up email for OPP-MK-2025-005"
2. Agent: Fetches opportunity from Sterling → enriches with order data → builds brief → drafts email
3. **HITL Gate 1**: User reviews draft
4. User: Approves + confirms CRM sync
5. **HITL Gate 2**: User reviews `manageOpportunity` XML
6. User: Confirms write
7. Agent: Updates Sterling notes, logs sync event

### Marketplace Listing
1. User: "Azure marketplace listing for Plantrix OMS"
2. Agent: Retrieves product docs → drafts listing with pricing/benefits/CTA
3. **HITL Gate**: User reviews
4. User: Approves
5. Agent: Saves as approved marketplace content

---

## 🛠️ Tech Stack

| Layer | Technology |
|-------|-----------|
| **Frontend** | Next.js 14, React, TypeScript, Tailwind-inspired CSS |
| **Backend** | FastAPI, Python 3.12, uvicorn |
| **Orchestration** | LangGraph + LangChain Deep Agents |
| **Database** | PostgreSQL (Azure Flexible Server) |
| **Vector Store** | Pinecone |
| **Memory** | mem0 |
| **CRM** | Sterling OMS (InteropHttpServlet) |
| **Observability** | LangSmith |
| **Package Management** | uv (Python), npm (Node) |

---

## 📖 Documentation

- [ARCHITECTURE.md](./ARCHITECTURE.md) - Comprehensive technical design and capabilities
- [services/agent/README.md](./services/agent/README.md) - Backend details
- [apps/web/README.md](./apps/web/README.md) - Frontend details
- [Implementation Plan](./.claude/plans/) - Step-by-step build plan

---

## 🔒 Security

- ✅ All credentials in `.env` (gitignored, never committed)
- ✅ PII redaction before mem0 storage
- ✅ Human-in-the-loop gates (no autonomous actions)
- ✅ Full audit trail (version history + review log)
- ✅ Source allowlists (whitelisted repos/drives only)
- ✅ SQL injection protection (SQLAlchemy ORM)

**⚠️ IMPORTANT**: Rotate any credentials that were accidentally committed.

---

## 🧪 Testing

```bash
# Backend contract tests (Sterling translators, tracking, guardrails)
cd services/agent
uv run pytest

# Frontend type checking
cd apps/web
npm run type-check
```

---

## 📈 Analytics & Observability

### Built-in Analytics Dashboard
- Cache performance (hit rate, time saved)
- Pipeline stats (approval rate, status breakdown)
- Channel distribution
- Sterling health monitoring
- Top personas ranking

### LangSmith Tracing
Every run traces:
- Node execution (latency, tokens)
- Tool calls (retrieval, Sterling API)
- Subagent planning
- Cache hits/misses
- Truncation events

Access at `/analytics` in the UI or via LangSmith dashboard.

---

## 🤝 Contributing

1. Fork the repo
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

---

## 📝 License

MIT License - see [LICENSE](./LICENSE) for details.

---

## 🙏 Acknowledgments

Built on:
- [LangChain Deep Agents](https://github.com/langchain-ai/deep-agents) - Agent orchestration framework
- [LangGraph](https://github.com/langchain-ai/langgraph) - Explicit workflow graphs
- [Next.js](https://nextjs.org/) - React framework
- [FastAPI](https://fastapi.tiangolo.com/) - Modern Python web framework

Pattern origin: `../Mastering-Agentic-AI-Week3/Session2/Deep Agent`

---

**Questions?** Open an issue or check [ARCHITECTURE.md](./ARCHITECTURE.md) for design details.
