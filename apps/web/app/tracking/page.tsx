"use client";

import { useEffect, useState } from "react";

type ContentAsset = {
  id: string;
  channel: string;
  persona: string | null;
  status: string;
  created_at: string | null;
  tracking: {
    campaign_id?: string | null;
    company_id?: string | null;
    opportunity_id?: string | null;
    marketplace_id?: string | null;
  };
};

type CachedBrief = {
  id: string;
  cache_key: string;
  request: string;
  persona: string | null;
  channel: string;
  hit_count: number;
  created_at: string | null;
  last_hit_at: string | null;
};

type TrackingData = {
  workspace_id: string;
  content_assets: ContentAsset[];
  cached_briefs: CachedBrief[];
};

export default function TrackingPage() {
  const [data, setData] = useState<TrackingData | null>(null);
  const [filter, setFilter] = useState({ channel: "", status: "" });
  const [loading, setLoading] = useState(true);

  const fetchData = async () => {
    setLoading(true);
    const params = new URLSearchParams({ workspace_id: "default" });
    if (filter.channel) params.append("channel", filter.channel);
    if (filter.status) params.append("status", filter.status);

    const res = await fetch(`http://localhost:8000/tracking?${params}`);
    const json = await res.json();
    setData(json);
    setLoading(false);
  };

  useEffect(() => {
    fetchData();
  }, []);

  if (loading || !data) {
    return (
      <div style={{ padding: 24 }}>
        <h2>Content Tracking</h2>
        <p>Loading...</p>
      </div>
    );
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", height: "100%" }}>
      <div className="header" style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <span>Content Tracking</span>
        <button onClick={fetchData} style={{ fontSize: 12, padding: "6px 12px" }}>Refresh</button>
      </div>

      <div style={{ padding: "12px 18px", borderBottom: "1px solid var(--border)", display: "flex", gap: 12 }}>
        <select
          value={filter.channel}
          onChange={(e) => setFilter({ ...filter, channel: e.target.value })}
          style={{ fontSize: 12 }}
        >
          <option value="">All channels</option>
          <option value="linkedin">LinkedIn</option>
          <option value="email">Email</option>
          <option value="blog">Blog</option>
          <option value="marketplace">Marketplace</option>
        </select>
        <select
          value={filter.status}
          onChange={(e) => setFilter({ ...filter, status: e.target.value })}
          style={{ fontSize: 12 }}
        >
          <option value="">All statuses</option>
          <option value="draft">Draft</option>
          <option value="in_review">In review</option>
          <option value="approved">Approved</option>
          <option value="cancelled">Cancelled</option>
        </select>
      </div>

      <div className="scroll">
        <div className="card">
          <h3 style={{ margin: "0 0 12px", fontSize: 16 }}>Content Assets ({data.content_assets.length})</h3>
        {data.content_assets.length === 0 ? (
          <div className="kv" style={{ color: "var(--muted)" }}>
            No content assets yet.
          </div>
        ) : (
          <table style={{ width: "100%", borderCollapse: "collapse", marginTop: 12 }}>
            <thead>
              <tr style={{ borderBottom: "1px solid var(--border)" }}>
                <th style={{ textAlign: "left", padding: "8px 4px" }}>Channel</th>
                <th style={{ textAlign: "left", padding: "8px 4px" }}>Persona</th>
                <th style={{ textAlign: "left", padding: "8px 4px" }}>Status</th>
                <th style={{ textAlign: "left", padding: "8px 4px" }}>Tracking</th>
                <th style={{ textAlign: "left", padding: "8px 4px" }}>Created</th>
              </tr>
            </thead>
            <tbody>
              {data.content_assets.map((a) => (
                <tr key={a.id} style={{ borderBottom: "1px solid var(--border)" }}>
                  <td style={{ padding: "8px 4px" }}>
                    <span className="pill">{a.channel}</span>
                  </td>
                  <td style={{ padding: "8px 4px" }}>{a.persona || "—"}</td>
                  <td style={{ padding: "8px 4px" }}>
                    <span
                      className={
                        "pill " +
                        (a.status === "approved"
                          ? "good"
                          : a.status === "in_review"
                          ? "warn"
                          : "")
                      }
                    >
                      {a.status}
                    </span>
                  </td>
                  <td style={{ padding: "8px 4px", fontSize: "0.9em", color: "var(--muted)" }}>
                    {a.tracking.campaign_id && <>campaign={a.tracking.campaign_id} </>}
                    {a.tracking.company_id && <>company={a.tracking.company_id} </>}
                    {a.tracking.opportunity_id && <>opp={a.tracking.opportunity_id} </>}
                    {a.tracking.marketplace_id && <>marketplace={a.tracking.marketplace_id} </>}
                  </td>
                  <td style={{ padding: "8px 4px", fontSize: "0.9em", color: "var(--muted)" }}>
                    {a.created_at ? new Date(a.created_at).toLocaleString() : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        </div>

        <div className="card">
          <h3 style={{ margin: "0 0 12px", fontSize: 16 }}>Cached Briefs ({data.cached_briefs.length})</h3>
        <p style={{ fontSize: "0.9em", color: "var(--muted)", marginBottom: 12 }}>
          Briefs older than 7 days are ignored; hit_count tracks reuse.
        </p>
        {data.cached_briefs.length === 0 ? (
          <div className="kv" style={{ color: "var(--muted)" }}>
            No cached briefs yet.
          </div>
        ) : (
          <table style={{ width: "100%", borderCollapse: "collapse" }}>
            <thead>
              <tr style={{ borderBottom: "1px solid var(--border)" }}>
                <th style={{ textAlign: "left", padding: "8px 4px" }}>Request</th>
                <th style={{ textAlign: "left", padding: "8px 4px" }}>Persona</th>
                <th style={{ textAlign: "left", padding: "8px 4px" }}>Channel</th>
                <th style={{ textAlign: "right", padding: "8px 4px" }}>Hits</th>
                <th style={{ textAlign: "left", padding: "8px 4px" }}>Created</th>
                <th style={{ textAlign: "left", padding: "8px 4px" }}>Last hit</th>
              </tr>
            </thead>
            <tbody>
              {data.cached_briefs.map((b) => (
                <tr key={b.id} style={{ borderBottom: "1px solid var(--border)" }}>
                  <td style={{ padding: "8px 4px", maxWidth: 300 }}>
                    {b.request}
                    {b.request.length >= 100 && "…"}
                  </td>
                  <td style={{ padding: "8px 4px" }}>{b.persona || "—"}</td>
                  <td style={{ padding: "8px 4px" }}>
                    <span className="pill">{b.channel}</span>
                  </td>
                  <td style={{ padding: "8px 4px", textAlign: "right" }}>
                    <span className={b.hit_count > 0 ? "pill good" : ""}>{b.hit_count}</span>
                  </td>
                  <td style={{ padding: "8px 4px", fontSize: "0.9em", color: "var(--muted)" }}>
                    {b.created_at ? new Date(b.created_at).toLocaleString() : "—"}
                  </td>
                  <td style={{ padding: "8px 4px", fontSize: "0.9em", color: "var(--muted)" }}>
                    {b.last_hit_at ? new Date(b.last_hit_at).toLocaleString() : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        </div>
      </div>
    </div>
  );
}
