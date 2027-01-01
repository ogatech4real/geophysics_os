import assert from "node:assert/strict";
import { test } from "node:test";
import { z } from "zod";
import {
  RunCreateSchema, WorkflowPayloadSchema, InterpretationOutputSchema,
  InterpretationArtifactSchema, ArtifactMetadataSchema,
} from "../src/lib/contracts.ts";
import { ProjectCreateSchema } from "../src/lib/schemas.ts";
import { Workflows, isSupportedErtInput, isSupportedInputSize, MAX_ERT_INPUT_BYTES } from "../src/lib/workflows/registry.ts";

const id = "a4edcbf1-029a-42c3-8fe0-8e24329e3025";
const legacyId = "00000000-0000-0000-0000-000000000001";
const config = { method: "ERT", count: 4, nested: { values: [1, 2, null] } };
const interpretation = {
  summary: "QC completed", key_findings: ["Verified"],
  qc_flags: [], recommended_next_steps: ["Review plots"],
};

test("run creation retains arbitrary JSON configuration and nullable project ID", () => {
  const payload = { project_id: null, workflow_name: "ert_qc", config };
  assert.deepEqual(RunCreateSchema.parse(payload), payload);
  assert.equal(RunCreateSchema.safeParse({ ...payload, project_id: legacyId }).success, true);
});

test("run creation rejects malformed IDs, missing configuration and array configuration", () => {
  const base = { project_id: id, workflow_name: "ert_qc", config };
  for (const bad of [
    { ...base, project_id: "invalid" }, { ...base, config: undefined },
    { ...base, config: [] }, { ...base, workflow_name: "" },
  ]) assert.equal(RunCreateSchema.safeParse(bad).success, false);
});

test("worker payload preserves optional linkage and arbitrary nested configuration", () => {
  const payload = { workflow_name: "ert_qc", config, run_id: id, dataset_id: legacyId };
  assert.deepEqual(WorkflowPayloadSchema.parse(payload), payload);
  assert.equal(WorkflowPayloadSchema.safeParse({ ...payload, workspace_id: "invalid" }).success, false);
});

test("interpretation schema accepts the current output and rejects non-string findings", () => {
  assert.deepEqual(InterpretationOutputSchema.parse(interpretation), interpretation);
  const parsed = InterpretationOutputSchema.safeParse({ ...interpretation, key_findings: [42] });
  assert.equal(parsed.success, false);
  assert.ok(parsed.error instanceof z.ZodError);
  assert.deepEqual(parsed.error.issues[0].path, ["key_findings", 0]);
});

test("interpretation artifact preserves provenance and validates source IDs", () => {
  const artifact = {
    type: "interpretation", generated_at: "2026-01-01T00:00:00Z",
    run_id: id, source_qc_artifact_id: legacyId, interpretation,
    prompt_version: "1.0.0", model_id: "test-model", input_artifact_sha256: "test-hash",
  };
  assert.deepEqual(InterpretationArtifactSchema.parse(artifact), artifact);
  assert.equal(InterpretationArtifactSchema.safeParse({ ...artifact, source_qc_artifact_id: "invalid" }).success, false);
});

test("project creation preserves flattened validation details and input boundaries", () => {
  assert.deepEqual(ProjectCreateSchema.parse({ name: "ERT survey", description: null }), { name: "ERT survey", description: null });
  const parsed = ProjectCreateSchema.safeParse({ name: "X", description: "A".repeat(2001) });
  assert.equal(parsed.success, false);
  const details = z.flattenError(parsed.error);
  assert.ok(details.fieldErrors.name.length);
  assert.ok(details.fieldErrors.description.length);
});

test("artifact metadata accepts provenance and rejects invalid byte counts", () => {
  const metadata = { content_type: "application/json", bytes: 12, engine_version: "0.2.0" };
  assert.deepEqual(ArtifactMetadataSchema.parse(metadata), metadata);
  assert.equal(ArtifactMetadataSchema.safeParse({ ...metadata, bytes: "12" }).success, false);
});

test("workflow registry accepts legacy dataset ID format and rejects malformed IDs", () => {
  assert.deepEqual(Workflows.map(workflow => workflow.name), ["ert_qc"]);
  const ert = Workflows.find((workflow) => workflow.name === "ert_qc");
  assert.ok(ert);
  assert.equal(ert.configSchema.safeParse({ dataset_id: legacyId }).success, true);
  assert.equal(ert.configSchema.safeParse({ dataset_id: "invalid" }).success, false);
});

test("run creation accepts the authoritative top-level dataset ID", () => {
  const payload = { project_id: id, dataset_id: legacyId, workflow_name: "ert_qc", config: {} };
  assert.deepEqual(RunCreateSchema.parse(payload), payload);
  assert.equal(RunCreateSchema.safeParse({ ...payload, dataset_id: "bad" }).success, false);
});

test("deterministic config hashing includes nested fields and array order", async () => {
  const { hashConfig } = await import("../src/lib/utils/hashing.ts");
  assert.equal(hashConfig({ b: [1,2], a: { y: 2, x: 1 } }), hashConfig({ a: { x: 1, y: 2 }, b: [1,2] }));
  assert.notEqual(hashConfig({ a: { x: 1 } }), hashConfig({ a: { x: 2 } }));
  assert.notEqual(hashConfig({ a: [1,2] }), hashConfig({ a: [2,1] }));
});

test("R09B harness reads real Node environment and preserves disposable-stack guards", async () => {
  const { verifyErtWorkflow } = await import("./r09b-ert-workflow.mjs");
  const savedFlag = process.env.GEO_R09B_QA;
  const savedUrl = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const stop = new Error("Reached synthetic upload boundary");
  let uploads = 0;
  const inputs = {
    a: { id: "fixture-user", sdk: { storage: { from: () => ({
      upload: async () => { uploads++; throw stop; },
    }) } } },
    aProject: { id: "fixture-project" },
  };
  try {
    delete process.env.GEO_R09B_QA;
    process.env.NEXT_PUBLIC_SUPABASE_URL = "http://127.0.0.1:54321";
    await assert.rejects(verifyErtWorkflow(inputs), { code: "ERR_ASSERTION", expected: "1" });
    process.env.GEO_R09B_QA = "1";
    process.env.NEXT_PUBLIC_SUPABASE_URL = "https://not-disposable.invalid";
    await assert.rejects(verifyErtWorkflow(inputs), { code: "ERR_ASSERTION", expected: "http://127.0.0.1:54321" });
    assert.equal(uploads, 0);

    process.env.NEXT_PUBLIC_SUPABASE_URL = "http://127.0.0.1:54321";
    await assert.rejects(verifyErtWorkflow(inputs), error => error === stop);
    assert.equal(uploads, 1);
  } finally {
    if (savedFlag === undefined) delete process.env.GEO_R09B_QA;
    else process.env.GEO_R09B_QA = savedFlag;
    if (savedUrl === undefined) delete process.env.NEXT_PUBLIC_SUPABASE_URL;
    else process.env.NEXT_PUBLIC_SUPABASE_URL = savedUrl;
  }
});

test("R09B unnormalized dataset contract accepts the database defaults and rejects false outputs", async () => {
  const { assertUnnormalizedDataset } = await import("./r09b-ert-workflow.mjs");
  const fresh = { normalized_uri: "", normalized_dataset_sha256: null };
  assert.doesNotThrow(() => assertUnnormalizedDataset(fresh));
  for (const invalid of [
    undefined,
    {},
    { ...fresh, normalized_uri: null },
    { ...fresh, normalized_uri: "supabase://datasets-norm/fixture/normalized.json" },
    { ...fresh, normalized_dataset_sha256: "a".repeat(64) },
  ]) assert.throws(() => assertUnnormalizedDataset(invalid), { code: "ERR_ASSERTION" });
});


test("release input admission is limited to QC CSV and native DC observation JSON", () => {
  for (const f of ["csv", "auto-detect", "syscal"]) assert.ok(isSupportedErtInput("ert", f, "survey.CSV"));
  assert.ok(isSupportedErtInput("ert_ip", "csv", "survey.csv"));
  assert.ok(isSupportedErtInput("ert", "ert-observation-package/v1", "observations.json"));
  for (const [method, format, file] of [
    ["seismic", "csv", "survey.csv"], ["ert", "xlsx", "survey.xlsx"],
    ["ert", "csv", "survey.json"], ["ert_ip", "ert-observation-package/v1", "observations.json"],
    ["ert", "ert-observation-package/v2", "observations.json"],
  ]) assert.equal(isSupportedErtInput(method, format, file), false);
  for (const bad of [0, -1, NaN, 2.5, Infinity, MAX_ERT_INPUT_BYTES + 1]) assert.equal(isSupportedInputSize(bad), false);
  assert.ok(isSupportedInputSize(1));
  assert.ok(isSupportedInputSize(MAX_ERT_INPUT_BYTES));
});
