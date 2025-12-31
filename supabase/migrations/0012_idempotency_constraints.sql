-- 0012_idempotency_constraints.sql
-- Add constraints for idempotency and concurrency safety

-- Partial unique index for singleton artifacts (only one qc_summary per run)
CREATE UNIQUE INDEX IF NOT EXISTS idx_artifacts_run_type_singleton 
ON public.artifacts(run_id, type) 
WHERE type IN ('qc_summary', 'inversion_model');

-- Unique constraint on (run_id, type, path) for all artifacts
-- This prevents duplicate artifacts with same path
CREATE UNIQUE INDEX IF NOT EXISTS idx_artifacts_run_type_path 
ON public.artifacts(run_id, type, path);

-- Add attempts column to jobs if not exists (for retry tracking)
DO $$ 
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name = 'jobs' AND column_name = 'attempts'
    ) THEN
        ALTER TABLE public.jobs ADD COLUMN attempts integer NOT NULL DEFAULT 1;
    END IF;
END $$;

-- Add next_run_at column to jobs if not exists (for backoff scheduling)
DO $$ 
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name = 'jobs' AND column_name = 'next_run_at'
    ) THEN
        ALTER TABLE public.jobs ADD COLUMN next_run_at timestamptz;
    END IF;
END $$;

-- Index for retry scheduling
CREATE INDEX IF NOT EXISTS idx_jobs_retry ON public.jobs(next_run_at, status)
WHERE status = 'queued' AND next_run_at IS NOT NULL;

-- Comments
COMMENT ON COLUMN public.jobs.attempts IS 'Number of processing attempts';
COMMENT ON COLUMN public.jobs.next_run_at IS 'Scheduled time for next retry attempt';

