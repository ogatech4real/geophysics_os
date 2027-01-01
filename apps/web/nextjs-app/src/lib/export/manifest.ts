// Portable descriptor; only the server-side builder knows database rows.
export const EXPORT_SCHEMA = "geophysics-os/ert-qc-export/v1";
export const MAX_EXPORT_BYTES = 64 * 1024 * 1024;
export const MAX_EXPORT_FILE_BYTES = 32 * 1024 * 1024;
export type ExportFile = {
  name: string;
  role: "raw_input" | "normalized_dataset" | "qc_summary" | "qc_plot";
  sha256: string;
  size_bytes: number | null;
};
export type ExportManifest = {
  schema: typeof EXPORT_SCHEMA;
  run_id: string;
  project_id: string;
  dataset_id: string;
  input_revision_id: string;
  input_format: string;
  workflow_version: string;
  worker_version: string;
  engine_version: string;
  attempt: number;
  published_at: string;
  config_hash: string;
  config: Record<string, unknown>;
  scientific_scope: "ert_qc_only";
  field_inversion_qualified: false;
  files: ExportFile[];
};
export type ExportLocation = { name: string; bucket: "datasets-input" | "datasets-norm" | "artifacts"; path: string };
export type ExportDescriptor = { manifest: ExportManifest; locations: ExportLocation[] };
