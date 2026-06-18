"use client";

import { useState } from "react";
import type { Decision } from "@/lib/api";

type Bundle = any;

export default function ReviewPanel({
  bundle,
  onDecision,
  busy,
}: {
  bundle: Bundle;
  onDecision: (d: Decision) => void;
  busy: boolean;
}) {
  const [message, setMessage] = useState("");
  const [confirmSync, setConfirmSync] = useState(false);

  if (!bundle) {
    return (
      <div className="card">
        <h4>Review</h4>
        <div className="kv" style={{ color: "var(--muted)" }}>
          No draft yet. Send a brief on the left to generate content.
        </div>
      </div>
    );
  }

  // Brief generation status
  if (bundle.kind === "brief_generating") {
    return (
      <div className="card">
        <h4>📝 Generating Research Brief</h4>
        <div className="kv" style={{ color: "var(--muted)" }}>
          Researcher is gathering context from product knowledge and GTM docs...
        </div>
        {bundle.cache_hit && (
          <div className="kv" style={{ color: "var(--good)", marginTop: 8 }}>
            ✓ Cache hit! Reusing previous research brief.
          </div>
        )}
      </div>
    );
  }

  // Brief ready
  if (bundle.kind === "brief_ready" && bundle.brief) {
    return (
      <div className="card">
        <h4>📝 Research Brief</h4>
        {bundle.brief.cache_hit && (
          <div className="pill good" style={{ marginBottom: 8 }}>
            Cached (reused)
          </div>
        )}
        <div className="kv">
          <b>Summary:</b> {bundle.brief.summary || "(no summary)"}
        </div>
        {bundle.brief.key_points && bundle.brief.key_points.length > 0 && (
          <div style={{ marginTop: 8 }}>
            <b style={{ fontSize: 12, color: "var(--muted)" }}>Key Points:</b>
            <ul style={{ fontSize: 13, marginTop: 4, paddingLeft: 20 }}>
              {bundle.brief.key_points.map((pt: string, i: number) => (
                <li key={i}>{pt}</li>
              ))}
            </ul>
          </div>
        )}
        {bundle.brief.sources && bundle.brief.sources.length > 0 && (
          <div className="source">
            <b>Sources:</b> {bundle.brief.sources.length} documents
          </div>
        )}
      </div>
    );
  }

  // CRM sync confirmation gate
  if (bundle.kind === "crm_sync_confirm") {
    const trunc = bundle.preview?.truncations || [];
    return (
      <div className="card">
        <h4>Confirm CRM writeback (Sterling)</h4>
        <div className="kv">
          <b>Opportunity:</b> {bundle.opportunity_id}
        </div>
        <p className="kv" style={{ color: "var(--warn)" }}>
          This will POST a <code>manageOpportunity</code> update to Sterling. Nothing is
          written until you approve.
        </p>
        {trunc.length > 0 && (
          <div className="kv">
            <b>Truncations:</b> {trunc.map((t: any) => `${t.field} ${t.original_length}→${t.truncated_length}`).join(", ")}
          </div>
        )}
        <h4 style={{ marginTop: 12 }}>manageOpportunity XML (deterministic)</h4>
        <pre>{bundle.preview?.xml}</pre>
        <div className="actions">
          <button className="good" disabled={busy} onClick={() => onDecision({ type: "approve" })}>
            Confirm &amp; write
          </button>
          <button className="ghost" disabled={busy} onClick={() => onDecision({ type: "reject" })}>
            Don&apos;t write
          </button>
        </div>
      </div>
    );
  }

  // Content review gate
  const draft = bundle.draft || {};
  const brief = bundle.brief || {};
  const tracking = bundle.tracking || {};
  const opp = bundle.opportunity_context;
  const sources = bundle.sources || [];
  const lint = bundle.lint_issues || [];

  const emit = (type: Decision["type"]) =>
    onDecision({ type, message: message || undefined, confirm_crm_sync: confirmSync });

  return (
    <div>
      <div className="card">
        <h4>Draft — {bundle.channel}</h4>
        {draft.subject && (
          <div className="kv" style={{ marginBottom: 6 }}>
            <b>Subject:</b> {draft.subject}
          </div>
        )}
        <pre>{draft.body}</pre>
      </div>

      <div className="card">
        <h4>Why this was generated (brief)</h4>
        {bundle.brief_cache_hit && (
          <div className="kv" style={{ color: "var(--accent)", marginBottom: 8 }}>
            <span className="pill good">✓ Cached brief</span> (reused from previous run, saved ~2-3 LLM calls)
          </div>
        )}
        {bundle.brief_cache_hit === false && (
          <div className="kv" style={{ color: "var(--muted)", marginBottom: 8 }}>
            <span className="pill">⟳ Fresh brief</span> (synthesized by researcher subagent)
          </div>
        )}
        <div className="kv"><b>Objective:</b> {brief.objective}</div>
        <div className="kv"><b>Persona:</b> {brief.persona || "—"}</div>
        <div className="kv"><b>Funnel stage:</b> {brief.funnel_stage || "—"}</div>
        {brief.key_messages && brief.key_messages.length > 0 && (
          <div className="kv" style={{ marginTop: 8 }}>
            <b>Key messages:</b>
            <ul style={{ margin: "4px 0", paddingLeft: 20 }}>
              {brief.key_messages.map((msg: string, idx: number) => (
                <li key={idx}>{msg}</li>
              ))}
            </ul>
          </div>
        )}
        {brief.channel_constraints && brief.channel_constraints.length > 0 && (
          <div className="kv" style={{ marginTop: 6 }}>
            <b>Channel constraints:</b> {brief.channel_constraints.join(", ")}
          </div>
        )}
      </div>

      <div className="card">
        <h4>Tracking</h4>
        <div className="kv">
          <span className={"pill " + (tracking.requires_confirmation ? "warn" : "good")}>
            {tracking.lens}
          </span>{" "}
          {tracking.campaign_id && <>campaign={tracking.campaign_id} </>}
          {tracking.company_id && <>company={tracking.company_id} </>}
          {tracking.opportunity_id && <>opportunity={tracking.opportunity_id} </>}
          {tracking.marketplace_id && <>marketplace={tracking.marketplace_id} </>}
        </div>
        {tracking.requires_confirmation && (
          <div className="kv" style={{ color: "var(--warn)", marginTop: 6 }}>
            Tracking is ambiguous — confirm or reassign before approving.
          </div>
        )}
      </div>

      {opp && (
        <div className="card">
          <h4>Opportunity context (Sterling)</h4>
          <div className="kv"><b>Pain:</b> {opp.deal?.painPoint || "—"}</div>
          <div className="kv"><b>Value prop:</b> {opp.deal?.valueProposition || "—"}</div>
          <div className="kv"><b>Next step:</b> {opp.outreach?.nextStep || "—"}</div>
          {opp.deal?.productModules?.length > 0 && (
            <div className="kv"><b>Modules:</b> {opp.deal.productModules.join(", ")}</div>
          )}
        </div>
      )}

      <div className="card">
        <h4>Sources</h4>
        {sources.length === 0 && <div className="kv" style={{ color: "var(--muted)" }}>No retrieved sources.</div>}
        {sources.map((s: any, i: number) => (
          <div className="source" key={i}>
            [{s.doc_id}] {s.title || ""} — <i>{s.tool}</i>
          </div>
        ))}
      </div>

      <div className="card">
        <h4>Checks</h4>
        {lint.length === 0 ? (
          <span className="pill good">linters pass</span>
        ) : (
          <ul>
            {lint.map((x: string, i: number) => (
              <li className="kv" key={i} style={{ color: "var(--warn)" }}>{x}</li>
            ))}
          </ul>
        )}
        {bundle.critic_review && <pre style={{ marginTop: 8 }}>{bundle.critic_review}</pre>}
      </div>

      <div className="card">
        <h4>Decision</h4>
        <textarea
          placeholder="Optional feedback for refine/regenerate…"
          value={message}
          onChange={(e) => setMessage(e.target.value)}
        />
        {bundle.channel === "email" && (
          <label className="kv" style={{ display: "block", margin: "8px 0" }}>
            <input
              type="checkbox"
              checked={confirmSync}
              onChange={(e) => setConfirmSync(e.target.checked)}
            />{" "}
            Also write this opportunity context back to Sterling (asks again to confirm)
          </label>
        )}
        <div className="actions">
          <button className="good" disabled={busy} onClick={() => emit("approve")}>Approve</button>
          <button className="ghost" disabled={busy} onClick={() => emit("refine")}>Refine</button>
          <button className="ghost" disabled={busy} onClick={() => emit("regenerate")}>Regenerate</button>
          <button className="bad" disabled={busy} onClick={() => emit("reject")}>Reject</button>
        </div>
      </div>
    </div>
  );
}
