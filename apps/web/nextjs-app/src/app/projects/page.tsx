import { TopNav } from "@/components/TopNav";
import { NeonCard } from "@/components/NeonCard";
import { ProjectsClient } from "./ProjectsClient";

async function fetchProjects() {
  const base =
    process.env.NEXT_PUBLIC_VERCEL_URL
      ? "https://" + process.env.NEXT_PUBLIC_VERCEL_URL
      : "http://localhost:3000";

  const res = await fetch(`${base}/api/projects`, { cache: "no-store" });
  if (!res.ok) return [];
  return res.json();
}

export default async function ProjectsPage() {
  const projects = await fetchProjects();

  return (
    <div className="min-h-screen">
      <TopNav />
      <main className="mx-auto max-w-6xl px-6 py-10">
        <h2 className="text-2xl font-semibold">Projects</h2>
        <p className="mt-2 text-sm text-white/70">
          Backed by Supabase table <span className="font-mono text-xs">public.projects</span>.
        </p>

        <div className="mt-6">
          <ProjectsClient />
        </div>

        <div className="mt-6 grid gap-6 md:grid-cols-2">
          {projects.length === 0 ? (
            <NeonCard title="No projects found">
              <p className="text-sm text-white/70">Create your first project above.</p>
            </NeonCard>
          ) : (
            projects.map((p: any) => (
              <NeonCard key={p.id} title={p.name}>
                <div className="text-xs text-white/60">ID: {p.id}</div>
                <div className="mt-2 text-sm text-white/70">{p.description ?? "—"}</div>
              </NeonCard>
            ))
          )}
        </div>
      </main>
    </div>
  );
}
