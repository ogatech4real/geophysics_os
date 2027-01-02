"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { supabaseBrowser } from "@/lib/supabase/browser";
import { validateStoragePath } from "@/lib/storage/validate-path";
import { NeonCard } from "@/components/NeonCard";
import { ERT_OBSERVATION_PACKAGE_FORMAT, ERT_QC_WORKFLOW, ERT_INPUT_FORMATS,
  isSupportedErtInput, isSupportedInputSize } from "@/lib/workflows/registry";

export function ProjectHubClient({ projectId, executionEnabled }: { projectId: string; executionEnabled: boolean }) {
  const router = useRouter();
  const supabase = supabaseBrowser();

  const method = "ert";
  const [format, setFormat] = useState<string>("auto-detect");
  const [file, setFile] = useState<File | null>(null);

  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const workflow_name = ERT_QC_WORKFLOW;

  async function run() {
    setErr(null);
    setMsg(null);

    if (!file) {
      setErr("Please select a dataset file to upload.");
      return;
    }

    if (!isSupportedErtInput(method, format, file.name) || !isSupportedInputSize(file.size)) {
      setErr("Choose a supported CSV or native observation JSON file, 1 byte to 20 MiB.");
      return;
    }
    const contentType = format === ERT_OBSERVATION_PACKAGE_FORMAT
      ? "application/json" : "text/csv";

    setBusy(true);
    try {
      setMsg("Uploading source file…");
      // 1) Upload raw dataset to Storage (private bucket with RLS policy)
      const { data: auth } = await supabase.auth.getUser();
      const uid = auth?.user?.id;
      if (!uid) throw new Error("Not authenticated.");

      const bucket = "datasets-raw";
      const datasetPath = `${uid}/${projectId}/${Date.now()}-${file.name}`;

      const validatedPath = validateStoragePath(datasetPath, uid);
      if (!validatedPath.valid) throw new Error(validatedPath.error ?? "Invalid upload filename");
      const up = await supabase.storage.from(bucket).upload(datasetPath, file, {
        upsert: false,
        contentType,
      });
      if (up.error) throw new Error(up.error.message);

      const raw_uri = `supabase://${bucket}/${datasetPath}`;

      // 2) Register dataset in DB
      setMsg("Verifying and registering the input snapshot…");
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

      if (!executionEnabled) {
        setMsg("Dataset verified and registered. Processing is not enabled; no run was queued.");
        setFile(null);
        return;
      }

      // 3) Create run (internal job queue), user sees "Run ERT QC"
      setMsg("Input registered. Queuing the ERT QC run…");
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

      setMsg("Run queued. Opening execution status…");
      router.push(`/runs/${runId}`);
    } catch (e: any) {
      setMsg(null);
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
            <p className="mt-1 text-white/90">DC ERT — quality control</p>
            <p className="mt-1 text-xs">Other methods and inversion are research-only and cannot be queued.</p>
          </div>

          <div>
            <label htmlFor="ert-format" className="text-xs text-white/60">Format</label>
            <select
              id="ert-format" disabled={busy}
              className="mt-1 w-full rounded-xl border border-white/10 bg-gray-900 px-3 py-2"
              value={format}
              onChange={(e) => { setFormat(e.target.value); setFile(null); }}
            >
              {ERT_INPUT_FORMATS.map(value => <option key={value} value={value}>{value}</option>)}
            </select>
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
            <label htmlFor="ert-file" className="text-xs text-white/60">Dataset file</label>
            <input
              key={format}
              id="ert-file" disabled={busy}
              type="file"
              accept={format === ERT_OBSERVATION_PACKAGE_FORMAT ? ".json" : ".csv"}
              className="mt-1 w-full rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-sm"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            />
          </div>
        </div>
      </NeonCard>

      <NeonCard title={executionEnabled ? "Run analysis" : "Register dataset"}>
        <div className="text-sm text-white/70">
          {executionEnabled ? <>Workflow selected: <span className="font-mono text-xs">{workflow_name}</span></> : "Processing is not enabled. Registration verifies the input only."}
        </div>

        <button
          onClick={run}
          disabled={busy || !file}
          className="mt-4 w-full rounded-xl border border-white/10 bg-white/10 px-4 py-2 text-sm hover:bg-white/15 disabled:opacity-50"
        >
          {busy ? "Submitting…" : executionEnabled ? "Run ERT QC" : "Register dataset"}
        </button>

        {msg ? <div role="status" className="mt-3 text-xs text-emerald-300/80">{msg}</div> : null}
        {err ? <div role="alert" className="mt-3 text-xs text-red-300/80">{err}</div> : null}

        <div className="mt-4 text-xs text-white/60">
          {executionEnabled ? "QC summaries and plots are published for successful runs. Field inversion is not enabled." : "No worker execution, QC publication or inversion is available during foundation staging."}
        </div>
      </NeonCard>
    </div>
  );
}
