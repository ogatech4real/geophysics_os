import { TopNav } from "@/components/TopNav";
import { NeonCard } from "@/components/NeonCard";
import { ProjectHubClient } from "./ProjectHubClient";

function baseUrl() {
  return process.env.NEXT_PUBLIC_VERCEL_URL ? "https://" + process.env.NEXT_PUBLIC_VERCEL_URL : "http://localhost:3000";
}

async function fetchProject(projectId: string) {
  const res = await fetch(`${baseUrl()}/api/projects`, { cache: "no-store" });
  if (!res.ok) return null;
  const projects = await res.json().catch(() => []);
  return (projects || []).find((p: any) => p.id === projectId) ?? null;
}

export default async function ProjectPage({
  params,
}: {
  params: { id: string };
}) {
  const p = await fetchProject(params.id);
  if (!p) {
    return (
      <div className="min-h-screen bg-mesh vignette">
        <TopNav />
        <main className="mx-auto max-w-6xl px-6 py-10">
          <NeonCard title="Project not found">
            <p className="text-sm text-white/70">This project does not exist or you do not have access.</p>
          </NeonCard>
        </main>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-mesh vignette">
      <TopNav />
      <main className="mx-auto max-w-6xl px-6 py-10">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h2 className="text-2xl font-semibold">{p.name}</h2>
            <p className="mt-2 text-sm text-white/70">{p.description ?? "Project hub for dataset uploads and runs."}</p>
          </div>
        </div>

        <div className="mt-6 grid gap-6 md:grid-cols-2">
          <NeonCard title="Start analysis">
            <p className="text-sm text-white/70">
              Upload your dataset, confirm minimal details, and run analysis. Results will appear automatically.
            </p>
          </NeonCard>

          <NeonCard title="Provenance">
            <p className="text-sm text-white/70">
              Every output is stored as artifacts with traceable config + run linkage.
            </p>
          </NeonCard>
        </div>

        <div className="mt-6">
          <ProjectHubClient projectId={params.id} />
        </div>
      </main>
    </div>
  );
}
