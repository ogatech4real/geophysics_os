-- 0010_reproducibility_columns.sql
-- Add columns required for publication-grade reproducibility

-- Add hash columns to datasets
ALTER TABLE public.datasets
  ADD COLUMN IF NOT EXISTS raw_dataset_sha256 text,
  ADD COLUMN IF NOT EXISTS normalized_dataset_sha256 text,
  ADD COLUMN IF NOT EXISTS updated_at timestamptz NOT NULL DEFAULT now();

-- Add version columns to runs
ALTER TABLE public.runs
  ADD COLUMN IF NOT EXISTS workflow_version text,
  ADD COLUMN IF NOT EXISTS engine_version text,
  ADD COLUMN IF NOT EXISTS dataset_id uuid REFERENCES public.datasets(id) ON DELETE SET NULL;

-- Add updated_at trigger for datasets (reuse existing function)
DROP TRIGGER IF EXISTS trg_datasets_updated ON public.datasets;
CREATE TRIGGER trg_datasets_updated
BEFORE UPDATE ON public.datasets
FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- Add comments for documentation
COMMENT ON COLUMN public.datasets.raw_dataset_sha256 IS 'SHA-256 hash of raw uploaded dataset file';
COMMENT ON COLUMN public.datasets.normalized_dataset_sha256 IS 'SHA-256 hash of normalized/canonical dataset';
COMMENT ON COLUMN public.runs.workflow_version IS 'Workflow version (e.g., "ert_qc@1.0.0")';
COMMENT ON COLUMN public.runs.engine_version IS 'Physics engine version (git commit or semantic version)';
COMMENT ON COLUMN public.runs.dataset_id IS 'Source dataset for this run (if applicable)';

