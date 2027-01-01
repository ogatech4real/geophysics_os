import { hashConfig } from "../utils/hashing.ts";
import { EXPORT_SCHEMA, MAX_EXPORT_BYTES, MAX_EXPORT_FILE_BYTES } from "./manifest.ts";
import type { ExportDescriptor, ExportFile, ExportLocation } from "./manifest.ts";

type Row = Record<string, unknown>;
const obj = (value: unknown): Row => {
  if (!value || typeof value !== "object" || Array.isArray(value)) throw new Error("Missing committed record");
  return value as Row;
};
const same = (a: unknown, b: unknown) => {
  if (a === null || a === undefined || a !== b) throw new Error("Publication linkage mismatch");
};
const str = (x: unknown): string => {
  if (typeof x !== "string" || !x) throw new Error("Missing committed field");
  return x;
};
const digest = (x: unknown) => {
  const s = str(x);
  if (!/^[a-f0-9]{64}$/.test(s)) throw new Error("Invalid committed digest");
  return s;
};
const guid = (x: unknown) => {
  const s = str(x);
  if (!/^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/.test(s)) throw new Error("Invalid committed ID");
  return s;
};
function size(x: unknown): number {
  if (typeof x !== "number" || !Number.isSafeInteger(x) || x <= 0 || x > MAX_EXPORT_FILE_BYTES) throw new Error("Invalid or oversized committed file");
  return x;
}

// Derive all locations solely from exact committed run/attempt/revision records.
// No mutable dataset pointer, client-supplied path, or staged object is eligible.
export function buildExportDescriptor(owner: string, run: Row, input: Row, revision: Row, jobs: Row[], artifacts: Row[]): ExportDescriptor {
  same(run.created_by, owner);
  same(run.status, "succeeded");
  same(run.workflow_name, "ert_qc");
  const runId = guid(run.id), datasetId = guid(run.dataset_id), projectId = guid(run.project_id);
  const inputId = guid(run.input_revision_id);
  same(inputId, datasetId);
  for (const row of [input, revision]) {
    same(row.created_by, owner);
    same(row.workspace_id, run.workspace_id);
    same(row.project_id, projectId);
    same(row.dataset_id, datasetId);
  }
  same(revision.run_id, runId);
  same(revision.input_revision_id, inputId);
  const config = obj(run.config);
  const configHash = digest(run.config_hash);
  same(hashConfig(config), configHash);
  same(revision.config_hash, configHash);
  const workflowVersion = str(run.workflow_version), engineVersion = str(run.engine_version), workerVersion = str(run.worker_version);
  same(revision.workflow_version, workflowVersion);
  same(revision.engine_version, engineVersion);
  same(revision.worker_version, workerVersion);
  const attempt = revision.attempt;
  if (typeof attempt !== "number" || ![1, 2, 3].includes(attempt)) throw new Error("Invalid publication attempt");
  const rawHash = digest(input.raw_sha256), normHash = digest(revision.normalized_dataset_sha256);
  same(revision.raw_dataset_sha256, rawHash);
  const rawPath = `${owner}/${datasetId}/${rawHash}/raw`;
  const normalizedPath = `${owner}/${datasetId}/${runId}/attempt-${attempt}/${normHash}/normalized.json`;
  same(input.snapshot_uri, "supabase://datasets-input/" + rawPath);
  same(revision.normalized_uri, "supabase://datasets-norm/" + normalizedPath);
  same(config.raw_sha256, rawHash);
  same(config.input_revision_id, inputId);
  same(config.raw_uri, input.snapshot_uri);
  const format = str(input.format);
  same(config.format, format);
  if (!["ert-observation-package/v1", "csv", "auto-detect", "syscal"].includes(format)) throw new Error("Unsupported committed input format");
  const matching = jobs.filter(j => j.kind === "workflow");
  if (matching.length !== 1) throw new Error("Expected one committed workflow job");
  const job = matching[0];
  same(job.status, "succeeded");
  same(job.run_id, runId);
  same(job.created_by, owner);
  same(job.workspace_id, run.workspace_id);
  same(job.attempts, attempt);
  const completion = obj(job.completion_manifest);
  const dataset = obj(completion.dataset);
  same(dataset.id, datasetId);
  same(dataset.raw_dataset_sha256, rawHash);
  same(dataset.normalized_dataset_sha256, normHash);
  same(dataset.normalized_uri, revision.normalized_uri);
  if (!Array.isArray(completion.artifacts) || completion.artifacts.length !== artifacts.length ||
      artifacts.length < 1 || artifacts.length > 100) throw new Error("Committed artifact count mismatch");

  const files: ExportFile[] = [];
  const locations: ExportLocation[] = [];
  function add(file: ExportFile, bucket: ExportLocation["bucket"], path: string) {
    if (files.some(f => f.name === file.name)) throw new Error("Duplicate export name");
    files.push(file);
    locations.push({name: file.name, bucket, path});
  }
  add({name: format === "ert-observation-package/v1" ? "input/raw.json" : "input/raw.csv", role: "raw_input",
    sha256: rawHash, size_bytes: size(input.size_bytes)}, "datasets-input", rawPath);
  // The committed revision stores the hash, not byte length; measure the
  // bounded verified download before writing the portable ZIP manifest.
  add({name: "data/normalized.json", role: "normalized_dataset", sha256: normHash, size_bytes: null}, "datasets-norm", normalizedPath);

  const manifestArtifacts = completion.artifacts.map(obj);
  const consumed = new Set<string>();
  let summaryCount = 0;
  for (const row of artifacts) {
    same(row.run_id, runId);
    same(row.created_by, owner);
    same(row.workspace_id, run.workspace_id);
    same(row.bucket, "artifacts");
    const hash = digest(row.content_sha256), path = str(row.path);
    same(row.uri, "supabase://artifacts/" + path);
    const prefix = `${owner}/${runId}/attempt-${attempt}/${hash}/`;
    if (!path.startsWith(prefix) || consumed.has(path)) throw new Error("Invalid committed artifact path");
    consumed.add(path);
    const entries = manifestArtifacts.filter(a => a.path === path);
    if (entries.length !== 1) throw new Error("Artifact not in commit manifest");
    const entry = entries[0];
    same(entry.content_sha256, hash);
    same(entry.type, row.type);
    const meta = obj(row.metadata), committedMeta = obj(entry.metadata);
    same(meta.bytes, committedMeta.bytes);
    same(meta.content_type, committedMeta.content_type);
    same(meta.engine_version, engineVersion);
    same(meta.worker_version, workerVersion);
    same(meta.attempt, attempt);
    const relative = path.slice(prefix.length);
    if (row.type === "qc_summary") {
      same(relative, "qc_summary/qc_summary.json");
      same(meta.content_type, "application/json");
      same(hash, revision.qc_summary_sha256);
      same(meta.config_hash, configHash);
      same(meta.input_revision_id, inputId);
      same(meta.raw_sha256, rawHash);
      same(meta.normalized_sha256, normHash);
      summaryCount++;
      add({name:"qc/qc_summary.json", role:"qc_summary", sha256:hash, size_bytes:size(meta.bytes)}, "artifacts", path);
    } else if (row.type === "qc_plot") {
      if (!/^plots\/qc_plot_[A-Za-z0-9_-]+\.png$/.test(relative)) throw new Error("Invalid QC plot location");
      same(meta.content_type, "image/png");
      add({name:"qc/" + relative, role:"qc_plot", sha256:hash, size_bytes:size(meta.bytes)}, "artifacts", path);
    } else throw new Error("Unsupported artifact type");
  }
  if (summaryCount !== 1 || consumed.size !== manifestArtifacts.length) throw new Error("Incomplete publication");
  if (files.reduce((sum,f)=> sum + (f.size_bytes ?? 0),0) > MAX_EXPORT_BYTES) throw new Error("Export exceeds size limit");
  files.sort((a,b)=>a.name < b.name ? -1 : a.name > b.name ? 1 : 0);
  locations.sort((a,b)=>a.name < b.name ? -1 : a.name > b.name ? 1 : 0);
  return { manifest: {
    schema: EXPORT_SCHEMA, run_id: runId, project_id: projectId, dataset_id: datasetId,
    input_revision_id:inputId, input_format:format, workflow_version:workflowVersion, engine_version:engineVersion, worker_version:workerVersion,
    attempt, published_at:str(revision.published_at), config_hash:configHash, config,
    scientific_scope:"ert_qc_only", field_inversion_qualified:false, files,
  }, locations };
}
