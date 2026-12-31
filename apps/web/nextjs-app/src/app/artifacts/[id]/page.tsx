import { TopNav } from "@/components/TopNav";
import { NeonCard } from "@/components/NeonCard";
import { ArtifactPreview } from "@/components/artifacts/ArtifactPreview";
import { supabaseServer } from "@/lib/supabase/server";

async function fetchArtifact(id: string) {
  const supabase = await supabaseServer({ readOnly: true });
  
  const { data: authData, error: authErr } = await supabase.auth.getUser();
  if (authErr || !authData.user) return null;

  const { data, error } = await supabase
    .from("artifacts")
    .select("*")
    .eq("id", id)
    .single();

  if (error || !data) return null;
  return data;
}

export default async function ArtifactPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const a = await fetchArtifact(id);

  if (!a) {
    return (
      <div className="min-h-screen bg-mesh vignette">
        <TopNav />
        <main className="mx-auto max-w-6xl px-6 py-10">
          <NeonCard title="Artifact not found">
            <p className="text-sm text-white/70">This artifact does not exist or you do not have access.</p>
          </NeonCard>
        </main>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-mesh vignette">
      <TopNav />
      <main className="mx-auto max-w-6xl px-6 py-10">
        <h2 className="text-2xl font-semibold">Artifact</h2>

        <div className="mt-6 grid gap-6 md:grid-cols-2">
          <NeonCard title="Metadata">
            <div className="text-xs text-white/60">ID: {a.id}</div>
            <div className="mt-2 text-sm text-white/70">Type: {a.type}</div>
            <div className="mt-2 text-xs text-white/60 break-all">URI: {a.uri}</div>
            <div className="mt-2 text-xs text-white/60 break-all">Bucket: {a.bucket ?? "—"}</div>
            <div className="mt-1 text-xs text-white/60 break-all">Path: {a.path ?? "—"}</div>
          </NeonCard>

          <NeonCard title="JSON metadata">
            <pre className="max-h-80 overflow-auto rounded-xl border border-white/10 bg-black/20 p-3 text-xs text-white/70">
              {JSON.stringify(a.metadata ?? {}, null, 2)}
            </pre>
          </NeonCard>
        </div>

        <div className="mt-6">
          <ArtifactPreview artifact={a} />
        </div>
      </main>
    </div>
  );
}
