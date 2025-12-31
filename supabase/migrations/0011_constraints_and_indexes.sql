-- 0011_constraints_and_indexes.sql
-- Add constraints and performance indexes

-- ============================================================================
-- Artifact Constraints
-- ============================================================================

-- Partial unique index: only one qc_summary and normalized_dataset per run
-- This enforces "one artifact type per run" for singleton types
CREATE UNIQUE INDEX IF NOT EXISTS idx_artifacts_run_type_unique 
ON public.artifacts(run_id, type) 
WHERE type IN ('qc_summary', 'normalized_dataset');

-- ============================================================================
-- Performance Indexes
-- ============================================================================

-- Artifacts indexes
CREATE INDEX IF NOT EXISTS idx_artifacts_run_type ON public.artifacts(run_id, type);
CREATE INDEX IF NOT EXISTS idx_artifacts_content_sha ON public.artifacts(content_sha256);
CREATE INDEX IF NOT EXISTS idx_artifacts_created_by ON public.artifacts(created_by);

-- Datasets indexes
CREATE INDEX IF NOT EXISTS idx_datasets_project_method ON public.datasets(project_id, method);
CREATE INDEX IF NOT EXISTS idx_datasets_created_by ON public.datasets(created_by);
CREATE INDEX IF NOT EXISTS idx_datasets_workspace ON public.datasets(workspace_id);

-- Jobs indexes (critical for queue polling)
CREATE INDEX IF NOT EXISTS idx_jobs_status_created ON public.jobs(status, created_at);
-- Partial index for queued jobs (hot path optimization)
CREATE INDEX IF NOT EXISTS idx_jobs_queued ON public.jobs(created_at)
WHERE status = 'queued';
CREATE INDEX IF NOT EXISTS idx_jobs_run_id ON public.jobs(run_id);

-- Runs indexes
CREATE INDEX IF NOT EXISTS idx_runs_project_status ON public.runs(project_id, status);
CREATE INDEX IF NOT EXISTS idx_runs_workflow_status ON public.runs(workflow_name, status);
CREATE INDEX IF NOT EXISTS idx_runs_created_by ON public.runs(created_by);
CREATE INDEX IF NOT EXISTS idx_runs_workspace ON public.runs(workspace_id);
CREATE INDEX IF NOT EXISTS idx_runs_dataset_id ON public.runs(dataset_id);

-- Ingestions indexes
CREATE INDEX IF NOT EXISTS idx_ingestions_dataset_status ON public.ingestions(dataset_id, status);
CREATE INDEX IF NOT EXISTS idx_ingestions_status ON public.ingestions(status)
WHERE status = 'queued';
CREATE INDEX IF NOT EXISTS idx_ingestions_created_by ON public.ingestions(created_by);

-- Projects indexes
CREATE INDEX IF NOT EXISTS idx_projects_workspace_created ON public.projects(workspace_id, created_by);
CREATE INDEX IF NOT EXISTS idx_projects_created_at ON public.projects(created_at);

