import { TopNav } from "@/components/TopNav";
import { NeonCard } from "@/components/NeonCard";

function baseUrl() {
  return process.env.NEXT_PUBLIC_VERCEL_URL
    ? "https://" + process.env.NEXT_PUBLIC_VERCEL_URL
    : "http://localhost:3000";
}

async function fetchDatasets() {
  const res = await fetch(`${baseUrl()}/api/datasets`, { cache: "no-store" });
  if (!res.ok) return [];
  return res.json();
}

export default async function DatasetsPage() {
  const datasets = await fetchDatasets();

  return (
    <div className="min-h-screen bg-mesh vignette">
      <TopNav />
      <main className="mx-auto max-w-6xl px-6 py-10">
        <h2 className="text-2xl font-semibold">Datasets</h2>
        <p className="mt-2 text-sm text-white/70">
          Dataset registry: raw uploads + metadata. Normalization and QC will attach artifacts.
        </p>

        <div className="mt-6 grid gap-6 md:grid-cols-2">
          {datasets.length === 0 ? (
            <NeonCard title="No datasets yet">
              <p className="text-sm text-white/70">
                Next: add upload wizard (/datasets/new) and ingestion worker.
              </p>
            </NeonCard>
          ) : (
            datasets.map((d: any) => (
              <NeonCard key={d.id} title={`${d.method} • ${d.format}`}>
                <div className="text-xs text-white/60">ID: {d.id}</div>
                <div className="mt-2 text-xs text-white/60 break-all">Raw URI: {d.raw_uri}</div>
              </NeonCard>
            ))
          )}
        </div>
      </main>
    </div>
  );
}
