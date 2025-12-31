"use client";

import { useEffect, useMemo, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { CreateRunForm } from "@/components/CreateRunForm";
import { ScientificCard } from "@/components/ScientificCard";
import { StatusBadge } from "@/components/StatusBadge";

type Project = { id: string; name: string };
type Run = {
  id: string;
  project_id: string | null;
  workflow_name: string;
  status: string;
  created_at: string;
};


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
          <ScientificCard title="Create a project first" variant="subtle">
            <p className="text-sm text-white/70">
              Runs are attached to a project. Go to <span className="font-mono text-xs">/projects</span> and create one.
            </p>
          </ScientificCard>
        ) : (
          <CreateRunForm projects={initialProjects} onCreated={() => router.refresh()} />
        )}

        <ScientificCard title="Controls" variant="subtle">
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
        </ScientificCard>
      </div>

      <div className="mt-6 grid gap-6 md:grid-cols-2">
        {visibleRuns.length === 0 ? (
          <ScientificCard
            title={projectFilter ? "No runs for this project yet" : "No runs yet"}
            variant="subtle"
            className="md:col-span-2"
          >
            <p className="text-sm text-white/70">
              {projectFilter ? "Queue a run for this project above." : "Queue a run above."}
            </p>
          </ScientificCard>
        ) : (
          visibleRuns.map((r) => (
            <ScientificCard key={r.id} title={r.workflow_name}>
              <div className="space-y-3">
                <div className="text-xs text-white/50 font-mono">Run: {r.id.slice(0, 8)}...</div>
                <div className="flex items-center gap-2">
                  <span className="text-sm text-white/60">Status:</span>
                  <StatusBadge status={r.status as any} showPulse={r.status === "running"} />
                </div>
                <div className="text-xs text-white/60">
                  Created: {new Date(r.created_at).toLocaleString()}
                </div>
                <div className="pt-2 border-t border-white/10 flex items-center justify-between">
                  {r.project_id && (
                    <span className="text-xs text-white/50 font-mono">
                      Project: {r.project_id.slice(0, 8)}...
                    </span>
                  )}
                  <a
                    className="text-xs text-cyan-400/90 hover:text-cyan-300 underline"
                    href={`/runs/${r.id}`}
                  >
                    View details →
                  </a>
                </div>
              </div>
            </ScientificCard>
          ))
        )}
      </div>
    </>
  );
}
