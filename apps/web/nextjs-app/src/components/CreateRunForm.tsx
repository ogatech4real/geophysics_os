"use client";

import { useMemo, useState } from "react";

type Project = { id: string; name: string };

export function CreateRunForm({
  projects,
  onCreated,
}: {
  projects: Project[];
  onCreated: () => void;
}) {
  const defaultProjectId = useMemo(() => projects[0]?.id ?? "", [projects]);
  const [projectId, setProjectId] = useState(defaultProjectId);
  const [workflow, setWorkflow] = useState("ert_ip_placeholder");
  const [configText, setConfigText] = useState("{\n  \n}");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  async function submit() {
    setErr(null);
    setBusy(true);
    try {
      if (!projectId) throw new Error("Create/select a project first.");

      let config = {};
      try {
        config = JSON.parse(configText || "{}");
      } catch {
        throw new Error("Config must be valid JSON.");
      }

      const res = await fetch("/api/runs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ project_id: projectId, workflow_name: workflow, config }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data?.error ?? "Failed to create run");

      onCreated();
    } catch (e: any) {
      setErr(e?.message ?? "Error");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="rounded-2xl border border-white/10 bg-white/5 p-4">
      <div className="text-sm font-semibold text-white/80">New run</div>

      <div className="mt-3 grid gap-3">
        <select
          className="w-full rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-sm text-white/90 outline-none focus:border-white/20 [&>option]:bg-gray-900 [&>option]:text-white"
          value={projectId}
          onChange={(e) => setProjectId(e.target.value)}
          style={{ colorScheme: 'dark' }}
        >
          {projects.map((p) => (
            <option key={p.id} value={p.id} className="bg-gray-900 text-white">
              {p.name}
            </option>
          ))}
        </select>

        <select
          className="w-full rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-sm text-white/90 outline-none focus:border-white/20 [&>option]:bg-gray-900 [&>option]:text-white"
          value={workflow}
          onChange={(e) => setWorkflow(e.target.value)}
          style={{ colorScheme: 'dark' }}
        >
          <option value="ert_ip_placeholder" className="bg-gray-900 text-white">ERT/IP (placeholder)</option>
          <option value="seismic_placeholder" className="bg-gray-900 text-white">Seismic (placeholder)</option>
          <option value="mag_grav_placeholder" className="bg-gray-900 text-white">Mag/Grav (placeholder)</option>
        </select>

        <textarea
          className="w-full rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-xs font-mono text-white/90 placeholder:text-white/40 outline-none focus:border-white/20"
          rows={7}
          value={configText}
          onChange={(e) => setConfigText(e.target.value)}
        />

        <button
          disabled={busy || !projectId}
          onClick={submit}
          className="rounded-xl border border-white/10 bg-white/10 px-4 py-2 text-sm hover:bg-white/15 disabled:opacity-50"
        >
          {busy ? "Queuing..." : "Queue run"}
        </button>

        {err ? <div className="text-xs text-red-300/80">{err}</div> : null}
      </div>
    </div>
  );
}
