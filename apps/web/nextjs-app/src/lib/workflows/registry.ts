import { z } from "zod";
import type { WorkflowPlugin } from "./types";

export const Workflows: WorkflowPlugin[] = [
  {
    name: "qc_placeholder",
    version: "0.1.0",
    description: "Placeholder QC workflow (validates pipeline + provenance).",
    configSchema: z.object({
      notes: z.string().optional(),
    }),
    expectedArtifacts: ["qc_summary.json"],
  },
  {
    name: "ert_ip_placeholder",
    version: "0.1.0",
    description: "Placeholder ERT/IP workflow (adapter-first ingestion ready).",
    configSchema: z.object({
      array_type: z.string().optional(),
      electrode_spacing_m: z.number().optional(),
    }),
    expectedArtifacts: ["ert_qc.json", "ert_preview.png"],
  },
];
