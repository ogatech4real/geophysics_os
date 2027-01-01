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
    dimensionality: "2.5D candidate / QC",
    description: "QC and observation admission are the enabled workflows. A bounded 2.5D DC solver is qualified for synthetic research only.",
    integrity: "Field inversion and 3D workflows are not enabled.",
  },
  {
    id: "seismic",
    name: "Seismic",
    fullName: "Seismic Refraction Travel-Time Tomography",
    icon: "🌊",
    status: "implementing",
    dimensionality: "2D (implementing)",
    description: "2D refraction travel-time tomography using FMM + backtrace sensitivities. Iterative nonlinear inversion. Implementing now.",
    integrity: "2D refraction tomography (FMM + backtrace). Not FWI. 3D not implemented. Multi-line 2.5D compilation is separate workflow.",
  },
  {
    id: "gpr",
    name: "GPR",
    fullName: "Ground Penetrating Radar",
    icon: "📡",
    status: "implementing",
    dimensionality: "2D (implementing)",
    description: "2D radargram processing + time→depth conversion. FFT bandpass, gain, background removal. Implementing now.",
    integrity: "2D processing + time→depth. 3D time-slice volumes only with gridded data; otherwise 2.5D interpolation. Not 3D inversion.",
  },
  {
    id: "magnetics",
    name: "Magnetics",
    fullName: "Magnetic Field Methods",
    icon: "🧲",
    status: "reference",
    dimensionality: "3D",
    description: "3D voxel forward model with rectangular prism approximation. Regularized linear least squares inversion. Research only; workflow unavailable.",
    integrity: "True 3D forward + inversion implemented. Research only; workflow unavailable.",
  },
  {
    id: "gravity",
    name: "Gravity",
    fullName: "Gravity Field Methods",
    icon: "⬇️",
    status: "reference",
    dimensionality: "3D",
    description: "3D voxel forward model with rectangular prism approximation. Regularized linear least squares inversion. Research only; workflow unavailable.",
    integrity: "True 3D forward + inversion implemented. Research only; workflow unavailable.",
  },
  {
    id: "em",
    name: "EM",
    fullName: "Electromagnetic Methods",
    icon: "📶",
    status: "baseline",
    dimensionality: "1D only",
    description: "1D layered apparent conductivity/resistivity forward model for frequency-domain EM. 2D/3D deferred (no Maxwell solver).",
    integrity: "1D layered only. 2D/3D requires Maxwell solver (not implemented). No false 3D claims.",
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
                  variant={method.status === "reference" ? "accent" : method.status === "implementing" ? "accent" : "default"}
                  title={method.fullName}
                  subtitle={
                    method.status === "reference" 
                      ? "Reference-grade implementation" 
                      : method.status === "implementing"
                      ? "Implementing now"
                      : "Baseline implementation"
                  }
                  icon={<span className="text-2xl">{method.icon}</span>}
                  className="cursor-pointer"
                  onClick={() => setExpandedMethod(expandedMethod === method.id ? null : method.id)}
                >
                  <div className="flex items-center gap-2 mb-2">
                    <span className="text-xs px-2 py-0.5 rounded bg-cyan-500/20 text-cyan-300/90 border border-cyan-500/30">
                      {method.dimensionality}
                    </span>
                    {method.status === "implementing" && (
                      <span className="text-xs px-2 py-0.5 rounded bg-yellow-500/20 text-yellow-300/90 border border-yellow-500/30">
                        In Progress
                      </span>
                    )}
                  </div>
                  <p className="text-sm text-white/70 mb-2">{method.description}</p>
                  <p className="text-xs text-white/50 italic mb-4">{method.integrity}</p>
                  <div className="flex items-center justify-between">
                    <Link
                      href={`/physics/${method.id}`}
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
                            <p className="mt-1 leading-relaxed">
                              {method.id === "ert_ip" && (
                                <>ERT injects current I into the ground and measures resulting voltage differences ΔV. Under quasi-static conditions, the electric potential φ satisfies ∇·(σ∇φ) = -I(δ(r-r_s+) - δ(r-r_s-)), where σ is electrical conductivity (ρ=1/σ). The measured data are apparent resistivities/voltages derived from φ at electrode locations. Inversion estimates σ(x) (or ρ(x)) that best reproduces observed voltages, typically with smoothness/TV regularization. Assumptions: quasi-static, isotropic σ unless declared anisotropic, electrode positions known, and 3D results require independently validated true 3D discretization.</>
                              )}
                              {method.id === "seismic" && (
                                <>Seismic refraction uses first-arrival travel times t(s,r) between a source s and receiver r to infer subsurface velocity v(x,z). Travel time satisfies the Eikonal equation |∇T|=1/v, where T is the travel-time field. We solve T using FMM (per source) and predict first arrivals by sampling T at receiver positions. Because ray paths bend with velocity, inversion is nonlinear: we iteratively update slowness s(x)=1/v(x). Sensitivities are computed by backtracing rays from receivers to the source along -∇T and accumulating path lengths per cell to form a sparse Jacobian. Assumptions: high-frequency (ray) approximation, first arrivals reliably picked, and results are 2D unless explicitly compiled as 2.5D from multiple 2D lines.</>
                              )}
                              {method.id === "gpr" && (
                                <>GPR transmits EM pulses and records reflected waveforms versus time, producing a radargram A(x,t). Reflections occur at contrasts in dielectric permittivity ε_r (and conductivity), which control wave velocity v≈c/√ε_r and attenuation. Processing removes instrument/low-frequency drift (dewow), applies time-zero correction, bandpass filtering, and gain to compensate attenuation. Time-to-depth conversion uses z = (v t)/2 for constant velocity or an integrated layered velocity model. Assumptions: velocity model quality dominates depth accuracy; strong conductive losses limit penetration; 3D &apos;volumes&apos; are produced by stacking gridded profiles (time-slice processing), not by 3D inversion.</>
                              )}
                              {method.id === "magnetics" && (
                                <>Magnetic surveys measure perturbations ΔB in Earth&apos;s magnetic field caused by subsurface magnetization M. In the induced-only approximation, M=κ H0 where κ is susceptibility and H0 is the ambient field; then ΔB can be computed from volume integrals of dipole contributions. Inversion estimates κ(x) (or magnetization) that matches observed total-field anomalies, with regularization due to non-uniqueness. Assumptions: induced-only unless remanence is explicitly modeled; correct field direction/declination/inclination; data leveling matters.</>
                              )}
                              {method.id === "gravity" && (
                                <>Gravity surveys measure variations in the gravitational acceleration g caused by subsurface density contrasts Δρ. The anomaly at observation point r is g(r)=G∫_V Δρ(r&apos;) (r-r&apos;)/|r-r&apos;|^3 dV&apos; (component form), with G the gravitational constant. Inversion estimates Δρ in a voxel/mesh that reproduces observed anomalies, typically with strong regularization because gravity is non-unique. Assumptions: small anomalies, correct topography/terrain corrections if applied, and non-uniqueness managed by priors and constraints.</>
                              )}
                              {method.id === "em" && (
                                <>EM methods measure the frequency- or time-domain response of the subsurface to EM excitation, governed by Maxwell&apos;s equations. True 2D/3D EM requires solving Maxwell&apos;s equations in heterogeneous media (frequency- or time-domain) with appropriate boundary conditions and meshing. The current implementation is strictly 1D layered (Earth varies only with depth), which enables fast forward modeling and inversion for layered conductivity. Assumptions: lateral homogeneity; results are not valid for 2D/3D structures; no 2D/3D Maxwell solver is implemented.</>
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
                                <>Maxwell&apos;s equations (quasi-static approximation)<br />
                                ∇ × E = -∂B/∂t, ∇ × H = J + ∂D/∂t</>
                              )}
                              {method.id === "magnetics" && (
                                <>ΔT = |B_total| - |B_reference|<br />
                                where B_total includes anomaly from subsurface magnetization</>
                              )}
                              {method.id === "gravity" && (
                                <>Δg = G ∫∫∫ (ρ(r&apos;) / |r - r&apos;|²) dV&apos;<br />
                                where G is gravitational constant, ρ is density</>
                              )}
                              {method.id === "em" && (
                                <>Maxwell&apos;s equations (frequency domain)<br />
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
                            <strong className="text-white/90">Implementation Status:</strong>
                            <p className="mt-1">
                              {method.id === "ert_ip" && (
                                <>Available: QC metrics, plots and observation admission. Synthetic candidate: bounded 2.5D forward and regularized inversion; field use is not enabled.</>
                              )}
                              {method.id === "seismic" && (
                                <>Forward: Eikonal equation solved via Fast Marching Method (FMM) per shot. Sensitivities: backtrace along -∇T to build sparse path-length matrix per iteration. Inversion: outer nonlinear loop (update slowness), inner LSQR/CG solve with smoothness + damping. Outputs: 2D velocity section, ray coverage, observed vs predicted, residual maps.</>
                              )}
                              {method.id === "gpr" && (
                                <>Processing: DC removal, dewow, time-zero correction, FFT bandpass magnitude masking (deterministic), gain (SEC/AGC), background removal. Depth conversion: z = v t / 2 (constant v) or layered v. Outputs: raw/processed radargrams, depth section, QC + processing report.</>
                              )}
                              {method.id === "magnetics" && (
                                <>Forward: 3D voxel forward model with rectangular prism approximation. Inversion: regularized linear least squares (LSQR/CG) for susceptibility. Outputs: 3D susceptibility volume, slices, anomaly maps.</>
                              )}
                              {method.id === "gravity" && (
                                <>Forward: 3D voxel forward model with rectangular prism approximation. Inversion: regularized linear least squares (LSQR/CG) for density contrast. Outputs: 3D density volume, slices, anomaly maps.</>
                              )}
                              {method.id === "em" && (
                                <>Forward: 1D layered response. Inversion: 1D only. 2D/3D deferred (no Maxwell solver).</>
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
