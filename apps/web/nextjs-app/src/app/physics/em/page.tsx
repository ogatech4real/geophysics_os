"use client";

import { TopNav } from "@/components/TopNav";
import { ScientificCard } from "@/components/ScientificCard";
import Link from "next/link";

export default function EMPage() {
  return (
    <div className="min-h-screen bg-mesh vignette">
      <TopNav />
      <main className="relative mx-auto max-w-4xl px-6 py-16">
        <div className="mb-6">
          <Link href="/physics" className="text-sm text-cyan-400/90 hover:text-cyan-300 underline">
            ← Back to Physics
          </Link>
        </div>
        
        <h1 className="text-3xl font-bold text-white/95 mb-2">EM</h1>
        <p className="text-lg text-white/75 mb-2">Electromagnetic Methods</p>
        <p className="text-sm text-yellow-300/80 mb-8">⚠️ 1D only; 2D/3D deferred (no Maxwell solver)</p>

        <p className="mb-5 text-sm text-amber-200">Educational and research reference. This method is not enabled for processing in the current ERT QC release.</p>
        <div className="space-y-6">
          <ScientificCard variant="default" title="Implementation Status">
            <div className="space-y-3 text-sm text-white/70">
              <div>
                <strong className="text-white/90">Dimensionality:</strong> 1D only
              </div>
              <div>
                <strong className="text-white/90">Forward:</strong> 1D layered response.
              </div>
              <div>
                <strong className="text-white/90">Inversion:</strong> 1D only.
              </div>
              <div className="pt-2 border-t border-white/10">
                <strong className="text-white/90">Note:</strong> 2D/3D deferred (no Maxwell solver). No false 3D claims.
              </div>
            </div>
          </ScientificCard>

          <ScientificCard title="Physical Principle">
            <p className="text-sm text-white/70 leading-relaxed">
              EM methods measure the frequency- or time-domain response of the subsurface to EM excitation, governed by Maxwell&apos;s equations. True 2D/3D EM requires solving Maxwell&apos;s equations in heterogeneous media (frequency- or time-domain) with appropriate boundary conditions and meshing. The current implementation is strictly 1D layered (Earth varies only with depth), which enables fast forward modeling and inversion for layered conductivity. Assumptions: lateral homogeneity; results are not valid for 2D/3D structures; no 2D/3D Maxwell solver is implemented.
            </p>
          </ScientificCard>

          <ScientificCard title="What This Is / What This Is Not">
            <ul className="text-sm text-white/70 space-y-2">
              <li className="flex items-start gap-2">
                <span className="text-green-400/80 mt-0.5">✓</span>
                <span><strong>This is:</strong> 1D layered EM forward modeling and inversion.</span>
              </li>
              <li className="flex items-start gap-2">
                <span className="text-red-400/80 mt-0.5">✗</span>
                <span><strong>This is NOT:</strong> 2D/3D EM (requires Maxwell solver, not implemented).</span>
              </li>
            </ul>
          </ScientificCard>
        </div>
      </main>
    </div>
  );
}

