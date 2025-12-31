-- 0005_datasets.sql
-- Dataset registry (raw + normalized references) with RLS + indexes.
-- Assumes you already have:
-- - public.workspace
-- - public.projects
-- - auth enabled (auth.uid())
-- - function public.current_workspace_id() returning uuid (single-tenant)
-- If you do NOT have current_workspace_id(), add it in an earlier migration.

create extension if not exists "uuid-ossp";

-- ========== TABLE: datasets ==========
create table if not exists public.datasets (
  id uuid primary key default uuid_generate_v4(),
  workspace_id uuid not null,
  created_by uuid not null default auth.uid(),
  project_id uuid references public.projects(id) on delete cascade,

  method text not null default 'unknown',
  format text not null default 'unknown',

  -- high-level URIs (human readable / stable)
  raw_uri text not null default '',
  normalized_uri text not null default '',

  -- storage addressing (explicit)
  raw_bucket text not null default 'datasets-raw',
  raw_path text not null default '',
  norm_bucket text not null default 'datasets-norm',
  norm_path text not null default '',

  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

-- ========== Indexes (production baseline) ==========
create index if not exists idx_datasets_workspace_created_at
  on public.datasets (workspace_id, created_at desc);

create index if not exists idx_datasets_project_created_at
  on public.datasets (project_id, created_at desc);

create index if not exists idx_datasets_created_by_created_at
  on public.datasets (created_by, created_at desc);

-- Optional: quickly find by storage pointer
create index if not exists idx_datasets_raw_pointer
  on public.datasets (raw_bucket, raw_path);

-- ========== RLS ==========
alter table public.datasets enable row level security;

-- Policy: single-tenant workspace boundary + ownership boundary.
-- For now: allow authenticated users to access rows in current workspace AND created_by == auth.uid()
drop policy if exists datasets_rw_own on public.datasets;
create policy datasets_rw_own
on public.datasets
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

-- If you want "any authenticated user in workspace can read all datasets" (single org team),
-- replace the above with a read-any/write-own model later.
