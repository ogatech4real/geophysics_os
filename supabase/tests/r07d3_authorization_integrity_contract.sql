-- R07D.3 behavioral tests: local disposable Supabase CI ONLY.
-- Synthetic identities and rows are rolled back. No hosted calls or files.
\set ON_ERROR_STOP on
begin;

do $test$
begin
  if to_regclass('supabase_migrations.schema_migrations') is null then
    raise exception 'Expected migration-managed disposable QA database';
  end if;
  if exists (select 1 from auth.users)
     or exists (select 1 from public.user_workspaces)
     or exists (select 1 from public.projects)
     or exists (select 1 from public.datasets)
     or exists (select 1 from public.runs)
     or exists (select 1 from public.jobs)
     or exists (select 1 from public.artifacts)
     or exists (select 1 from public.ingestions)
     or exists (select 1 from public.usage_limits)
     or exists (select 1 from public.security_events)
     or exists (select 1 from public.worker_metrics)
     or exists (select 1 from storage.objects) then
    raise exception 'Refusing fixtures: expected empty disposable QA baseline';
  end if;
end;
$test$;

insert into auth.users(id,instance_id,aud,role,email,created_at,updated_at) values
 ('11000000-0000-4000-8000-000000000001','00000000-0000-0000-0000-000000000000',
  'authenticated','authenticated','geophos-d3-a@example.invalid',now(),now()),
 ('11000000-0000-4000-8000-000000000002','00000000-0000-0000-0000-000000000000',
  'authenticated','authenticated','geophos-d3-b@example.invalid',now(),now());

do $test$
begin
  if (select count(*) from public.user_workspaces) <> 2
     or (select count(distinct workspace_id) from public.user_workspaces) <> 2
     or exists (select 1 from auth.users u
       left join public.user_workspaces w on w.user_id=u.id
       left join public.workspace p on p.id=w.workspace_id where p.id is null) then
    raise exception 'FAIL: automatic per-user workspace provisioning';
  end if;
  if (select count(*) from pg_catalog.pg_constraint c
      join pg_catalog.pg_namespace n on n.oid=c.connamespace
      where n.nspname='public' and c.contype='f' and c.convalidated
        and c.conname like 'r07d3_%_fk') <> 12 then
    raise exception 'FAIL: expected 12 validated tenant/parent foreign keys';
  end if;
  raise notice 'PASS: isolated signup provisioning and 12 validated tenant foreign keys';
end;
$test$;

-- A: authorized inputs and owner-only reads.
set local role authenticated;
select set_config('request.jwt.claim.sub','11000000-0000-4000-8000-000000000001',true);
select set_config('request.jwt.claims','{"sub":"11000000-0000-4000-8000-000000000001","role":"authenticated"}',true);

do $test$
begin
  if public.get_user_workspace_id() is null
     or public.current_workspace_id() is distinct from public.get_user_workspace_id()
     or (select count(*) from public.workspace) <> 1
     or (select count(*) from public.user_workspaces) <> 1
     or not exists (select 1 from public.workspace where id=public.get_user_workspace_id()) then
    raise exception 'FAIL: workspace visibility or legacy lookup';
  end if;
end;
$test$;

insert into public.projects(id,name) values
 ('31000000-0000-4000-8000-000000000001','QA D3 A');
update public.projects set name='QA D3 A edited'
where id='31000000-0000-4000-8000-000000000001';
insert into public.datasets(id,project_id,method,format,raw_uri) values
 ('41000000-0000-4000-8000-000000000001','31000000-0000-4000-8000-000000000001',
  'ert','csv','supabase://datasets-raw/11000000-0000-4000-8000-000000000001/qa.csv');
insert into public.runs(id,project_id,dataset_id,workflow_name,status) values
 ('51000000-0000-4000-8000-000000000001','31000000-0000-4000-8000-000000000001',
  '41000000-0000-4000-8000-000000000001','ert_qc','queued');
insert into public.jobs(id,run_id,kind,status,payload) values
 ('61000000-0000-4000-8000-000000000001','51000000-0000-4000-8000-000000000001',
  'workflow','queued','{}');
insert into public.ingestions(id,dataset_id,status) values
 ('71000000-0000-4000-8000-000000000001','41000000-0000-4000-8000-000000000001','queued');

do $test$
declare
  statement text;
  rpc text;
begin
  if not exists (select 1 from public.projects where name='QA D3 A edited')
     or not exists (select 1 from public.jobs where status='queued' and attempts=0)
     or not exists (select 1 from public.ingestions where status='queued') then
    raise exception 'FAIL: permitted client path';
  end if;

  foreach statement in array array[
    $$insert into public.runs(workflow_name,status) values ('ert_qc','succeeded')$$,
    $$insert into public.jobs(run_id,status) values ('51000000-0000-4000-8000-000000000001','running')$$,
    $$insert into public.ingestions(dataset_id,status) values ('41000000-0000-4000-8000-000000000001','succeeded')$$,
    $$insert into public.jobs(run_id,attempts) values ('51000000-0000-4000-8000-000000000001',99)$$,
    $$insert into public.runs(workflow_name,engine_version) values ('ert_qc','fabricated')$$,
    $$insert into public.datasets(method,format,normalized_uri) values ('ert','csv','fabricated')$$,
    $$update public.runs set status='succeeded'$$,
    $$update public.jobs set attempts=0$$,
    $$update public.ingestions set detected='{"fake":true}'::jsonb$$,
    $$update public.datasets set normalized_dataset_sha256='fake'$$,
    $$insert into public.artifacts(run_id,type,uri) values ('51000000-0000-4000-8000-000000000001','qc_summary','fake')$$,
    $$insert into public.usage_limits(user_id,ai_requests) values ('11000000-0000-4000-8000-000000000001',0)$$,
    $$update public.usage_limits set ai_requests=0$$,
    $$insert into public.security_events(event_type) values ('fake')$$,
    $$select * from public.worker_metrics$$,
    $$delete from public.projects$$,
    $$update public.user_workspaces set workspace_id=workspace_id$$
  ] loop
    begin
      execute statement;
      raise exception 'FAIL: unauthorized SQL accepted: %', statement;
    exception when insufficient_privilege then null;
    end;
  end loop;

  foreach rpc in array array[
    'public.lock_next_job(text)', 'public.get_latest_worker_metrics(text)',
    'public.get_queue_age_alert(integer)', 'public.get_runs_by_worker_version(text)',
    'public.get_daily_security_digest(date)', 'public.handle_new_user()'
  ] loop
    if has_function_privilege(current_user,rpc,'EXECUTE') then
      raise exception 'FAIL: authenticated role can execute %',rpc;
    end if;
  end loop;
  raise notice 'PASS: client initial-state, processing-output, quota and RPC protections';
end;
$test$;

-- B: the workspace lookup follows the JWT rather than the original default.
select set_config('request.jwt.claim.sub','11000000-0000-4000-8000-000000000002',true);
select set_config('request.jwt.claims','{"sub":"11000000-0000-4000-8000-000000000002","role":"authenticated"}',true);

do $test$
begin
  if (select count(*) from public.workspace) <> 1
     or (select count(*) from public.user_workspaces) <> 1
     or public.current_workspace_id() is distinct from public.get_user_workspace_id()
     or exists (select 1 from public.projects where id='31000000-0000-4000-8000-000000000001') then
    raise exception 'FAIL: cross-user workspace visibility';
  end if;
end;
$test$;

-- Anonymous role has neither table-level nor column-level application rights.
reset role;
set local role anon;
select set_config('request.jwt.claim.sub','',true);
select set_config('request.jwt.claims','{"role":"anon"}',true);

do $test$
declare
  t text;
  privilege text;
  rpc text;
begin
  foreach t in array array['workspace','user_workspaces','projects','datasets','runs',
    'jobs','artifacts','ingestions','usage_limits','security_events','worker_metrics'] loop
    foreach privilege in array array['SELECT','INSERT','UPDATE','DELETE','TRUNCATE','REFERENCES','TRIGGER'] loop
      if has_table_privilege(current_user,'public.' || t,privilege) then
        raise exception 'FAIL: anon table grant % on %', privilege,t;
      end if;
    end loop;
    foreach privilege in array array['SELECT','INSERT','UPDATE','REFERENCES'] loop
      if has_any_column_privilege(current_user,'public.' || t,privilege) then
        raise exception 'FAIL: anon column grant % on %', privilege,t;
      end if;
    end loop;
  end loop;
  foreach rpc in array array[
    'public.current_workspace_id()', 'public.get_user_workspace_id()',
    'public.lock_next_job(text)', 'public.get_latest_worker_metrics(text)',
    'public.get_queue_age_alert(integer)', 'public.get_runs_by_worker_version(text)',
    'public.get_daily_security_digest(date)', 'public.handle_new_user()'
  ] loop
    if has_function_privilege(current_user,rpc,'EXECUTE') then
      raise exception 'FAIL: anon can execute %',rpc;
    end if;
  end loop;
  raise notice 'PASS: anonymous application and privileged RPC access denied';
end;
$test$;

-- Service role: legitimate lifecycle writes and declarative deletion behavior.
reset role;
set local role service_role;
select set_config('request.jwt.claim.sub','',true);
select set_config('request.jwt.claims','{"role":"service_role"}',true);

do $test$
declare
  owner_id uuid := '11000000-0000-4000-8000-000000000001';
  workspace uuid;
  rpc text;
begin
  select workspace_id into strict workspace from public.user_workspaces where user_id=owner_id;
  update public.runs set status='succeeded',worker_version='qa-worker'
    where id='51000000-0000-4000-8000-000000000001';
  update public.jobs set status='succeeded',attempts=1
    where id='61000000-0000-4000-8000-000000000001';
  update public.ingestions set status='succeeded',detected='{"format":"csv"}'
    where id='71000000-0000-4000-8000-000000000001';
  update public.datasets set normalized_dataset_sha256=repeat('a',64)
    where id='41000000-0000-4000-8000-000000000001';

  insert into public.artifacts(run_id,type,uri,created_by,workspace_id)
    values ('51000000-0000-4000-8000-000000000001','qc_summary','qa',owner_id,workspace);
  insert into public.usage_limits(user_id,ai_requests) values (owner_id,1);
  insert into public.security_events(event_type,user_id,workspace_id) values ('qa',owner_id,workspace);
  insert into public.worker_metrics(worker_id) values ('qa-worker');
  if not exists (select 1 from public.worker_metrics where worker_id='qa-worker')
     or not exists (select 1 from public.usage_limits where user_id=owner_id and ai_requests=1)
     or not exists (select 1 from public.runs where status='succeeded' and worker_version='qa-worker')
  then raise exception 'FAIL: trusted worker lifecycle'; end if;

  foreach rpc in array array['public.lock_next_job(text)',
    'public.get_latest_worker_metrics(text)', 'public.get_queue_age_alert(integer)',
    'public.get_runs_by_worker_version(text)', 'public.get_daily_security_digest(date)'] loop
    if not has_function_privilege(current_user,rpc,'EXECUTE') then
      raise exception 'FAIL: trusted role denied %',rpc;
    end if;
  end loop;

  begin
    delete from public.user_workspaces where user_id=owner_id;
    raise exception 'FAIL: mapping removed with live tenant records';
  exception when foreign_key_violation then null;
  end;

  -- Deleting a dataset detaches the run and deletes its ingestion only.
  delete from public.datasets where id='41000000-0000-4000-8000-000000000001';
  if not exists (select 1 from public.runs
       where id='51000000-0000-4000-8000-000000000001' and dataset_id is null
       and workspace_id=workspace and created_by=owner_id)
     or exists (select 1 from public.ingestions where id='71000000-0000-4000-8000-000000000001') then
    raise exception 'FAIL: dataset delete integrity';
  end if;

  -- Another dataset is detached when its project is removed; the run's
  -- jobs and artifacts cascade. No tenant ownership field is nulled.
  insert into public.datasets(id,project_id,method,format,created_by,workspace_id)
    values ('41000000-0000-4000-8000-000000000002','31000000-0000-4000-8000-000000000001',
      'ert','csv',owner_id,workspace);
  delete from public.projects where id='31000000-0000-4000-8000-000000000001';
  if not exists (select 1 from public.datasets
      where id='41000000-0000-4000-8000-000000000002' and project_id is null
      and workspace_id=workspace and created_by=owner_id)
     or exists (select 1 from public.runs where id='51000000-0000-4000-8000-000000000001')
     or exists (select 1 from public.jobs where id='61000000-0000-4000-8000-000000000001')
     or exists (select 1 from public.artifacts where run_id='51000000-0000-4000-8000-000000000001') then
    raise exception 'FAIL: project delete integrity';
  end if;
  raise notice 'PASS: trusted worker writes, mapping restriction and parent deletion semantics';
end;
$test$;

reset role;
rollback;
\echo 'R07D.3 authorization and integrity tests passed; fixtures rolled back.'
