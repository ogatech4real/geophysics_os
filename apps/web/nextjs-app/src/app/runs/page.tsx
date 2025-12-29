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
    <div className="min-h-screen">
      <TopNav />
      <main className="mx-auto max-w-6xl px-6 py-10">
        <h2 className="text-2xl font-semibold">Runs</h2>
        <p className="mt-2 text-sm text-white/70">
          Backed by Supabase tables <span className="font-mono text-xs">public.runs</span> and{" "}
          <span className="font-mono text-xs">public.jobs</span>.
        </p>

        <RunsClient initialProjects={projects} initialRuns={runs} />
      </main>
    </div>
  );
}
