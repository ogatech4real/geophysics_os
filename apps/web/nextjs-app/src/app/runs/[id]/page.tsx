"use client";

import { RunActionsClient } from "./RunActionsClient";
import { TopNav } from "@/components/TopNav";
import { ScientificCard } from "@/components/ScientificCard";
import { StatusBadge } from "@/components/StatusBadge";
import { GridField } from "@/components/GridField";
import { motion } from "framer-motion";
import { useEffect, useState } from "react";

function baseUrl() {
  return process.env.NEXT_PUBLIC_VERCEL_URL
    ? "https://" + process.env.NEXT_PUBLIC_VERCEL_URL
    : "http://localhost:3000";
}

export default function RunDetailsPage({ params }: { params: { id: string } }) {
  const [data, setData] = useState<any>(null);

  useEffect(() => {
    fetch(`${baseUrl()}/api/runs/details?run_id=${params.id}`, { cache: "no-store" })
      .then((res) => res.json())
      .then((data) => setData(data))
      .catch(() => setData(null));
  }, [params.id]);

  if (!data?.run) {
    return (
      <div className="min-h-screen bg-mesh vignette relative overflow-hidden">
        <TopNav />
        <GridField density="low" animated={false} />
        <main className="relative mx-auto max-w-6xl px-6 py-10">
          <ScientificCard variant="accent" title="Run not found">
            <p className="text-sm text-white/70">
              This run does not exist or you do not have access to it.
            </p>
          </ScientificCard>
        </main>
      </div>
    );
  }

  const { run, jobs, artifacts } = data;

  return (
    <div className="min-h-screen bg-mesh vignette relative overflow-hidden">
      <TopNav />
      <GridField density="low" animated={false} />
      
      <main className="relative mx-auto max-w-6xl px-6 py-10">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5 }}
          className="mb-8"
        >
          <div className="flex items-center justify-between mb-4">
            <h1 className="text-3xl font-bold text-white/95">Run Details</h1>
            <StatusBadge status={run.status as any} showPulse={run.status === "running"} />
          </div>
          <p className="text-base text-white/70 leading-relaxed max-w-2xl">
            Complete provenance and execution details for this workflow run. All artifacts, 
            configuration, and execution history are immutable and traceable.
          </p>
        </motion.div>

        <div className="grid gap-6 md:grid-cols-2 mb-6">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.4, delay: 0.1 }}
          >
            <ScientificCard
              title="Run Summary"
              subtitle="Workflow execution metadata"
            >
              <div className="space-y-3 text-sm">
                <div>
                  <span className="text-white/50">Workflow:</span>
                  <span className="ml-2 text-white/90 font-medium">{run.workflow_name}</span>
                </div>
                <div>
                  <span className="text-white/50">Status:</span>
                  <span className="ml-2">
                    <StatusBadge status={run.status as any} />
                  </span>
                </div>
                <div>
                  <span className="text-white/50">Created:</span>
                  <span className="ml-2 text-white/70">{new Date(run.created_at).toLocaleString()}</span>
                </div>
                {run.started_at && (
                  <div>
                    <span className="text-white/50">Started:</span>
                    <span className="ml-2 text-white/70">{new Date(run.started_at).toLocaleString()}</span>
                  </div>
                )}
                {run.finished_at && (
                  <div>
                    <span className="text-white/50">Finished:</span>
                    <span className="ml-2 text-white/70">{new Date(run.finished_at).toLocaleString()}</span>
                  </div>
                )}
                {run.config_hash && (
                  <div className="pt-2 border-t border-white/10">
                    <span className="text-white/50 text-xs">Config Hash:</span>
                    <div className="mt-1 text-xs text-white/60 font-mono break-all">{run.config_hash}</div>
                  </div>
                )}
                {run.workflow_version && (
                  <div>
                    <span className="text-white/50 text-xs">Workflow Version:</span>
                    <div className="mt-1 text-xs text-white/60">{run.workflow_version}</div>
                  </div>
                )}
                {run.engine_version && (
                  <div>
                    <span className="text-white/50 text-xs">Engine Version:</span>
                    <div className="mt-1 text-xs text-white/60">{run.engine_version}</div>
                  </div>
                )}
              </div>
            </ScientificCard>
          </motion.div>

          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.4, delay: 0.2 }}
          >
            <ScientificCard
              title="Configuration"
              subtitle="Workflow parameters"
            >
              <pre className="max-h-72 overflow-auto rounded-lg border border-white/10 bg-black/20 p-3 text-xs text-white/70 font-mono">
                {JSON.stringify(run.config ?? {}, null, 2)}
              </pre>
            </ScientificCard>
          </motion.div>
        </div>

        <div className="mb-6">
          <RunActionsClient runId={run.id} artifacts={artifacts ?? []} />
        </div>

        <div className="grid gap-6 md:grid-cols-2">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.4, delay: 0.3 }}
          >
            <ScientificCard
              title={`Jobs (${(jobs ?? []).length})`}
              subtitle="Execution history"
            >
              {(jobs ?? []).length === 0 ? (
                <p className="text-sm text-white/70">No jobs recorded for this run.</p>
              ) : (
                <div className="space-y-3">
                  {jobs.map((j: any) => (
                    <div key={j.id} className="rounded-lg border border-white/10 bg-white/5 p-3">
                      <div className="flex items-center justify-between mb-2">
                        <span className="text-xs text-white/50 font-mono">{j.id.slice(0, 8)}...</span>
                        <StatusBadge status={j.status as any} />
                      </div>
                      <div className="text-xs text-white/60">
                        Attempts: {j.attempts || 1}
                      </div>
                      {j.last_error && (
                        <div className="mt-2 text-xs text-red-300/80 whitespace-pre-wrap bg-red-500/10 p-2 rounded border border-red-500/20">
                          {j.last_error}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </ScientificCard>
          </motion.div>

          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.4, delay: 0.4 }}
          >
            <ScientificCard
              title={`Artifacts (${(artifacts ?? []).length})`}
              subtitle="Scientific outputs"
            >
              {(artifacts ?? []).length === 0 ? (
                <p className="text-sm text-white/70">
                  No artifacts yet. Worker will attach outputs here as the workflow executes.
                </p>
              ) : (
                <div className="space-y-3">
                  {artifacts.map((a: any) => (
                    <div key={a.id} className="rounded-lg border border-white/10 bg-white/5 p-3 hover:bg-white/8 transition-colors">
                      <div className="flex items-center justify-between mb-2">
                        <span className="text-sm font-medium text-white/90">{a.type}</span>
                        {a.content_sha256 && (
                          <span className="text-xs text-white/50 font-mono">
                            {a.content_sha256.slice(0, 8)}...
                          </span>
                        )}
                      </div>
                      <div className="text-xs text-white/60 break-all mb-2">
                        {a.path || a.uri}
                      </div>
                      <a
                        className="text-xs text-cyan-400/90 hover:text-cyan-300 underline"
                        href={`/artifacts/${a.id}`}
                      >
                        View artifact →
                      </a>
                    </div>
                  ))}
                </div>
              )}
            </ScientificCard>
          </motion.div>
        </div>
      </main>
    </div>
  );
}
