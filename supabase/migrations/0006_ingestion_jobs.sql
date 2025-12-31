-- 0006_ingestion_jobs.sql
-- Deterministic ingestion control plane + job locking for workers.
-- Adds: ingestions table + job queue function lock_next_job + helpful indexes + RLS.

create extension if not exists "uuid-ossp";

-- ========== TABLE: ingestions ==========
create table if not exists public.ingestions (
  id uuid primary key default uuid_generate_v4(),
  workspace_id uuid not null,
  created_by uuid not null default auth.uid(),

  dataset_id uuid not null references public.datasets(id) on delete cascade,

  status text not null default 'queued', -- queued|running|succeeded|failed
  detected jsonb not null default '{}'::jsonb, -- file sniffing results
  mapping jsonb not null default '{}'::jsonb,  -- column mapping / parse plan

  created_at timestamptz not null default now(),
  started_at timestamptz,
  finished_at timestamptz,
  last_error text
);

create index if not exists idx_ingestions_workspace_created_at
  on public.ingestions (workspace_id, created_at desc);

create index if not exists idx_ingestions_dataset_created_at
  on public.ingestions (dataset_id, created_at desc);

create index if not exists idx_ingestions_status_created_at
  on public.ingestions (status, created_at asc);

-- ========== JOBS table (ensure columns exist; do not recreate if already present) ==========
-- If jobs already exists in your DB, this section just adds indexes safely.
-- Your schema shows jobs already exists with: id, run_id, kind, status, payload, attempts, last_error, created_at, locked_at, locked_by, workspace_id, created_by.
create index if not exists idx_jobs_status_created_at
  on public.jobs (status, created_at asc);

create index if not exists idx_jobs_locked
  on public.jobs (locked_at);

create index if not exists idx_jobs_workspace_status
  on public.jobs (workspace_id, status, created_at asc);

-- ========== RLS ==========
alter table public.ingestions enable row level security;
alter table public.jobs enable row level security;

-- Ingestions: workspace boundary + ownership boundary (safe baseline)
drop policy if exists ingestions_rw_own on public.ingestions;
create policy ingestions_rw_own
on public.ingestions
for all
to authenticated
using (
  workspace_id = public.current_workspace_id()
  and created_by = auth.uid()
)
with check (
  workspace_id = public.current_workspace_id()
  and created_by = auth.uid()
);

-- Jobs: allow authenticated to read their jobs (workspace+created_by),
-- but DO NOT allow clients to lock jobs or change statuses in production.
-- Worker uses service_role via REST, which bypasses RLS anyway.
drop policy if exists jobs_read_own on public.jobs;
create policy jobs_read_own
on public.jobs
for select
to authenticated
using (
  workspace_id = public.current_workspace_id()
  and created_by = auth.uid()
);

-- Optional: allow client to insert workflow jobs indirectly only via API route
-- (recommended: keep INSERT blocked at DB level; do insertion via API with service role ONLY).
-- If you want to allow authenticated inserts (not recommended), uncomment:
-- drop policy if exists jobs_insert_own on public.jobs;
-- create policy jobs_insert_own
-- on public.jobs
-- for insert
-- to authenticated
-- with check (
--   workspace_id = public.current_workspace_id()
--   and created_by = auth.uid()
-- );

-- ========== RPC: lock_next_job ==========
-- This function is called by the worker to atomically claim a queued job.
-- SECURITY DEFINER so that a service_role caller can execute it reliably.
-- In practice service_role bypasses RLS, but SECURITY DEFINER helps consistency.
create or replace function public.lock_next_job(worker_id text)
returns setof public.jobs
language plpgsql
security definer
as $$
declare
  j public.jobs;
begin
  -- Claim the next queued job (oldest first)
  update public.jobs
  set
    status = 'running',
    locked_at = now(),
    locked_by = worker_id,
    attempts = attempts + 1
  where id = (
    select id
    from public.jobs
    where status = 'queued'
      and (locked_at is null or locked_at < now() - interval '15 minutes')
    order by created_at asc
    limit 1
    for update skip locked
  )
  returning * into j;

  if j.id is not null then
    return next j;
  end if;

  return;
end;
$$;

-- Permissions: only service_role should call this in production.
revoke all on function public.lock_next_job(text) from public;
grant execute on function public.lock_next_job(text) to service_role;

-- Optional helper: mark ingestion status transitions (keep logic in worker if preferred)
