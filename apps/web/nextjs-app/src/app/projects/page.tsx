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
    <div className="min-h-screen bg-mesh vignette">
      <TopNav />
      <main className="mx-auto max-w-6xl px-6 py-10">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h2 className="text-2xl font-semibold">Projects</h2>
            <p className="mt-2 text-sm text-white/70">
              Create projects, attach runs, and track outputs with provenance.
            </p>
          </div>
          <div className="text-xs text-white/60">
            Tip: Create a project to start an investigation workflow.
          </div>
        </div>

        <div className="mt-6">
          <ProjectsClient />
        </div>

        <div className="mt-6 grid gap-6 md:grid-cols-2">
          {projects.length === 0 ? (
            <NeonCard title="No projects yet">
              <p className="text-sm text-white/70">
                Create your first project above to start capturing runs, artifacts, and reports.
              </p>
            </NeonCard>
          ) : (
            projects.map((p: any) => (
              <NeonCard key={p.id} title={p.name}>
                <div className="text-xs text-white/60">ID: {p.id}</div>
                <div className="mt-2 text-sm text-white/70">{p.description ?? "—"}</div>
                <div className="mt-4">
                  <a
                    className="text-xs text-white/75 underline hover:text-white"
                    href={`/runs?project=${p.id}`}
                  >
                    View runs for this project
                  </a>
                </div>
              </NeonCard>
            ))
          )}
        </div>
      </main>
    </div>
  );
}
