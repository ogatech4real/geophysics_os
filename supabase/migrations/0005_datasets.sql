-- 0005_datasets.sql
create table if not exists public.datasets (
  id uuid primary key default uuid_generate_v4(),
  workspace_id uuid not null,
  created_by uuid not null,
  project_id uuid references public.projects(id) on delete set null,
  method text not null default 'unknown',
  format text not null default 'unknown',
  raw_uri text not null default '',
  normalized_uri text not null default '',
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

alter table public.datasets enable row level security;

drop policy if exists "datasets_rw" on public.datasets;
create policy "datasets_rw" on public.datasets
for all to authenticated
using (workspace_id = public.current_workspace_id() and created_by = auth.uid())
with check (workspace_id = public.current_workspace_id() and created_by = auth.uid());
