"use client";

import { useEffect, useState } from "react";
import { useToast } from "@/components/Toast";
import { SkeletonList } from "@/components/Skeleton";
import { downloadAsMarkdown, downloadAsHTML } from "@/lib/download";

type ContentAsset = {
  id: string;
  channel: string;
  persona: string | null;
  status: string;
  created_at: string | null;
  updated_at: string | null;
  tracking: {
    campaign_id?: string | null;
    campaign_name?: string | null;
    campaign_description?: string | null;
    opportunity_id?: string | null;
    opportunity_name?: string | null;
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

export default function CampaignsPage() {
  const [assets, setAssets] = useState<ContentAsset[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState({ channel: "", status: "", startDate: "", endDate: "" });
  const [selectedAsset, setSelectedAsset] = useState<ContentAsset | null>(null);
  const { showToast } = useToast();

  const fetchAssets = async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams({ workspace_id: "default" });
      if (filter.channel) params.append("channel", filter.channel);
      if (filter.status) params.append("status", filter.status);
      if (filter.startDate) params.append("start_date", new Date(filter.startDate).toISOString());
      if (filter.endDate) params.append("end_date", new Date(filter.endDate).toISOString());

      const res = await fetch(`http://localhost:8000/tracking?${params}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const json = await res.json();
      setAssets(json.content_assets || []);
    } catch (err: any) {
      setError(err.message || "Failed to load campaigns");
      console.error("Fetch error:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAssets();
  }, []);

  const campaigns = assets.filter((a) => a.tracking.campaign_id);
  const groupedByCampaign: Record<string, ContentAsset[]> = {};
  campaigns.forEach((a) => {
    const cid = a.tracking.campaign_id!;
    if (!groupedByCampaign[cid]) groupedByCampaign[cid] = [];
    groupedByCampaign[cid].push(a);
  });

  return (
    <div style={{ display: "flex", flexDirection: "column", height: "100%" }}>
      <div className="header" style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <span>📊 Campaign Content Tracking</span>
        <button onClick={fetchAssets} style={{ fontSize: 12, padding: "6px 12px" }}>
          🔄 Refresh
        </button>
      </div>

      <div style={{ padding: "12px 18px", borderBottom: "1px solid var(--border)", display: "flex", gap: 12, flexWrap: "wrap" }}>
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
          <SkeletonList count={3} />
        ) : Object.keys(groupedByCampaign).length === 0 ? (
          <div className="card">
            <p style={{ color: "var(--muted)" }}>
              No campaign content found. Fetched {assets.length} assets, {campaigns.length} with campaign_id.
              <br />
              Go to Chat to generate LinkedIn or Blog content with a campaign_id.
            </p>
          </div>
        ) : (
          Object.entries(groupedByCampaign).map(([campaignId, items]) => {
            const firstItem = items[0];
            return (
              <div key={campaignId} className="card">
                <div style={{ marginBottom: 12 }}>
                  <h3 style={{ margin: "0 0 4px", fontSize: 16, color: "var(--text)" }}>
                    {campaignId}
                  </h3>
                  {firstItem.tracking.campaign_name && (
                    <div style={{ fontSize: 14, color: "var(--text)", marginBottom: 4 }}>
                      {firstItem.tracking.campaign_name}
                    </div>
                  )}
                  {firstItem.tracking.campaign_description && (
                    <div style={{ fontSize: 12, color: "var(--muted)" }}>
                      {firstItem.tracking.campaign_description}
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
                          <span className="pill">{asset.channel}</span>
                          <span>{asset.persona || "(no persona)"}</span>
                          {asset.tracking.opportunity_id && (
                            <span style={{ fontSize: 11, color: "var(--muted)" }}>
                              🎯 {asset.tracking.opportunity_name || asset.tracking.opportunity_id}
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

        {/* Content Viewer */}
        {selectedAsset && (
          <div className="card" style={{ position: "sticky", bottom: 0, background: "var(--bg)", border: "2px solid var(--accent)" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
              <h4 style={{ margin: 0 }}>📄 Content Viewer</h4>
              <div style={{ display: "flex", gap: 8 }}>
                {selectedAsset.latest_version && (
                  <>
                    <button
                      onClick={() => {
                        downloadAsMarkdown(
                          {
                            subject: selectedAsset.latest_version?.subject || undefined,
                            body: selectedAsset.latest_version!.body,
                          },
                          `${selectedAsset.tracking.campaign_id || selectedAsset.id}_${selectedAsset.channel}`
                        );
                        showToast("Downloaded as Markdown", "success");
                      }}
                      style={{ fontSize: 12, padding: "4px 10px" }}
                      className="ghost"
                    >
                      ⬇️ MD
                    </button>
                    <button
                      onClick={() => {
                        downloadAsHTML(
                          {
                            subject: selectedAsset.latest_version?.subject || undefined,
                            body: selectedAsset.latest_version!.body,
                          },
                          `${selectedAsset.tracking.campaign_id || selectedAsset.id}_${selectedAsset.channel}`,
                          {
                            persona: selectedAsset.persona || undefined,
                            channel: selectedAsset.channel,
                            created: selectedAsset.created_at || undefined,
                          }
                        );
                        showToast("Downloaded as HTML", "success");
                      }}
                      style={{ fontSize: 12, padding: "4px 10px" }}
                      className="ghost"
                    >
                      ⬇️ HTML
                    </button>
                  </>
                )}
                <button onClick={() => setSelectedAsset(null)} style={{ fontSize: 12, padding: "4px 10px" }}>
                  ✕ Close
                </button>
              </div>
            </div>
            <div className="kv" style={{ marginBottom: 8 }}>
              <b>Channel:</b> {selectedAsset.channel} · <b>Status:</b>{" "}
              {STATUS_CONFIG[selectedAsset.status as keyof typeof STATUS_CONFIG]?.label || selectedAsset.status}
            </div>
            {selectedAsset.latest_version ? (
              <>
                {selectedAsset.latest_version.subject && (
                  <div style={{ marginBottom: 8 }}>
                    <b style={{ fontSize: 12, color: "var(--muted)" }}>Subject:</b>
                    <div style={{ fontSize: 14, marginTop: 4 }}>{selectedAsset.latest_version.subject}</div>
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
              <div style={{ color: "var(--muted)" }}>No content version available</div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
