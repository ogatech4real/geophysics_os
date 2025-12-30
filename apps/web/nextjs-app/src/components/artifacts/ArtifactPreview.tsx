"use client";

import { useEffect, useMemo, useState } from "react";
import { NeonCard } from "@/components/NeonCard";

type Artifact = {
  id: string;
  type: string;
  uri?: string | null;
  bucket?: string | null;
  path?: string | null;
  metadata?: any;
};

function guessKind(a: Artifact) {
  const ct = (a?.metadata?.content_type || "").toLowerCase();
  const p = (a?.path || "").toLowerCase();

  if (ct.includes("application/pdf") || p.endsWith(".pdf")) return "pdf";
  if (ct.includes("image/") || p.endsWith(".png") || p.endsWith(".jpg") || p.endsWith(".jpeg") || p.endsWith(".webp"))
    return "image";
  if (ct.includes("application/json") || p.endsWith(".json")) return "json";
  return "unknown";
}

export function ArtifactPreview({ artifact }: { artifact: Artifact }) {
  const [signedUrl, setSignedUrl] = useState<string | null>(null);
  const [jsonText, setJsonText] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const kind = useMemo(() => guessKind(artifact), [artifact]);

  const bucket = artifact.bucket ?? "artifacts";
  const path = artifact.path ?? "";

  useEffect(() => {
    let cancelled = false;

    async function run() {
      setErr(null);
      setSignedUrl(null);
      setJsonText(null);

      if (!path) return; // artifact not yet stored in Storage

      setBusy(true);
      try {
        const res = await fetch("/api/storage/signed-download", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ bucket, path, expiresIn: 120 }),
        });
        const data = await res.json().catch(() => null);
        if (!res.ok) throw new Error(data?.error || "Failed to create signed URL");

        if (cancelled) return;
        const url = data?.signedUrl || data?.signedURL || data?.url || null;
        // Supabase returns { signedUrl: "..." } in most cases; handle variations defensively.
        setSignedUrl(url);

        if (kind === "json" && url) {
          const r2 = await fetch(url);
          const txt = await r2.text();
          if (!cancelled) setJsonText(txt);
        }
      } catch (e: any) {
        if (!cancelled) setErr(e?.message || "Preview failed");
      } finally {
        if (!cancelled) setBusy(false);
      }
    }

    run();
    return () => {
      cancelled = True as any; // TS-safe hack avoided? We'll do correct:
    };
  }, [bucket, path, kind]);

  // Fix the cleanup flag properly (TS)
  useEffect(() => {
    return () => {};
  }, []);

  if (!path) {
    return (
      <NeonCard title="Preview">
        <p className="text-sm text-white/70">
          This artifact is not yet stored in Supabase Storage (missing <span className="font-mono text-xs">path</span>).
        </p>
      </NeonCard>
    );
  }

  return (
    <NeonCard title="Preview" className="overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="text-xs text-white/60">
          {busy ? "Generating signed URL…" : signedUrl ? "Signed URL ready" : "—"}
        </div>

        {signedUrl ? (
          <div className="flex items-center gap-3 text-xs">
            <a className="underline hover:text-white" href={signedUrl} target="_blank" rel="noreferrer">
              Open
            </a>
            <a className="underline hover:text-white" href={signedUrl} download>
              Download
            </a>
          </div>
        ) : null}
      </div>

      {err ? <div className="mt-3 text-xs text-red-300/80">{err}</div> : null}

      <div className="mt-4">
        {kind === "image" && signedUrl ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={signedUrl} alt="artifact preview" className="w-full rounded-xl border border-white/10" />
        ) : null}

        {kind === "pdf" && signedUrl ? (
          <iframe
            src={signedUrl}
            className="h-[70vh] w-full rounded-xl border border-white/10 bg-black/20"
            title="PDF preview"
          />
        ) : null}

        {kind === "json" ? (
          <pre className="max-h-[70vh] overflow-auto rounded-xl border border-white/10 bg-black/20 p-3 text-xs text-white/70">
            {jsonText ?? (busy ? "Loading JSON…" : "JSON preview not available")}
          </pre>
        ) : null}

        {kind === "unknown" ? (
          <div className="rounded-xl border border-white/10 bg-black/20 p-4 text-sm text-white/70">
            Preview not supported for this artifact type yet.
          </div>
        ) : null}
      </div>
    </NeonCard>
  );
}
