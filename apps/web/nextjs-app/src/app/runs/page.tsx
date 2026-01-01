"use client";

import { TopNav } from "@/components/TopNav";
import { RunsClient } from "./RunsClient";
import { GridField } from "@/components/GridField";
import { motion } from "framer-motion";
import { useEffect, useState, Suspense } from "react";

function baseUrl() {
  return process.env.NEXT_PUBLIC_VERCEL_URL
    ? "https://" + process.env.NEXT_PUBLIC_VERCEL_URL
    : "http://localhost:3000";
}

export default function RunsPage() {
  const [projects, setProjects] = useState<any[]>([]);
  const [runs, setRuns] = useState<any[]>([]);

  useEffect(() => {
    Promise.all([
      fetch(`${baseUrl()}/api/projects`, { cache: "no-store" })
        .then((res) => res.json())
        .catch(() => []),
      fetch(`${baseUrl()}/api/runs`, { cache: "no-store" })
        .then((res) => res.json())
        .catch(() => []),
    ]).then(([projData, runsData]) => {
      setProjects(projData || []);
      setRuns(runsData || []);
    });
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
            <h1 className="text-3xl font-bold text-white/95 mb-2">Runs</h1>
            <p className="text-base text-white/70 leading-relaxed max-w-2xl">
              Runs are workflow executions that transform datasets into scientific outputs. 
              Each run represents a single computational workflow: QC, inversion, interpretation, 
              or data processing. Runs move through states: <span className="text-amber-400/80">queued</span> → 
              <span className="text-cyan-400/80"> running</span> → <span className="text-emerald-400/80">succeeded</span> or 
              <span className="text-red-400/80"> failed</span>.
            </p>
          </div>
        </motion.div>

        <Suspense fallback={<div className="text-white/70">Loading runs...</div>}>
          <RunsClient initialProjects={projects} initialRuns={runs} />
        </Suspense>
      </main>
    </div>
  );
}
