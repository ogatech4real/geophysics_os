"use client";

import { TopNav } from "@/components/TopNav";
import { ScientificCard } from "@/components/ScientificCard";
import Link from "next/link";

export default function SeismicPage() {
  return (
    <div className="min-h-screen bg-mesh vignette">
      <TopNav />
      <main className="relative mx-auto max-w-4xl px-6 py-16">
        <div className="mb-6">
          <Link href="/physics" className="text-sm text-cyan-400/90 hover:text-cyan-300 underline">
            ← Back to Physics
          </Link>
        </div>
        
        <h1 className="text-3xl font-bold text-white/95 mb-2">Seismic</h1>
        <p className="text-lg text-white/75 mb-2">Seismic Refraction Travel-Time Tomography</p>
        <p className="text-sm text-yellow-300/80 mb-8">⚠️ 2D being implemented now; 3D not implemented</p>

        <p className="mb-5 text-sm text-amber-200">Educational and research reference. This method is not enabled for processing in the current ERT QC release.</p>
        <div className="space-y-6">
          <ScientificCard variant="accent" title="Implementation Status">
            <div className="space-y-3 text-sm text-white/70">
              <div>
                <strong className="text-white/90">Dimensionality:</strong> 2D (Implementing now)
              </div>
              <div>
                <strong className="text-white/90">Forward:</strong> Eikonal equation solved via Fast Marching Method (FMM) per shot.
              </div>
              <div>
                <strong className="text-white/90">Sensitivities:</strong> Backtrace along -∇T to build sparse path-length matrix per iteration.
              </div>
              <div>
                <strong className="text-white/90">Inversion:</strong> Outer nonlinear loop (update slowness), inner LSQR/CG solve with smoothness + damping.
              </div>
              <div>
                <strong className="text-white/90">Outputs:</strong> 2D velocity section, ray coverage, observed vs predicted, residual maps.
              </div>
              <div className="pt-2 border-t border-white/10">
                <strong className="text-white/90">Note:</strong> &quot;2.5D compilation&quot; is a separate workflow for multi-line surveys (not true 3D inversion).
              </div>
            </div>
          </ScientificCard>

          <ScientificCard title="Physical Principle">
            <p className="text-sm text-white/70 leading-relaxed">
              Seismic refraction uses first-arrival travel times t(s,r) between a source s and receiver r to infer subsurface velocity v(x,z). Travel time satisfies the Eikonal equation |∇T|=1/v, where T is the travel-time field. We solve T using FMM (per source) and predict first arrivals by sampling T at receiver positions. Because ray paths bend with velocity, inversion is nonlinear: we iteratively update slowness s(x)=1/v(x). Sensitivities are computed by backtracing rays from receivers to the source along -∇T and accumulating path lengths per cell to form a sparse Jacobian. Assumptions: high-frequency (ray) approximation, first arrivals reliably picked, and results are 2D unless explicitly compiled as 2.5D from multiple 2D lines.
            </p>
          </ScientificCard>

          <ScientificCard title="What This Is / What This Is Not">
            <ul className="text-sm text-white/70 space-y-2">
              <li className="flex items-start gap-2">
                <span className="text-green-400/80 mt-0.5">✓</span>
                <span><strong>This is:</strong> 2D refraction travel-time tomography (FMM + backtrace sensitivities), not FWI.</span>
              </li>
              <li className="flex items-start gap-2">
                <span className="text-red-400/80 mt-0.5">✗</span>
                <span><strong>This is NOT:</strong> Full waveform inversion (FWI), 3D inversion, or reflection processing.</span>
              </li>
            </ul>
          </ScientificCard>
        </div>
      </main>
    </div>
  );
}

