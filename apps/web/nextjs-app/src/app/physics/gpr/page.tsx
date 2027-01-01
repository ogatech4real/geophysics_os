"use client";

import { TopNav } from "@/components/TopNav";
import { ScientificCard } from "@/components/ScientificCard";
import Link from "next/link";

export default function GPRPage() {
  return (
    <div className="min-h-screen bg-mesh vignette">
      <TopNav />
      <main className="relative mx-auto max-w-4xl px-6 py-16">
        <div className="mb-6">
          <Link href="/physics" className="text-sm text-cyan-400/90 hover:text-cyan-300 underline">
            ← Back to Physics
          </Link>
        </div>
        
        <h1 className="text-3xl font-bold text-white/95 mb-2">GPR</h1>
        <p className="text-lg text-white/75 mb-2">Ground Penetrating Radar</p>
        <p className="text-sm text-yellow-300/80 mb-8">⚠️ 2D processing implemented now; 3D time-slice volumes only with gridded data</p>

        <p className="mb-5 text-sm text-amber-200">Educational and research reference. This method is not enabled for processing in the current ERT QC release.</p>
        <div className="space-y-6">
          <ScientificCard variant="accent" title="Implementation Status">
            <div className="space-y-3 text-sm text-white/70">
              <div>
                <strong className="text-white/90">Dimensionality:</strong> 2D (Implementing now)
              </div>
              <div>
                <strong className="text-white/90">Processing:</strong> DC removal, dewow, time-zero correction, FFT bandpass magnitude masking (deterministic), gain (SEC/AGC), background removal.
              </div>
              <div>
                <strong className="text-white/90">Depth conversion:</strong> z = v t / 2 (constant v) or layered v.
              </div>
              <div>
                <strong className="text-white/90">Outputs:</strong> Raw/processed radargrams, depth section, QC + processing report.
              </div>
              <div className="pt-2 border-t border-white/10">
                <strong className="text-white/90">Note:</strong> 3D time-slice volumes only when data is gridded; otherwise label 2.5D interpolation. Not 3D inversion.
              </div>
            </div>
          </ScientificCard>

          <ScientificCard title="Physical Principle">
            <p className="text-sm text-white/70 leading-relaxed">
              GPR transmits EM pulses and records reflected waveforms versus time, producing a radargram A(x,t). Reflections occur at contrasts in dielectric permittivity ε_r (and conductivity), which control wave velocity v≈c/√ε_r and attenuation. Processing removes instrument/low-frequency drift (dewow), applies time-zero correction, bandpass filtering, and gain to compensate attenuation. Time-to-depth conversion uses z = (v t)/2 for constant velocity or an integrated layered velocity model. Assumptions: velocity model quality dominates depth accuracy; strong conductive losses limit penetration; 3D &apos;volumes&apos; are produced by stacking gridded profiles (time-slice processing), not by 3D inversion.
            </p>
          </ScientificCard>

          <ScientificCard title="What This Is / What This Is Not">
            <ul className="text-sm text-white/70 space-y-2">
              <li className="flex items-start gap-2">
                <span className="text-green-400/80 mt-0.5">✓</span>
                <span><strong>This is:</strong> 2D processing + time→depth conversion. 3D time-slice volumes from gridded profiles.</span>
              </li>
              <li className="flex items-start gap-2">
                <span className="text-red-400/80 mt-0.5">✗</span>
                <span><strong>This is NOT:</strong> 3D inversion, migration, or full waveform processing.</span>
              </li>
            </ul>
          </ScientificCard>
        </div>
      </main>
    </div>
  );
}

