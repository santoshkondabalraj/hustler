"use client";

import { useEffect, useState } from "react";
import { SkeletonList } from "@/components/Skeleton";

type Analytics = {
  workspace_id: string;
  period_days: number;
  cache: {
    total_briefs: number;
    total_hits: number;
    hit_rate_pct: number;
    time_saved_estimate: string;
  };
  pipeline: {
    total: number;
    approved: number;
    rejected: number;
    in_review: number;
    approval_rate_pct: number;
  };
  by_channel: Array<{ channel: string; count: number }>;
  sterling: {
    total_calls: number;
    errors: number;
    success_rate_pct: number;
    avg_latency_ms: number | null;
  };
  top_personas: Array<{ persona: string; count: number }>;
  workflow_runs: number;
};

export default function AnalyticsPage() {
  const [data, setData] = useState<Analytics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [days, setDays] = useState(30);

  const fetchAnalytics = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(`http://localhost:8000/analytics?workspace_id=default&days=${days}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const json = await res.json();
      setData(json);
    } catch (err: any) {
      setError(err.message || "Failed to load analytics");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAnalytics();
  }, [days]);

  return (
    <div style={{ display: "flex", flexDirection: "column", height: "100%" }}>
      <div className="header" style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <span>📊 Analytics Dashboard</span>
        <div style={{ display: "flex", gap: 12, alignItems: "center" }}>
          <select
            value={days}
            onChange={(e) => setDays(Number(e.target.value))}
            style={{ fontSize: 12 }}
          >
            <option value={7}>Last 7 days</option>
            <option value={30}>Last 30 days</option>
            <option value={90}>Last 90 days</option>
          </select>
          <button onClick={fetchAnalytics} style={{ fontSize: 12, padding: "6px 12px" }}>
            🔄 Refresh
          </button>
        </div>
      </div>

      <div className="scroll">
        {error ? (
          <div className="card">
            <p style={{ color: "var(--bad)" }}>Error: {error}</p>
            <button onClick={fetchAnalytics} style={{ marginTop: 8 }}>Retry</button>
          </div>
        ) : loading ? (
          <SkeletonList count={4} />
        ) : data ? (
          <>
            {/* Cache Performance */}
            <div className="card">
              <h3 style={{ margin: "0 0 16px", fontSize: 16 }}>⚡ Cache Performance</h3>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))", gap: 16 }}>
                <div>
                  <div style={{ fontSize: 28, fontWeight: 700, color: "var(--accent)" }}>
                    {data.cache.hit_rate_pct}%
                  </div>
                  <div style={{ fontSize: 12, color: "var(--muted)" }}>Cache Hit Rate</div>
                </div>
                <div>
                  <div style={{ fontSize: 28, fontWeight: 700, color: "var(--good)" }}>
                    {data.cache.total_hits}
                  </div>
                  <div style={{ fontSize: 12, color: "var(--muted)" }}>Cache Hits</div>
                </div>
                <div>
                  <div style={{ fontSize: 28, fontWeight: 700, color: "var(--text)" }}>
                    {data.cache.total_briefs}
                  </div>
                  <div style={{ fontSize: 12, color: "var(--muted)" }}>Cached Briefs</div>
                </div>
                <div>
                  <div style={{ fontSize: 28, fontWeight: 700, color: "var(--warn)" }}>
                    {data.cache.time_saved_estimate}
                  </div>
                  <div style={{ fontSize: 12, color: "var(--muted)" }}>Time Saved (est.)</div>
                </div>
              </div>
            </div>

            {/* Content Pipeline */}
            <div className="card">
              <h3 style={{ margin: "0 0 16px", fontSize: 16 }}>📈 Content Pipeline</h3>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(120px, 1fr))", gap: 16, marginBottom: 16 }}>
                <div>
                  <div style={{ fontSize: 24, fontWeight: 700 }}>{data.pipeline.total}</div>
                  <div style={{ fontSize: 12, color: "var(--muted)" }}>Total</div>
                </div>
                <div>
                  <div style={{ fontSize: 24, fontWeight: 700, color: "var(--good)" }}>
                    {data.pipeline.approved}
                  </div>
                  <div style={{ fontSize: 12, color: "var(--muted)" }}>Approved</div>
                </div>
                <div>
                  <div style={{ fontSize: 24, fontWeight: 700, color: "var(--bad)" }}>
                    {data.pipeline.rejected}
                  </div>
                  <div style={{ fontSize: 12, color: "var(--muted)" }}>Rejected</div>
                </div>
                <div>
                  <div style={{ fontSize: 24, fontWeight: 700, color: "var(--warn)" }}>
                    {data.pipeline.in_review}
                  </div>
                  <div style={{ fontSize: 12, color: "var(--muted)" }}>In Review</div>
                </div>
              </div>
              <div style={{ background: "var(--panel-2)", padding: 12, borderRadius: 6 }}>
                <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 4 }}>
                  <span style={{ fontSize: 12 }}>Approval Rate</span>
                  <span style={{ fontSize: 12, fontWeight: 600 }}>{data.pipeline.approval_rate_pct}%</span>
                </div>
                <div style={{ background: "var(--border)", height: 8, borderRadius: 4, overflow: "hidden" }}>
                  <div
                    style={{
                      background: "var(--good)",
                      height: "100%",
                      width: `${data.pipeline.approval_rate_pct}%`,
                      transition: "width 0.3s",
                    }}
                  />
                </div>
              </div>
            </div>

            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16 }}>
              {/* By Channel */}
              <div className="card">
                <h3 style={{ margin: "0 0 16px", fontSize: 16 }}>📺 By Channel</h3>
                {data.by_channel.length === 0 ? (
                  <p style={{ color: "var(--muted)", fontSize: 13 }}>No content yet</p>
                ) : (
                  <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                    {data.by_channel.map((item) => (
                      <div key={item.channel} style={{ display: "flex", justifyContent: "space-between", fontSize: 13 }}>
                        <span className="pill">{item.channel}</span>
                        <span style={{ fontWeight: 600 }}>{item.count}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Top Personas */}
              <div className="card">
                <h3 style={{ margin: "0 0 16px", fontSize: 16 }}>👥 Top Personas</h3>
                {data.top_personas.length === 0 ? (
                  <p style={{ color: "var(--muted)", fontSize: 13 }}>No content yet</p>
                ) : (
                  <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                    {data.top_personas.map((item, i) => (
                      <div key={i} style={{ display: "flex", justifyContent: "space-between", fontSize: 13 }}>
                        <span>{item.persona}</span>
                        <span style={{ fontWeight: 600, color: "var(--muted)" }}>{item.count}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>

            {/* Sterling Health */}
            <div className="card">
              <h3 style={{ margin: "0 0 16px", fontSize: 16 }}>🔌 Sterling CRM Health</h3>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))", gap: 16 }}>
                <div>
                  <div style={{ fontSize: 24, fontWeight: 700 }}>{data.sterling.total_calls}</div>
                  <div style={{ fontSize: 12, color: "var(--muted)" }}>Total Calls</div>
                </div>
                <div>
                  <div style={{ fontSize: 24, fontWeight: 700, color: data.sterling.success_rate_pct >= 95 ? "var(--good)" : "var(--warn)" }}>
                    {data.sterling.success_rate_pct}%
                  </div>
                  <div style={{ fontSize: 12, color: "var(--muted)" }}>Success Rate</div>
                </div>
                <div>
                  <div style={{ fontSize: 24, fontWeight: 700, color: data.sterling.errors > 0 ? "var(--bad)" : "var(--good)" }}>
                    {data.sterling.errors}
                  </div>
                  <div style={{ fontSize: 12, color: "var(--muted)" }}>Errors</div>
                </div>
                {data.sterling.avg_latency_ms && (
                  <div>
                    <div style={{ fontSize: 24, fontWeight: 700 }}>{data.sterling.avg_latency_ms}ms</div>
                    <div style={{ fontSize: 12, color: "var(--muted)" }}>Avg Latency</div>
                  </div>
                )}
              </div>
            </div>

            {/* System Stats */}
            <div className="card">
              <h3 style={{ margin: "0 0 16px", fontSize: 16 }}>⚙️ System Stats</h3>
              <div style={{ fontSize: 13 }}>
                <div style={{ marginBottom: 8 }}>
                  <span style={{ color: "var(--muted)" }}>Workflow Runs:</span>{" "}
                  <span style={{ fontWeight: 600 }}>{data.workflow_runs}</span>
                </div>
                <div>
                  <span style={{ color: "var(--muted)" }}>Period:</span>{" "}
                  <span style={{ fontWeight: 600 }}>Last {data.period_days} days</span>
                </div>
              </div>
            </div>
          </>
        ) : null}
      </div>
    </div>
  );
}
