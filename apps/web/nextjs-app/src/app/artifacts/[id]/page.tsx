import { TopNav } from "@/components/TopNav";
import { NeonCard } from "@/components/NeonCard";
import { ArtifactPreview } from "@/components/artifacts/ArtifactPreview";

function baseUrl() {
  return process.env.NEXT_PUBLIC_VERCEL_URL
    ? "https://" + process.env.NEXT_PUBLIC_VERCEL_URL
    : "http://localhost:3000";
}

async function fetchArtifact(id: string) {
  const res = await fetch(`${baseUrl()}/api/artifacts?id=${id}`, { cache: "no-store" });
  if (!res.ok) return null;
  return res.json();
}

export default async function ArtifactPage({ params }: { params: { id: string } }) {
  const a = await fetchArtifact(params.id);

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

        <div className="mt-6">
          <ArtifactPreview artifact={a} />          
        </div>
      </main>
    </div>
  );
}
