"use client";

import { TopNav } from "@/components/TopNav";
import { ScientificCard } from "@/components/ScientificCard";
import Link from "next/link";

export default function MagneticsPage() {
  return (
    <div className="min-h-screen bg-mesh vignette">
      <TopNav />
      <main className="relative mx-auto max-w-4xl px-6 py-16">
        <div className="mb-6">
          <Link href="/physics" className="text-sm text-cyan-400/90 hover:text-cyan-300 underline">
            ← Back to Physics
          </Link>
        </div>
        
        <h1 className="text-3xl font-bold text-white/95 mb-2">Magnetics</h1>
        <p className="text-lg text-white/75 mb-8">Magnetic Field Methods</p>

        <p className="mb-5 text-sm text-amber-200">Educational and research reference. This method is not enabled for processing in the current ERT QC release.</p>
        <div className="space-y-6">
          <ScientificCard variant="accent" title="Implementation Status">
            <div className="space-y-3 text-sm text-white/70">
              <div>
                <strong className="text-white/90">Dimensionality:</strong> 3D (Research only — workflow not enabled)
              </div>
              <div>
                <strong className="text-white/90">Forward:</strong> 3D voxel forward model with rectangular prism approximation.
              </div>
              <div>
                <strong className="text-white/90">Inversion:</strong> Regularized linear least squares (LSQR/CG) for susceptibility.
              </div>
              <div>
                <strong className="text-white/90">Outputs:</strong> 3D susceptibility volume, slices, anomaly maps.
              </div>
            </div>
          </ScientificCard>

          <ScientificCard title="Physical Principle">
            <p className="text-sm text-white/70 leading-relaxed">
              Magnetic surveys measure perturbations ΔB in Earth&apos;s magnetic field caused by subsurface magnetization M. In the induced-only approximation, M=κ H0 where κ is susceptibility and H0 is the ambient field; then ΔB can be computed from volume integrals of dipole contributions. Inversion estimates κ(x) (or magnetization) that matches observed total-field anomalies, with regularization due to non-uniqueness. Assumptions: induced-only unless remanence is explicitly modeled; correct field direction/declination/inclination; data leveling matters.
            </p>
          </ScientificCard>
        </div>
      </main>
    </div>
  );
}

