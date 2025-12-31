-- 0006_ingestion_jobs.sql
create table if not exists public.ingestions (
  id uuid primary key default uuid_generate_v4(),
  workspace_id uuid not null,
  created_by uuid not null,
  dataset_id uuid not null references public.datasets(id) on delete cascade,
  status text not null default 'queued',
  detected jsonb not null default '{}'::jsonb,
  mapping jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  started_at timestamptz,
  finished_at timestamptz,
  last_error text
);

alter table public.ingestions enable row level security;

drop policy if exists "ingestions_rw" on public.ingestions;
create policy "ingestions_rw" on public.ingestions
for all to authenticated
using (workspace_id = public.current_workspace_id() and created_by = auth.uid())
with check (workspace_id = public.current_workspace_id() and created_by = auth.uid());
