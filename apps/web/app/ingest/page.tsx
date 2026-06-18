"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { getIngestStatus, ingestFiles, type Corpus, type IngestResult } from "@/lib/api";

type CardProps = {
  title: string;
  corpus: Corpus;
  accept: string;
  hint: string;
  disabled: boolean;
};

function UploadCard({ title, corpus, accept, hint, disabled }: CardProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [files, setFiles] = useState<File[]>([]);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<IngestResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function onUpload() {
    if (!files.length || busy) return;
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      setResult(await ingestFiles(corpus, files));
      setFiles([]);
      if (inputRef.current) inputRef.current.value = "";
    } catch (e: any) {
      setError(e?.message || String(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="card">
      <h4>{title}</h4>
      <div className="kv" style={{ color: "var(--muted)", marginBottom: 10 }}>{hint}</div>
      <div className="row">
        <input
          ref={inputRef}
          type="file"
          accept={accept}
          multiple
          disabled={disabled}
          onChange={(e) => setFiles(Array.from(e.target.files || []))}
        />
        <button onClick={onUpload} disabled={disabled || busy || !files.length}>
          {busy ? "Ingesting…" : `Ingest ${files.length || ""} file${files.length === 1 ? "" : "s"}`}
        </button>
      </div>
      <div className="kv" style={{ marginTop: 6 }}>
        Target corpus: <span className="pill">{corpus}</span>
      </div>

      {error && <div className="kv" style={{ color: "var(--bad)", marginTop: 10 }}>Error: {error}</div>}

      {result && (
        <div style={{ marginTop: 12 }}>
          <div className="kv">
            <b>Ingested:</b> {result.total_chunks} chunks
          </div>
          {result.results.map((r, i) => (
            <div className="source" key={i}>
              {r.filename} —{" "}
              {r.error ? (
                <span style={{ color: "var(--bad)" }}>{r.error}</span>
              ) : r.skipped ? (
                <span className="pill warn">skipped ({r.reason || "unchanged"})</span>
              ) : (
                <span className="pill good">{r.chunks} chunks</span>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export default function IngestPage() {
  const [status, setStatus] = useState<{ available: boolean; index: string } | null>(null);

  useEffect(() => {
    getIngestStatus().then(setStatus).catch(() => setStatus(null));
  }, []);

  const unavailable = status ? !status.available : false;

  return (
    <div style={{ display: "flex", flexDirection: "column", height: "100%" }}>
      <div className="header">
        <span>Knowledge Ingestion</span>
      </div>
      <div className="scroll" style={{ maxWidth: 760 }}>
        {status && (
          <div className="card">
            <h4>Vector store</h4>
            <div className="kv">
              Status:{" "}
              {status.available ? (
                <span className="pill good">connected</span>
              ) : (
                <span className="pill warn">not configured</span>
              )}{" "}
              {status.index && <>· index <code>{status.index}</code></>}
            </div>
            {unavailable && (
              <div className="kv" style={{ color: "var(--warn)", marginTop: 6 }}>
                Set <code>PINECONE_API_KEY</code> (and an embedding key) in the backend
                <code> .env</code> to enable ingestion.
              </div>
            )}
          </div>
        )}

        <UploadCard
          title="Product knowledge (Plantrix docs)"
          corpus="product_knowledge"
          accept=".md,text/markdown"
          hint="Upload Markdown (.md) product docs. Split into heading-aware chunks and embedded into the product-knowledge corpus used by search_product_knowledge."
          disabled={unavailable}
        />

        <UploadCard
          title="ICP & GTM context"
          corpus="icp_and_gtm"
          accept=".csv,text/csv"
          hint="Upload ICP/persona CSV files. Each row becomes one record (title from a persona/name/segment column) in the ICP/GTM corpus used by search_icp_and_gtm_context."
          disabled={unavailable}
        />
      </div>
    </div>
  );
}
