"use client";

import { NeonCard } from "@/components/NeonCard";
import { motion } from "framer-motion";

/**
 * UI-only placeholder for an AI assistant experience.
 * In production, wire this to an AI gateway that:
 * - reads project context (metadata only),
 * - suggests QC/inversion parameters,
 * - drafts report sections with citations to provenance artifacts.
 */
export function AIAssistantPanel() {
  return (
    <NeonCard title="AI Assistant (placeholder)" className="overflow-hidden">
      <div className="text-sm text-white/70">
        This panel is designed for explainable suggestions:
        <ul className="mt-2 list-disc pl-5">
          <li>QC anomalies and likely causes</li>
          <li>Parameter recommendations with traceable rationale</li>
          <li>Auto-drafted report sections referencing artifacts</li>
        </ul>
      </div>
      <motion.div
        className="mt-4 rounded-xl border border-white/10 bg-white/5 p-4 text-xs text-white/60"
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ delay: 0.2 }}
      >
        Next step: add an AI Gateway route handler with guardrails and audit logging.
      </motion.div>
    </NeonCard>
  );
}
