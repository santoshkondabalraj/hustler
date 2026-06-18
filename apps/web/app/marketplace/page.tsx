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
    marketplace_id?: string | null;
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

export default function MarketplacePage() {
  const [assets, setAssets] = useState<ContentAsset[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState({ status: "", startDate: "", endDate: "" });
  const [selectedAsset, setSelectedAsset] = useState<ContentAsset | null>(null);

  const fetchAssets = async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams({
        workspace_id: "default",
        channel: "marketplace",
      });
      if (filter.status) params.append("status", filter.status);
      if (filter.startDate) params.append("start_date", new Date(filter.startDate).toISOString());
      if (filter.endDate) params.append("end_date", new Date(filter.endDate).toISOString());

      const res = await fetch(`http://localhost:8000/tracking?${params}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const json = await res.json();
      setAssets(json.content_assets || []);
    } catch (err: any) {
      setError(err.message || "Failed to load marketplace listings");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAssets();
  }, []);

  const groupedByMarketplace: Record<string, ContentAsset[]> = {};
  assets.forEach((a) => {
    const mid = a.tracking.marketplace_id || "unknown";
    if (!groupedByMarketplace[mid]) groupedByMarketplace[mid] = [];
    groupedByMarketplace[mid].push(a);
  });

  return (
    <div style={{ display: "flex", flexDirection: "column", height: "100%" }}>
      <div
        className="header"
        style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}
      >
        <span>🏪 Marketplace Listings</span>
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
        {error ? (
          <div className="card">
            <p style={{ color: "var(--bad)" }}>Error: {error}</p>
            <button onClick={fetchAssets} style={{ marginTop: 8 }}>Retry</button>
          </div>
        ) : loading ? (
          <div className="card">
            <p style={{ color: "var(--muted)" }}>Loading marketplace listings...</p>
          </div>
        ) : Object.keys(groupedByMarketplace).length === 0 ? (
          <div className="card">
            <p style={{ color: "var(--muted)" }}>
              No marketplace listings found. Go to Chat to generate marketplace content with a marketplace ID (azure/aws/gcp).
            </p>
          </div>
        ) : (
          Object.entries(groupedByMarketplace).map(([marketplaceId, items]) => (
            <div key={marketplaceId} className="card">
              <div style={{ marginBottom: 12 }}>
                <h3 style={{ margin: "0 0 4px", fontSize: 16, color: "var(--text)", textTransform: "uppercase" }}>
                  {marketplaceId === "azure" && "☁️ Azure Marketplace"}
                  {marketplaceId === "aws" && "☁️ AWS Marketplace"}
                  {marketplaceId === "gcp" && "☁️ GCP Marketplace"}
                  {!["azure", "aws", "gcp"].includes(marketplaceId) && `🏪 ${marketplaceId}`}
                </h3>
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
                        <span className="pill">marketplace</span>
                        <span>{asset.persona || "(no persona)"}</span>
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
          ))
        )}

        {/* Listing Viewer */}
        {selectedAsset && selectedAsset.latest_version && (
          <div className="card" style={{ position: "sticky", bottom: 0, background: "var(--bg)", border: "2px solid var(--accent)" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
              <h4 style={{ margin: 0 }}>🏪 Marketplace Listing</h4>
              <button onClick={() => setSelectedAsset(null)} style={{ fontSize: 12, padding: "4px 10px" }}>
                ✕ Close
              </button>
            </div>
            <div className="kv" style={{ marginBottom: 8 }}>
              <b>Marketplace:</b> {selectedAsset.tracking.marketplace_id?.toUpperCase()} · <b>Status:</b>{" "}
              {STATUS_CONFIG[selectedAsset.status as keyof typeof STATUS_CONFIG]?.label || selectedAsset.status}
            </div>
            <div>
              <b style={{ fontSize: 12, color: "var(--muted)" }}>Content (v{selectedAsset.latest_version.version_no}):</b>
              <pre style={{ marginTop: 8, whiteSpace: "pre-wrap", fontSize: 13, lineHeight: 1.5, maxHeight: "400px", overflow: "auto" }}>
                {selectedAsset.latest_version.body}
              </pre>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
