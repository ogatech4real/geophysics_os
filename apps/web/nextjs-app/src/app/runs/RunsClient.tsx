"use client";

import { useEffect, useMemo, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { CreateRunForm } from "@/components/CreateRunForm";
import { NeonCard } from "@/components/NeonCard";

type Project = { id: string; name: string };
type Run = {
  id: string;
  project_id: string | null;
  workflow_name: string;
  status: string;
  created_at: string;
};

function StatusPill({ status }: { status: string }) {
  const s = (status || "").toLowerCase();
  const cls =
    s === "succeeded"
      ? "bg-emerald-500/15 text-emerald-200 border-emerald-400/20"
      : s === "failed"
      ? "bg-red-500/15 text-red-200 border-red-400/20"
      : s === "running"
      ? "bg-sky-500/15 text-sky-200 border-sky-400/20"
      : "bg-white/10 text-white/70 border-white/10";

  return (
    <span className={`inline-flex items-center rounded-full border px-2 py-0.5 text-xs ${cls}`}>
      {status}
    </span>
  );
}

export function RunsClient({
  initialProjects,
  initialRuns,
}: {
  initialProjects: Project[];
  initialRuns: Run[];
}) {
  const router = useRouter();
  const params = useSearchParams();

  const [runs, setRuns] = useState<Run[]>(initialRuns ?? []);
  const [busy, setBusy] = useState(false);

  const hasProjects = useMemo(() => (initialProjects?.length ?? 0) > 0, [initialProjects]);
  const projectFilter = params.get("project");

  const visibleRuns = useMemo(() => {
    if (!projectFilter) return runs;
    return runs.filter((r) => r.project_id === projectFilter);
  }, [runs, projectFilter]);

  async function refreshRuns() {
    setBusy(true);
    try {
      const res = await fetch("/api/runs", { cache: "no-store" });
      const data = await res.json().catch(() => []);
      if (res.ok) setRuns((data ?? []) as Run[]);
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    const t = setInterval(() => {
      refreshRuns();
    }, 8000);
    return () => clearInterval(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <>
      <div className="mt-6 grid gap-6 md:grid-cols-2">
        {!hasProjects ? (
          <NeonCard title="Create a project first">
            <p className="text-sm text-white/70">
              Runs are attached to a project. Go to <span className="font-mono text-xs">/projects</span> and create one.
            </p>
          </NeonCard>
        ) : (
          <CreateRunForm projects={initialProjects} onCreated={() => router.refresh()} />
        )}

        <NeonCard title="Controls">
          <div className="text-sm text-white/70">
            <button
              onClick={refreshRuns}
              disabled={busy}
              className="rounded-xl border border-white/10 bg-white/10 px-4 py-2 text-sm hover:bg-white/15 disabled:opacity-50"
            >
              {busy ? "Refreshing..." : "Refresh now"}
            </button>

            <div className="mt-3 text-xs text-white/60">Auto-refresh: every ~8 seconds</div>

            {projectFilter ? (
              <div className="mt-4 rounded-xl border border-white/10 bg-white/5 p-3 text-xs text-white/70">
                Filter active: <span className="font-mono">{projectFilter}</span>{" "}
                <a className="ml-2 underline hover:text-white" href="/runs">
                  Clear filter
                </a>
              </div>
            ) : null}
          </div>
        </NeonCard>
      </div>

      <div className="mt-6 grid gap-6 md:grid-cols-2">
        {visibleRuns.length === 0 ? (
          <NeonCard title={projectFilter ? "No runs for this project yet" : "No runs yet"}>
            <p className="text-sm text-white/70">
              {projectFilter ? "Queue a run for this project above." : "Queue a run above."}
            </p>
          </NeonCard>
        ) : (
          visibleRuns.map((r) => (
            <NeonCard key={r.id} title={r.workflow_name}>
              <div className="text-xs text-white/60">Run: {r.id}</div>
              <div className="mt-2 flex items-center gap-2 text-sm text-white/70">
                Status: <StatusPill status={r.status} />
              </div>
              <div className="mt-1 text-xs text-white/60">Created: {r.created_at}</div>

              {r.project_id ? (
                <>
                  <div className="mt-4 text-xs text-white/60">
                    Project:{" "}
                    <a className="underline hover:text-white" href={`/projects`}>
                      {r.project_id}
                    </a>
                  </div>
                  <div className="mt-4 text-xs text-white/60">
                    <a className="underline hover:text-white" href={`/runs/${r.id}`}>
                      Open details
                    </a>
                  </div>
                </>
              ) : (
                <div className="mt-4 text-xs text-white/60">
                  <a className="underline hover:text-white" href={`/runs/${r.id}`}>
                    Open details
                  </a>
                </div>
              )}
            </NeonCard>
          ))
        )}
      </div>
    </>
  );
}
