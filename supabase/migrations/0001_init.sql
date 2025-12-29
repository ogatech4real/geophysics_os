-- Geophysics OS schema (Control Plane + Data Plane minimal baseline)
-- Apply in Supabase SQL editor or via CLI migrations.

create extension if not exists "uuid-ossp";

-- ===== Control Plane =====
create table if not exists public.projects (
  id uuid primary key default uuid_generate_v4(),
  name text not null,
  description text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create or replace function public.set_updated_at()
returns trigger language plpgsql as $$
begin
  new.updated_at = now();
  return new;
end $$;

drop trigger if exists trg_projects_updated on public.projects;
create trigger trg_projects_updated
before update on public.projects
for each row execute function public.set_updated_at();

-- ===== Provenance =====
create table if not exists public.runs (
  id uuid primary key default uuid_generate_v4(),
  project_id uuid references public.projects(id) on delete cascade,
  status text not null default 'queued',
  workflow_name text not null,
  config jsonb not null default '{}'::jsonb,
  config_hash text not null default '',
  code_ref text not null default '',
  created_at timestamptz not null default now(),
  started_at timestamptz,
  finished_at timestamptz
);

create table if not exists public.artifacts (
  id uuid primary key default uuid_generate_v4(),
  run_id uuid references public.runs(id) on delete cascade,
  type text not null,
  uri text not null,
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

-- ===== Data Plane Jobs =====
create table if not exists public.jobs (
  id uuid primary key default uuid_generate_v4(),
  run_id uuid references public.runs(id) on delete cascade,
  kind text not null default 'workflow',
  status text not null default 'queued',
  payload jsonb not null default '{}'::jsonb,
  attempts int not null default 0,
  last_error text,
  created_at timestamptz not null default now(),
  locked_at timestamptz,
  locked_by text
);

create index if not exists idx_jobs_status on public.jobs(status);
create index if not exists idx_runs_project on public.runs(project_id);

-- ===== Row Level Security (RLS) baseline =====
-- For production, tie access to auth.uid() and org/workspace membership.
alter table public.projects enable row level security;
alter table public.runs enable row level security;
alter table public.artifacts enable row level security;
alter table public.jobs enable row level security;

-- Minimal policies: authenticated users can read/write (tighten later).
drop policy if exists "projects_all" on public.projects;
create policy "projects_all" on public.projects
for all to authenticated
using (true)
with check (true);

drop policy if exists "runs_all" on public.runs;
create policy "runs_all" on public.runs
for all to authenticated
using (true)
with check (true);

drop policy if exists "artifacts_all" on public.artifacts;
create policy "artifacts_all" on public.artifacts
for all to authenticated
using (true)
with check (true);

drop policy if exists "jobs_all" on public.jobs;
create policy "jobs_all" on public.jobs
for all to authenticated
using (true)
with check (true);
