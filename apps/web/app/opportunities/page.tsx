"use client";

import { useEffect, useState } from "react";

type ContentAsset = {
  id: string;
  channel: string;
  persona: string | null;
  status: string;
  created_at: string | null;
  updated_at: string | null;
  tracking: {
    opportunity_id?: string | null;
    opportunity_name?: string | null;
    company_id?: string | null;
  };
  latest_version?: {
    subject?: string | null;
    body: string;
    version_no: number;
    is_approved: boolean;
  } | null;
};

const STATUS_CONFIG = {
  draft: { icon: "📝", color: "var(--muted)", label: "Draft" },
  in_review: { icon: "👁️", color: "var(--warn)", label: "In Review" },
  approved: { icon: "✅", color: "var(--good)", label: "Approved" },
  rejected: { icon: "❌", color: "var(--bad)", label: "Rejected" },
  cancelled: { icon: "🚫", color: "var(--muted)", label: "Cancelled" },
};

export default function OpportunitiesPage() {
  const [assets, setAssets] = useState<ContentAsset[]>([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState({ status: "", startDate: "", endDate: "" });
  const [selectedAsset, setSelectedAsset] = useState<ContentAsset | null>(null);

  const fetchAssets = async () => {
    setLoading(true);
    const params = new URLSearchParams({
      workspace_id: "default",
      channel: "email",
    });
    if (filter.status) params.append("status", filter.status);
    if (filter.startDate) params.append("start_date", new Date(filter.startDate).toISOString());
    if (filter.endDate) params.append("end_date", new Date(filter.endDate).toISOString());

    const res = await fetch(`http://localhost:8000/tracking?${params}`);
    const json = await res.json();
    setAssets(json.content_assets || []);
    setLoading(false);
  };

  useEffect(() => {
    fetchAssets();
  }, []);

  const opportunities = assets.filter((a) => a.tracking.opportunity_id);
  const groupedByOpp: Record<string, ContentAsset[]> = {};
  opportunities.forEach((a) => {
    const oid = a.tracking.opportunity_id!;
    if (!groupedByOpp[oid]) groupedByOpp[oid] = [];
    groupedByOpp[oid].push(a);
  });

  return (
    <div style={{ display: "flex", flexDirection: "column", height: "100%" }}>
      <div
        className="header"
        style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}
      >
        <span>🎯 Email Campaigns by Opportunity</span>
        <button onClick={fetchAssets} style={{ fontSize: 12, padding: "6px 12px" }}>
          🔄 Refresh
        </button>
      </div>

      <div style={{ padding: "12px 18px", borderBottom: "1px solid var(--border)", display: "flex", gap: 12, flexWrap: "wrap" }}>
        <select
          value={filter.status}
          onChange={(e) => setFilter({ ...filter, status: e.target.value })}
          style={{ fontSize: 12 }}
        >
          <option value="">All statuses</option>
          <option value="draft">Draft</option>
          <option value="in_review">In review</option>
          <option value="approved">Approved</option>
          <option value="rejected">Rejected</option>
        </select>
        <input
          type="date"
          placeholder="Start date"
          value={filter.startDate}
          onChange={(e) => setFilter({ ...filter, startDate: e.target.value })}
          style={{ fontSize: 12 }}
        />
        <input
          type="date"
          placeholder="End date"
          value={filter.endDate}
          onChange={(e) => setFilter({ ...filter, endDate: e.target.value })}
          style={{ fontSize: 12 }}
        />
        <button onClick={fetchAssets} style={{ fontSize: 12, padding: "6px 12px" }}>
          Apply Filters
        </button>
      </div>

      <div className="scroll">
        {loading ? (
          <div className="card">
            <p style={{ color: "var(--muted)" }}>Loading opportunities...</p>
          </div>
        ) : Object.keys(groupedByOpp).length === 0 ? (
          <div className="card">
            <p style={{ color: "var(--muted)" }}>
              No opportunity-linked emails found. Go to Chat to generate email content with an opportunity_id.
            </p>
          </div>
        ) : (
          Object.entries(groupedByOpp).map(([oppId, items]) => {
            const firstItem = items[0];
            return (
              <div key={oppId} className="card">
                <div style={{ marginBottom: 12 }}>
                  <h3 style={{ margin: "0 0 4px", fontSize: 16, color: "var(--text)" }}>
                    {oppId}
                  </h3>
                  {firstItem.tracking.opportunity_name && (
                    <div style={{ fontSize: 14, color: "var(--text)" }}>
                      {firstItem.tracking.opportunity_name}
                    </div>
                  )}
                </div>
                <div style={{ display: "grid", gap: 8 }}>
                  {items.map((asset) => {
                    const statusConfig = STATUS_CONFIG[asset.status as keyof typeof STATUS_CONFIG] || STATUS_CONFIG.draft;
                    return (
                      <div
                        key={asset.id}
                        style={{
                          display: "flex",
                          justifyContent: "space-between",
                          padding: "10px 12px",
                          background: "var(--panel-2)",
                          borderRadius: 6,
                          fontSize: 13,
                          cursor: "pointer",
                          border: selectedAsset?.id === asset.id ? "2px solid var(--accent)" : "1px solid var(--border)",
                        }}
                        onClick={() => setSelectedAsset(asset)}
                      >
                        <div style={{ display: "flex", gap: 12, alignItems: "center", flex: 1 }}>
                          <span className="pill">email</span>
                          <span>{asset.persona || "(no persona)"}</span>
                          {asset.latest_version?.subject && (
                            <span style={{ fontSize: 11, color: "var(--muted)", fontStyle: "italic" }}>
                              "{asset.latest_version.subject.substring(0, 50)}..."
                            </span>
                          )}
                        </div>
                        <div style={{ display: "flex", gap: 12, alignItems: "center" }}>
                          <span style={{ color: statusConfig.color, fontSize: 16 }}>
                            {statusConfig.icon}
                          </span>
                          <span style={{ color: statusConfig.color, fontSize: 12, fontWeight: 600 }}>
                            {statusConfig.label}
                          </span>
                          <span style={{ color: "var(--muted)", fontSize: 11 }}>
                            {asset.created_at
                              ? new Date(asset.created_at).toLocaleString()
                              : ""}
                          </span>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            );
          })
        )}

        {/* Email Viewer */}
        {selectedAsset && (
          <div className="card" style={{ position: "sticky", bottom: 0, background: "var(--bg)", border: "2px solid var(--accent)" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
              <h4 style={{ margin: 0 }}>📧 Email Viewer</h4>
              <button onClick={() => setSelectedAsset(null)} style={{ fontSize: 12, padding: "4px 10px" }}>
                ✕ Close
              </button>
            </div>
            <div className="kv" style={{ marginBottom: 8 }}>
              <b>Opportunity:</b> {selectedAsset.tracking.opportunity_id} · <b>Status:</b>{" "}
              {STATUS_CONFIG[selectedAsset.status as keyof typeof STATUS_CONFIG]?.label || selectedAsset.status}
            </div>
            {selectedAsset.latest_version ? (
              <>
                {selectedAsset.latest_version.subject && (
                  <div style={{ marginBottom: 8 }}>
                    <b style={{ fontSize: 12, color: "var(--muted)" }}>Subject:</b>
                    <div style={{ fontSize: 14, marginTop: 4, fontWeight: 600 }}>{selectedAsset.latest_version.subject}</div>
                  </div>
                )}
                <div>
                  <b style={{ fontSize: 12, color: "var(--muted)" }}>Body (v{selectedAsset.latest_version.version_no}):</b>
                  <pre style={{ marginTop: 8, whiteSpace: "pre-wrap", fontSize: 13, lineHeight: 1.5 }}>
                    {selectedAsset.latest_version.body}
                  </pre>
                </div>
              </>
            ) : (
              <div style={{ color: "var(--muted)" }}>No email version available</div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
