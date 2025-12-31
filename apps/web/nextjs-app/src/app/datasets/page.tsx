"use client";

import { TopNav } from "@/components/TopNav";
import { ScientificCard } from "@/components/ScientificCard";
import { GridField } from "@/components/GridField";
import { motion } from "framer-motion";
import { useEffect, useState } from "react";

function baseUrl() {
  return process.env.NEXT_PUBLIC_VERCEL_URL
    ? "https://" + process.env.NEXT_PUBLIC_VERCEL_URL
    : "http://localhost:3000";
}

export default function DatasetsPage() {
  const [datasets, setDatasets] = useState<any[]>([]);

  useEffect(() => {
    fetch(`${baseUrl()}/api/datasets`, { cache: "no-store" })
      .then((res) => res.json())
      .then((data) => setDatasets(data || []))
      .catch(() => setDatasets([]));
  }, []);

  return (
    <div className="min-h-screen bg-mesh vignette relative overflow-hidden">
      <TopNav />
      <GridField density="low" animated={false} />
      
      <main className="relative mx-auto max-w-6xl px-6 py-10">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5 }}
          className="mb-8"
        >
          <h1 className="text-3xl font-bold text-white/95 mb-2">Datasets</h1>
          <p className="text-base text-white/70 leading-relaxed max-w-2xl mb-4">
            Datasets are the foundation of geophysical investigations. Raw datasets are uploaded 
            from field instruments; normalized datasets are produced by the ingestion pipeline 
            with format detection, parsing, and canonicalization.
          </p>
          <div className="grid gap-4 md:grid-cols-2 mb-6">
            <ScientificCard variant="subtle" title="Raw Datasets" className="text-sm">
              <p className="text-white/70 leading-relaxed">
                Original data files as uploaded from instruments. Format may vary (CSV, SEG-Y, etc.). 
                Stored with SHA-256 hash for integrity verification.
              </p>
            </ScientificCard>
            <ScientificCard variant="subtle" title="Normalized Datasets" className="text-sm">
              <p className="text-white/70 leading-relaxed">
                Canonical, standardized representation of geophysical data. Produced by ingestion 
                pipeline with deterministic serialization. Enables reproducible workflows.
              </p>
            </ScientificCard>
          </div>
        </motion.div>

        <div className="grid gap-6 md:grid-cols-2">
          {datasets.length === 0 ? (
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.4, delay: 0.2 }}
              className="md:col-span-2"
            >
              <ScientificCard
                variant="subtle"
                title="No datasets yet"
                subtitle="Upload your first dataset to begin"
              >
                <div className="space-y-3 text-sm text-white/70">
                  <p>
                    Datasets are uploaded through the project interface. Once uploaded, the ingestion 
                    pipeline will:
                  </p>
                  <ul className="space-y-1.5 ml-4">
                    <li className="flex items-start gap-2">
                      <span className="text-cyan-400/80 mt-0.5">•</span>
                      <span>Detect format (Syscal, AGI, generic ERT CSV, etc.)</span>
                    </li>
                    <li className="flex items-start gap-2">
                      <span className="text-cyan-400/80 mt-0.5">•</span>
                      <span>Parse electrodes, measurements, geometry</span>
                    </li>
                    <li className="flex items-start gap-2">
                      <span className="text-cyan-400/80 mt-0.5">•</span>
                      <span>Canonicalize to standardized JSON</span>
                    </li>
                    <li className="flex items-start gap-2">
                      <span className="text-cyan-400/80 mt-0.5">•</span>
                      <span>Compute raw and normalized SHA-256 hashes</span>
                    </li>
                  </ul>
                  <p className="pt-2 text-xs text-white/60">
                    Upload datasets through a project to start workflow execution.
                  </p>
                </div>
              </ScientificCard>
            </motion.div>
          ) : (
            datasets.map((d: any, index: number) => (
              <motion.div
                key={d.id}
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.4, delay: index * 0.1 }}
              >
                <ScientificCard
                  title={`${d.method?.toUpperCase() || "Unknown"} • ${d.format || "Unknown Format"}`}
                  subtitle={d.normalized_uri ? "Normalized" : "Raw only"}
                  variant={d.normalized_uri ? "accent" : "default"}
                  className="h-full"
                >
                  <div className="space-y-3">
                    <div className="flex items-center gap-2 text-xs">
                      <span className="text-white/50 font-mono">{d.id.slice(0, 8)}...</span>
                      {d.normalized_uri && (
                        <span className="rounded px-1.5 py-0.5 bg-emerald-500/20 text-emerald-400/90 text-xs">
                          Normalized
                        </span>
                      )}
                    </div>
                    {d.raw_uri && (
                      <div className="text-xs text-white/60 break-all">
                        <span className="text-white/50">Raw URI:</span> {d.raw_uri}
                      </div>
                    )}
                    {d.normalized_uri && (
                      <div className="text-xs text-white/60 break-all">
                        <span className="text-white/50">Normalized URI:</span> {d.normalized_uri}
                      </div>
                    )}
                    {d.raw_sha256 && (
                      <div className="text-xs text-white/50 font-mono">
                        Raw hash: {d.raw_sha256.slice(0, 16)}...
                      </div>
                    )}
                    {d.normalized_sha256 && (
                      <div className="text-xs text-white/50 font-mono">
                        Normalized hash: {d.normalized_sha256.slice(0, 16)}...
                      </div>
                    )}
                  </div>
                </ScientificCard>
              </motion.div>
            ))
          )}
        </div>
      </main>
    </div>
  );
}
