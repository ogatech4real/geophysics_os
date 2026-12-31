-- Disposable CI only: prove rollback if the second insert fails.
-- All synthetic data, function and trigger are removed by transaction rollback.
\set ON_ERROR_STOP on
begin;
do $test$
begin
  if exists (select 1 from auth.users) or exists (select 1 from public.runs)
     or exists (select 1 from public.jobs) then
    raise exception 'Expected empty local fixtures database';
  end if;
  if has_function_privilege('anon','public.enqueue_workflow_run(uuid,uuid,text,text,jsonb,text)','EXECUTE')
     or has_function_privilege('service_role','public.enqueue_workflow_run(uuid,uuid,text,text,jsonb,text)','EXECUTE')
     or not has_function_privilege('authenticated','public.enqueue_workflow_run(uuid,uuid,text,text,jsonb,text)','EXECUTE') then
    raise exception 'Unexpected enqueue RPC privileges';
  end if;
end;
$test$;

create function public.r09b1_test_reject_job() returns trigger
language plpgsql set search_path = pg_catalog, pg_temp as $$
begin
  if new.payload->'config'->>'qa_fail_job' = 'true' then
    raise check_violation using message = 'R09B1 intentionally rejected job insert';
  end if;
  return new;
end;
$$;
create trigger zzz_r09b1_test_reject_job before insert on public.jobs
for each row execute function public.r09b1_test_reject_job();

insert into auth.users(id,instance_id,aud,role,email,created_at,updated_at)
values ('11000000-0000-4000-8000-000000000009','00000000-0000-0000-0000-000000000000',
 'authenticated','authenticated','geophos-r09b-fixture@example.invalid',now(),now());

set local role authenticated;
select set_config('request.jwt.claim.sub','11000000-0000-4000-8000-000000000009',true);
select set_config('request.jwt.claims','{"sub":"11000000-0000-4000-8000-000000000009","role":"authenticated"}',true);
insert into public.projects(id,name) values ('31000000-0000-4000-8000-000000000009','R09B fixture');
-- Metadata-only snapshot fixture; real byte readback is tested through HTTP.
reset role;
insert into storage.objects(bucket_id,name) values
 ('datasets-input','11000000-0000-4000-8000-000000000009/41000000-0000-4000-8000-000000000009/'||repeat('c',64)||'/raw');
set local role service_role;
select set_config('request.jwt.claim.sub','',true);
select set_config('request.jwt.claims','{"role":"service_role"}',true);
select public.register_verified_ert_dataset('41000000-0000-4000-8000-000000000009','11000000-0000-4000-8000-000000000009','31000000-0000-4000-8000-000000000009',
  'ert','csv','supabase://datasets-raw/11000000-0000-4000-8000-000000000009/qa.csv',repeat('c',64),100,'{}'::jsonb);
reset role;
set local role authenticated;
select set_config('request.jwt.claim.sub','11000000-0000-4000-8000-000000000009',true);
select set_config('request.jwt.claims','{"sub":"11000000-0000-4000-8000-000000000009","role":"authenticated"}',true);

do $test$
declare
  v_result jsonb;
  v_config jsonb := '{"dataset_id":"41000000-0000-4000-8000-000000000009","qa_fail_job":true}';
begin
  begin
    perform public.enqueue_workflow_run(
      '31000000-0000-4000-8000-000000000009','41000000-0000-4000-8000-000000000009',
      'ert_qc','ert_qc@0.1.0',v_config,repeat('a',64));
    raise exception 'FAIL: expected second insert failure';
  exception when check_violation then
    if sqlerrm <> 'R09B1 intentionally rejected job insert' then
      raise;
    end if;
  end;
  if exists (select 1 from public.runs) or exists (select 1 from public.jobs) then
    raise exception 'FAIL: failed job left a partially inserted run';
  end if;

  v_result := public.enqueue_workflow_run(
    '31000000-0000-4000-8000-000000000009','41000000-0000-4000-8000-000000000009',
    'ert_qc','ert_qc@0.1.0',v_config - 'qa_fail_job',repeat('a',64));
  if (select count(*) from public.runs) <> 1 or (select count(*) from public.jobs) <> 1
    or not exists (select 1 from public.runs r join public.jobs j on j.run_id=r.id
      where r.id=(v_result->'run'->>'id')::uuid and j.id=(v_result->>'job_id')::uuid
        and r.dataset_id='41000000-0000-4000-8000-000000000009'
        and r.input_revision_id=r.dataset_id
        and j.payload->>'dataset_id'=r.dataset_id::text
        and r.created_by=j.created_by and r.workspace_id=j.workspace_id
        and r.status='queued' and j.status='queued') then
    raise exception 'FAIL: atomic run/job linkage';
  end if;
end;
$test$;
reset role;
rollback;
\echo R09B1 atomic enqueue rollback and successful linkage passed.
