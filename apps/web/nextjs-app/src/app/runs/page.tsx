import { TopNav } from "@/components/TopNav";
import { NeonCard } from "@/components/NeonCard";

async function fetchRuns() {
  const res = await fetch(`${process.env.NEXT_PUBLIC_VERCEL_URL ? "https://" + process.env.NEXT_PUBLIC_VERCEL_URL : "http://localhost:3000"}/api/runs`, { cache: "no-store" });
  if (!res.ok) return [];
  return res.json();
}

export default async function RunsPage() {
  const runs = await fetchRuns();

  return (
    <div className="min-h-screen">
      <TopNav />
      <main className="mx-auto max-w-6xl px-6 py-10">
        <h2 className="text-2xl font-semibold">Runs</h2>
        <p className="mt-2 text-sm text-white/70">
          Backed by Supabase tables <span className="font-mono text-xs">public.runs</span> and <span className="font-mono text-xs">public.jobs</span>.
        </p>

        <div className="mt-6 grid gap-6 md:grid-cols-2">
          {runs.length === 0 ? (
            <NeonCard title="No runs yet">
              <p className="text-sm text-white/70">
                Create a run by POSTing to <span className="font-mono text-xs">/api/runs</span>.
              </p>
            </NeonCard>
          ) : (
            runs.map((r: any) => (
              <NeonCard key={r.id} title={r.workflow_name}>
                <div className="text-xs text-white/60">Run: {r.id}</div>
                <div className="mt-2 text-sm text-white/70">Status: {r.status}</div>
                <div className="mt-1 text-xs text-white/60">Created: {r.created_at}</div>
              </NeonCard>
            ))
          )}
        </div>
      </main>
    </div>
  );
}
