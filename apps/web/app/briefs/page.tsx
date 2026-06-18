"use client";

import { useEffect, useState } from "react";

type CachedBrief = {
  id: string;
  workspace_id: string;
  request: string;
  persona: string | null;
  channel: string;
  brief: {
    summary?: string;
    key_points?: string[];
  };
  sources: Array<{ doc_id: string; title?: string }>;
  hit_count: number;
  created_at: string;
  last_hit_at: string | null;
};

export default function BriefsPage() {
  const [briefs, setBriefs] = useState<CachedBrief[]>([]);
  const [loading, setLoading] = useState(true);

  const fetchBriefs = async () => {
    setLoading(true);
    const res = await fetch("http://localhost:8000/briefs?workspace_id=default");
    const json = await res.json();
    setBriefs(json.briefs || []);
    setLoading(false);
  };

  useEffect(() => {
    fetchBriefs();
  }, []);

  return (
    <div style={{ display: "flex", flexDirection: "column", height: "100%" }}>
      <div
        className="header"
        style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}
      >
        <span>Cached Research Briefs</span>
        <button onClick={fetchBriefs} style={{ fontSize: 12, padding: "6px 12px" }}>
          Refresh
        </button>
      </div>

      <div className="scroll">
        {loading ? (
          <div className="card">
            <p style={{ color: "var(--muted)" }}>Loading cached briefs...</p>
          </div>
        ) : briefs.length === 0 ? (
          <div className="card">
            <p style={{ color: "var(--muted)" }}>
              No cached briefs yet. Generate content in Chat — briefs are cached for 7 days and
              reused for similar requests.
            </p>
          </div>
        ) : (
          briefs.map((brief) => (
            <div key={brief.id} className="card">
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "flex-start",
                  marginBottom: 12,
                }}
              >
                <div style={{ flex: 1 }}>
                  <h4 style={{ margin: "0 0 4px", fontSize: 14, color: "var(--text)" }}>
                    {brief.request}
                  </h4>
                  <div style={{ display: "flex", gap: 8, fontSize: 11, color: "var(--muted)" }}>
                    <span className="pill">{brief.channel}</span>
                    {brief.persona && <span>{brief.persona}</span>}
                  </div>
                </div>
                <div style={{ textAlign: "right", fontSize: 11, color: "var(--muted)" }}>
                  <div>
                    <span className="pill good">{brief.hit_count} reuses</span>
                  </div>
                  <div style={{ marginTop: 4 }}>
                    {new Date(brief.created_at).toLocaleDateString()}
                  </div>
                </div>
              </div>

              {brief.brief.summary && (
                <div style={{ fontSize: 13, color: "var(--text)", marginBottom: 8 }}>
                  {brief.brief.summary}
                </div>
              )}

              {brief.brief.key_points && brief.brief.key_points.length > 0 && (
                <div style={{ fontSize: 12, color: "var(--muted)" }}>
                  <strong>Key points:</strong>
                  <ul style={{ marginTop: 4, paddingLeft: 20 }}>
                    {brief.brief.key_points.slice(0, 3).map((point, i) => (
                      <li key={i}>{point}</li>
                    ))}
                    {brief.brief.key_points.length > 3 && (
                      <li>+ {brief.brief.key_points.length - 3} more</li>
                    )}
                  </ul>
                </div>
              )}

              <div
                style={{
                  marginTop: 8,
                  paddingTop: 8,
                  borderTop: "1px solid var(--border)",
                  fontSize: 11,
                  color: "var(--muted)",
                }}
              >
                <strong>Sources:</strong> {brief.sources.length} documents
                {brief.last_hit_at && (
                  <span style={{ marginLeft: 12 }}>
                    Last reused: {new Date(brief.last_hit_at).toLocaleDateString()}
                  </span>
                )}
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
