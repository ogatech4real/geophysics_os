import { TopNav } from "@/components/TopNav";
import { NeonCard } from "@/components/NeonCard";

export default function PhysicsPage() {
  return (
    <div className="min-h-screen bg-mesh vignette">
      <TopNav />
      <main className="mx-auto max-w-6xl px-6 py-10">
        <h2 className="text-2xl font-semibold">Physics</h2>
        <p className="mt-2 max-w-3xl text-sm text-white/70">
          This page documents the theoretical and methodological basis of Geophysics OS workflows. It is structured to support
          reproducibility, benchmarking, and publication-grade reporting.
        </p>

        <div className="mt-6 grid gap-6 md:grid-cols-2">
          <NeonCard title="Forward modelling">
            <ul className="list-disc pl-5 text-sm text-white/70">
              <li>Governing equations per modality (ERT/IP, Seismic, Mag/Grav)</li>
              <li>Boundary conditions, discretization, and numerical stability</li>
              <li>Data units, sign conventions, and acquisition geometry</li>
            </ul>
          </NeonCard>

          <NeonCard title="Inverse problems">
            <ul className="list-disc pl-5 text-sm text-white/70">
              <li>Objective functions, regularization, and constraints</li>
              <li>Linearization, Jacobians, and iterative solvers</li>
              <li>Model resolution and sensitivity</li>
            </ul>
          </NeonCard>

          <NeonCard title="Quality control">
            <ul className="list-disc pl-5 text-sm text-white/70">
              <li>Outlier detection and instrument drift checks</li>
              <li>Geometry validation and reciprocity tests (where applicable)</li>
              <li>Misfit diagnostics and acceptance criteria</li>
            </ul>
          </NeonCard>

          <NeonCard title="Uncertainty & provenance">
            <ul className="list-disc pl-5 text-sm text-white/70">
              <li>Uncertainty propagation and confidence intervals</li>
              <li>Run configuration hashing + artifact traceability</li>
              <li>Reproducible reporting pipeline</li>
            </ul>
          </NeonCard>
        </div>

        <div className="mt-8 text-xs text-white/60">
          Next: we will expand each section with equations, references, and implementation notes per workflow.
        </div>
      </main>
    </div>
  );
}
