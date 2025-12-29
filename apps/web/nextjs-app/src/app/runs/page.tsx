import { TopNav } from "@/components/TopNav";
import { RunsClient } from "./RunsClient";

function baseUrl() {
  return process.env.NEXT_PUBLIC_VERCEL_URL
    ? "https://" + process.env.NEXT_PUBLIC_VERCEL_URL
    : "http://localhost:3000";
}

async function fetchRuns() {
  const res = await fetch(`${baseUrl()}/api/runs`, { cache: "no-store" });
  if (!res.ok) return [];
  return res.json();
}

async function fetchProjects() {
  const res = await fetch(`${baseUrl()}/api/projects`, { cache: "no-store" });
  if (!res.ok) return [];
  return res.json();
}

export default async function RunsPage() {
  const [projects, runs] = await Promise.all([fetchProjects(), fetchRuns()]);

  return (
    <div className="min-h-screen bg-mesh vignette">
      <TopNav />
      <main className="mx-auto max-w-6xl px-6 py-10">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h2 className="text-2xl font-semibold">Runs</h2>
            <p className="mt-2 text-sm text-white/70">
              Runs are workflow executions. They move from queued → running → succeeded/failed and produce artifacts.
            </p>
          </div>
          <div className="text-xs text-white/60">
            Tip: Queue a run from an existing project.
          </div>
        </div>

        <RunsClient initialProjects={projects} initialRuns={runs} />
      </main>
    </div>
  );
}
