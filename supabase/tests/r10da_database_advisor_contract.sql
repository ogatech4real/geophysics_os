-- Disposable only. All fixture rows and session settings roll back.
\set ON_ERROR_STOP on
begin;
do $test$
declare f regprocedure;
begin
  if (select count(*) from public.workflow_execution_gate) <> 1
     or exists(select 1 from public.workflow_execution_gate where enabled)
     or exists(select 1 from auth.users)
     or exists(select 1 from public.runs)
     or exists(select 1 from public.jobs)
     or exists(select 1 from public.ingestions) then
    raise exception 'Expected fresh, closed staging foundation';
  end if;
  foreach f in array array[
    'public.set_updated_at()'::regprocedure,
    'public.prevent_tenant_field_updates()'::regprocedure,
    'public.update_usage_limits_updated_at()'::regprocedure,
    'public.get_latest_worker_metrics(text)'::regprocedure,
    'public.get_queue_age_alert(integer)'::regprocedure,
    'public.get_runs_by_worker_version(text)'::regprocedure,
    'public.get_daily_security_digest(date)'::regprocedure,
    'public.get_user_workspace_id()'::regprocedure
  ] loop
    if not exists(
      select 1 from pg_catalog.pg_proc
      where oid=f and not prosecdef
        and proconfig @> array['search_path=pg_catalog, pg_temp']::text[]
    ) then
      raise exception 'Function remains unpinned or privileged: %',f;
    end if;
  end loop;
  foreach f in array array[
    'public.get_latest_worker_metrics(text)'::regprocedure,
    'public.get_queue_age_alert(integer)'::regprocedure,
    'public.get_runs_by_worker_version(text)'::regprocedure,
    'public.get_daily_security_digest(date)'::regprocedure
  ] loop
    if has_function_privilege('anon',f,'EXECUTE')
       or has_function_privilege('authenticated',f,'EXECUTE')
       or not has_function_privilege('service_role',f,'EXECUTE') then
      raise exception 'Service-only monitoring privileges regressed: %',f;
    end if;
  end loop;
  if has_function_privilege('anon','public.get_user_workspace_id()','EXECUTE')
     or not has_function_privilege('authenticated','public.get_user_workspace_id()','EXECUTE')
     or not has_function_privilege('service_role','public.get_user_workspace_id()','EXECUTE')
     or not has_table_privilege('authenticated','public.user_workspaces','SELECT')
     or has_table_privilege('authenticated','public.user_workspaces','INSERT')
     or has_table_privilege('authenticated','public.user_workspaces','UPDATE') then
    raise exception 'Workspace lookup privilege contract regressed';
  end if;
end;
$test$;

-- Two separate workspaces provisioned through the actual Auth trigger.
insert into auth.users(id,instance_id,aud,role,email,created_at,updated_at)
values
 ('11000000-0000-4000-8000-000000000041','00000000-0000-0000-0000-000000000000',
 'authenticated','authenticated','r10da-advisor-a@example.invalid',now(),now()),
 ('11000000-0000-4000-8000-000000000042','00000000-0000-0000-0000-000000000000',
 'authenticated','authenticated','r10da-advisor-b@example.invalid',now(),now());
select set_config('geo.test_workspace_a',workspace_id::text,true) from public.user_workspaces
where user_id='11000000-0000-4000-8000-000000000041';
select set_config('geo.test_workspace_b',workspace_id::text,true) from public.user_workspaces
where user_id='11000000-0000-4000-8000-000000000042';

set local role authenticated;
-- Prove null subject cannot enumerate any workspace.
select set_config('request.jwt.claim.sub','',true);
select set_config('request.jwt.claims','{}',true);
do $test$
begin
  if public.get_user_workspace_id() is not null
     or exists(select 1 from public.user_workspaces)
     or exists(select 1 from public.workspace) then
    raise exception 'Missing subject gained access to a workspace';
  end if;
end;
$test$;

select set_config('request.jwt.claim.sub','11000000-0000-4000-8000-000000000041',true);
select set_config('request.jwt.claims','{"sub":"11000000-0000-4000-8000-000000000041","role":"authenticated"}',true);
do $test$
begin
  if public.get_user_workspace_id() is distinct from current_setting('geo.test_workspace_a')::uuid
     or public.current_workspace_id() is distinct from public.get_user_workspace_id()
     or (select count(*) from public.user_workspaces) <> 1
     or (select count(*) from public.workspace) <> 1
     or exists(select 1 from public.user_workspaces where user_id='11000000-0000-4000-8000-000000000042')
     or exists(select 1 from public.workspace where id=current_setting('geo.test_workspace_b')::uuid) then
    raise exception 'Tenant A lookup or isolation regressed';
  end if;
end;
$test$;
insert into public.projects(id,name) values('31000000-0000-4000-8000-000000000041','Advisor fixture A');
update public.projects set name='Advisor A updated' where id='31000000-0000-4000-8000-000000000041';
insert into public.datasets(id,project_id,method,format,raw_uri)
values('41000000-0000-4000-8000-000000000041','31000000-0000-4000-8000-000000000041',
  'ert','csv','supabase://datasets-raw/11000000-0000-4000-8000-000000000041/fixture.csv');
do $test$
begin
  if not exists(select 1 from public.projects where id='31000000-0000-4000-8000-000000000041'
                  and workspace_id=current_setting('geo.test_workspace_a')::uuid and name='Advisor A updated')
     or not exists(select 1 from public.datasets where id='41000000-0000-4000-8000-000000000041'
                  and workspace_id=current_setting('geo.test_workspace_a')::uuid) then
    raise exception 'Authorized project or dataset creation regressed';
  end if;
end;
$test$;

select set_config('request.jwt.claim.sub','11000000-0000-4000-8000-000000000042',true);
select set_config('request.jwt.claims','{"sub":"11000000-0000-4000-8000-000000000042","role":"authenticated"}',true);
do $test$
begin
  if public.get_user_workspace_id() is distinct from current_setting('geo.test_workspace_b')::uuid
     or (select count(*) from public.user_workspaces) <> 1
     or (select count(*) from public.workspace) <> 1
     or exists(select 1 from public.projects where id='31000000-0000-4000-8000-000000000041')
     or exists(select 1 from public.datasets where id='41000000-0000-4000-8000-000000000041') then
    raise exception 'Tenant B lookup or isolation regressed';
  end if;
end;
$test$;
insert into public.projects(id,name) values('31000000-0000-4000-8000-000000000042','Advisor fixture B');
do $test$
begin
  if not exists(select 1 from public.projects where id='31000000-0000-4000-8000-000000000042'
           and workspace_id=current_setting('geo.test_workspace_b')::uuid) then
    raise exception 'Tenant B project creation regressed';
  end if;
end;
$test$;

reset role;
set local role service_role;
-- Execute all four service-only RPCs on empty operational tables.
select * from public.get_latest_worker_metrics(null);
select * from public.get_queue_age_alert(300);
select * from public.get_runs_by_worker_version('disposable-fixture');
select * from public.get_daily_security_digest(current_date);
reset role;
do $test$
begin
  if exists(select 1 from public.workflow_execution_gate where enabled)
     or exists(select 1 from public.runs)
     or exists(select 1 from public.jobs)
     or exists(select 1 from public.ingestions) then
    raise exception 'Advisor correction opened execution or created queue rows';
  end if;
end;
$test$;
rollback;
\echo R10DA database advisor and invoker tenant isolation contract passed.
