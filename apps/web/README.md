# Hustler Web (Frontend)

A modern, enterprise-ready Next.js (App Router) UI for **Hustler**. Features a LibreChat-styled chat interface to request content, a comprehensive review surface showing drafts + briefs + sources + tracking, and an analytics dashboard for executive visibility.

**Tech Stack:** Next.js 14, React, TypeScript, Server-Sent Events (SSE)

See [ARCHITECTURE.md](../../ARCHITECTURE.md) for system design and data flows.

---

## ⚡ Quickstart

```bash
# Install dependencies
npm install

# Configure environment
cp .env.local.example .env.local
# Edit .env.local:
#   NEXT_PUBLIC_API_URL=http://localhost:8000

# Start development server
npm run dev  # http://localhost:3000
```

**Backend Required:** The FastAPI backend must be running at `http://localhost:8000`:

```bash
cd ../../services/agent
uv run uvicorn hustler.api.app:app --reload --port 8000
```

---

## 🎨 Features

### 1. Chat Interface
- **Request content** via natural language
- **Select channel**: LinkedIn, Email, Blog, Marketplace
- **Specify tracking**: Campaign ID, Opportunity ID, Company ID, Marketplace ID
- **Real-time streaming**: See workflow progress as nodes execute
- **Stop generation**: Cancel mid-generation if needed

### 2. Review Surface (HITL Gates)
**Content Review Gate:**
- Draft (subject + body)
- Brief (objective, persona, funnel stage, key messages)
- Source citations
- Tracking associations (campaign/opportunity/company)
- Lint issues (if any)
- Actions: **Approve**, **Reject**, **Regenerate**, **Refine**

**CRM Sync Gate:**
- `manageOpportunity` XML preview
- Field truncations (if any)
- Opportunity ID + metadata
- Actions: **Confirm & Write**, **Don't Write**

### 3. Analytics Dashboard
- **Cache performance**: Hit rate, time saved, cache size
- **Pipeline stats**: Approval rate, status breakdown (draft/in_review/approved/rejected)
- **Channel distribution**: Content by channel
- **Sterling health**: API success rate, avg latency
- **Top personas**: Most-used personas
- **Period selector**: 7/30/90 days

### 4. Content Tracking
- **Campaign view**: Grouped by campaign with names + descriptions
- **Opportunity view**: Filtered by opportunity with deal context
- **Marketplace view**: Azure/AWS/GCP listings
- **Status filtering**: Draft, In Review, Approved, Rejected
- **Date range search**: Filter by creation date
- **Content viewer**: View full subject + body with version history
- **Download options**: Export as Markdown or HTML

### 5. Enterprise UI Polish
- **Toast notifications**: Real-time feedback for user actions (success/error/warning/info)
- **Loading skeletons**: Animated placeholders for perceived performance
- **Dark/Light mode**: Accessible theme toggle with warm light palette
- **Responsive design**: Mobile-friendly sidebar + content panels
- **Keyboard shortcuts**: Navigate efficiently

---

## 📁 Project Structure

```
apps/web/
├── app/                      # Next.js App Router pages
│   ├── page.tsx             # Chat interface (home)
│   ├── analytics/           # Analytics dashboard
│   ├── campaigns/           # Campaign content tracking
│   ├── opportunities/       # Opportunity content tracking
│   ├── marketplace/         # Marketplace listings
│   ├── briefs/              # Cached briefs viewer
│   ├── ingest/              # Document upload
│   └── layout.tsx           # Root layout (ToastProvider)
├── components/
│   ├── Sidebar.tsx          # Navigation + branding
│   ├── ReviewPanel.tsx      # HITL gates (content + CRM sync)
│   ├── Toast.tsx            # Toast notification system
│   ├── Skeleton.tsx         # Loading skeletons
│   └── ThemeToggle.tsx      # Dark/light mode toggle
├── lib/
│   ├── api.ts               # Typed FastAPI client (SSE streaming)
│   └── download.ts          # MD/HTML export utilities
└── globals.css              # Global styles + CSS custom properties
```

---

## 🔌 Backend Integration

### Server-Sent Events (SSE)
`lib/api.ts` streams events from `POST /run` and `POST /resume`:

**Event Types:**
- `node`: Workflow step completed (e.g., "draft_content", "critic_check")
- `interrupt`: HITL gate reached (content review or CRM sync)
- `done`: Run completed successfully
- `error`: Run failed with error message

**Example:**
```typescript
const response = await fetch(`${API_URL}/run`, {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(payload)
});

const reader = response.body.getReader();
const decoder = new TextDecoder();

while (true) {
  const { done, value } = await reader.read();
  if (done) break;
  
  const chunk = decoder.decode(value);
  const lines = chunk.split('\n');
  
  for (const line of lines) {
    if (line.startsWith('data: ')) {
      const event = JSON.parse(line.slice(6));
      
      if (event.kind === 'node') {
        console.log(`Node: ${event.name}`);
      } else if (event.kind === 'interrupt') {
        // Show review surface
        setReviewBundle(event.bundle);
      } else if (event.kind === 'done') {
        console.log('Run complete');
      }
    }
  }
}
```

### API Endpoints Used
| Endpoint | Usage |
|----------|-------|
| `POST /run` | Start content generation (SSE) |
| `POST /resume` | Resume with user decision (SSE) |
| `GET /review/{thread_id}` | Fetch review bundle |
| `GET /tracking` | List content assets |
| `GET /analytics` | Dashboard metrics |
| `POST /stop/{thread_id}` | Cancel generation |
| `POST /ingest` | Upload documents |

---

## 🎨 Theming

### Dark Mode (Default)
```css
:root {
  --bg: #0f1117;
  --panel: #171a23;
  --border: #2a2f3a;
  --text: #e6e8ee;
  --accent: #5b8cff;
  --good: #3fbf7f;
  --warn: #e0a93b;
}
```

### Light Mode
```css
[data-theme="light"] {
  --bg: #fafaf9;        /* Warm stone, not harsh white */
  --panel: #f5f5f4;
  --border: #d6d3d1;
  --text: #292524;
  --accent: #3b82f6;
  --good: #16a34a;
  --warn: #f59e0b;
}
```

**Why warm stone?** Pure white (#ffffff) is harsh on eyes during long sessions. The beige undertones (#fafaf9) are easier to read, inspired by Notion/Linear.

---

## 📦 Download Utilities

### Markdown Export
```typescript
downloadAsMarkdown(
  { subject: "...", body: "..." },
  "campaign_linkedin_post"
);
```

Generates:
```markdown
# Campaign LinkedIn Post

**Subject:** ...

---

...body...
```

### HTML Export
```typescript
downloadAsHTML(
  { subject: "...", body: "..." },
  "opportunity_email",
  { persona: "IT Leader", channel: "email", created: "2026-06-18" }
);
```

Generates styled HTML with metadata header.

---

## 🧪 Development

```bash
# Type checking
npm run type-check

# Linting
npm run lint

# Build for production
npm run build

# Start production server
npm run start
```

---

## 🎯 User Flows

### 1. Generate Campaign Content
1. Navigate to **Chat** (/)
2. Enter request: "LinkedIn post about our new Azure ATP feature"
3. Select channel: **LinkedIn**
4. Enter campaign ID: `CAMP-Q2-2026`
5. Click **Generate**
6. Watch streaming progress (nodes execute in real-time)
7. **HITL Gate**: Review draft + brief + sources
8. Click **Approve** → Content saved with status "approved"
9. Toast notification confirms success

### 2. Generate Opportunity Email
1. Navigate to **Chat** (/)
2. Enter request: "Follow-up email for stalled deal"
3. Select channel: **Email**
4. Enter opportunity ID: `OPP-MK-2025-005`
5. Click **Generate**
6. Agent fetches Sterling data → builds brief → drafts email
7. **HITL Gate 1**: Review draft
8. Check **Confirm CRM Sync** + Click **Approve**
9. **HITL Gate 2**: Review `manageOpportunity` XML
10. Click **Confirm & Write** → Sterling updated
11. Toast notification confirms CRM write success

### 3. View Analytics
1. Navigate to **Analytics** (/analytics)
2. Select period: **30 days**
3. View metrics:
   - Cache hit rate (e.g., 67% - saved 15 research calls)
   - Approval rate (e.g., 82%)
   - Sterling health (e.g., 98% success rate, 245ms avg latency)
   - Top personas (e.g., IT Leader - 12 uses)

### 4. Track Campaign Content
1. Navigate to **Campaigns** (/campaigns)
2. Filter by status: **Approved**
3. Click content card → Content viewer opens
4. View full subject + body (latest version)
5. Download as **Markdown** or **HTML**
6. Toast notification confirms download

---

## 🔒 Security

- ✅ **Environment variables**: API URL in `.env.local` (gitignored)
- ✅ **CORS**: Backend enforces allowed origins
- ✅ **No secrets in frontend**: All auth/credentials handled by backend
- ✅ **Input validation**: Form validation before API calls
- ✅ **XSS protection**: React automatically escapes user input

---

## 📚 Further Reading

- [ARCHITECTURE.md](../../ARCHITECTURE.md) - System design + data flows
- [Next.js Docs](https://nextjs.org/docs) - Framework documentation
- [SSE Guide](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events) - Server-Sent Events

---

**Questions?** See [ARCHITECTURE.md](../../ARCHITECTURE.md) or open an issue.
