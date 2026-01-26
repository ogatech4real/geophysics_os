-- 0019_worker_version_tracking.sql
-- Add worker version tracking to runs and artifacts

-- Add worker_version to runs table
alter table public.runs
add column if not exists worker_version text;

-- Add index for worker version queries
create index if not exists idx_runs_worker_version on public.runs(worker_version);

-- Add worker_version to artifacts table (in metadata or as column)
-- We'll store it in metadata for now (already has metadata jsonb column)
-- But add a comment documenting it

comment on column public.runs.worker_version is 'Version of worker that processed this run (e.g., "0.1.0")';
comment on column public.artifacts.metadata is 'Artifact metadata including worker_version, engine_version, etc.';

-- Function to get runs by worker version (for monitoring)
create or replace function public.get_runs_by_worker_version(target_version text)
returns table (
  id uuid,
  workflow_name text,
  status text,
  created_at timestamptz,
  started_at timestamptz,
  finished_at timestamptz,
  worker_version text,
  workflow_version text
)
language plpgsql
as $$
begin
  return query
  select
    r.id,
    r.workflow_name,
    r.status,
    r.created_at,
    r.started_at,
    r.finished_at,
    r.worker_version,
    r.workflow_version
  from public.runs r
  where r.worker_version = target_version
  order by r.created_at desc
  limit 100;
end;
$$;
