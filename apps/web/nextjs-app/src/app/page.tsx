import { NeonCard } from "@/components/NeonCard";
import { TopNav } from "@/components/TopNav";
import { AIAssistantPanel } from "@/components/AIAssistantPanel";

export default function HomePage() {
  return (
    <div className="min-h-screen">
      <TopNav />
      <main className="mx-auto max-w-6xl px-6 py-10">
        <div className="mb-10">
          <h1 className="text-3xl font-semibold tracking-tight">Geophysics OS</h1>
          <p className="mt-3 max-w-2xl text-white/70">
            An end-to-end platform scaffold for geophysical investigations: ingest → QC → inversion → uncertainty → reporting,
            with Supabase as the system of record and Vercel as the delivery layer.
          </p>
          <div className="mt-6 flex flex-wrap gap-3">
            <a className="rounded-xl border border-white/10 bg-white/5 px-4 py-2 text-sm text-white/80 hover:bg-white/10" href="/projects">
              Open Projects
            </a>
            <a className="rounded-xl border border-white/10 bg-white/5 px-4 py-2 text-sm text-white/80 hover:bg-white/10" href="/runs">
              View Runs
            </a>
          </div>
        </div>

        <div className="grid gap-6 md:grid-cols-3">
          <NeonCard title="Supabase-native">
            <p className="text-sm text-white/70">
              Projects, runs, artifacts and jobs are stored in Postgres with RLS-ready policies.
            </p>
          </NeonCard>
          <NeonCard title="Vercel delivery">
            <p className="text-sm text-white/70">
              UI and API routes run as serverless functions. Heavy compute is delegated to external workers.
            </p>
          </NeonCard>
          <NeonCard title="Provenance governance">
            <p className="text-sm text-white/70">
              Every result is linked to a run config hash, code reference, and artifact URIs for reproducibility.
            </p>
          </NeonCard>
        </div>

        <div className="mt-10 grid gap-6 md:grid-cols-2">
          <AIAssistantPanel />
          <NeonCard title="Next build targets">
            <ul className="list-disc pl-5 text-sm text-white/70">
              <li>Auth flows (Supabase) + workspace RBAC</li>
              <li>Workflow builder + job queue UI</li>
              <li>Artifact viewer (sections, volumes, QC reports)</li>
              <li>Worker service: plugin container runner + artifact uploader</li>
            </ul>
          </NeonCard>
        </div>
      </main>
    </div>
  );
}
