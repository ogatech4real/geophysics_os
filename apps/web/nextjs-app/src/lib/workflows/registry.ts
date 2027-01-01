import { z } from "zod";
import type { WorkflowPlugin } from "./types";

// Public release admission, not the internal research-handler registry.
// Changes must be paired with the SQL and worker release gates.
export const ERT_QC_WORKFLOW = "ert_qc";
export const ERT_OBSERVATION_PACKAGE_FORMAT = "ert-observation-package/v1";
export const MAX_ERT_INPUT_BYTES = 20 * 1024 * 1024;
export const ERT_LEGACY_FORMATS = ["csv", "auto-detect", "syscal"] as const;
export const ERT_INPUT_FORMATS = [...ERT_LEGACY_FORMATS, ERT_OBSERVATION_PACKAGE_FORMAT] as const;

export function isSupportedErtInput(method: unknown, format: unknown, filename: string): boolean {
  if (format === ERT_OBSERVATION_PACKAGE_FORMAT) {
    return method === "ert" && filename.toLowerCase().endsWith(".json");
  }
  return (method === "ert" || method === "ert_ip")
    && ERT_LEGACY_FORMATS.some(value => value === format)
    && filename.toLowerCase().endsWith(".csv");
}

export function isSupportedInputSize(size: number): boolean {
  return Number.isSafeInteger(size) && size >= 1 && size <= MAX_ERT_INPUT_BYTES;
}

export const Workflows: WorkflowPlugin[] = [
  {
    name: ERT_QC_WORKFLOW,
    version: "0.1.0",
    description: "ERT quality control and observation package admission; not field inversion.",
    configSchema: z.object({
      dataset_id: z.guid().optional(),
      method: z.string().optional(),
      format: z.string().optional(),
    }),
    expectedArtifacts: ["qc_summary.json"],
  },
];
