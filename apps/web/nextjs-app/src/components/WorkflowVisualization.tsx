"use client";

import { motion } from "framer-motion";
import { ScientificCard } from "./ScientificCard";

const workflowSteps = [
  {
    id: "upload",
    label: "Upload",
    description: "Raw geophysical data",
    icon: "📤",
  },
  {
    id: "ingest",
    label: "Ingest",
    description: "Format detection & parsing",
    icon: "🔍",
  },
  {
    id: "qc",
    label: "QC",
    description: "Quality control & validation",
    icon: "✓",
  },
  {
    id: "inversion",
    label: "Inversion",
    description: "Model recovery",
    icon: "⚡",
  },
  {
    id: "interpretation",
    label: "Interpretation",
    description: "AI-assisted insights",
    icon: "🧠",
  },
  {
    id: "export",
    label: "Export",
    description: "Reproducible bundles",
    icon: "📦",
  },
];

export function WorkflowVisualization() {
  return (
    <div className="relative">
      {/* Flow lines (animated) */}
      <svg
        className="absolute inset-0 h-full w-full overflow-visible"
        style={{ zIndex: 0 }}
        viewBox="0 0 1000 200"
        preserveAspectRatio="none"
      >
        <motion.path
          d="M 50 100 Q 200 100 350 100 T 650 100 T 950 100"
          stroke="rgba(34,211,238,0.3)"
          strokeWidth="2"
          fill="none"
          strokeDasharray="5,5"
          initial={{ pathLength: 0, opacity: 0 }}
          animate={{ pathLength: 1, opacity: 1 }}
          transition={{ duration: 2, ease: "easeInOut" }}
        />
        {/* Animated dots along path */}
        {[0.2, 0.4, 0.6, 0.8].map((offset, i) => (
          <motion.circle
            key={i}
            r="3"
            fill="rgba(34,211,238,0.6)"
            initial={{ opacity: 0 }}
            animate={{
              opacity: [0, 1, 0],
              cx: 50 + offset * 900,
              cy: 100,
            }}
            transition={{
              duration: 3,
              repeat: Infinity,
              delay: i * 0.5,
              ease: "easeInOut",
            }}
          />
        ))}
      </svg>

      {/* Steps */}
      <div className="relative grid grid-cols-2 gap-4 md:grid-cols-3 lg:grid-cols-6">
        {workflowSteps.map((step, index) => (
          <motion.div
            key={step.id}
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.4, delay: index * 0.1 }}
          >
            <ScientificCard
              variant="subtle"
              className="text-center"
              title={
                <div className="flex flex-col items-center gap-2">
                  <span className="text-2xl">{step.icon}</span>
                  <span className="text-sm font-semibold">{step.label}</span>
                </div>
              }
            >
              <p className="mt-2 text-xs text-white/60">{step.description}</p>
            </ScientificCard>
          </motion.div>
        ))}
      </div>
    </div>
  );
}

