# Hustler Architecture

**Hustler** is a SaaS GTM content agent that drafts persona-targeted, campaign-ready content (LinkedIn posts, blog articles, opportunity emails, marketplace listings) by synthesizing CRM context (Sterling CRM), product knowledge, and GTM guidance — with human-in-the-loop approval before any content is published or written back to CRM.

**Tagline:** *Ship Content. Skip the Grind.*

---

## System Overview

### High-Level Architecture

```mermaid
graph LR
    User([👤 User])
    Frontend[🎨 Next.js Frontend]
    Backend[⚙️ FastAPI Backend]
    Data[(💾 Data Stores)]
    
    User -->|interacts| Frontend
    Frontend -->|API calls| Backend
    Backend -->|reads/writes| Data
    
    style User fill:#e1f5ff,stroke:#333
    style Frontend fill:#fff4e6,stroke:#333
    style Backend fill:#e8f5e9,stroke:#333
    style Data fill:#f3e5f5,stroke:#333
```

**Simple Flow:** User → Frontend UI → Backend API → Data Stores → Content Generated

---

### 1. Frontend Layer (Next.js)

```mermaid
graph TB
    subgraph Frontend["🎨 Frontend Pages"]
        Chat[💬 Chat<br/>Request content]
        Review[✅ Review<br/>Approve/Reject]
        Analytics[📊 Analytics<br/>Metrics dashboard]
        Tracking[📋 Tracking<br/>Content history]
    end
    
    API[⚙️ FastAPI Backend]
    
    Chat -->|POST /run| API
    Review -->|POST /resume| API
    Analytics -->|GET /analytics| API
    Tracking -->|GET /tracking| API
    
    style Chat fill:#e3f2fd,stroke:#1976d2,stroke-width:2px
    style Review fill:#fff3e0,stroke:#f57c00,stroke-width:2px
    style Analytics fill:#f3e5f5,stroke:#7b1fa2,stroke-width:2px
    style Tracking fill:#e8f5e9,stroke:#388e3c,stroke-width:2px
```

---

### 2. Backend Workflow (Simplified)

```mermaid
graph LR
    A[📝 Request] --> B[🔍 Research]
    B --> C[✍️ Draft]
    C --> D[👁️ Review Gate]
    D -->|approve| E[💾 Save]
    D -->|reject| C
    E --> F[✅ Done]
    
    style D fill:#ffe082,stroke:#f57f17,stroke-width:3px
```

**Key Steps:**
1. **Request** - User submits content request
2. **Research** - Gather context (CRM, docs, memory)
3. **Draft** - AI generates content
4. **Review Gate** - Human approves/rejects ⚠️
5. **Save** - Store approved content

---

### 3. Data Layer

```mermaid
graph TB
    subgraph Data["💾 Data Stores"]
        PG[(🐘 PostgreSQL<br/>Content & Tracking)]
        PC[(🔎 Pinecone<br/>Vector Search)]
        M0[(🧠 mem0<br/>Memory & Learning)]
        ST[(🏢 Sterling OMS<br/>CRM System)]
    end
    
    Backend[⚙️ Backend]
    
    Backend -->|save content| PG
    Backend -->|search docs| PC
    Backend -->|recall memory| M0
    Backend -->|read opportunities| ST
    
    style PG fill:#bbdefb,stroke:#1976d2
    style PC fill:#c8e6c9,stroke:#388e3c
    style M0 fill:#f8bbd0,stroke:#c2185b
    style ST fill:#fff9c4,stroke:#f57f00
```

**What Each Stores:**
- **PostgreSQL** - Content versions, campaigns, reviews (transactional data)
- **Pinecone** - Product docs, ICP profiles (semantic search)
- **mem0** - Approved examples, user preferences (learning)
- **Sterling** - Opportunities, deals, accounts (CRM source of truth)

---

### 4. Content Generation Flow

```mermaid
graph LR
    subgraph Channels["📢 Output Channels"]
        LI[💼 LinkedIn]
        EM[📧 Email]
        BL[📝 Blog]
        MP[🏪 Marketplace]
    end
    
    Agent[🤖 AI Agent]
    
    Agent -->|generates| LI
    Agent -->|generates| EM
    Agent -->|generates| BL
    Agent -->|generates| MP
    
    style Agent fill:#e1bee7,stroke:#7b1fa2,stroke-width:2px
    style LI fill:#e3f2fd,stroke:#1976d2
    style EM fill:#fff3e0,stroke:#f57c00
    style BL fill:#f3e5f5,stroke:#7b1fa2
    style MP fill:#e8f5e9,stroke:#388e3c
```

**Multi-Channel Support:**
- LinkedIn posts (campaign-based)
- Opportunity emails (CRM-driven)
- Blog articles (thought leadership)
- Marketplace listings (Azure/AWS/GCP)

---

### 5. Human-in-the-Loop Gates

```mermaid
graph TB
    Draft[✍️ Draft Generated]
    
    Gate1{👁️ Content<br/>Review Gate}
    
    Gate2{👁️ CRM Sync<br/>Gate}
    
    Save[💾 Save Content]
    CRM[🏢 Update CRM]
    Done[✅ Complete]
    
    Draft --> Gate1
    Gate1 -->|✅ approve| Save
    Gate1 -->|❌ reject| Draft
    Gate1 -->|🔄 regenerate| Draft
    
    Save -->|if email + confirm| Gate2
    Gate2 -->|✅ confirm| CRM
    Gate2 -->|❌ skip| Done
    CRM --> Done
    Save -->|if campaign| Done
    
    style Gate1 fill:#ffe082,stroke:#f57f17,stroke-width:3px
    style Gate2 fill:#ffe082,stroke:#f57f17,stroke-width:3px
```

**Two Safety Gates:**
1. **Content Review** - Human approves draft before saving
2. **CRM Sync** - Human confirms before writing to Sterling

**No autonomous actions** - Everything requires human approval ✅

---

### 6. Complete System (Text Diagram)

```
┌─────────────────────────────────────────────────────────────────┐
│                      👤 USER INTERFACE                          │
│  💬 Chat  │  ✅ Review  │  📊 Analytics  │  📋 Tracking         │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         │ HTTP/SSE
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│                    ⚙️  BACKEND (FastAPI)                        │
│                                                                   │
│   ┌─────────────── LangGraph Workflow ───────────────┐          │
│   │                                                    │          │
│   │  1️⃣  Collect Input                                │          │
│   │  2️⃣  Research (Pinecone + Sterling + mem0)       │          │
│   │  3️⃣  Build Brief (cached if seen before)         │          │
│   │  4️⃣  Draft Content (Deep Agents)                 │          │
│   │  5️⃣  Critic Check (linters)                      │          │
│   │  6️⃣  👁️  REVIEW GATE → User Approval ⚠️           │          │
│   │  7️⃣  Save to Database                            │          │
│   │  8️⃣  👁️  CRM SYNC GATE → User Confirms ⚠️         │          │
│   │  9️⃣  Update Sterling (if confirmed)              │          │
│   │                                                    │          │
│   └────────────────────────────────────────────────────┘          │
│                                                                   │
└───────┬───────────┬───────────┬───────────┬──────────────────────┘
        │           │           │           │
        ▼           ▼           ▼           ▼
   ┌────────┐  ┌────────┐  ┌────────┐  ┌─────────┐
   │   🐘   │  │   🔎   │  │   🧠   │  │   🏢    │
   │Postgres│  │Pinecone│  │  mem0  │  │Sterling │
   │Content │  │ Vector │  │ Memory │  │   CRM   │
   └────────┘  └────────┘  └────────┘  └─────────┘

                         │
                         ▼
              📢 GENERATED CONTENT
   ┌──────────┬──────────┬──────────┬──────────┐
   │💼LinkedIn│📧  Email │📝  Blog  │🏪Mktplace│
   └──────────┴──────────┴──────────┴──────────┘
```

---

## Core Capabilities

### 1. Multi-Channel Content Generation
- **LinkedIn Posts** - Campaign-based, persona-targeted social content
- **Blog Articles** - Long-form thought leadership content
- **Opportunity Emails** - CRM-driven, deal-specific outreach
- **Marketplace Listings** - Azure/AWS/GCP product descriptions

### 2. CRM Integration (Sterling OMS)
- **Read**: Fetch opportunity details via `getOpportunityDetails` and `getOpportunityList`
- **Enrich**: Pull order/quote data via `getOrderDetails` for solution context
- **Write**: Update opportunities via `manageOpportunity` with HITL confirmation
- **Deterministic Translation**: XML ↔ Pydantic models (NO LLM in CRM layer)

### 3. Intelligent Briefing & Caching
- **Research Phase**: Synthesizes product knowledge, ICP/GTM context, and CRM data
- **Brief Caching**: SHA256-based deduplication (7-day TTL) to avoid redundant research
  - Cache key: `(request + persona + channel + opportunity_id + campaign_id + sources)`
  - Saves ~2-3 LLM calls per cache hit
- **Brief Isolation**: Separate cache entries per opportunity to prevent context bleed

### 4. Human-in-the-Loop (HITL) Gates
- **Content Review Gate**: Approve, Reject, Regenerate, Refine before saving
- **CRM Sync Gate**: Explicit confirmation before writing to Sterling
- **No Auto-Publish**: Content never sent/published without human approval

### 5. Memory & Learning (mem0)
- **Session Memory**: Thread-scoped context (current opportunity, persona, channel)
- **Long-term Memory**: Workspace-scoped approved examples and preferences
- **PII Redaction**: Emails/phones stripped before storage
- **Graceful Degradation**: Falls back to no-op if mem0 unavailable

### 6. Content Lifecycle Management
- **Version Control**: Full version history per content asset
- **Status Tracking**: draft → in_review → approved/rejected
- **Dual Tracking**: Normalized links between content and campaigns/opportunities
- **Audit Trail**: All reviews recorded with decisions and timestamps

### 7. Enterprise UI Features
- **Analytics Dashboard**: Cache hit rate, approval rate, Sterling health, channel distribution
- **Toast Notifications**: Real-time feedback for user actions
- **Loading Skeletons**: Perceived performance during data fetches
- **Dark/Light Mode**: Accessible theme toggle with warm light palette
- **Download Options**: Export content as Markdown or HTML
- **Stop Generation**: Cancel mid-generation if needed

---

## Design Choices

### 1. Hybrid Orchestration: LangGraph + Deep Agents

**Problem**: Need deterministic workflow control + flexible LLM orchestration

**Solution**: 
- **LangGraph StateGraph** for outer workflow (tracking, Sterling I/O, approval gates)
- **Deep Agents** for creative tasks (research, drafting, critique)
- **Named nodes** for observability and debugging

**Why not pure Deep Agents?** Sterling translation, tracking resolution, and CRM sync must be deterministic, not LLM-driven.

**Why not pure LangGraph?** Content generation benefits from Deep Agents' planning + subagent delegation.

---

### 2. PostgreSQL for Transactional State Only

**What's in Postgres:**
- Content assets, versions, reviews
- Campaigns, opportunities, companies
- Sterling sync logs
- Workflow runs

**What's NOT in Postgres:**
- Session/working memory → **mem0**
- Long-term preferences → **mem0**
- Vector embeddings → **Pinecone**
- Thread execution state → **LangGraph MemorySaver**

**Why?** Clear separation: Postgres = durable transactions, mem0 = learning, Pinecone = semantic search, MemorySaver = execution state.

---

### 3. Deterministic Sterling Translation (No LLM)

**Problem**: CRM writeback errors are expensive and hard to debug

**Solution**: 
- **Read Translator**: XML → Pydantic (fixed mapping table)
- **Write Translator**: Pydantic → XML (fixed template)
- **Truncation**: Hard limits with sentence-safe fallback
- **Contract Tests**: Every mapping rule has a fixture-based test

**Why no LLM?** CRM writes must be auditable, reproducible, and never hallucinated.

---

### 4. Brief Caching with Isolation

**Problem**: Research phase is expensive (2-3 LLM calls + retrieval)

**Solution**:
- Cache key includes `opportunity_id` + `campaign_id` for isolation
- SHA256 hash prevents collisions
- 7-day TTL with hit count tracking
- Upsert logic replaces stale entries

**What we learned**: Initial implementation omitted `opportunity_id`, causing cache hits to return wrong company context. Fixed by adding full isolation.

---

### 5. Two HITL Gates (Not One)

**Content Review Gate:**
- User sees: draft, brief, sources, tracking associations
- Actions: Approve, Reject, Regenerate, Refine

**CRM Sync Gate:**
- User sees: manageOpportunity XML, field truncations, opportunity ID
- Actions: Confirm & Write, Don't Write

**Why two gates?** Approving content ≠ approving CRM write. User may want content without updating Sterling.

---

### 6. Channel-Specific Linters + Skills

**Linters** (deterministic validators):
- LinkedIn: length ≤ 3000 chars, 3-5 hashtags, single CTA
- Email: subject ≤ 78 chars, no spam triggers, clear CTA
- Blog: proper heading hierarchy, SEO metadata
- Marketplace: required fields (pricing, benefits, CTA)

**Skills** (LLM guidance):
- `SKILL.md` files with frontmatter metadata
- Channel-specific examples and constraints
- Loaded into Deep Agent context per channel

**Why both?** Linters catch hard errors fast; skills guide style/tone.

---

### 7. Tracking Resolution (Deterministic Rules + Threshold)

**Logic:**
1. If `opportunity_id` → derive `company_id` from Sterling
2. If `campaign_id` → standalone campaign
3. If `marketplace_id` → one-time listing (no campaign/opportunity)
4. Ambiguous → force user confirmation

**Output:**
- `lens`: campaign | opportunity | company | marketplace
- `confidence`: 0.0-1.0 (based on input completeness)
- `tracking`: normalized IDs + names + descriptions

**Why deterministic?** Mis-attributed content is worse than asking the user.

---

### 8. Guardrails (Hard Constraints)

- ❌ No auto-publish/send
- ❌ No LLM-authored XML
- ❌ No ambiguous save without tracking resolution
- ❌ No CRM write without confirmation
- ✅ Source allowlists (whitelisted GitHub/Drive only)
- ✅ Claim grounding required
- ✅ PII hygiene enforced

---

## Technology Stack

| Layer | Technology | Why? |
|-------|-----------|------|
| **Frontend** | Next.js 14 (App Router) | SSR, file-based routing, TypeScript |
| **Backend** | FastAPI | Async Python, auto-docs, SSE streaming |
| **Orchestration** | LangGraph + Deep Agents | Hybrid deterministic + LLM flexibility |
| **Database** | PostgreSQL (Azure Flexible) | ACID transactions, relational integrity |
| **Vector Store** | Pinecone | Managed, fast semantic search |
| **Memory** | mem0 | Session + long-term learning |
| **CRM** | Sterling OMS | InteropHttpServlet integration |
| **LLM** | Configurable per role | Router, researcher, writer, critic |
| **Observability** | LangSmith | Trace every node, token count, latency |
| **Package Manager** | uv (Python), npm (Node) | Fast, deterministic dependency resolution |

---

## Data Flow: Email Generation Example

```mermaid
sequenceDiagram
    participant User
    participant UI as Next.js UI
    participant API as FastAPI
    participant Graph as LangGraph
    participant Sterling as Sterling OMS
    participant Pinecone as Pinecone
    participant Mem0 as mem0
    participant DB as PostgreSQL
    participant DeepAgent as Deep Agents

    User->>UI: Request: "Follow-up email for OPP-MK-2025-005"
    UI->>API: POST /run (SSE stream)
    API->>Graph: Start workflow
    
    Graph->>Mem0: Recall session + long-term memory
    Mem0-->>Graph: Previous context + approved examples
    
    Graph->>Graph: resolve_tracking_scope → opportunity
    Graph->>Sterling: getOpportunityDetails(OPP-MK-2025-005)
    Sterling-->>Graph: Opportunity context (Michael Kors deal)
    
    Graph->>Sterling: getOrderDetails (enrich solution)
    Sterling-->>Graph: Order line items
    
    Graph->>Pinecone: Search product knowledge
    Pinecone-->>Graph: Relevant docs
    
    Graph->>Pinecone: Search ICP/GTM context
    Pinecone-->>Graph: Persona guidance
    
    Graph->>Graph: Check brief cache (MISS)
    Graph->>DeepAgent: build_brief
    DeepAgent-->>Graph: ContentBrief
    Graph->>DB: Save cached brief
    
    Graph->>DeepAgent: draft_content (email-writer)
    DeepAgent-->>Graph: Draft email
    
    Graph->>Graph: critic_check (linter)
    Graph-->>UI: SSE: interrupt (content review)
    
    UI->>User: Show draft + brief + sources
    User->>UI: Approve + Confirm CRM Sync
    
    UI->>API: POST /resume (approve)
    API->>Graph: Resume with decision
    
    Graph->>DB: Save approved version
    Graph->>Mem0: Record long-term (approved example)
    
    Graph->>Graph: prepare_crm_sync
    Graph-->>UI: SSE: interrupt (CRM sync confirm)
    
    UI->>User: Show manageOpportunity XML
    User->>UI: Confirm Write
    
    UI->>API: POST /resume (confirm)
    API->>Graph: Resume with confirm
    
    Graph->>Sterling: manageOpportunity (update notes)
    Sterling-->>Graph: Success
    
    Graph->>DB: Log sync event
    Graph->>Mem0: Record session summary
    Graph-->>UI: SSE: done
    
    UI->>User: Content approved ✅
```

---

## Key Learnings & Fixes

### 1. Sterling Case Sensitivity Bug
**Issue**: `Opportunity_id` (lowercase) returned wrong opportunity  
**Root Cause**: Sterling expects `OpportunityID` (capital ID)  
**Fix**: Updated XML template to match Sterling's exact case  

### 2. Brief Cache Cross-Contamination
**Issue**: Different opportunities shared cached briefs  
**Root Cause**: Cache key missing `opportunity_id` and `campaign_id`  
**Fix**: Added full isolation to cache key computation  

### 3. Rejected Content Not Saved
**Issue**: Rejected drafts disappeared (no audit trail)  
**Root Cause**: Graph routing skipped save node on reject  
**Fix**: Always route through `save_or_approve` regardless of decision  

### 4. Empty Draft Generation
**Issue**: Intermittent LLM failures produced empty drafts  
**Root Cause**: No validation on draft output  
**Fix**: Added validation in `draft_content` to fail fast with clear error  

---

## Observability

### LangSmith Tracing
Every graph run traces:
- Node execution (latency, tokens)
- Tool calls (retrieval, Sterling API)
- Subagent planning + task delegation
- Failure codes + retry attempts
- Cache hits/misses
- Truncation events

### Analytics Dashboard Metrics
- **Cache Performance**: Hit rate, time saved
- **Pipeline Stats**: Approval rate, status breakdown
- **Channel Distribution**: Content by channel
- **Sterling Health**: API success rate, avg latency
- **Top Personas**: Most-used personas

---

## Future Enhancements (Out of Scope for v1)

- [ ] Multi-language support
- [ ] A/B testing framework for content variants
- [ ] Scheduled content publishing
- [ ] Slack/Teams integration for approval workflows
- [ ] Custom brand voice training per workspace
- [ ] RAGAS evaluation framework for content quality
- [ ] Multi-modal content (images, videos)
- [ ] LinkedIn auto-posting (with approval)

---

## Security & Compliance

- ✅ **No Secrets in Code**: All credentials in `.env` (gitignored)
- ✅ **PII Redaction**: Email/phone stripped before mem0 storage
- ✅ **HITL Gates**: No autonomous actions
- ✅ **Audit Trail**: Full version history + review log
- ✅ **Source Allowlists**: Only whitelisted repos/drives
- ✅ **SQL Injection Protection**: SQLAlchemy ORM + parameterized queries
- ✅ **CORS**: Configured for production origins

---

## Getting Started

See [README.md](./README.md) for quickstart instructions.

For detailed implementation plan, see the plan file in `.claude/plans/`.

---

**Built with:** Python 3.12, FastAPI, LangGraph, Deep Agents, Next.js 14, PostgreSQL, Pinecone, mem0, Sterling OMS
