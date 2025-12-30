import { RunActionsClient } from "./RunActionsClient";
import { TopNav } from "@/components/TopNav";
import { NeonCard } from "@/components/NeonCard";

function baseUrl() {
  return process.env.NEXT_PUBLIC_VERCEL_URL
    ? "https://" + process.env.NEXT_PUBLIC_VERCEL_URL
    : "http://localhost:3000";
}

async function fetchRunDetails(run_id: string) {
  const res = await fetch(`${baseUrl()}/api/runs/details?run_id=${run_id}`, { cache: "no-store" });
  if (!res.ok) return null;
  return res.json();
}

export default async function RunDetailsPage({ params }: { params: { id: string } }) {
  const data = await fetchRunDetails(params.id);

  if (!data?.run) {
    return (
      <div className="min-h-screen bg-mesh vignette">
        <TopNav />
        <main className="mx-auto max-w-6xl px-6 py-10">
          <NeonCard title="Run not found">
            <p className="text-sm text-white/70">This run does not exist or you do not have access.</p>
          </NeonCard>
        </main>
      </div>
    );
  }

  const { run, jobs, artifacts } = data;

  return (
    <div className="min-h-screen bg-mesh vignette">
      <TopNav />
      <main className="mx-auto max-w-6xl px-6 py-10">
        <h2 className="text-2xl font-semibold">Run Details</h2>
        <p className="mt-2 text-sm text-white/70">Single source of truth: run config + jobs + artifacts.</p>

        <div className="mt-6 grid gap-6 md:grid-cols-2">
          <NeonCard title="Run">
            <div className="text-xs text-white/60">ID: {run.id}</div>
            <div className="mt-2 text-sm text-white/70">Workflow: {run.workflow_name}</div>
            <div className="mt-1 text-sm text-white/70">Status: {run.status}</div>
            <div className="mt-1 text-xs text-white/60">Created: {run.created_at}</div>
            {run.config_hash ? <div className="mt-2 text-xs text-white/60">Config hash: {run.config_hash}</div> : null}
          </NeonCard>

        <div className="mt-6">
          <RunActionsClient runId={run.id} artifacts={artifacts ?? []} />
        </div>
        
          <NeonCard title="Config">
            <pre className="max-h-72 overflow-auto rounded-xl border border-white/10 bg-black/20 p-3 text-xs text-white/70">
{JSON.stringify(run.config ?? {}, null, 2)}
            </pre>
          </NeonCard>
        </div>

        <div className="mt-6 grid gap-6 md:grid-cols-2">
          <NeonCard title={`Jobs (${(jobs ?? []).length})`}>
            {(jobs ?? []).length === 0 ? (
              <p className="text-sm text-white/70">No jobs recorded for this run.</p>
            ) : (
              <div className="space-y-3">
                {jobs.map((j: any) => (
                  <div key={j.id} className="rounded-xl border border-white/10 bg-white/5 p-3">
                    <div className="text-xs text-white/60">Job: {j.id}</div>
                    <div className="mt-1 text-sm text-white/70">Status: {j.status}</div>
                    <div className="mt-1 text-xs text-white/60">Attempts: {j.attempts}</div>
                    {j.last_error ? (
                      <div className="mt-2 text-xs text-red-300/80 whitespace-pre-wrap">{j.last_error}</div>
                    ) : null}
                  </div>
                ))}
              </div>
            )}
          </NeonCard>

          <NeonCard title={`Artifacts (${(artifacts ?? []).length})`}>
            {(artifacts ?? []).length === 0 ? (
              <p className="text-sm text-white/70">No artifacts yet. Worker will attach outputs here.</p>
            ) : (
              <div className="space-y-3">
                {artifacts.map((a: any) => (
                  <div key={a.id} className="rounded-xl border border-white/10 bg-white/5 p-3">
                    <div className="text-xs text-white/60">Artifact: {a.id}</div>
                    <div className="mt-1 text-sm text-white/70">Type: {a.type}</div>
                    <div className="mt-1 text-xs text-white/60 break-all">URI: {a.uri}</div>
                    <div className="mt-3">
                      <a className="text-xs underline hover:text-white" href={`/artifacts/${a.id}`}>
                        Open artifact
                      </a>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </NeonCard>
        </div>
      </main>
    </div>
  );
}
