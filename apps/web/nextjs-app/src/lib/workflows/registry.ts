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
  {
    name: "ert_qc",
    version: "0.1.0",
    description: "ERT QC workflow (will be implemented in Phase 1-2).",
    configSchema: z.object({
      dataset_id: z.string().uuid().optional(),
      method: z.string().optional(),
      format: z.string().optional(),
    }),
    expectedArtifacts: ["qc_summary.json"],
  },
];
