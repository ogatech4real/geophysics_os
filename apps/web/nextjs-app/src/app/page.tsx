import { TopNav } from "@/components/TopNav";
import { NeonCard } from "@/components/NeonCard";
import { ValueTabs } from "@/components/ValueTabs";
import { TwinkleField } from "@/components/TwinkleField";

export default function HomePage() {
  return (
    <div className="min-h-screen bg-mesh vignette">
      <TopNav />

      <main className="relative mx-auto max-w-6xl px-6 py-10">
        <TwinkleField />

        <section className="relative">
          <div className="max-w-3xl">
            <h1 className="text-4xl font-semibold tracking-tight">Geophysics OS</h1>
            <p className="mt-4 text-white/70">
              A provenance-first platform for geophysical investigations—build projects, run workflows, validate quality,
              and generate defensible deliverables for industry and reproducible outputs for academia.
            </p>

            <div className="mt-6 flex flex-wrap gap-3">
              <a
                className="rounded-xl border border-white/10 bg-white/10 px-4 py-2 text-sm text-white/90 hover:bg-white/15"
                href="/login?intent=signup"
              >
                Get started
              </a>
              <a
                className="rounded-xl border border-white/10 bg-white/5 px-4 py-2 text-sm text-white/80 hover:bg-white/10"
                href="/projects"
              >
                Open projects
              </a>
              <a
                className="rounded-xl border border-white/10 bg-white/5 px-4 py-2 text-sm text-white/80 hover:bg-white/10"
                href="/runs"
              >
                View runs
              </a>
            </div>

            <div className="mt-6 text-xs text-white/60">
              Returning user? Use <span className="text-white/80">Open projects</span>. First time? Use{" "}
              <span className="text-white/80">Get started</span>.
            </div>
          </div>
        </section>

        <section className="mt-10 grid gap-6 md:grid-cols-2">
          <ValueTabs />

          <NeonCard title="What you get">
            <ul className="list-disc pl-5 text-sm text-white/70">
              <li>Project workspace with run history and traceable artifacts</li>
              <li>QC + inversion workflow execution pipeline (worker-driven)</li>
              <li>Results linked to configuration, timestamps, and artifact URIs</li>
              <li>Physics-backed documentation page for methods and equations</li>
            </ul>

            <div className="mt-4 text-xs text-white/60">
              This is a production migration path: clarity, reproducibility, and scale-friendly execution.
            </div>
          </NeonCard>
        </section>

        <footer className="mt-12 border-t border-white/10 pt-6 text-xs text-white/60">
          <div className="flex flex-wrap items-center gap-4">
            <a className="hover:text-white/80" href="/physics">Physics</a>
            <a className="hover:text-white/80" href="/projects">Projects</a>
            <a className="hover:text-white/80" href="/runs">Runs</a>
          </div>
        </footer>
      </main>
    </div>
  );
}
