"use client";

import { useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { NeonCard } from "@/components/NeonCard";

type Artifact = {
  id: string;
  type: string;
  created_at: string;
};

export function RunActionsClient({
  runId,
  artifacts,
}: {
  runId: string;
  artifacts: Artifact[];
}) {
  const router = useRouter();
  const [busyAI, setBusyAI] = useState(false);
  const [busyZip, setBusyZip] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const interpretation = useMemo(
    () => (artifacts ?? []).find((a) => a.type === "interpretation"),
    [artifacts]
  );

  async function generateInterpretation() {
    setErr(null);
    setMsg(null);
    setBusyAI(true);
    try {
      const res = await fetch("/api/ai/interpret-run", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ run_id: runId }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data?.error ?? "Failed to generate interpretation");

      const id = data?.interpretation_artifact?.id;
      setMsg("Interpretation generated.");
      if (id) router.push(`/artifacts/${encodeURIComponent(id)}`);
      else window.location.reload();
    } catch (e: any) {
      setErr(e?.message ?? "Failed");
    } finally {
      setBusyAI(false);
    }
  }

  async function downloadZip() {
    setErr(null);
    setMsg(null);
    setBusyZip(true);
    try {
      const res = await fetch("/api/runs/download-zip", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ run_id: runId }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data?.error ?? "Failed to prepare download");

      const signedUrl = data?.signedUrl || data?.signedURL || data?.url;
      if (!signedUrl) throw new Error("Signed URL missing");
      window.open(signedUrl, "_blank", "noreferrer");
    } catch (e: any) {
      setErr(e?.message ?? "Failed");
    } finally {
      setBusyZip(false);
    }
  }

  return (
    <NeonCard title="Next actions">
      <div className="grid gap-3">
        <button
          onClick={generateInterpretation}
          disabled={busyAI}
          className="rounded-xl border border-white/10 bg-white/10 px-4 py-2 text-sm hover:bg-white/15 disabled:opacity-50"
        >
          {busyAI ? "Generating interpretation…" : interpretation ? "Regenerate interpretation" : "Generate interpretation"}
        </button>

        <button
          onClick={downloadZip}
          disabled={busyZip}
          className="rounded-xl border border-white/10 bg-white/5 px-4 py-2 text-sm hover:bg-white/10 disabled:opacity-50"
        >
          {busyZip ? "Preparing zip…" : "Download all results (ZIP)"}
        </button>

        {msg ? <div className="text-xs text-emerald-300/80">{msg}</div> : null}
        {err ? <div className="text-xs text-red-300/80">{err}</div> : null}

        <div className="text-xs text-white/60">
          Interpretation is saved as a Storage-backed artifact. ZIP bundles all artifacts for this run.
        </div>
      </div>
    </NeonCard>
  );
}
