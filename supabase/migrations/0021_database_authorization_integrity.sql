-- R07D.3: database grants, initial queue state, tenant foreign keys and Auth.
-- Forward-only migration. First replay on disposable PostgreSQL 17 Supabase.
-- Existing invalid rows cause validation failure; this migration deletes no data.
-- Browser/API redesign and end-to-end queue authorization are separate gates.

-- Keep the one-user workspace model and eliminate the global-workspace lookup.
create or replace function public.current_workspace_id()
returns uuid
language sql stable security invoker
set search_path = pg_catalog, pg_temp
as $$
  select public.get_user_workspace_id()
$$;

drop policy if exists workspace_read on public.workspace;
create policy workspace_read on public.workspace
for select to authenticated
using (id = public.get_user_workspace_id());

revoke execute on function public.current_workspace_id() from public, anon;
revoke execute on function public.get_user_workspace_id() from public, anon;
grant execute on function public.current_workspace_id(), public.get_user_workspace_id()
to authenticated, service_role;

-- Auth creates its workspace and mapping in the same transaction as the user.
-- Do not trust user-supplied metadata or use the browser to provision ownership.
create or replace function public.handle_new_user()
returns trigger
language plpgsql security definer
set search_path = pg_catalog, pg_temp
as $$
declare
  new_workspace_id uuid;
begin
  insert into public.workspace(name)
  values ('user-workspace-' || new.id::text)
  returning id into new_workspace_id;

  insert into public.user_workspaces(user_id, workspace_id)
  values (new.id, new_workspace_id);
  return new;
end;
$$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
after insert on auth.users
for each row execute function public.handle_new_user();

revoke execute on function public.handle_new_user() from public, anon, authenticated;
-- Trigger execution is internal; signup does not call the function as an RPC.

-- Scope grants to application relations only, never all of Supabase.
revoke all privileges on table public.workspace, public.user_workspaces,
  public.projects, public.datasets, public.runs, public.jobs, public.artifacts,
  public.ingestions, public.usage_limits, public.security_events, public.worker_metrics
from public, anon, authenticated;

-- All authenticated reads remain constrained by RLS. Operational telemetry
-- is internal, including the global metrics table and its monitoring RPCs.
grant select on table public.workspace, public.user_workspaces, public.projects,
  public.datasets, public.runs, public.jobs, public.artifacts, public.ingestions,
  public.usage_limits, public.security_events to authenticated;

-- Only permit client-authored inputs. Exclude worker outputs, timestamps,
-- retry counters, locks, hashes of processed data and execution versions.
-- The tenant stamping trigger still derives both ownership fields.
grant insert (id, name, description, workspace_id, created_by)
  on public.projects to authenticated;
grant update (name, description) on public.projects to authenticated;
grant insert (id, project_id, method, format, raw_uri, metadata, workspace_id, created_by)
  on public.datasets to authenticated;
grant insert (id, project_id, dataset_id, workflow_name, workflow_version,
  config, config_hash, status, workspace_id, created_by)
  on public.runs to authenticated;
grant insert (id, run_id, kind, status, payload, workspace_id, created_by)
  on public.jobs to authenticated;
grant insert (id, dataset_id, status, workspace_id, created_by)
  on public.ingestions to authenticated;

-- Trusted backend and worker retain DML. They are subject to integrity
-- constraints, even where service_role bypasses RLS.
grant select, insert, update, delete on table public.workspace,
  public.user_workspaces, public.projects, public.datasets, public.runs,
  public.jobs, public.artifacts, public.ingestions, public.usage_limits,
  public.security_events, public.worker_metrics to service_role;

-- Remove obsolete policies as a second layer beyond privilege revocation.
drop policy if exists artifacts_own_insert on public.artifacts;
drop policy if exists artifacts_own_update on public.artifacts;
drop policy if exists artifacts_own_delete on public.artifacts;
drop policy if exists runs_own_update on public.runs;
drop policy if exists runs_own_delete on public.runs;
drop policy if exists projects_own_delete on public.projects;
drop policy if exists jobs_own_update on public.jobs;
drop policy if exists datasets_own_update on public.datasets;
drop policy if exists datasets_own_delete on public.datasets;
drop policy if exists ingestions_own_update on public.ingestions;
drop policy if exists usage_limits_own_insert on public.usage_limits;
drop policy if exists usage_limits_own_update on public.usage_limits;
drop policy if exists worker_metrics_authenticated_read on public.worker_metrics;

revoke execute on function public.get_latest_worker_metrics(text),
  public.get_queue_age_alert(integer), public.get_runs_by_worker_version(text),
  public.get_daily_security_digest(date) from public, anon, authenticated;
grant execute on function public.get_latest_worker_metrics(text),
  public.get_queue_age_alert(integer), public.get_runs_by_worker_version(text),
  public.get_daily_security_digest(date) to service_role;

-- Clients may initiate queued work, not assert that it already ran.
-- Column grants already protect worker fields even on INSERT.
create or replace function public.guard_client_initial_state()
returns trigger
language plpgsql security invoker
set search_path = pg_catalog, pg_temp
as $$
begin
  if current_user = 'authenticated' and new.status is distinct from 'queued' then
    raise exception using errcode = '42501',
      message = 'Client-created work must start queued';
  end if;
  return new;
end;
$$;

do $migration$
declare
  t text;
begin
  foreach t in array array['runs','jobs','ingestions'] loop
    execute format('create trigger zz_r07d3_initial_state_guard before insert
      on public.%I for each row execute function public.guard_client_initial_state()', t);
  end loop;
end;
$migration$;

-- Declarative integrity protects every writer and closes concurrent races
-- that cannot be prevented by simple read-before-write trigger checks.
alter table public.user_workspaces
  add constraint r07d3_user_workspace_pair_unique unique (user_id, workspace_id);

do $migration$
declare
  t text;
begin
  foreach t in array array['projects','datasets','runs','jobs','artifacts','ingestions'] loop
    execute format('alter table public.%I add constraint %I foreign key
      (created_by, workspace_id) references public.user_workspaces(user_id, workspace_id)
      on delete restrict', t, 'r07d3_' || t || '_tenant_fk');
  end loop;
  foreach t in array array['projects','datasets','runs'] loop
    execute format('alter table public.%I add constraint %I
      unique (id, workspace_id, created_by)', t, 'r07d3_' || t || '_owner_key');
  end loop;
end;
$migration$;

-- Replace historical scalar FKs with ownership-aware parent FKs.
-- Preserve the prior CASCADE / SET NULL behavior; PostgreSQL 17 can clear
-- only the optional reference instead of clearing non-null tenant columns.
alter table public.runs
  drop constraint runs_project_id_fkey,
  drop constraint runs_dataset_id_fkey,
  add constraint r07d3_runs_project_fk foreign key(project_id,workspace_id,created_by)
    references public.projects(id,workspace_id,created_by) on delete cascade,
  add constraint r07d3_runs_dataset_fk foreign key(dataset_id,workspace_id,created_by)
    references public.datasets(id,workspace_id,created_by) on delete set null (dataset_id);

alter table public.datasets
  drop constraint datasets_project_id_fkey,
  add constraint r07d3_datasets_project_fk foreign key(project_id,workspace_id,created_by)
    references public.projects(id,workspace_id,created_by) on delete set null (project_id);

alter table public.jobs
  drop constraint jobs_run_id_fkey,
  add constraint r07d3_jobs_run_fk foreign key(run_id,workspace_id,created_by)
    references public.runs(id,workspace_id,created_by) on delete cascade;

alter table public.artifacts
  drop constraint artifacts_run_id_fkey,
  add constraint r07d3_artifacts_run_fk foreign key(run_id,workspace_id,created_by)
    references public.runs(id,workspace_id,created_by) on delete cascade;

alter table public.ingestions
  drop constraint ingestions_dataset_id_fkey,
  add constraint r07d3_ingestions_dataset_fk foreign key(dataset_id,workspace_id,created_by)
    references public.datasets(id,workspace_id,created_by) on delete cascade;

-- Account/mapping deletion is intentionally restricted while tenant data
-- exists. A trusted lifecycle workflow must remove database and Storage
-- resources explicitly before removing the workspace mapping.
