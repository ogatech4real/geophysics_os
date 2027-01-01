"use client";

import { TopNav } from "@/components/TopNav";
import { ScientificCard } from "@/components/ScientificCard";
import { MethodCard } from "@/components/MethodCard";
import { WorkflowVisualization } from "@/components/WorkflowVisualization";
import { WaveformBackground } from "@/components/WaveformBackground";
import { GridField } from "@/components/GridField";
import { FlowLines } from "@/components/FlowLines";
import { BrandLogo } from "@/components/BrandLogo";
import { motion } from "framer-motion";
import Link from "next/link";

export default function HomePage() {
  return (
    <div className="min-h-screen bg-mesh vignette relative overflow-hidden">
      <TopNav />
      
      {/* Background graphics */}
      <GridField density="medium" animated={true} />
      <FlowLines direction="diagonal" count={4} />
      <div className="absolute inset-0 opacity-30">
        <WaveformBackground intensity="low" />
      </div>

      <main className="relative mx-auto max-w-7xl px-6 py-16">
        {/* Hero Section */}
        <section className="relative mb-20">
          <motion.div
            initial={{ opacity: 0, y: 30 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, ease: [0.16, 1, 0.3, 1] }}
            className="max-w-4xl"
          >
            <div className="mb-8">
              <BrandLogo size="lg" variant="icon-text" priority={true} showAnimation={true} />
            </div>
            <h1 className="text-5xl md:text-6xl font-bold tracking-tight text-white/95 mb-6 leading-tight">
              Geophysical Theory,
              <br />
              <span className="text-cyan-400/90">Implemented with Rigor</span>
            </h1>
            <p className="text-xl text-white/75 leading-relaxed mb-8 max-w-2xl">
              Geophysics OS is a computational operating system for geophysical investigations. 
              It transforms raw field data into reproducible, provenance-complete scientific outputs 
              through deterministic workflows.
            </p>
            <div className="flex flex-wrap gap-4">
              <Link
                href="/login"
                className="group relative rounded-xl border border-cyan-500/30 bg-cyan-500/10 px-6 py-3 text-sm font-medium text-cyan-300/90 hover:bg-cyan-500/15 hover:border-cyan-500/40 transition-all duration-200"
              >
                <span className="relative z-10">Start ERT QC</span>
                <motion.div
                  className="absolute inset-0 rounded-xl bg-cyan-500/20"
                  initial={{ opacity: 0 }}
                  whileHover={{ opacity: 1 }}
                  transition={{ duration: 0.2 }}
                />
              </Link>
              <Link
                href="/physics"
                className="rounded-xl border border-white/10 bg-white/5 px-6 py-3 text-sm font-medium text-white/80 hover:bg-white/10 hover:border-white/20 transition-all duration-200"
              >
                Explore Physics
              </Link>
              <Link
                href="/projects"
                className="rounded-xl border border-white/10 bg-white/5 px-6 py-3 text-sm font-medium text-white/80 hover:bg-white/10 hover:border-white/20 transition-all duration-200"
              >
                View Projects
              </Link>
            </div>
          </motion.div>
        </section>

        {/* What is Geophysics OS */}
        <section className="mb-20">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.2 }}
          >
            <h2 className="text-3xl font-bold text-white/90 mb-4">What is Geophysics OS?</h2>
            <p className="text-lg text-white/70 mb-6 max-w-3xl leading-relaxed">
              Geophysics OS treats geophysical interpretation as a <strong>model-based inference problem</strong>. 
              Rather than embedding ad-hoc processing scripts, the platform enforces explicit modeling assumptions 
              for the enabled ERT quality-control workflow. Forward modelling, inversion and uncertainty research are separately qualified; they are not available as field-processing workflows.
            </p>
            <p className="text-base text-white/65 max-w-3xl leading-relaxed">
              Every computational action produces immutable artifacts with complete provenance: workflow version, 
              engine version, configuration hash, and dataset hashes. This enables exact reruns, auditable scientific 
              workflows, and long-term data stewardship.
            </p>
          </motion.div>
        </section>

        {/* Workflow Overview */}
        <section className="mb-20">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.3 }}
          >
            <h2 className="text-3xl font-bold text-white/90 mb-2">Workflow Structure</h2>
            <p className="text-base text-white/60 mb-8">
              Research workflow concept — current release enables ERT quality control only
            </p>
            <WorkflowVisualization />
          </motion.div>
        </section>

        {/* Method coverage */}
        <section className="mb-20">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.4 }}
          >
            <h2 className="text-3xl font-bold text-white/90 mb-2">Supported Geophysical Methods</h2>
            <p className="text-base text-white/60 mb-8">
              ERT QC is available; the other method descriptions are educational research references, not enabled workflows
            </p>
            <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
              <MethodCard
                method="ERT/IP"
                fullName="Electrical Resistivity Tomography & Induced Polarization"
                description="ERT quality control and explicit observation admission. Bounded 2.5D inversion is a synthetic research candidate; field inversion is disabled."
                status="reference"
                href="/physics/ert_ip"
                icon="⚡"
              />
              <MethodCard
                method="Seismic"
                fullName="Seismic Wave Propagation"
                description="1D layered travel-time forward model. Baseline implementation for refraction and reflection surveys."
                status="baseline"
                href="/physics/seismic"
                icon="🌊"
              />
              <MethodCard
                method="GPR"
                fullName="Ground Penetrating Radar"
                description="1D time-to-depth mapping with reflectivity model. Baseline implementation for radargram generation."
                status="baseline"
                href="/physics/gpr"
                icon="📡"
              />
              <MethodCard
                method="Magnetics"
                fullName="Magnetic Field Methods"
                description="2D prism/dipole anomaly forward model. Baseline implementation for total field anomaly computation."
                status="baseline"
                href="/physics/magnetics"
                icon="🧲"
              />
              <MethodCard
                method="Gravity"
                fullName="Gravity Field Methods"
                description="2D slab/prism Bouguer anomaly forward model. Baseline implementation for density contrast imaging."
                status="baseline"
                href="/physics/gravity"
                icon="⬇️"
              />
              <MethodCard
                method="EM"
                fullName="Electromagnetic Methods"
                description="1D layered apparent conductivity/resistivity forward model. Baseline implementation for frequency-domain EM."
                status="baseline"
                href="/physics/em"
                icon="📶"
              />
            </div>
          </motion.div>
        </section>

        {/* Reproducibility Emphasis */}
        <section className="mb-20">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.5 }}
          >
            <ScientificCard
              variant="accent"
              title="Reproducibility & Scientific Integrity"
              subtitle="Every result is fully reproducible"
            >
              <div className="space-y-4">
                <p className="text-base text-white/75 leading-relaxed">
                  Geophysics OS ensures complete reproducibility through deterministic computation and 
                  comprehensive provenance tracking. Every run is uniquely identified by:
                </p>
                <ul className="space-y-2 text-sm text-white/70">
                  <li className="flex items-start gap-2">
                    <span className="text-cyan-400/80 mt-0.5">•</span>
                    <span><strong>Dataset hashes</strong>: Raw and normalized dataset SHA-256 hashes</span>
                  </li>
                  <li className="flex items-start gap-2">
                    <span className="text-cyan-400/80 mt-0.5">•</span>
                    <span><strong>Config hash</strong>: Deterministic hash of workflow configuration</span>
                  </li>
                  <li className="flex items-start gap-2">
                    <span className="text-cyan-400/80 mt-0.5">•</span>
                    <span><strong>Workflow version</strong>: Exact version of workflow handler</span>
                  </li>
                  <li className="flex items-start gap-2">
                    <span className="text-cyan-400/80 mt-0.5">•</span>
                    <span><strong>Engine version</strong>: Physics engine version for forward/inverse models</span>
                  </li>
                  <li className="flex items-start gap-2">
                    <span className="text-cyan-400/80 mt-0.5">•</span>
                    <span><strong>Artifact hashes</strong>: Content SHA-256 for all outputs</span>
                  </li>
                </ul>
                <div className="pt-2">
                  <Link
                    href="/docs/reproducibility"
                    className="text-sm text-cyan-400/90 hover:text-cyan-300 underline"
                  >
                    Read the reproducibility guide →
                  </Link>
                </div>
              </div>
            </ScientificCard>
          </motion.div>
        </section>

        {/* Who It's For */}
        <section className="mb-12">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.6 }}
            className="grid gap-6 md:grid-cols-2"
          >
            <ScientificCard
              title="For Researchers"
              subtitle="Academic & industrial research"
            >
              <p className="text-sm text-white/70 leading-relaxed">
                Publish reproducible results with complete provenance. Every workflow execution 
                produces publication-ready artifacts with full traceability from raw data to 
                final interpretation.
              </p>
            </ScientificCard>
            <ScientificCard
              title="For Practitioners"
              subtitle="Consulting & site investigation"
            >
              <p className="text-sm text-white/70 leading-relaxed">
                Standardize workflows across projects. Generate defensible deliverables with 
                immutable audit trails. Scale from single-site investigations to multi-project 
                portfolios.
              </p>
            </ScientificCard>
          </motion.div>
        </section>
      </main>
    </div>
  );
}
