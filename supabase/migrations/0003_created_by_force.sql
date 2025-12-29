-- 0003_created_by_force.sql
-- Clean + force ownership tracking using auth.uid() (single-tenant)

-- Safety: remove existing rows (you said no data to keep)
truncate table public.artifacts restart identity cascade;
truncate table public.jobs restart identity cascade;
truncate table public.runs restart identity cascade;
truncate table public.projects restart identity cascade;

-- Add created_by columns (force NOT NULL)
alter table public.projects
  add column if not exists created_by uuid;

alter table public.runs
  add column if not exists created_by uuid;

alter table public.artifacts
  add column if not exists created_by uuid;

alter table public.jobs
  add column if not exists created_by uuid;

-- Set defaults for new inserts (best practice)
alter table public.projects
  alter column created_by set default auth.uid(),
  alter column created_by set not null;

alter table public.runs
  alter column created_by set default auth.uid(),
  alter column created_by set not null;

alter table public.artifacts
  alter column created_by set default auth.uid(),
  alter column created_by set not null;

alter table public.jobs
  alter column created_by set default auth.uid(),
  alter column created_by set not null;

-- Helpful indexes
create index if not exists idx_projects_created_by  on public.projects(created_by);
create index if not exists idx_runs_created_by      on public.runs(created_by);
create index if not exists idx_artifacts_created_by on public.artifacts(created_by);
create index if not exists idx_jobs_created_by      on public.jobs(created_by);

-- Replace existing single-tenant policies with "own data only" policies

-- PROJECTS
drop policy if exists "projects_single_tenant" on public.projects;
drop policy if exists "projects_read_all_authed" on public.projects;
drop policy if exists "projects_insert_own" on public.projects;
drop policy if exists "projects_update_own" on public.projects;
drop policy if exists "projects_delete_own" on public.projects;

create policy "projects_own_select" on public.projects
for select to authenticated
using (
  workspace_id = public.current_workspace_id()
  and created_by = auth.uid()
);

create policy "projects_own_insert" on public.projects
for insert to authenticated
with check (
  workspace_id = public.current_workspace_id()
  and created_by = auth.uid()
);

create policy "projects_own_update" on public.projects
for update to authenticated
using (
  workspace_id = public.current_workspace_id()
  and created_by = auth.uid()
)
with check (
  workspace_id = public.current_workspace_id()
  and created_by = auth.uid()
);

create policy "projects_own_delete" on public.projects
for delete to authenticated
using (
  workspace_id = public.current_workspace_id()
  and created_by = auth.uid()
);

-- RUNS
drop policy if exists "runs_single_tenant" on public.runs;
drop policy if exists "runs_read_all_authed" on public.runs;
drop policy if exists "runs_insert_own" on public.runs;
drop policy if exists "runs_update_own" on public.runs;
drop policy if exists "runs_delete_own" on public.runs;

create policy "runs_own_select" on public.runs
for select to authenticated
using (
  workspace_id = public.current_workspace_id()
  and created_by = auth.uid()
);

create policy "runs_own_insert" on public.runs
for insert to authenticated
with check (
  workspace_id = public.current_workspace_id()
  and created_by = auth.uid()
);

create policy "runs_own_update" on public.runs
for update to authenticated
using (
  workspace_id = public.current_workspace_id()
  and created_by = auth.uid()
)
with check (
  workspace_id = public.current_workspace_id()
  and created_by = auth.uid()
);

create policy "runs_own_delete" on public.runs
for delete to authenticated
using (
  workspace_id = public.current_workspace_id()
  and created_by = auth.uid()
);

-- ARTIFACTS (append-only is typical; keep update/delete allowed for now)
drop policy if exists "artifacts_single_tenant" on public.artifacts;
drop policy if exists "artifacts_read_all_authed" on public.artifacts;
drop policy if exists "artifacts_insert_own" on public.artifacts;
drop policy if exists "artifacts_update_own" on public.artifacts;
drop policy if exists "artifacts_delete_own" on public.artifacts;

create policy "artifacts_own_select" on public.artifacts
for select to authenticated
using (
  workspace_id = public.current_workspace_id()
  and created_by = auth.uid()
);

create policy "artifacts_own_insert" on public.artifacts
for insert to authenticated
with check (
  workspace_id = public.current_workspace_id()
  and created_by = auth.uid()
);

create policy "artifacts_own_update" on public.artifacts
for update to authenticated
using (
  workspace_id = public.current_workspace_id()
  and created_by = auth.uid()
)
with check (
  workspace_id = public.current_workspace_id()
  and created_by = auth.uid()
);

create policy "artifacts_own_delete" on public.artifacts
for delete to authenticated
using (
  workspace_id = public.current_workspace_id()
  and created_by = auth.uid()
);

-- JOBS
drop policy if exists "jobs_single_tenant" on public.jobs;
drop policy if exists "jobs_read_all_authed" on public.jobs;
drop policy if exists "jobs_insert_own" on public.jobs;
drop policy if exists "jobs_update_own" on public.jobs;

create policy "jobs_own_select" on public.jobs
for select to authenticated
using (
  workspace_id = public.current_workspace_id()
  and created_by = auth.uid()
);

create policy "jobs_own_insert" on public.jobs
for insert to authenticated
with check (
  workspace_id = public.current_workspace_id()
  and created_by = auth.uid()
);

create policy "jobs_own_update" on public.jobs
for update to authenticated
using (
  workspace_id = public.current_workspace_id()
  and created_by = auth.uid()
)
with check (
  workspace_id = public.current_workspace_id()
  and created_by = auth.uid()
);
