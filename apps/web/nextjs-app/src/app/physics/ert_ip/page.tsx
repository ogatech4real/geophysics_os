"use client";

import { TopNav } from "@/components/TopNav";
import { ScientificCard } from "@/components/ScientificCard";
import Link from "next/link";

export default function ERTIPPage() {
  return (
    <div className="min-h-screen bg-mesh vignette">
      <TopNav />
      <main className="relative mx-auto max-w-4xl px-6 py-16">
        <div className="mb-6">
          <Link href="/physics" className="text-sm text-cyan-400/90 hover:text-cyan-300 underline">
            ← Back to Physics
          </Link>
        </div>
        
        <h1 className="text-3xl font-bold text-white/95 mb-2">ERT / IP</h1>
        <p className="text-lg text-white/75 mb-8">Electrical Resistivity Tomography & Induced Polarization</p>

        <div className="space-y-6">
          <ScientificCard variant="accent" title="Implementation Status">
            <div className="space-y-3 text-sm text-white/70">
              <div>
                <strong className="text-white/90">Dimensionality:</strong> Bounded 2.5D synthetic research; QC available.
              </div>
              <div>
                <strong className="text-white/90">Forward:</strong> Poisson equation for potential with spatial conductivity/resistivity.
              </div>
              <div>
                <strong className="text-white/90">Inversion:</strong> Bounded regularized synthetic candidate; measured inversion not enabled.
              </div>
              <div>
                <strong className="text-white/90">Outputs:</strong> QC metrics and plots; native observation admission.
              </div>
            </div>
          </ScientificCard>

          <ScientificCard title="Physical Principle">
            <p className="text-sm text-white/70 leading-relaxed">
              ERT injects current I into the ground and measures resulting voltage differences ΔV. Under quasi-static conditions, the electric potential φ satisfies ∇·(σ∇φ) = -I(δ(r-r_s+) - δ(r-r_s-)), where σ is electrical conductivity (ρ=1/σ). The measured data are apparent resistivities/voltages derived from φ at electrode locations. Inversion estimates σ(x) (or ρ(x)) that best reproduces observed voltages, typically with smoothness/TV regularization. Assumptions: quasi-static, isotropic σ unless declared anisotropic, electrode positions known, and 3D results require independently validated true 3D discretization.
            </p>
          </ScientificCard>

          <ScientificCard title="IP (Induced Polarization)">
            <p className="text-sm text-white/70 leading-relaxed">
              IP measures the delayed voltage response of the subsurface to an injected current, caused by electrochemical polarization. In time-domain IP, the observable is the decay curve V(t) after current shutoff; in frequency-domain IP, it is phase shift/complex resistivity. A common model treats resistivity ρ(x) with an additional chargeability/relaxation term (e.g., complex conductivity σ*(ω)). Inversion estimates resistivity and chargeability (and optionally time constants) that explain the measured decay/phase. Assumptions: quasi-static, stable transmitter waveform, and model choice (time vs frequency) must match acquisition.
            </p>
          </ScientificCard>
        </div>
      </main>
    </div>
  );
}

