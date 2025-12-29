"use client";

import { useState } from "react";
import { motion } from "framer-motion";
import { NeonCard } from "@/components/NeonCard";

const tabs = [
  {
    id: "workflow",
    label: "Workflows",
    title: "Ingest → QC → Inversion → Uncertainty → Reporting",
    body: "Standardize investigations from field data to report. Every run produces traceable artifacts and consistent outputs.",
  },
  {
    id: "repro",
    label: "Reproducibility",
    title: "Provenance-first by design",
    body: "Each result is tied to the workflow config, code reference, timestamps, and artifacts—built for defensible decisions and publication.",
  },
  {
    id: "ops",
    label: "Execution",
    title: "Serverless UI, external compute workers",
    body: "UI/API run on Vercel; heavy computation runs in workers. You scale compute independently without bloating the web tier.",
  },
  {
    id: "outputs",
    label: "Outputs",
    title: "QC summaries, sections/volumes, and reports",
    body: "Generate structured QC, intermediate products, and final reporting artifacts suitable for industry deliverables and academic reproducibility.",
  },
];

export function ValueTabs() {
  const [active, setActive] = useState(tabs[0]);

  return (
    <NeonCard className="p-0">
      <div className="flex flex-wrap gap-2 border-b border-white/10 p-4">
        {tabs.map((t) => {
          const on = t.id === active.id;
          return (
            <button
              key={t.id}
              onClick={() => setActive(t)}
              className={[
                "rounded-xl border px-3 py-1.5 text-xs",
                on ? "border-white/20 bg-white/10 text-white" : "border-white/10 bg-white/5 text-white/70 hover:bg-white/10",
              ].join(" ")}
            >
              {t.label}
            </button>
          );
        })}
      </div>

      <motion.div
        key={active.id}
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.25 }}
        className="p-6"
      >
        <div className="text-base font-semibold text-white/90">{active.title}</div>
        <p className="mt-2 text-sm text-white/70">{active.body}</p>

        <div className="mt-4 text-xs text-white/60">
          Learn the theory behind these workflows on the <a className="text-white/80 underline" href="/physics">Physics</a> page.
        </div>
      </motion.div>
    </NeonCard>
  );
}
