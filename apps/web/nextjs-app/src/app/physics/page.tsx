"use client";

import { TopNav } from "@/components/TopNav";
import { ScientificCard } from "@/components/ScientificCard";
import { GridField } from "@/components/GridField";
import { FlowLines } from "@/components/FlowLines";
import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import Link from "next/link";

const methods = [
  {
    id: "ert_ip",
    name: "ERT / IP",
    fullName: "Electrical Resistivity Tomography & Induced Polarization",
    icon: "⚡",
    status: "reference",
    description: "2D DC resistivity forward modeling with analytical and numerical solvers. Gauss-Newton inversion with Tikhonov regularization.",
  },
  {
    id: "seismic",
    name: "Seismic",
    fullName: "Seismic Wave Propagation",
    icon: "🌊",
    status: "baseline",
    description: "1D layered travel-time forward model for refraction and reflection surveys.",
  },
  {
    id: "gpr",
    name: "GPR",
    fullName: "Ground Penetrating Radar",
    icon: "📡",
    status: "baseline",
    description: "1D time-to-depth mapping with reflectivity model for radargram generation.",
  },
  {
    id: "magnetics",
    name: "Magnetics",
    fullName: "Magnetic Field Methods",
    icon: "🧲",
    status: "baseline",
    description: "2D prism/dipole anomaly forward model for total field anomaly computation.",
  },
  {
    id: "gravity",
    name: "Gravity",
    fullName: "Gravity Field Methods",
    icon: "⬇️",
    status: "baseline",
    description: "2D slab/prism Bouguer anomaly forward model for density contrast imaging.",
  },
  {
    id: "em",
    name: "EM",
    fullName: "Electromagnetic Methods",
    icon: "📶",
    status: "baseline",
    description: "1D layered apparent conductivity/resistivity forward model for frequency-domain EM.",
  },
];

export default function PhysicsPage() {
  const [expandedMethod, setExpandedMethod] = useState<string | null>(null);

  return (
    <div className="min-h-screen bg-mesh vignette relative overflow-hidden">
      <TopNav />
      
      {/* Background graphics */}
      <GridField density="low" animated={true} />
      <FlowLines direction="diagonal" count={3} />

      <main className="relative mx-auto max-w-6xl px-6 py-16">
        {/* Hero Section */}
        <section className="mb-16">
          <motion.div
            initial={{ opacity: 0, y: 30 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6 }}
          >
            <h1 className="text-4xl md:text-5xl font-bold tracking-tight text-white/95 mb-4">
              The Physics Behind Geophysics OS
            </h1>
            <p className="text-xl text-white/75 leading-relaxed max-w-3xl">
              From governing equations to computational workflows. How physical laws become 
              reproducible, deterministic computation.
            </p>
          </motion.div>
        </section>

        {/* Philosophy Section */}
        <section className="mb-16">
          <ScientificCard
            variant="accent"
            title="Physics-Driven Computation"
            subtitle="Separation of physics engine from UI"
          >
            <div className="space-y-4 text-sm text-white/75 leading-relaxed">
              <p>
                Geophysics OS enforces a strict separation between the <strong>physics engine</strong> 
                (pure computation, no I/O) and the <strong>workflow layer</strong> (orchestration, 
                storage, artifacts). This architecture ensures:
              </p>
              <ul className="space-y-2 ml-4">
                <li className="flex items-start gap-2">
                  <span className="text-cyan-400/80 mt-0.5">•</span>
                  <span><strong>Determinism</strong>: Same inputs → identical outputs, always</span>
                </li>
                <li className="flex items-start gap-2">
                  <span className="text-cyan-400/80 mt-0.5">•</span>
                  <span><strong>Reproducibility</strong>: Every result can be exactly rerun</span>
                </li>
                <li className="flex items-start gap-2">
                  <span className="text-cyan-400/80 mt-0.5">•</span>
                  <span><strong>Provenance</strong>: Complete traceability from raw data to final outputs</span>
                </li>
                <li className="flex items-start gap-2">
                  <span className="text-cyan-400/80 mt-0.5">•</span>
                  <span><strong>Versioning</strong>: Engine versions are tracked and immutable</span>
                </li>
              </ul>
            </div>
          </ScientificCard>
        </section>

        {/* Core Concepts */}
        <section className="mb-16">
          <h2 className="text-2xl font-bold text-white/90 mb-6">Core Concepts</h2>
          <div className="grid gap-6 md:grid-cols-2">
            <ScientificCard title="Forward Modeling" variant="subtle">
              <p className="text-sm text-white/70 leading-relaxed">
                Given a subsurface model (e.g., resistivity distribution) and survey geometry, 
                compute predicted observables (e.g., apparent resistivities). Forward models are 
                deterministic functions: <code className="text-cyan-400/80">f(model, geometry) → observables</code>.
              </p>
            </ScientificCard>
            <ScientificCard title="Inverse Problems" variant="subtle">
              <p className="text-sm text-white/70 leading-relaxed">
                Given observed data and survey geometry, recover the subsurface model that best 
                explains the observations. Inversion solves: <code className="text-cyan-400/80">minimize ||f(model) - data||²</code>.
              </p>
            </ScientificCard>
            <ScientificCard title="Regularization" variant="subtle">
              <p className="text-sm text-white/70 leading-relaxed">
                Inverse problems are ill-posed. Regularization (e.g., Tikhonov smoothness) stabilizes 
                solutions by penalizing model complexity. Balances data fit with model simplicity.
              </p>
            </ScientificCard>
            <ScientificCard title="Uncertainty Quantification" variant="subtle">
              <p className="text-sm text-white/70 leading-relaxed">
                Quantify uncertainty in recovered models through linearized covariance, bootstrap 
                resampling, or Bayesian methods. Essential for scientific interpretation.
              </p>
            </ScientificCard>
            <ScientificCard title="Quality Control" variant="subtle">
              <p className="text-sm text-white/70 leading-relaxed">
                Systematic validation of data quality: outliers, geometry checks, reciprocity, 
                coverage analysis. QC flags guide interpretation and workflow decisions.
              </p>
            </ScientificCard>
            <ScientificCard title="Provenance & Reproducibility" variant="subtle">
              <p className="text-sm text-white/70 leading-relaxed">
                Every computation is tagged with: dataset hashes, config hash, workflow version, 
                engine version. Enables exact reruns and long-term data stewardship.
              </p>
            </ScientificCard>
          </div>
        </section>

        {/* Method-Specific Sections */}
        <section className="mb-16">
          <h2 className="text-2xl font-bold text-white/90 mb-6">Method-Specific Implementations</h2>
          <div className="space-y-4">
            {methods.map((method) => (
              <motion.div
                key={method.id}
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.4 }}
              >
                <ScientificCard
                  variant={method.status === "reference" ? "accent" : "default"}
                  title={method.fullName}
                  subtitle={method.status === "reference" ? "Reference-grade implementation" : "Baseline implementation"}
                  icon={<span className="text-2xl">{method.icon}</span>}
                  className="cursor-pointer"
                  onClick={() => setExpandedMethod(expandedMethod === method.id ? null : method.id)}
                >
                  <p className="text-sm text-white/70 mb-4">{method.description}</p>
                  <div className="flex items-center justify-between">
                    <Link
                      href={`/docs/physics/${method.id}`}
                      className="text-xs text-cyan-400/90 hover:text-cyan-300 underline"
                      onClick={(e) => e.stopPropagation()}
                    >
                      View detailed documentation →
                    </Link>
                    <motion.span
                      animate={{ rotate: expandedMethod === method.id ? 180 : 0 }}
                      transition={{ duration: 0.2 }}
                      className="text-white/60"
                    >
                      ▼
                    </motion.span>
                  </div>
                  <AnimatePresence>
                    {expandedMethod === method.id && (
                      <motion.div
                        initial={{ height: 0, opacity: 0 }}
                        animate={{ height: "auto", opacity: 1 }}
                        exit={{ height: 0, opacity: 0 }}
                        transition={{ duration: 0.3 }}
                        className="overflow-hidden"
                      >
                        <div className="mt-4 pt-4 border-t border-white/10 space-y-3 text-sm text-white/70">
                          <div>
                            <strong className="text-white/90">Physical Principle:</strong>
                            <p className="mt-1">
                              {method.id === "ert_ip" && (
                                <>DC resistivity methods measure subsurface electrical conductivity. Current injection 
                                between electrodes A and B creates a potential field; voltage measurement between M and N 
                                yields apparent resistivity via geometric factor.</>
                              )}
                              {method.id === "seismic" && (
                                <>Seismic methods measure elastic wave propagation. Travel times of refracted/reflected 
                                waves reveal subsurface velocity structure.</>
                              )}
                              {method.id === "gpr" && (
                                <>GPR transmits electromagnetic pulses and records reflections from dielectric contrasts. 
                                Time-to-depth conversion reveals subsurface structure.</>
                              )}
                              {method.id === "magnetics" && (
                                <>Magnetic methods measure spatial variations in Earth's magnetic field caused by 
                                magnetic susceptibility contrasts in subsurface materials.</>
                              )}
                              {method.id === "gravity" && (
                                <>Gravity methods measure spatial variations in gravitational acceleration caused by 
                                density contrasts in subsurface materials.</>
                              )}
                              {method.id === "em" && (
                                <>Electromagnetic methods measure subsurface conductivity through induced eddy currents. 
                                Frequency-domain methods use multiple frequencies to probe different depths.</>
                              )}
                            </p>
                          </div>
                          <div>
                            <strong className="text-white/90">Governing Equations:</strong>
                            <p className="mt-1 font-mono text-xs bg-white/5 p-2 rounded border border-white/10">
                              {method.id === "ert_ip" && (
                                <>∇ · (σ ∇φ) = -I δ(r - r_s)<br />
                                where σ is conductivity, φ is potential, I is current, r_s is source location</>
                              )}
                              {method.id === "seismic" && (
                                <>∂²u/∂t² = c² ∇²u<br />
                                where u is displacement, c is velocity, t is time</>
                              )}
                              {method.id === "gpr" && (
                                <>Maxwell's equations (quasi-static approximation)<br />
                                ∇ × E = -∂B/∂t, ∇ × H = J + ∂D/∂t</>
                              )}
                              {method.id === "magnetics" && (
                                <>ΔT = |B_total| - |B_reference|<br />
                                where B_total includes anomaly from subsurface magnetization</>
                              )}
                              {method.id === "gravity" && (
                                <>Δg = G ∫∫∫ (ρ(r') / |r - r'|²) dV'<br />
                                where G is gravitational constant, ρ is density</>
                              )}
                              {method.id === "em" && (
                                <>Maxwell's equations (frequency domain)<br />
                                ∇ × E = -iωμH, ∇ × H = (σ + iωε)E</>
                              )}
                            </p>
                          </div>
                          <div>
                            <strong className="text-white/90">QC Checks:</strong>
                            <ul className="mt-1 space-y-1 ml-4">
                              {method.id === "ert_ip" && (
                                <>
                                  <li>• Resistivity range validation</li>
                                  <li>• Outlier detection (MAD/z-score)</li>
                                  <li>• Geometry sanity checks</li>
                                  <li>• Coverage analysis</li>
                                  <li>• Reciprocity checks</li>
                                </>
                              )}
                              {method.id === "seismic" && (
                                <>
                                  <li>• Trace count and sampling</li>
                                  <li>• Amplitude statistics</li>
                                  <li>• Dead trace detection</li>
                                  <li>• Frequency content analysis</li>
                                </>
                              )}
                              {method.id === "gpr" && (
                                <>
                                  <li>• Trace count and time range</li>
                                  <li>• DC drift detection</li>
                                  <li>• Clipping detection</li>
                                  <li>• Spectrum analysis</li>
                                </>
                              )}
                              {method.id === "magnetics" && (
                                <>
                                  <li>• Range checks</li>
                                  <li>• Spike/outlier detection</li>
                                  <li>• Drift trend analysis</li>
                                  <li>• Sampling coverage</li>
                                </>
                              )}
                              {method.id === "gravity" && (
                                <>
                                  <li>• Range checks</li>
                                  <li>• Repeat station consistency</li>
                                  <li>• Drift/loop closure</li>
                                  <li>• Coverage analysis</li>
                                </>
                              )}
                              {method.id === "em" && (
                                <>
                                  <li>• Range checks</li>
                                  <li>• Non-physical value detection</li>
                                  <li>• Channel completeness</li>
                                  <li>• Noise floor indicators</li>
                                </>
                              )}
                            </ul>
                          </div>
                          <div>
                            <strong className="text-white/90">Inversion Approach:</strong>
                            <p className="mt-1">
                              {method.id === "ert_ip" && (
                                <>Gauss-Newton with weighted L2 misfit, Tikhonov smoothness regularization, 
                                Levenberg-Marquardt damping. Log-space parameterization for positivity.</>
                              )}
                              {method.id === "seismic" && (
                                <>1D layered velocity inversion from travel-times using least squares 
                                (baseline implementation).</>
                              )}
                              {method.id === "gpr" && (
                                <>Time-to-depth parameter fitting (baseline implementation).</>
                              )}
                              {method.id === "magnetics" && (
                                <>Dipole/prism parameter fitting via least squares (baseline implementation).</>
                              )}
                              {method.id === "gravity" && (
                                <>Slab/prism parameter fitting via least squares (baseline implementation).</>
                              )}
                              {method.id === "em" && (
                                <>1D layered conductivity inversion via deterministic optimization (baseline implementation).</>
                              )}
                            </p>
                          </div>
                        </div>
                      </motion.div>
                    )}
                  </AnimatePresence>
                </ScientificCard>
              </motion.div>
            ))}
          </div>
        </section>

        {/* Reproducibility Section */}
        <section className="mb-12">
          <ScientificCard
            variant="accent"
            title="Reproducibility & Scientific Integrity"
            subtitle="Deterministic computation with complete provenance"
          >
            <div className="space-y-4 text-sm text-white/75 leading-relaxed">
              <p>
                Every computation in Geophysics OS is <strong>deterministic</strong> and <strong>reproducible</strong>. 
                This is enforced through:
              </p>
              <ul className="space-y-2 ml-4">
                <li className="flex items-start gap-2">
                  <span className="text-cyan-400/80 mt-0.5">•</span>
                  <span><strong>Config hashing</strong>: Deterministic SHA-256 hash of workflow configuration</span>
                </li>
                <li className="flex items-start gap-2">
                  <span className="text-cyan-400/80 mt-0.5">•</span>
                  <span><strong>Dataset hashing</strong>: Raw and normalized dataset SHA-256 hashes</span>
                </li>
                <li className="flex items-start gap-2">
                  <span className="text-cyan-400/80 mt-0.5">•</span>
                  <span><strong>Engine versioning</strong>: Immutable version tags for physics engine</span>
                </li>
                <li className="flex items-start gap-2">
                  <span className="text-cyan-400/80 mt-0.5">•</span>
                  <span><strong>Workflow versioning</strong>: Versioned workflow handlers</span>
                </li>
                <li className="flex items-start gap-2">
                  <span className="text-cyan-400/80 mt-0.5">•</span>
                  <span><strong>Artifact immutability</strong>: Content SHA-256 for all outputs</span>
                </li>
              </ul>
              <div className="pt-2">
                <Link
                  href="/docs/reproducibility"
                  className="text-sm text-cyan-400/90 hover:text-cyan-300 underline"
                >
                  Read the complete reproducibility guide →
                </Link>
              </div>
            </div>
          </ScientificCard>
        </section>

        {/* About / Author Section */}
        <section className="mt-16">
          <ScientificCard variant="subtle" title="About">
            <div className="space-y-3 text-sm text-white/70">
              <p>
                Geophysics OS is developed with a focus on scientific rigor, reproducibility, and computational integrity.
              </p>
              <div className="pt-3 border-t border-white/10">
                <p className="text-xs text-white/60 mb-2">
                  <span className="text-white/80">Built by </span>
                  <span className="text-white/90 font-medium">Adewale Ogabi</span>
                </p>
                <div className="flex flex-wrap gap-4 text-xs">
                  <a
                    href="https://www.linkedin.com/in/ogabiadewale/"
                    target="_blank"
                    rel="noreferrer noopener"
                    className="text-cyan-400/90 hover:text-cyan-300 underline flex items-center gap-1"
                  >
                    LinkedIn
                    <svg
                      className="w-3 h-3 ml-1"
                      fill="none"
                      stroke="currentColor"
                      viewBox="0 0 24 24"
                    >
                      <path
                        strokeLinecap="round"
                        strokeLinejoin="round"
                        strokeWidth={2}
                        d="M10 6H6a2 2 0 00-2 2v10a2 2 0 002 2h10a2 2 0 002-2v-4M14 4h6m0 0v6m0-6L10 14"
                      />
                    </svg>
                  </a>
                  <a
                    href="mailto:hello@adewaleogabi.info"
                    className="text-cyan-400/90 hover:text-cyan-300 underline"
                  >
                    Email
                  </a>
                </div>
              </div>
            </div>
          </ScientificCard>
        </section>
      </main>
    </div>
  );
}
