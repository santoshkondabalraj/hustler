# Hustler Architecture

**Hustler** is a SaaS GTM content agent that drafts persona-targeted, campaign-ready content (LinkedIn posts, blog articles, opportunity emails, marketplace listings) by synthesizing CRM context (Sterling CRM), product knowledge, and GTM guidance — with human-in-the-loop approval before any content is published or written back to CRM.

**Tagline:** *Ship Content. Skip the Grind.*

---

## System Overview

```mermaid
graph TB
    subgraph "Frontend - Next.js"
        UI[Chat Interface]
        Review[Review Surface]
        Analytics[Analytics Dashboard]
        Tracking[Content Tracking]
        Marketplace[Marketplace Viewer]
    end

    subgraph "Backend - FastAPI + LangGraph"
        API[FastAPI Endpoints]
        Graph[LangGraph Workflow]
        
        subgraph "Graph Nodes"
            Input[collect_inputs]
            Resolve[resolve_tracking_scope]
            Sterling[read_opportunity_context]
            Enrich[enrich_solution_scope]
            Retrieve[retrieve_context]
            Brief[build_brief]
            Draft[draft_content]
            Critic[critic_check]
            ReviewGate[present_for_review]
            Save[save_or_approve]
            CRMPrep[prepare_crm_sync]
            CRMGate[write_opportunity_context]
            Update[update_tracking_state]
        end
    end

    subgraph "Deep Agents (LangChain)"
        Orchestrator[Orchestrator Agent]
        Researcher[Researcher Subagent]
        Writers[Channel Writers]
        CriticAgent[Critic Subagent]
    end

    subgraph "Data Layer"
        Postgres[(PostgreSQL<br/>Transactional State)]
        Pinecone[(Pinecone<br/>Vector Store)]
        Mem0[(mem0<br/>Memory Service)]
        SterlingOMS[Sterling OMS<br/>InteropHttpServlet]
    end

    subgraph "Content Channels"
        LinkedIn[LinkedIn Post]
        Email[Opportunity Email]
        Blog[Blog Article]
        MarketplaceListing[Marketplace Listing]
    end

    UI --> API
    Review --> API
    Analytics --> API
    Tracking --> API
    Marketplace --> API
    
    API --> Graph
    Graph --> Input
    Input --> Resolve
    Resolve -->|email channel| Sterling
    Resolve -->|campaign channels| Retrieve
    Sterling --> Enrich
    Enrich --> Retrieve
    Retrieve --> Brief
    Brief --> Draft
    Draft --> Critic
    Critic --> ReviewGate
    ReviewGate -->|HITL Gate| Review
    Review -->|approve/reject/regenerate| Save
    Save -->|email + approved + confirm| CRMPrep
    CRMPrep --> CRMGate
    CRMGate -->|HITL Gate| Review
    Review -->|confirm| Update
    Save -->|campaign| Update
    
    Draft --> Orchestrator
    Orchestrator --> Researcher
    Orchestrator --> Writers
    Orchestrator --> CriticAgent
    
    Researcher --> Pinecone
    Brief --> Pinecone
    Input --> Mem0
    Save --> Mem0
    Update --> Mem0
    
    Sterling --> SterlingOMS
    CRMGate --> SterlingOMS
    
    Input --> Postgres
    Save --> Postgres
    Update --> Postgres
    
    Writers -->|output| LinkedIn
    Writers -->|output| Email
    Writers -->|output| Blog
    Writers -->|output| MarketplaceListing

    style ReviewGate fill:#e0a93b,stroke:#333,stroke-width:3px
    style CRMGate fill:#e0a93b,stroke:#333,stroke-width:3px
    style Postgres fill:#5b8cff,stroke:#333
    style Pinecone fill:#5b8cff,stroke:#333
    style Mem0 fill:#5b8cff,stroke:#333
    style SterlingOMS fill:#3fbf7f,stroke:#333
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
