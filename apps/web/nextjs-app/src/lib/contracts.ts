/**
 * Contracts for Geophysics OS web application.
 * 
 * Zod schemas that match Python contracts for type safety and validation.
 */

import { z } from "zod";

// ============================================================================
// Run Creation Contracts
// ============================================================================

export const RunCreateSchema = z.object({
  project_id: z.guid().nullable(),
  dataset_id: z.guid().nullable().optional(),
  workflow_name: z.string().min(1),
  config: z.record(z.string(), z.unknown()),
});

export type RunCreate = z.infer<typeof RunCreateSchema>;

// ============================================================================
// Workflow Payload Contracts
// ============================================================================

export const WorkflowPayloadSchema = z.object({
  workflow_name: z.string(),
  workflow_version: z.string().optional(),
  run_id: z.guid().optional(),
  workspace_id: z.guid().optional(),
  created_by: z.guid().optional(),
  config: z.record(z.string(), z.unknown()),
  dataset_id: z.guid().optional(),
  method: z.string().optional(),
  format: z.string().optional(),
  raw_uri: z.string().optional(),
});

export type WorkflowPayload = z.infer<typeof WorkflowPayloadSchema>;

// ============================================================================
// Interpretation Output Contract
// ============================================================================

export const InterpretationOutputSchema = z.object({
  summary: z.string(),
  key_findings: z.array(z.string()),
  qc_flags: z.array(z.string()),
  recommended_next_steps: z.array(z.string()),
});

export type InterpretationOutput = z.infer<typeof InterpretationOutputSchema>;

// ============================================================================
// Interpretation Artifact Contract (with versioning)
// ============================================================================

export const InterpretationArtifactSchema = z.object({
  type: z.literal("interpretation"),
  generated_at: z.string(),
  run_id: z.guid(),
  source_qc_artifact_id: z.guid(),
  interpretation: InterpretationOutputSchema,
  // Versioning metadata
  prompt_version: z.string(),
  model_id: z.string(),
  input_artifact_sha256: z.string().optional(),
  workflow_name: z.string().optional(),
  workflow_version: z.string().optional(),
  engine_version: z.string().optional(),
});

export type InterpretationArtifact = z.infer<typeof InterpretationArtifactSchema>;

// ============================================================================
// Artifact Metadata Contract
// ============================================================================

export const ArtifactMetadataSchema = z.object({
  content_type: z.string(),
  bytes: z.number(),
  workflow_name: z.string().optional(),
  workflow_version: z.string().optional(),
  engine_version: z.string().optional(),
  config_hash: z.string().optional(),
  raw_sha256: z.string().optional(),
  normalized_sha256: z.string().optional(),
  worker_id: z.string().optional(),
  generated_at: z.string().optional(),
});

export type ArtifactMetadata = z.infer<typeof ArtifactMetadataSchema>;

