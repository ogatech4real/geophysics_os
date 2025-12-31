"use client";

import { TopNav } from "@/components/TopNav";
import { ScientificCard } from "@/components/ScientificCard";
import { ProjectsClient } from "./ProjectsClient";
import { GridField } from "@/components/GridField";
import { motion } from "framer-motion";
import { useEffect, useState } from "react";

export default function ProjectsPage() {
  const [projects, setProjects] = useState<any[]>([]);

  useEffect(() => {
    const base =
      process.env.NEXT_PUBLIC_VERCEL_URL
        ? "https://" + process.env.NEXT_PUBLIC_VERCEL_URL
        : "http://localhost:3000";

    fetch(`${base}/api/projects`, { cache: "no-store" })
      .then((res) => res.json())
      .then((data) => setProjects(data || []))
      .catch(() => setProjects([]));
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
          className="flex flex-wrap items-end justify-between gap-4 mb-8"
        >
          <div>
            <h1 className="text-3xl font-bold text-white/95 mb-2">Projects</h1>
            <p className="text-base text-white/70 leading-relaxed max-w-2xl">
              Projects are scientific workspaces that organize datasets, runs, and artifacts. 
              Each project maintains complete provenance for all computational workflows.
            </p>
          </div>
        </motion.div>

        <div className="mb-8">
          <ProjectsClient />
        </div>

        <div className="grid gap-6 md:grid-cols-2">
          {projects.length === 0 ? (
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.4, delay: 0.2 }}
              className="md:col-span-2"
            >
              <ScientificCard
                variant="subtle"
                title="No projects yet"
                subtitle="Create your first project to begin"
              >
                <div className="space-y-3 text-sm text-white/70">
                  <p>
                    Projects organize your geophysical investigations. Each project can contain:
                  </p>
                  <ul className="space-y-1.5 ml-4">
                    <li className="flex items-start gap-2">
                      <span className="text-cyan-400/80 mt-0.5">•</span>
                      <span><strong>Datasets</strong>: Raw and normalized geophysical data</span>
                    </li>
                    <li className="flex items-start gap-2">
                      <span className="text-cyan-400/80 mt-0.5">•</span>
                      <span><strong>Runs</strong>: Workflow executions (QC, inversion, interpretation)</span>
                    </li>
                    <li className="flex items-start gap-2">
                      <span className="text-cyan-400/80 mt-0.5">•</span>
                      <span><strong>Artifacts</strong>: Immutable outputs (plots, models, summaries)</span>
                    </li>
                  </ul>
                  <p className="pt-2 text-xs text-white/60">
                    Create a project above to start capturing runs, artifacts, and reports with full provenance.
                  </p>
                </div>
              </ScientificCard>
            </motion.div>
          ) : (
            projects.map((p: any, index: number) => (
              <motion.div
                key={p.id}
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.4, delay: index * 0.1 }}
              >
                <ScientificCard
                  title={p.name}
                  subtitle={p.description ? undefined : "No description"}
                  className="h-full"
                >
                  <div className="space-y-3">
                    {p.description && (
                      <p className="text-sm text-white/70 leading-relaxed">{p.description}</p>
                    )}
                    <div className="flex items-center justify-between pt-2 border-t border-white/10">
                      <span className="text-xs text-white/50 font-mono">{p.id.slice(0, 8)}...</span>
                      <a
                        className="text-xs text-cyan-400/90 hover:text-cyan-300 underline"
                        href={`/projects/${p.id}`}
                      >
                        View project →
                      </a>
                    </div>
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
