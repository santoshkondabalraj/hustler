"use client";

import Link from "next/link";
import { useRef, useState } from "react";
import ReviewPanel from "@/components/ReviewPanel";
import { runStream, resumeStream, type Decision, type RunPayload, type SSEEvent } from "@/lib/api";

type LogItem = { kind: "user" | "node" | "info"; text: string };

const CHANNELS: RunPayload["channel"][] = ["linkedin", "blog", "email", "marketplace"];

export default function Page() {
  const [channel, setChannel] = useState<RunPayload["channel"]>("linkedin");
  const [request, setRequest] = useState("");
  const [persona, setPersona] = useState("");
  const [campaign, setCampaign] = useState("");
  const [opportunity, setOpportunity] = useState("");
  const [marketplace, setMarketplace] = useState("");
  const [log, setLog] = useState<LogItem[]>([]);
  const [bundle, setBundle] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const threadId = useRef<string>("");

  const pushLog = (item: LogItem) => setLog((l) => [...l, item]);

  const handleEvent = (e: SSEEvent) => {
    if (e.event === "stopped") {
      pushLog({ kind: "info", text: "⚠️ Generation stopped by user" });
      setBusy(false);
      return;
    }
    if (e.event === "node") {
      pushLog({ kind: "node", text: `· ${e.data.node}` });

      // Show brief generation status
      if (e.data.node === "build_brief") {
        setBundle({ kind: "brief_generating" });
      }

      // Show brief once ready
      if (e.data.node === "draft_content" && e.data.state?.brief) {
        setBundle({
          kind: "brief_ready",
          brief: {
            ...e.data.state.brief,
            cache_hit: e.data.state.brief_cache_hit,
          },
        });
      }
    } else if (e.event === "interrupt") {
      setBundle(e.data);
      pushLog({ kind: "info", text: "Paused for your review." });
    } else if (e.event === "done") {
      setBundle(null);
      const v = e.data || {};
      pushLog({
        kind: "info",
        text: `Done — ${v.approved ? "approved" : "finished"}${
          v.crm_sync_status ? `, CRM: ${v.crm_sync_status}` : ""
        }.`,
      });
    }
  };

  async function onSend() {
    if (!request.trim() || busy) return;
    threadId.current = crypto.randomUUID();
    setBundle(null);
    pushLog({ kind: "user", text: `[${channel}] ${request}` });
    setBusy(true);
    try {
      const payload: RunPayload = {
        request,
        channel,
        thread_id: threadId.current,
        persona: persona || null,
        campaign_id: campaign || null,
        opportunity_id: opportunity || null,
        marketplace_id: marketplace || null,
      };
      await runStream(payload, handleEvent);
    } catch (err: any) {
      pushLog({ kind: "info", text: `Error: ${err?.message || err}` });
    } finally {
      setBusy(false);
    }
  }

  async function onDecision(d: Decision) {
    setBusy(true);
    setBundle(null);
    pushLog({ kind: "info", text: `Decision: ${d.type}${d.confirm_crm_sync ? " (+CRM sync)" : ""}` });
    try {
      await resumeStream(threadId.current, d, handleEvent);
    } catch (err: any) {
      pushLog({ kind: "info", text: `Error: ${err?.message || err}` });
    } finally {
      setBusy(false);
    }
  }

  async function onStop() {
    if (!threadId.current) return;
    try {
      const resp = await fetch(`http://localhost:8000/stop/${threadId.current}`, {
        method: "POST",
      });
      if (resp.ok) {
        pushLog({ kind: "info", text: "⏹️ Stopping generation..." });
      }
    } catch (err: any) {
      pushLog({ kind: "info", text: `Stop failed: ${err?.message || err}` });
    }
  }

  return (
    <div className="app">
      {/* Left: chat */}
      <div className="col">
        <div className="header">
          <span>Generate Content</span>
        </div>
        <div className="scroll">
          {log.length === 0 && (
            <div className="bubble">
              Ask me to draft campaign content. Pick a channel, add tracking context
              (campaign / opportunity / marketplace), and describe the brief.
            </div>
          )}
          {log.map((item, i) =>
            item.kind === "node" ? (
              <div className="node" key={i}>{item.text}</div>
            ) : (
              <div className={"bubble " + (item.kind === "user" ? "user" : "")} key={i}>
                {item.text}
              </div>
            ),
          )}
        </div>
        <div className="composer">
          <div className="row">
            <select value={channel} onChange={(e) => setChannel(e.target.value as any)}>
              {CHANNELS.map((c) => (
                <option key={c} value={c}>{c}</option>
              ))}
            </select>
            <input placeholder="persona" value={persona} onChange={(e) => setPersona(e.target.value)} />
            {(channel === "linkedin" || channel === "blog") && (
              <input placeholder="campaign id" value={campaign} onChange={(e) => setCampaign(e.target.value)} />
            )}
            {channel === "email" && (
              <input placeholder="opportunity id" value={opportunity} onChange={(e) => setOpportunity(e.target.value)} />
            )}
            {channel === "marketplace" && (
              <input placeholder="marketplace (azure/aws/gcp)" value={marketplace} onChange={(e) => setMarketplace(e.target.value)} />
            )}
          </div>
          <textarea
            placeholder="Describe the campaign brief…"
            value={request}
            onChange={(e) => setRequest(e.target.value)}
          />
          <div className="row">
            <button onClick={onSend} disabled={busy || !request.trim()}>
              {busy ? "Working…" : "Generate"}
            </button>
            {busy && (
              <button onClick={onStop} className="bad">
                ⏹️ Stop
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Right: review surface */}
      <div className="col">
        <div className="header">Review</div>
        <div className="scroll">
          <ReviewPanel bundle={bundle} onDecision={onDecision} busy={busy} />
        </div>
      </div>
    </div>
  );
}
