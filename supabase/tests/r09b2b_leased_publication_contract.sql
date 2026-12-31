-- Disposable CI only. Storage catalog fixtures here are metadata-only;
-- real bytes, signed reads and recovery are covered by the live HTTP gate.
\set ON_ERROR_STOP on
begin;
do $test$
declare f text;
begin
  if exists(select 1 from auth.users) or exists(select 1 from public.jobs)
    or exists(select 1 from storage.objects) then raise exception 'Expected empty fixtures'; end if;
  foreach f in array array['public.renew_workflow_lease(uuid,text,integer)',
    'public.publish_workflow_outputs(uuid,text,integer,jsonb,jsonb,text,text)'] loop
    if has_function_privilege('anon',f,'EXECUTE') or has_function_privilege('authenticated',f,'EXECUTE')
      or not has_function_privilege('service_role',f,'EXECUTE') then
      raise exception 'Unexpected lease/publication grants';
    end if;
  end loop;
  if not has_table_privilege('authenticated','public.dataset_qc_revisions','SELECT')
    or has_table_privilege('anon','public.dataset_qc_revisions','SELECT')
    or has_table_privilege('authenticated','public.dataset_qc_revisions','INSERT,UPDATE,DELETE,TRUNCATE')
    or not has_table_privilege('service_role','public.dataset_qc_revisions','INSERT')
    or has_table_privilege('service_role','public.dataset_qc_revisions','UPDATE,DELETE,TRUNCATE')
  then raise exception 'Unexpected immutable QC revision grants'; end if;
end;
$test$;

insert into auth.users(id,instance_id,aud,role,email,created_at,updated_at)
values ('11000000-0000-4000-8000-000000000024','00000000-0000-0000-0000-000000000000',
  'authenticated','authenticated','geophos-r09b2b-fixture@example.invalid',now(),now());
set local role authenticated;
select set_config('request.jwt.claim.sub','11000000-0000-4000-8000-000000000024',true);
select set_config('request.jwt.claims','{"sub":"11000000-0000-4000-8000-000000000024","role":"authenticated"}',true);
insert into public.projects(id,name) values ('31000000-0000-4000-8000-000000000024','Lease fixture');
-- Metadata-only snapshot fixture; real byte readback is tested through HTTP.
reset role;
insert into storage.objects(bucket_id,name) values
 ('datasets-input','11000000-0000-4000-8000-000000000024/41000000-0000-4000-8000-000000000024/'||repeat('c',64)||'/raw');
set local role service_role;
select set_config('request.jwt.claim.sub','',true);
select set_config('request.jwt.claims','{"role":"service_role"}',true);
select public.register_verified_ert_dataset('41000000-0000-4000-8000-000000000024','11000000-0000-4000-8000-000000000024','31000000-0000-4000-8000-000000000024',
  'ert','csv','supabase://datasets-raw/11000000-0000-4000-8000-000000000024/fixture.csv',repeat('c',64),100,'{}'::jsonb);
reset role;
set local role authenticated;
select set_config('request.jwt.claim.sub','11000000-0000-4000-8000-000000000024',true);
select set_config('request.jwt.claims','{"sub":"11000000-0000-4000-8000-000000000024","role":"authenticated"}',true);
insert into public.runs(id,project_id,dataset_id,workflow_name,status) values
 ('51000000-0000-4000-8000-000000000024','31000000-0000-4000-8000-000000000024',
  '41000000-0000-4000-8000-000000000024','ert_qc','queued');
insert into public.jobs(id,run_id,kind,status,payload) values
 ('61000000-0000-4000-8000-000000000024','51000000-0000-4000-8000-000000000024',
  'workflow','queued','{"workflow_name":"ert_qc"}');
reset role;

insert into storage.objects(bucket_id,name) values
 ('artifacts','11000000-0000-4000-8000-000000000024/51000000-0000-4000-8000-000000000024/attempt-2/'||repeat('a',64)||'/summary.json'),
 ('datasets-norm','11000000-0000-4000-8000-000000000024/41000000-0000-4000-8000-000000000024/51000000-0000-4000-8000-000000000024/attempt-2/'||repeat('b',64)||'/normalized.json');

create function public.r09b2b_test_rollback() returns trigger
language plpgsql set search_path=pg_catalog,pg_temp as $$
begin
  if new.status='succeeded' and current_setting('qa.r09b2b_fail_publish',true)='on' then
    raise check_violation using message='Synthetic publication rollback';
  end if;
  return new;
end;
$$;
create trigger zzz_r09b2b_rollback before update on public.runs
for each row execute function public.r09b2b_test_rollback();

-- Force failure at the *last* publication write (after the run, job,
-- dataset pointer and artifacts have been updated). It must roll all back.
create function public.r09c0b1_test_revision_rollback() returns trigger
language plpgsql set search_path=pg_catalog,pg_temp as $$
begin
  if current_setting('qa.r09c0b1_fail_revision',true)='on' then
    raise check_violation using message='Synthetic QC revision rollback';
  end if;
  return new;
end;
$$;
create trigger zzz_r09c0b1_revision_rollback before insert on public.dataset_qc_revisions
for each row execute function public.r09c0b1_test_revision_rollback();

set local role service_role;
select set_config('request.jwt.claim.sub','',true);
select set_config('request.jwt.claims','{"role":"service_role"}',true);

do $test$
declare
  j constant uuid:='61000000-0000-4000-8000-000000000024';
  r constant uuid:='51000000-0000-4000-8000-000000000024';
  d constant uuid:='41000000-0000-4000-8000-000000000024';
  u constant text:='11000000-0000-4000-8000-000000000024';
  claim record; a jsonb; ds jsonb; old_expiry timestamptz;
begin
  select * into claim from public.lock_next_job('crashed');
  if claim.id is distinct from j or claim.attempts<>1 then raise exception 'Initial claim failed'; end if;
  update public.jobs set lease_expires_at=clock_timestamp()+interval '30 seconds' where id=j;
  select lease_expires_at into old_expiry from public.jobs where id=j;
  if not public.renew_workflow_lease(j,'crashed',1) then raise exception 'Renewal failed'; end if;
  if not exists(select 1 from public.jobs where id=j and lease_expires_at>old_expiry) then
    raise exception 'Lease not extended';
  end if;
  if public.renew_workflow_lease(j,'other',1) then raise exception 'Wrong worker renewed'; end if;
  update public.jobs set lease_expires_at=clock_timestamp()-interval '1 second' where id=j;
  if public.renew_workflow_lease(j,'crashed',1) or
     public.finish_workflow_job(j,'crashed',1,'failed','stale',null,'w','e') then
    raise exception 'Expired worker retained authority'; end if;
  if exists(select 1 from public.lock_next_job('new')) then raise exception 'Retry delay bypassed'; end if;
  if not exists(select 1 from public.jobs where id=j and status='queued' and attempts=1
      and locked_by is null and lease_expires_at is null and next_run_at>clock_timestamp())
    or not exists(select 1 from public.runs where id=r and status='queued') then
    raise exception 'Expired claim was not recovered atomically';
  end if;
  update public.jobs set next_run_at=clock_timestamp()-interval '1 second' where id=j;
  select * into claim from public.lock_next_job('new');
  if claim.id is distinct from j or claim.attempts<>2 then raise exception 'Recovery claim failed'; end if;
  a:=jsonb_build_array(jsonb_build_object('type','qc_summary','path',
    u||'/'||r||'/attempt-2/'||repeat('a',64)||'/summary.json',
    'content_sha256',repeat('a',64),'metadata','{}'::jsonb));
  ds:=jsonb_build_object('id',d,'raw_dataset_sha256',repeat('c',64),
    'normalized_dataset_sha256',repeat('b',64),'normalized_uri',
    'supabase://datasets-norm/'||u||'/'||d||'/'||r||'/attempt-2/'||repeat('b',64)||'/normalized.json');
  if public.publish_workflow_outputs(j,'crashed',1,a,ds,'w','e')
    or public.finish_workflow_job(j,'new',2,'succeeded',null,null,'w','e') then
    raise exception 'Stale or manifest-free success accepted';
  end if;
  -- Missing Storage record and forged dataset both roll back all rows.
  begin
    perform public.publish_workflow_outputs(j,'new',2,
      jsonb_set(a,'{0,path}',to_jsonb(u||'/'||r||'/attempt-2/'||repeat('a',64)||'/missing.json')),ds,'w','e');
    raise exception 'Missing object accepted';
  exception when invalid_parameter_value then null; end;
  begin
    perform public.publish_workflow_outputs(j,'new',2,a,ds||'{"id":"forged"}'::jsonb,'w','e');
    raise exception 'Forged dataset accepted';
  exception when invalid_parameter_value then null; end;
  begin
    perform public.publish_workflow_outputs(j,'new',2,a,ds||jsonb_build_object('raw_dataset_sha256',repeat('e',64)),'w','e');
    raise exception 'Wrong raw hash accepted';
  exception when invalid_parameter_value then null; end;
  perform set_config('qa.r09b2b_fail_publish','on',true);
  begin
    perform public.publish_workflow_outputs(j,'new',2,a,ds,'w','e');
    raise exception 'Expected transaction failure';
  exception when check_violation then
    if sqlerrm<>'Synthetic publication rollback' then raise; end if;
  end;
  perform set_config('qa.r09b2b_fail_publish','off',true);
  perform set_config('qa.r09c0b1_fail_revision','on',true);
  begin
    perform public.publish_workflow_outputs(j,'new',2,a,ds,'w','e');
    raise exception 'Expected QC revision transaction failure';
  exception when check_violation then
    if sqlerrm<>'Synthetic QC revision rollback' then raise; end if;
  end;
  perform set_config('qa.r09c0b1_fail_revision','off',true);
  if exists(select 1 from public.dataset_qc_revisions where run_id=r)
    or exists(select 1 from public.artifacts where run_id=r)
    or exists(select 1 from public.datasets where id=d and normalized_uri<>'')
    or not exists(select 1 from public.jobs where id=j and status='running' and locked_by='new') then
    raise exception 'Publication rollback left partial state';
  end if;
  if not public.publish_workflow_outputs(j,'new',2,a,ds,'w','e') then raise exception 'Publish failed'; end if;
  if not public.publish_workflow_outputs(j,'new',2,a,ds,'w','e')
    or public.publish_workflow_outputs(j,'new',2,a,ds||'{"extra":true}'::jsonb,'w','e')
    or public.publish_workflow_outputs(j,'other',2,a,ds,'w','e') then
    raise exception 'Manifest replay identity failed'; end if;
  if (select count(*) from public.artifacts where run_id=r)<>1
    or (select count(*) from public.dataset_qc_revisions where run_id=r)<>1
    or not exists(select 1 from public.dataset_qc_revisions q where q.run_id=r
      and q.dataset_id=d and q.input_revision_id=d and q.created_by=u::uuid and q.attempt=2
      and q.raw_dataset_sha256=ds->>'raw_dataset_sha256'
      and q.normalized_dataset_sha256=ds->>'normalized_dataset_sha256'
      and q.normalized_uri=ds->>'normalized_uri' and q.qc_summary_sha256=repeat('a',64)
      and q.worker_version='w' and q.engine_version='e')
    or not exists(select 1 from public.datasets where id=d and normalized_uri=ds->>'normalized_uri')
    or not exists(select 1 from public.jobs where id=j and status='succeeded'
      and locked_by is null and lease_expires_at is null and attempts=2)
    or not exists(select 1 from public.runs where id=r and status='succeeded' and finished_at is not null)
  then raise exception 'Atomic publication state incorrect'; end if;
  begin
    update public.dataset_qc_revisions set worker_version='changed' where run_id=r;
    raise exception 'Service role modified a published revision';
  exception when insufficient_privilege then null; end;
  begin
    delete from public.dataset_qc_revisions where run_id=r;
    raise exception 'Service role deleted a published revision';
  exception when insufficient_privilege then null; end;
  raise notice 'PASS R09B2B and R09C0B1 lease fencing, rollback of revision publication, replay and append-only revision grants';
end;
$test$;

-- Publish a second successful QC run for the same logical dataset.
-- The first object must remain readable after the compatibility pointer moves.
reset role;
set local role authenticated;
select set_config('request.jwt.claim.sub','11000000-0000-4000-8000-000000000024',true);
select set_config('request.jwt.claims','{"sub":"11000000-0000-4000-8000-000000000024","role":"authenticated"}',true);
insert into public.runs(id,project_id,dataset_id,workflow_name,status) values
 ('51000000-0000-4000-8000-000000000026','31000000-0000-4000-8000-000000000024',
  '41000000-0000-4000-8000-000000000024','ert_qc','queued');
insert into public.jobs(id,run_id,kind,status,payload) values
 ('61000000-0000-4000-8000-000000000026','51000000-0000-4000-8000-000000000026',
  'workflow','queued','{"workflow_name":"ert_qc"}');
reset role;
insert into storage.objects(bucket_id,name) values
 ('artifacts','11000000-0000-4000-8000-000000000024/51000000-0000-4000-8000-000000000026/attempt-1/'||repeat('d',64)||'/summary.json'),
 ('datasets-norm','11000000-0000-4000-8000-000000000024/41000000-0000-4000-8000-000000000024/51000000-0000-4000-8000-000000000026/attempt-1/'||repeat('b',64)||'/normalized.json');
set local role authenticated;
do $test$
begin
  if (select count(*) from public.dataset_qc_revisions)<>1
    or (select count(*) from storage.objects where bucket_id='datasets-norm')<>1
  then raise exception 'Unpublished normalized revision became readable'; end if;
end;
$test$;
reset role;
set local role service_role;
select set_config('request.jwt.claim.sub','',true);
select set_config('request.jwt.claims','{"role":"service_role"}',true);
do $test$
declare
  j constant uuid:='61000000-0000-4000-8000-000000000026';
  r constant uuid:='51000000-0000-4000-8000-000000000026';
  d constant uuid:='41000000-0000-4000-8000-000000000024';
  u constant text:='11000000-0000-4000-8000-000000000024';
  c record; a jsonb; ds jsonb;
begin
  select * into c from public.lock_next_job('revision-worker');
  if c.id is distinct from j or c.attempts<>1 then raise exception 'Revision claim failed'; end if;
  a:=jsonb_build_array(jsonb_build_object('type','qc_summary','path',
    u||'/'||r||'/attempt-1/'||repeat('d',64)||'/summary.json',
    'content_sha256',repeat('d',64),'metadata','{}'::jsonb));
  ds:=jsonb_build_object('id',d,'raw_dataset_sha256',repeat('c',64),
    'normalized_dataset_sha256',repeat('b',64),'normalized_uri',
    'supabase://datasets-norm/'||u||'/'||d||'/'||r||'/attempt-1/'||repeat('b',64)||'/normalized.json');
  if not public.publish_workflow_outputs(j,'revision-worker',1,a,ds,'w','e')
    or not public.publish_workflow_outputs(j,'revision-worker',1,a,ds,'w','e')
  then raise exception 'Second revision publication/replay failed'; end if;
  if (select count(*) from public.dataset_qc_revisions where dataset_id=d)<>2
    or not exists(select 1 from public.datasets where id=d and normalized_uri=ds->>'normalized_uri')
  then raise exception 'Two-revision publication or latest pointer failed'; end if;
end;
$test$;
reset role;
set local role authenticated;
select set_config('request.jwt.claim.sub','11000000-0000-4000-8000-000000000024',true);
select set_config('request.jwt.claims','{"sub":"11000000-0000-4000-8000-000000000024","role":"authenticated"}',true);
do $test$
begin
  if (select count(*) from public.dataset_qc_revisions)<>2
    or (select count(*) from storage.objects where bucket_id='datasets-norm')<>2
  then raise exception 'Historical normalized revision not retained or readable'; end if;
end;
$test$;
reset role;
insert into auth.users(id,instance_id,aud,role,email,created_at,updated_at)
values ('12000000-0000-4000-8000-000000000024','00000000-0000-0000-0000-000000000000',
  'authenticated','authenticated','geophos-r09c0b1-foreign@example.invalid',now(),now());
set local role authenticated;
select set_config('request.jwt.claim.sub','12000000-0000-4000-8000-000000000024',true);
select set_config('request.jwt.claims','{"sub":"12000000-0000-4000-8000-000000000024","role":"authenticated"}',true);
do $test$
begin
  if exists(select 1 from public.dataset_qc_revisions)
    or exists(select 1 from storage.objects where bucket_id='datasets-norm')
  then raise exception 'Foreign tenant saw QC revisions or normalized objects'; end if;
  raise notice 'PASS R09C0B1 two QC publications, historical access and cross-tenant denial';
end;
$test$;

-- Exhaustion of the last lease must fail both rows rather than requeue forever.
reset role;
set local role authenticated;
select set_config('request.jwt.claim.sub','11000000-0000-4000-8000-000000000024',true);
select set_config('request.jwt.claims','{"sub":"11000000-0000-4000-8000-000000000024","role":"authenticated"}',true);
insert into public.runs(id,workflow_name,status) values ('51000000-0000-4000-8000-000000000025','qc_placeholder','queued');
insert into public.jobs(id,run_id,kind,status,payload) values
 ('61000000-0000-4000-8000-000000000025','51000000-0000-4000-8000-000000000025','workflow','queued','{}');
reset role;
set local role service_role;
select set_config('request.jwt.claim.sub','',true);
select set_config('request.jwt.claims','{"role":"service_role"}',true);
do $test$
declare j constant uuid:='61000000-0000-4000-8000-000000000025'; c record;
begin
  update public.jobs set attempts=2 where id=j;
  select * into c from public.lock_next_job('last-worker');
  if c.id is distinct from j or c.attempts<>3 then raise exception 'Expected last attempt'; end if;
  update public.jobs set lease_expires_at=clock_timestamp()-interval '1 second' where id=j;
  if exists(select 1 from public.lock_next_job('next-worker')) then raise exception 'Exceeded attempt budget'; end if;
  if not exists(select 1 from public.jobs j2 join public.runs r on r.id=j2.run_id
    where j2.id=j and j2.status='failed' and r.status='failed' and r.finished_at is not null
      and j2.locked_by is null and j2.lease_expires_at is null and j2.next_run_at is null)
  then raise exception 'Final lease expiry did not fail both rows'; end if;
end;
$test$;
reset role;
rollback;
\echo R09B2B leased publication contracts passed.
