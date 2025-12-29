-- Single-tenant hardening (one workspace)
create extension if not exists "uuid-ossp";

create table if not exists public.workspace (
  id uuid primary key default uuid_generate_v4(),
  name text not null default 'default-workspace',
  created_at timestamptz not null default now()
);

-- Ensure exactly one workspace exists (idempotent)
insert into public.workspace (name)
select 'default-workspace'
where not exists (select 1 from public.workspace);

alter table public.projects add column if not exists workspace_id uuid;
alter table public.runs add column if not exists workspace_id uuid;
alter table public.artifacts add column if not exists workspace_id uuid;
alter table public.jobs add column if not exists workspace_id uuid;

with w as (select id from public.workspace limit 1)
update public.projects p set workspace_id = (select id from w) where p.workspace_id is null;

with w as (select id from public.workspace limit 1)
update public.runs r set workspace_id = (select id from w) where r.workspace_id is null;

with w as (select id from public.workspace limit 1)
update public.artifacts a set workspace_id = (select id from w) where a.workspace_id is null;

with w as (select id from public.workspace limit 1)
update public.jobs j set workspace_id = (select id from w) where j.workspace_id is null;

alter table public.projects alter column workspace_id set not null;
alter table public.runs alter column workspace_id set not null;
alter table public.artifacts alter column workspace_id set not null;
alter table public.jobs alter column workspace_id set not null;

create or replace function public.current_workspace_id()
returns uuid language sql stable as $$
  select id from public.workspace limit 1
$$;

-- RLS tightening pattern: rows must be in the single workspace.
alter table public.workspace enable row level security;

drop policy if exists "workspace_read" on public.workspace;
create policy "workspace_read" on public.workspace
for select to authenticated
using (true);

drop policy if exists "projects_all" on public.projects;
create policy "projects_single_tenant" on public.projects
for all to authenticated
using (workspace_id = public.current_workspace_id())
with check (workspace_id = public.current_workspace_id());

drop policy if exists "runs_all" on public.runs;
create policy "runs_single_tenant" on public.runs
for all to authenticated
using (workspace_id = public.current_workspace_id())
with check (workspace_id = public.current_workspace_id());

drop policy if exists "artifacts_all" on public.artifacts;
create policy "artifacts_single_tenant" on public.artifacts
for all to authenticated
using (workspace_id = public.current_workspace_id())
with check (workspace_id = public.current_workspace_id());

drop policy if exists "jobs_all" on public.jobs;
create policy "jobs_single_tenant" on public.jobs
for all to authenticated
using (workspace_id = public.current_workspace_id())
with check (workspace_id = public.current_workspace_id());
