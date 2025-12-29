"use client";

import { NeonCard } from "@/components/NeonCard";
import { motion } from "framer-motion";

export function AIAssistantPanel() {
  return (
    <NeonCard title="AI Copilot (planned)" className="overflow-hidden">
      <div className="text-sm text-white/70">
        A guided, explainable assistant that accelerates geophysical workflows without compromising scientific rigor.
      </div>

      <div className="mt-4 grid gap-3">
        <div className="rounded-xl border border-white/10 bg-white/5 p-4">
          <div className="text-xs font-semibold text-white/80">What it helps you do</div>
          <ul className="mt-2 list-disc pl-5 text-sm text-white/70">
            <li>Flag QC anomalies and propose likely causes with evidence</li>
            <li>Recommend inversion parameters with a traceable rationale</li>
            <li>Draft report sections referencing run artifacts and provenance</li>
          </ul>
        </div>

        <motion.div
          className="rounded-xl border border-white/10 bg-white/5 p-4"
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.25 }}
        >
          <div className="text-xs font-semibold text-white/80">Trust and control</div>
          <div className="mt-2 text-sm text-white/70">
            The copilot will only use project metadata and approved artifacts. It will not invent measurements or overwrite your data.
          </div>
          <div className="mt-3 text-xs text-white/60">
            Next step: AI gateway route with guardrails, citations-to-artifacts, and audit logging.
          </div>
        </motion.div>
      </div>
    </NeonCard>
  );
}
