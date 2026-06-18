// Typed client for the Hustler FastAPI backend, including SSE stream parsing.

const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export type SSEEvent = { event: string; data: any };

export type RunPayload = {
  request: string;
  channel: "linkedin" | "blog" | "email" | "marketplace";
  thread_id: string;
  workspace_id?: string;
  persona?: string | null;
  campaign_id?: string | null;
  company_id?: string | null;
  opportunity_id?: string | null;
  marketplace_id?: string | null;
  enterprise_code?: string | null;
};

export type Decision = {
  type: "approve" | "reject" | "regenerate" | "refine";
  message?: string;
  confirm_crm_sync?: boolean;
};

// Parse an SSE byte stream, invoking onEvent for each {event,data} record.
async function consumeSSE(resp: Response, onEvent: (e: SSEEvent) => void) {
  if (!resp.body) return;
  const reader = resp.body.getReader();
  const decoder = new TextDecoder();
  let buf = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buf += decoder.decode(value, { stream: true }).replace(/\r\n/g, "\n");
    const records = buf.split("\n\n");
    buf = records.pop() || "";
    for (const rec of records) {
      let ev = "message";
      const dataLines: string[] = [];
      for (const line of rec.split("\n")) {
        if (line.startsWith("event:")) ev = line.slice(6).trim();
        else if (line.startsWith("data:")) dataLines.push(line.slice(5).trim());
      }
      if (dataLines.length) {
        let data: any = dataLines.join("\n");
        try {
          data = JSON.parse(data);
        } catch {
          /* keep string */
        }
        onEvent({ event: ev, data });
      }
    }
  }
}

export async function runStream(payload: RunPayload, onEvent: (e: SSEEvent) => void) {
  const resp = await fetch(`${API}/run`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  await consumeSSE(resp, onEvent);
}

export async function resumeStream(
  thread_id: string,
  decision: Decision,
  onEvent: (e: SSEEvent) => void,
) {
  const resp = await fetch(`${API}/resume`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ thread_id, decision }),
  });
  await consumeSSE(resp, onEvent);
}

export async function getReview(thread_id: string) {
  const resp = await fetch(`${API}/review/${thread_id}`);
  return resp.json();
}

export async function getPipeline(owner_user_id: string) {
  const resp = await fetch(`${API}/pipeline?owner_user_id=${encodeURIComponent(owner_user_id)}`);
  return resp.json();
}

export type Corpus = "product_knowledge" | "icp_and_gtm";

export type IngestResult = {
  corpus: Corpus;
  total_chunks: number;
  results: { filename: string; chunks?: number; error?: string; skipped?: boolean; reason?: string }[];
};

export async function getIngestStatus() {
  const resp = await fetch(`${API}/ingest/status`);
  return resp.json() as Promise<{ available: boolean; index: string; corpora: string[] }>;
}

export async function ingestFiles(corpus: Corpus, files: FileList | File[]): Promise<IngestResult> {
  const form = new FormData();
  form.append("corpus", corpus);
  for (const f of Array.from(files)) form.append("files", f, f.name);
  const resp = await fetch(`${API}/ingest`, { method: "POST", body: form });
  if (!resp.ok) {
    const err = await resp.json().catch(() => ({ error: resp.statusText }));
    throw new Error(err.error || `Upload failed (${resp.status})`);
  }
  return resp.json();
}
