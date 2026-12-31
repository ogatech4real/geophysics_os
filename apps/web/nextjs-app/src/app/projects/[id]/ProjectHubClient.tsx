"use client";

import { useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { supabaseBrowser } from "@/lib/supabase/browser";
import { NeonCard } from "@/components/NeonCard";
import { ERT_OBSERVATION_PACKAGE_FORMAT } from "@/lib/ert-observation-package";

type Method = "ert" | "seismic" | "magnetics" | "gpr" | "gravity";

function workflowFor(method: Method) {
  // map method → workflow plugin (placeholder naming)
  if (method === "ert") return "ert_qc";
  if (method === "seismic") return "seismic_qc";
  if (method === "magnetics") return "mag_qc";
  if (method === "gpr") return "gpr_qc";
  return "grav_qc"; // FIX: Changed from "gravity_qc" to match worker registry
}

export function ProjectHubClient({ projectId }: { projectId: string }) {
  const router = useRouter();
  const supabase = supabaseBrowser();

  const [method, setMethod] = useState<Method>("ert");
  const [format, setFormat] = useState<string>("auto-detect");
  const [file, setFile] = useState<File | null>(null);

  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const workflow_name = useMemo(() => workflowFor(method), [method]);

  async function run() {
    setErr(null);
    setMsg(null);

    if (!file) {
      setErr("Please select a dataset file to upload.");
      return;
    }

    if (format === ERT_OBSERVATION_PACKAGE_FORMAT && !file.name.toLowerCase().endsWith(".json")) {
      setErr("Select an ERT observation package JSON file.");
      return;
    }
    const contentType = format === ERT_OBSERVATION_PACKAGE_FORMAT
      ? "application/json" : file.type || "application/octet-stream";

    setBusy(true);
    try {
      // 1) Upload raw dataset to Storage (private bucket with RLS policy)
      const { data: auth } = await supabase.auth.getUser();
      const uid = auth?.user?.id;
      if (!uid) throw new Error("Not authenticated.");

      const bucket = "datasets-raw";
      const datasetPath = `${uid}/${projectId}/${Date.now()}-${file.name}`;

      const up = await supabase.storage.from(bucket).upload(datasetPath, file, {
        upsert: false,
        contentType,
      });
      if (up.error) throw new Error(up.error.message);

      const raw_uri = `supabase://${bucket}/${datasetPath}`;

      // 2) Register dataset in DB
      const dsRes = await fetch("/api/datasets", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          project_id: projectId,
          method,
          format,
          raw_uri,
          metadata: {
            filename: file.name,
            size_bytes: file.size,
            content_type: contentType,
            bucket,
            path: datasetPath,
          },
        }),
      });

      const ds = await dsRes.json().catch(() => ({}));
      if (!dsRes.ok) throw new Error(ds?.error ?? "Failed to register dataset");

      // 3) Create run (internal job queue), user sees "Run Analysis"
      const runRes = await fetch("/api/runs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          project_id: projectId,
          workflow_name,
          dataset_id: ds.id,
          config: {
            dataset_id: ds.id,
            method,
            format,
            raw_uri,
          },
        }),
      });

      const runData = await runRes.json().catch(() => ({}));
      if (!runRes.ok) throw new Error(runData?.error ?? "Failed to start run");

      const runId = runData?.run?.id;
      if (!runId) throw new Error("Run id missing");

      setMsg("Run started. Redirecting to results…");
      router.push(`/runs/${runId}`);
    } catch (e: any) {
      setErr(e?.message ?? "Failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="grid gap-6 md:grid-cols-2">
      <NeonCard title="Upload dataset">
        <div className="grid gap-3 text-sm text-white/70">
          <div>
            <label className="text-xs text-white/60">Method</label>
            <select
              className="mt-1 w-full rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-sm text-white/90 focus:border-white/20 focus:outline-none [&>option]:bg-gray-900 [&>option]:text-white"
              value={method}
              onChange={(e) => setMethod(e.target.value as Method)}
              style={{ colorScheme: 'dark' }}
            >
              <option value="ert" className="bg-gray-900 text-white">ERT / IP</option>
              <option value="seismic" disabled className="bg-gray-900 text-white">Seismic — pending integration</option>
              <option value="magnetics" disabled className="bg-gray-900 text-white">Magnetics — pending integration</option>
              <option value="gpr" disabled className="bg-gray-900 text-white">GPR — pending integration</option>
              <option value="gravity" disabled className="bg-gray-900 text-white">Gravity — pending integration</option>
            </select>
          </div>

          <div>
            <label className="text-xs text-white/60">Format</label>
            <input
              className="mt-1 w-full rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-sm text-white/90 placeholder:text-white/40 focus:border-white/20 focus:outline-none"
              value={format}
              onChange={(e) => setFormat(e.target.value)}
              list="dataset-format-options"
              placeholder="auto-detect / syscal / observation package"
            />
            <datalist id="dataset-format-options">
              <option value="auto-detect" />
              <option value="csv" />
              <option value="syscal" />
              <option value={ERT_OBSERVATION_PACKAGE_FORMAT} />
            </datalist>
            <button type="button" className="mt-2 text-xs text-cyan-300 underline"
              onClick={() => setFormat(ERT_OBSERVATION_PACKAGE_FORMAT)}>
              Use explicit ERT observation package (JSON)
            </button>
            {format === ERT_OBSERVATION_PACKAGE_FORMAT && (
              <p className="mt-2 text-xs leading-relaxed">
                Requires explicit coordinates, ABMN, units, uncertainty and acquisition references.
                Admission checks the package only; field inversion remains disabled.
                {" "}<a className="text-cyan-300 underline" href="/examples/ert-observation-package-v1.json" download>
                  Download synthetic example
                </a>.
              </p>
            )}
          </div>

          <div>
            <label className="text-xs text-white/60">Dataset file</label>
            <input
              type="file"
              className="mt-1 w-full rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-sm"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            />
          </div>
        </div>
      </NeonCard>

      <NeonCard title="Run analysis">
        <div className="text-sm text-white/70">
          Workflow selected: <span className="font-mono text-xs">{workflow_name}</span>
        </div>

        <button
          onClick={run}
          disabled={busy || !file}
          className="mt-4 w-full rounded-xl border border-white/10 bg-white/10 px-4 py-2 text-sm hover:bg-white/15 disabled:opacity-50"
        >
          {busy ? "Running…" : "Run Analysis"}
        </button>

        {msg ? <div className="mt-3 text-xs text-emerald-300/80">{msg}</div> : null}
        {err ? <div className="mt-3 text-xs text-red-300/80">{err}</div> : null}

        <div className="mt-4 text-xs text-white/60">
          Results will be stored as artifacts and visible in the run results view.
        </div>
      </NeonCard>
    </div>
  );
}
