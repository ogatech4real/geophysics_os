-- Disposable CI ONLY, all test state rolled back. No real Auth/Storage writes.
\set ON_ERROR_STOP on
begin;
do $test$
begin
  if (select count(*) from public.workflow_execution_gate) <> 1
     or exists (select 1 from public.workflow_execution_gate where enabled)
     or exists (select 1 from auth.users)
     or exists (select 1 from public.runs)
     or exists (select 1 from public.jobs)
     or exists (select 1 from public.ingestions) then
    raise exception 'Expected fresh, disabled workflow gate';
  end if;
end;
$test$;
insert into auth.users(id,instance_id,aud,role,email,created_at,updated_at)
values ('11000000-0000-4000-8000-000000000029','00000000-0000-0000-0000-000000000000',
 'authenticated','authenticated','r10da-gate@example.invalid',now(),now());
set local role authenticated;
select set_config('request.jwt.claim.sub','11000000-0000-4000-8000-000000000029',true);
select set_config('request.jwt.claims','{"sub":"11000000-0000-4000-8000-000000000029","role":"authenticated"}',true);
insert into public.projects(id,name) values ('31000000-0000-4000-8000-000000000029','Foundation fixture');
insert into public.datasets(id,project_id,method,format,raw_uri)
values ('41000000-0000-4000-8000-000000000029','31000000-0000-4000-8000-000000000029',
 'ert','csv','supabase://datasets-raw/11000000-0000-4000-8000-000000000029/fixture.csv');
do $test$
declare statement text;
begin
  if not exists(select 1 from public.workflow_execution_gate where not enabled)
     or not exists(select 1 from public.datasets where id='41000000-0000-4000-8000-000000000029') then
    raise exception 'Foundation reads or dataset registration blocked';
  end if;
  foreach statement in array array[
    $$insert into public.runs(project_id,dataset_id,workflow_name) values
      ('31000000-0000-4000-8000-000000000029','41000000-0000-4000-8000-000000000029','ert_qc')$$,
    $$insert into public.jobs(kind,payload) values ('workflow','{}')$$,
    $$insert into public.ingestions(dataset_id,status) values ('41000000-0000-4000-8000-000000000029','queued')$$,
    $$select public.enqueue_workflow_run('31000000-0000-4000-8000-000000000029',
      '41000000-0000-4000-8000-000000000029','ert_qc','ert_qc@0.1.0',
      '{"dataset_id":"41000000-0000-4000-8000-000000000029"}',repeat('a',64))$$
  ] loop
    begin
      execute statement;
      raise exception 'FAIL: processing admitted while disabled: %', statement;
    exception when sqlstate '55000' then null;
    end;
  end loop;
  begin
    update public.workflow_execution_gate set enabled=true;
    raise exception 'FAIL: authenticated role can enable gate';
  exception when insufficient_privilege then null;
  end;
end;
$test$;
reset role;
set local role service_role;
do $test$
declare statement text;
begin
  foreach statement in array array[
    'insert into public.runs(workflow_name) values (''ert_qc'')',
    'insert into public.jobs(kind,payload) values (''workflow'',''{}'')',
    'insert into public.ingestions(status) values (''queued'')'
  ] loop
    begin
      execute statement;
      raise exception 'FAIL: service_role bypassed gate';
    exception when sqlstate '55000' then null;
    end;
  end loop;
  begin
    update public.workflow_execution_gate set enabled=true;
    raise exception 'FAIL: service role can enable gate';
  exception when insufficient_privilege then null;
  end;
end;
$test$;
reset role;
do $test$
begin
  if exists(select 1 from public.runs) or exists(select 1 from public.jobs)
     or exists(select 1 from public.ingestions) then
    raise exception 'Denied processing left rows';
  end if;
end;
$test$;
-- Missing singleton must fail closed as well, not enable work.
delete from public.workflow_execution_gate;
do $test$
begin
  begin
    insert into public.runs(workflow_name) values ('ert_qc');
    raise exception 'FAIL: missing singleton enabled processing';
  exception when sqlstate '55000' then null;
  end;
end;
$test$;
rollback;
\echo R10DA default-disabled processing and tenant admission contract passed.
