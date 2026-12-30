-- 0020_worker_tenant_storage_security.sql
-- R07D.2: first forward-only correction. Validate in disposable Supabase CI.
-- No historical records or storage files are deleted. Do not apply to a hosted
-- project until this migration and the subsequent R07D security gates pass.

-- Fully qualified lookup objects; do not use a caller-writable search path.
alter function public.get_user_workspace_id() set search_path = pg_catalog, pg_temp;

-- Preserve the existing user-facing stamping contract and allow the worker
-- (whose database role is service_role, usually with no end-user JWT subject)
-- to supply a validated owner/workspace pair.
create or replace function public.stamp_tenant_fields()
returns trigger
language plpgsql
security invoker
set search_path = pg_catalog, pg_temp
as $function$
begin
  if current_user = 'authenticated' then
    new.created_by := auth.uid();
    new.workspace_id := public.get_user_workspace_id();
  elsif current_user = 'service_role' then
    -- Do not accept a missing or fabricated pair, even from a trusted worker.
    null;
  else
    raise exception using errcode = '42501', message = 'Tenant insert requires an authenticated user or service role';
  end if;

  if new.created_by is null or new.workspace_id is null or not exists (
    select 1
    from public.user_workspaces uw
    where uw.user_id = new.created_by and uw.workspace_id = new.workspace_id
  ) then
    raise exception using errcode = '42501', message = 'Invalid tenant ownership mapping';
  end if;
  return new;
end;
$function$;

-- A valid user/workspace pair alone does not prove that a referenced parent
-- belongs to that pair. Check on INSERT and UPDATE, including trusted workers.
-- NULL optional references retain the historical schema contract.
create or replace function public.validate_tenant_parent_links()
returns trigger
language plpgsql
security invoker
set search_path = pg_catalog, pg_temp
as $function$
begin
  if tg_table_schema <> 'public' then
    raise exception using errcode = '42501', message = 'Unexpected tenant table';
  end if;

  if tg_table_name = 'runs' then
    if new.project_id is not null and not exists (
      select 1 from public.projects p where p.id = new.project_id
        and p.workspace_id = new.workspace_id and p.created_by = new.created_by
    ) then
      raise exception using errcode = '42501', message = 'Invalid run project ownership';
    end if;
    if new.dataset_id is not null and not exists (
      select 1 from public.datasets d where d.id = new.dataset_id
        and d.workspace_id = new.workspace_id and d.created_by = new.created_by
    ) then
      raise exception using errcode = '42501', message = 'Invalid run dataset ownership';
    end if;
  elsif tg_table_name = 'datasets' then
    if new.project_id is not null and not exists (
      select 1 from public.projects p where p.id = new.project_id
        and p.workspace_id = new.workspace_id and p.created_by = new.created_by
    ) then
      raise exception using errcode = '42501', message = 'Invalid dataset project ownership';
    end if;
  elsif tg_table_name in ('jobs','artifacts') then
    if new.run_id is not null and not exists (
      select 1 from public.runs r where r.id = new.run_id
        and r.workspace_id = new.workspace_id and r.created_by = new.created_by
    ) then
      raise exception using errcode = '42501', message = 'Invalid run child ownership';
    end if;
  elsif tg_table_name = 'ingestions' then
    if new.dataset_id is not null and not exists (
      select 1 from public.datasets d where d.id = new.dataset_id
        and d.workspace_id = new.workspace_id and d.created_by = new.created_by
    ) then
      raise exception using errcode = '42501', message = 'Invalid ingestion dataset ownership';
    end if;
  else
    raise exception using errcode = '42501', message = 'Unexpected tenant table';
  end if;

  return new;
end;
$function$;

-- PostgreSQL fires same-kind triggers by name. The zz_ prefix intentionally
-- runs after stamp_* and prevent_* triggers, validating stamped ownership.
do $migration$
declare
  table_name text;
begin
  foreach table_name in array array['runs','datasets','jobs','artifacts','ingestions'] loop
    execute format('drop trigger if exists zz_r07d2_tenant_parent_guard on public.%I', table_name);
    execute format(
      'create trigger zz_r07d2_tenant_parent_guard before insert or update on public.%I
       for each row execute function public.validate_tenant_parent_links()', table_name
    );
  end loop;
end;
$migration$;

-- Known historical / manually installed permission policies. Drop only named
-- application policies; unrelated Storage buckets and policies remain intact.
drop policy if exists "datasets_raw_all" on storage.objects;
drop policy if exists "datasets_raw_read_own" on storage.objects;
drop policy if exists "datasets_raw_upload_own" on storage.objects;
drop policy if exists "datasets_raw_update_own" on storage.objects;
drop policy if exists "artifacts_read_own" on storage.objects;
drop policy if exists "artifacts_upload_service_only" on storage.objects;
drop policy if exists "artifacts_update_service_only" on storage.objects;
drop policy if exists "user_prefix_read" on storage.objects;
drop policy if exists "user_prefix_write" on storage.objects;
drop policy if exists "user_prefix_update" on storage.objects;
drop policy if exists "user_prefix_delete" on storage.objects;

-- Owners can read all three application buckets; only raw datasets may be
-- written by authenticated users. Generated files are worker-controlled.
create policy "geo_read_own_files" on storage.objects
for select to authenticated
using (bucket_id in ('datasets-raw','datasets-norm','artifacts')
       and name like (auth.uid()::text || '/%'));

create policy "geo_insert_own_raw" on storage.objects
for insert to authenticated
with check (bucket_id = 'datasets-raw' and name like (auth.uid()::text || '/%'));

create policy "geo_update_own_raw" on storage.objects
for update to authenticated
using (bucket_id = 'datasets-raw' and name like (auth.uid()::text || '/%'))
with check (bucket_id = 'datasets-raw' and name like (auth.uid()::text || '/%'));

create policy "geo_delete_own_raw" on storage.objects
for delete to authenticated
using (bucket_id = 'datasets-raw' and name like (auth.uid()::text || '/%'));

-- Restrictive gates also prevent any remaining permissive policies from
-- bypassing these rules for the three application buckets. They do not grant
-- permissions and leave unrelated buckets unaffected.
create policy "geo_guard_read" on storage.objects as restrictive
for select to authenticated
using (bucket_id not in ('datasets-raw','datasets-norm','artifacts')
       or name like (auth.uid()::text || '/%'));

create policy "geo_guard_insert" on storage.objects as restrictive
for insert to authenticated
with check (bucket_id not in ('datasets-raw','datasets-norm','artifacts')
       or (bucket_id = 'datasets-raw' and name like (auth.uid()::text || '/%')));

create policy "geo_guard_update" on storage.objects as restrictive
for update to authenticated
using (bucket_id not in ('datasets-raw','datasets-norm','artifacts')
       or (bucket_id = 'datasets-raw' and name like (auth.uid()::text || '/%')))
with check (bucket_id not in ('datasets-raw','datasets-norm','artifacts')
       or (bucket_id = 'datasets-raw' and name like (auth.uid()::text || '/%')));

create policy "geo_guard_delete" on storage.objects as restrictive
for delete to authenticated
using (bucket_id not in ('datasets-raw','datasets-norm','artifacts')
       or (bucket_id = 'datasets-raw' and name like (auth.uid()::text || '/%')));

create policy "geo_guard_anon" on storage.objects as restrictive
for all to anon
using (bucket_id not in ('datasets-raw','datasets-norm','artifacts'))
with check (bucket_id not in ('datasets-raw','datasets-norm','artifacts'));

-- Bucket visibility is independent of object policies. Fail closed if the
-- historical migration chain did not create the three private buckets.
do $migration$
begin
  if (select count(*) from storage.buckets
      where id in ('datasets-raw','datasets-norm','artifacts') and "public" is false) <> 3 then
    raise exception 'Expected all three application storage buckets to be private';
  end if;
end;
$migration$;

-- Job locking is an internal worker operation. Keep SECURITY INVOKER and
-- existing atomic SKIP LOCKED behavior; remove default PUBLIC execution.
revoke execute on function public.lock_next_job(text) from public, anon, authenticated;
grant execute on function public.lock_next_job(text) to service_role;

-- Whole-table truncate is never a browser API operation; RLS does not protect it.
revoke truncate on table public.workspace, public.user_workspaces, public.projects,
  public.runs, public.artifacts, public.jobs, public.datasets, public.ingestions,
  public.usage_limits, public.security_events, public.worker_metrics
from public, anon, authenticated;

-- Broader table/column grants, protected job-state transitions, usage counters,
-- declarative tenant foreign keys and Auth provisioning remain R07D.3 work.
