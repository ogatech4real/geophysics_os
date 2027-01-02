import { TopNav } from "@/components/TopNav";
import { NeonCard } from "@/components/NeonCard";
import { ProjectHubClient } from "./ProjectHubClient";
import { workflowExecutionEnabled } from "@/lib/workflows/execution-gate";
import { supabaseServer } from "@/lib/supabase/server";

async function fetchProject(projectId: string) {
  const supabase = await supabaseServer({ readOnly: true });
  
  const { data: authData, error: authErr } = await supabase.auth.getUser();
  if (authErr || !authData.user) return null;

  const { data, error } = await supabase
    .from("projects")
    .select("*")
    .eq("id", projectId)
    .single();

  if (error || !data) return null;
  return { data, executionEnabled: await workflowExecutionEnabled(supabase) };
}

export default async function ProjectPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const result = await fetchProject(id);
  if (!result) {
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

  const { data: p, executionEnabled } = result;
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
          <NeonCard title={executionEnabled ? "Start analysis" : "Staging foundation"}>
            <p className="text-sm text-white/70">
              {executionEnabled ? "Upload your dataset, confirm minimal details, and run analysis. Results will appear automatically." : "You can register datasets and verify input storage. Processing is disabled while the worker is being qualified."}
            </p>
          </NeonCard>

          <NeonCard title="Provenance">
            <p className="text-sm text-white/70">
              Every output is stored as artifacts with traceable config + run linkage.
            </p>
          </NeonCard>
        </div>

        <div className="mt-6">
          <ProjectHubClient projectId={id} executionEnabled={executionEnabled} />
        </div>
      </main>
    </div>
  );
}
