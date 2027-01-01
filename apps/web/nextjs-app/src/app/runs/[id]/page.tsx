"use client";

import { RunActionsClient } from "./RunActionsClient";
import { TopNav } from "@/components/TopNav";
import { ScientificCard } from "@/components/ScientificCard";
import { StatusBadge } from "@/components/StatusBadge";
import { GridField } from "@/components/GridField";
import { motion } from "framer-motion";
import { use, useEffect, useState } from "react";
import { ERT_OBSERVATION_PACKAGE_FORMAT } from "@/lib/ert-observation-package";

export default function RunDetailsPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);
  const [refresh, setRefresh] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout> | undefined;
    async function poll() {
      try {
        const res = await fetch(`/api/runs/details?run_id=${encodeURIComponent(id)}`, {
          cache: "no-store", signal: controller.signal,
        });
        if (!res.ok) {
          if (controller.signal.aborted) return;
          setData(null);
          setError(res.status === 404 ? "Run not found" : res.status === 401 ? "Sign in to view this run" : "Run status temporarily unavailable");
          if (res.status !== 404 && res.status !== 401) timer = setTimeout(poll, 4000);
          return;
        }
        const next = await res.json();
        if (controller.signal.aborted) return;
        if (!next.run || next.run.id !== id) throw new Error("Invalid run response");
        setData(next);
        setError(null);
        if (next.run.status === "queued" || next.run.status === "running") timer = setTimeout(poll, 2000);
      } catch {
        if (controller.signal.aborted) return;
        setError("Run status temporarily unavailable");
        timer = setTimeout(poll, 4000);
      }
    }
    void poll();
    return () => { controller.abort(); if (timer) clearTimeout(timer); };
  }, [id, refresh]);

  if (!data?.run || data.run.id !== id) {
    return (
      <div className="min-h-screen bg-mesh vignette relative overflow-hidden">
        <TopNav />
        <main className="relative mx-auto max-w-6xl px-6 py-10">
          <ScientificCard variant="accent" title={error ?? "Loading run"}>
            <p role="status" className="text-sm text-white/70">
              {error ? "The requested run is unavailable. Check access or retry." : "Retrieving execution status…"}
            </p>
            {error && <button className="mt-3 underline text-sm" onClick={()=>setRefresh(v=>v+1)}>Retry</button>}
          </ScientificCard>
        </main>
      </div>
    );
  }

  const { run, jobs, artifacts, input_revision, dataset_revision } = data;
  // Derive the label from the immutable per-run publication, not the mutable
  // dataset, user config, or a queued registration.
  const qcSummary = (artifacts ?? []).find((a: any) =>
    a.type === "qc_summary" && a.content_sha256 === dataset_revision?.qc_summary_sha256);
  const scientific = qcSummary?.metadata?.scientific_readiness;
  const observationsAdmitted = run.status === "succeeded" &&
    input_revision?.format === ERT_OBSERVATION_PACKAGE_FORMAT &&
    input_revision?.dataset_id === run.input_revision_id &&
    dataset_revision?.input_revision_id === run.input_revision_id &&
    dataset_revision?.raw_dataset_sha256 === input_revision?.raw_sha256 &&
    qcSummary?.metadata?.input_revision_id === run.input_revision_id &&
    qcSummary?.metadata?.raw_sha256 === input_revision?.raw_sha256 &&
    qcSummary?.metadata?.normalized_sha256 === dataset_revision?.normalized_dataset_sha256 &&
    scientific?.status === "observation_contract_admitted" &&
    scientific?.package_schema === ERT_OBSERVATION_PACKAGE_FORMAT &&
    scientific?.required_observation_schema === "ert-observations/v1" &&
    scientific?.acquisition_provenance_verified === false &&
    ["synthetic", "measured"].includes(scientific?.declared_data_origin) &&
    scientific?.observation_contract_qualified === true &&
    scientific?.field_inversion_qualified === false;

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
            <div data-testid="run-status"><StatusBadge status={run.status as any} showPulse={run.status === "running" || run.status === "queued"} /></div>
          </div>
          <p className="text-base text-white/70 leading-relaxed max-w-2xl">
            Execution status and committed publication provenance for this run.
          </p>
        </motion.div>

        {error && <p role="alert" className="mb-4 text-sm text-amber-300">{error}; showing last known status.</p>}
        {(run.status === "queued" || run.status === "running") && <p role="status" className="mb-4 text-sm text-white/70">Status updates automatically while the worker processes this run.</p>}
        {run.status === "failed" && <p role="alert" className="mb-4 text-sm text-red-300">Processing failed. No successful QC publication is available. Review the job error below.</p>}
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

        {run.workflow_name === "ert_qc" && (
          <div className="mb-6">
            <ScientificCard title="Scientific readiness">
              <p className="text-sm text-white/90 font-medium">
                {observationsAdmitted
                  ? "Observation contract admitted"
                  : run.status === "succeeded" ? "QC only — observation contract not qualified"
                    : run.status === "failed" ? "No scientific admission published"
                      : "Awaiting observation/QC processing"}
              </p>
              {observationsAdmitted && (
                <p className="mt-2 text-xs text-white/70">
                  Declared origin: {scientific.declared_data_origin === "synthetic" ? "Synthetic" : "Measured"}.
                  Acquisition declarations and uncertainty adequacy are not independently verified.
                </p>
              )}
              <p className="mt-2 text-xs text-white/70">Field inversion is disabled.</p>
            </ScientificCard>
          </div>
        )}

        <div className="mb-6">
          <RunActionsClient key={run.id} runId={run.id} eligible={run.status === "succeeded" && run.workflow_name === "ert_qc" && Boolean(input_revision && dataset_revision)} />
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
                        Attempts: {j.attempts ?? 0}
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
