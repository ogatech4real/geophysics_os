-- R07D.2 behavioral regression tests. DISPOSABLE Supabase database only.
-- Runs as the local QA database admin and switches between synthetic roles.
-- All fixture changes are contained in a transaction and rolled back.
-- No real Auth users, customer records or binary storage objects are used.
\set ON_ERROR_STOP on
begin;

-- Fail before fixtures if this is not an empty, migration-managed QA baseline.
do $test$
begin
  if to_regclass('supabase_migrations.schema_migrations') is null then
    raise exception 'Local migration ledger required';
  end if;
  if exists (select 1 from auth.users)
     or exists (select 1 from public.projects)
     or exists (select 1 from public.runs)
     or exists (select 1 from public.jobs)
     or exists (select 1 from public.datasets)
     or exists (select 1 from public.artifacts)
     or exists (select 1 from public.ingestions)
     or exists (select 1 from storage.objects) then
    raise exception 'Refusing fixtures: expected an empty disposable QA database';
  end if;
end;
$test$;

-- Two synthetic account identities; no sign-up API or mail delivery.
insert into auth.users (id, instance_id, aud, role, email, created_at, updated_at)
values
  ('10000000-0000-4000-8000-000000000001','00000000-0000-0000-0000-000000000000',
   'authenticated','authenticated','geophos-qa-a@example.invalid',now(),now()),
  ('10000000-0000-4000-8000-000000000002','00000000-0000-0000-0000-000000000000',
   'authenticated','authenticated','geophos-qa-b@example.invalid',now(),now());

-- R07D.3 enables automatic provisioning. Confirm the two synthetic accounts
-- were provisioned, then replace ONLY their empty workspace fixtures with
-- the original deterministic IDs required by the R07D.2 assertions.
do $test$
begin
  if (select count(*) from public.user_workspaces
      where user_id in ('10000000-0000-4000-8000-000000000001',
                        '10000000-0000-4000-8000-000000000002')) <> 2 then
    raise exception 'FAIL: automatic fixture provisioning';
  end if;
end;
$test$;
delete from public.workspace
where id in (select workspace_id from public.user_workspaces
             where user_id in ('10000000-0000-4000-8000-000000000001',
                               '10000000-0000-4000-8000-000000000002'));

insert into public.workspace (id,name) values
  ('20000000-0000-4000-8000-000000000001','QA workspace A'),
  ('20000000-0000-4000-8000-000000000002','QA workspace B');

insert into public.user_workspaces (user_id, workspace_id) values
  ('10000000-0000-4000-8000-000000000001','20000000-0000-4000-8000-000000000001'),
  ('10000000-0000-4000-8000-000000000002','20000000-0000-4000-8000-000000000002');

-- Simulate a mistakenly broad legacy policy in the disposable transaction.
-- Restrictive storage policies must still enforce the three bucket contracts.
-- The synthetic policy is rolled back with all fixtures.
create policy r07d2_synthetic_permissive on storage.objects
for all to authenticated using (true) with check (true);

-- A: normal authenticated application user. Supplied forged ownership must
-- be replaced with identity derived from verified authentication context.
set local role authenticated;
select set_config('request.jwt.claim.sub','10000000-0000-4000-8000-000000000001',true);
select set_config('request.jwt.claims','{"sub":"10000000-0000-4000-8000-000000000001","role":"authenticated"}',true);

insert into public.projects (id,name,created_by,workspace_id) values
  ('30000000-0000-4000-8000-000000000001','QA project A',
   '10000000-0000-4000-8000-000000000002','20000000-0000-4000-8000-000000000002');

do $test$
begin
  if not exists (
    select 1 from public.projects
    where id='30000000-0000-4000-8000-000000000001'
      and created_by='10000000-0000-4000-8000-000000000001'
      and workspace_id='20000000-0000-4000-8000-000000000001'
  ) then raise exception 'FAIL: authenticated tenant stamping'; end if;

  if has_function_privilege(current_user,'public.lock_next_job(text)','EXECUTE') then
    raise exception 'FAIL: authenticated role can lock jobs';
  end if;

  if exists (
    select 1 from unnest(array['workspace','user_workspaces','projects','runs','jobs','artifacts',
      'datasets','ingestions','usage_limits','security_events','worker_metrics']) t(name)
    where has_table_privilege(current_user,'public.' || t.name,'TRUNCATE')
  ) then raise exception 'FAIL: authenticated role retains TRUNCATE'; end if;
end;
$test$;

insert into public.datasets (id,project_id,method,format,raw_uri) values
  ('40000000-0000-4000-8000-000000000001','30000000-0000-4000-8000-000000000001',
   'ert','csv','supabase://datasets-raw/10000000-0000-4000-8000-000000000001/qa.csv');

insert into public.runs (id,project_id,dataset_id,workflow_name,status) values
  ('50000000-0000-4000-8000-000000000001','30000000-0000-4000-8000-000000000001',
   '40000000-0000-4000-8000-000000000001','ert_qc','queued');

insert into public.jobs (id,run_id,kind,status,payload) values
  ('60000000-0000-4000-8000-000000000001','50000000-0000-4000-8000-000000000001',
   'workflow','queued','{}');

insert into public.ingestions (id,dataset_id,status) values
  ('70000000-0000-4000-8000-000000000001','40000000-0000-4000-8000-000000000001','queued');

-- Storage metadata only; actual binary upload/download API tests follow.
insert into storage.objects (bucket_id,name) values
  ('datasets-raw','10000000-0000-4000-8000-000000000001/qa.csv');

do $test$
begin
  begin
    insert into storage.objects (bucket_id,name) values
      ('artifacts','10000000-0000-4000-8000-000000000001/not-worker.json');
    raise exception 'FAIL: owner was allowed to write generated artifact';
  exception when insufficient_privilege then null;
  end;
  begin
    insert into storage.objects (bucket_id,name) values
      ('datasets-norm','10000000-0000-4000-8000-000000000001/not-worker.json');
    raise exception 'FAIL: owner was allowed to write normalized dataset';
  exception when insufficient_privilege then null;
  end;
  raise notice 'PASS: authenticated ownership stamping and raw-only uploads';
end;
$test$;

-- B: an independent account must not access A's project/dataset/run/job/files
-- or attach its own records to A's parent records.
select set_config('request.jwt.claim.sub','10000000-0000-4000-8000-000000000002',true);
select set_config('request.jwt.claims','{"sub":"10000000-0000-4000-8000-000000000002","role":"authenticated"}',true);

insert into public.projects (id,name) values
  ('30000000-0000-4000-8000-000000000002','QA project B');

do $test$
begin
  if exists (select 1 from public.projects where id='30000000-0000-4000-8000-000000000001')
     or exists (select 1 from public.datasets where id='40000000-0000-4000-8000-000000000001')
     or exists (select 1 from public.runs where id='50000000-0000-4000-8000-000000000001')
     or exists (select 1 from public.jobs where id='60000000-0000-4000-8000-000000000001')
     or exists (select 1 from public.ingestions where id='70000000-0000-4000-8000-000000000001')
     or exists (select 1 from storage.objects where name like '10000000-0000-4000-8000-000000000001/%')
  then raise exception 'FAIL: cross-tenant read'; end if;

  begin
    insert into public.datasets (project_id,method,format) values
      ('30000000-0000-4000-8000-000000000001','ert','csv');
    raise exception 'FAIL: cross-tenant dataset project';
  exception when insufficient_privilege then null;
  end;
  begin
    insert into public.runs (project_id,workflow_name) values
      ('30000000-0000-4000-8000-000000000001','ert_qc');
    raise exception 'FAIL: cross-tenant run project';
  exception when insufficient_privilege then null;
  end;
  begin
    insert into public.runs (project_id,dataset_id,workflow_name) values
      ('30000000-0000-4000-8000-000000000002',
       '40000000-0000-4000-8000-000000000001','ert_qc');
    raise exception 'FAIL: cross-tenant run dataset';
  exception when insufficient_privilege then null;
  end;
  begin
    insert into public.jobs (run_id) values
      ('50000000-0000-4000-8000-000000000001');
    raise exception 'FAIL: cross-tenant job run';
  exception when insufficient_privilege then null;
  end;
  begin
    insert into public.ingestions (dataset_id) values
      ('40000000-0000-4000-8000-000000000001');
    raise exception 'FAIL: cross-tenant ingestion dataset';
  exception when insufficient_privilege then null;
  end;
  begin
    insert into storage.objects (bucket_id,name) values
      ('datasets-raw','10000000-0000-4000-8000-000000000001/cross-tenant.csv');
    raise exception 'FAIL: cross-tenant raw upload';
  exception when insufficient_privilege then null;
  end;

  raise notice 'PASS: cross-tenant reads, links and raw uploads denied';
end;
$test$;

insert into public.runs (id, project_id, workflow_name) values
  ('50000000-0000-4000-8000-000000000002','30000000-0000-4000-8000-000000000002','ert_qc');

do $test$
begin
  begin
    update public.runs set project_id='30000000-0000-4000-8000-000000000001'
    where id='50000000-0000-4000-8000-000000000002';
    raise exception 'FAIL: cross-tenant parent update';
  exception when insufficient_privilege then null;
  end;
end;
$test$;

-- Worker role: no end-user sub. Explicit tenant fields must be preserved and
-- checked against the referenced parent, not overwritten by auth.uid().
reset role;
set local role service_role;
select set_config('request.jwt.claim.sub','',true);
select set_config('request.jwt.claims','{"role":"service_role"}',true);

do $test$
declare
  locked record;
begin
  if auth.uid() is not null then
    raise exception 'FAIL: worker test unexpectedly has user identity';
  end if;
  if not has_function_privilege(current_user,'public.lock_next_job(text)','EXECUTE') then
    raise exception 'FAIL: service role cannot lock jobs';
  end if;

  select * into locked from public.lock_next_job('r07d2-qa-worker');
  if locked.id is distinct from '60000000-0000-4000-8000-000000000001'::uuid
     or locked.attempts is distinct from 1 then
    raise exception 'FAIL: worker did not lock expected queued job';
  end if;

  if not exists (select 1 from public.jobs
     where id=locked.id and status='running' and locked_by='r07d2-qa-worker'
        and lease_expires_at > clock_timestamp()) then
    raise exception 'FAIL: job state not updated by worker lock';
  end if;

  begin
    insert into public.artifacts (run_id,type,uri)
    values ('50000000-0000-4000-8000-000000000001','qc_summary','');
    raise exception 'FAIL: service insert accepted missing ownership';
  exception when insufficient_privilege then null;
  end;
  begin
    insert into public.artifacts (run_id,type,uri,created_by,workspace_id)
    values ('50000000-0000-4000-8000-000000000001','qc_summary','',
      '10000000-0000-4000-8000-000000000001','20000000-0000-4000-8000-000000000002');
    raise exception 'FAIL: service insert accepted inconsistent mapping';
  exception when insufficient_privilege then null;
  end;
  begin
    insert into public.artifacts (run_id,type,uri,created_by,workspace_id)
    values ('50000000-0000-4000-8000-000000000001','qc_summary','',
      '10000000-0000-4000-8000-000000000002','20000000-0000-4000-8000-000000000002');
    raise exception 'FAIL: service insert accepted valid pair with wrong parent';
  exception when insufficient_privilege then null;
  end;
end;
$test$;

insert into public.artifacts (id,run_id,type,uri,bucket,path,created_by,workspace_id)
values (
  '80000000-0000-4000-8000-000000000001','50000000-0000-4000-8000-000000000001',
  'qc_summary','supabase://artifacts/10000000-0000-4000-8000-000000000001/qa.json',
  'artifacts','10000000-0000-4000-8000-000000000001/qa.json',
  '10000000-0000-4000-8000-000000000001','20000000-0000-4000-8000-000000000001'
);

insert into storage.objects (bucket_id,name) values
  ('artifacts','10000000-0000-4000-8000-000000000001/qa.json'),
  ('datasets-norm','10000000-0000-4000-8000-000000000001/qa-normalized.json');

-- This legacy fixture intentionally checks direct trusted-role writes and
-- legacy Storage paths. Production leased publication is exercised separately
-- in R09B.2B. Preserve the lease constraint rather than disabling it.
do $test$
declare
  rejected_constraint text;
begin
  begin
    update public.jobs set status='succeeded'
    where id='60000000-0000-4000-8000-000000000001';
    raise exception 'FAIL: terminal workflow job retained its active lease';
  exception when check_violation then
    get stacked diagnostics rejected_constraint = constraint_name;
    if rejected_constraint is distinct from 'workflow_lease_state' then raise; end if;
  end;

  update public.jobs
    set status='succeeded', locked_at=null, locked_by=null,
        lease_expires_at=null, next_run_at=null
    where id='60000000-0000-4000-8000-000000000001';
  update public.runs
    set status='succeeded', finished_at=clock_timestamp()
    where id='50000000-0000-4000-8000-000000000001';

  if not exists (select 1 from public.jobs j join public.runs r on r.id=j.run_id
    where j.id='60000000-0000-4000-8000-000000000001'
      and j.status='succeeded' and r.status='succeeded'
      and j.lease_expires_at is null and j.locked_at is null and j.locked_by is null
      and j.next_run_at is null and r.finished_at is not null) then
    raise exception 'FAIL: trusted fixture left inconsistent terminal state';
  end if;
  if not exists (select 1 from public.artifacts
     where id='80000000-0000-4000-8000-000000000001'
       and created_by='10000000-0000-4000-8000-000000000001'
       and workspace_id='20000000-0000-4000-8000-000000000001') then
    raise exception 'FAIL: worker artifact ownership not preserved';
  end if;
  raise notice 'PASS: worker lock, ownership validation and artifact registration';
end;
$test$;

-- A reads worker-generated files; B cannot. A cannot modify generated files.
reset role;
set local role authenticated;
select set_config('request.jwt.claim.sub','10000000-0000-4000-8000-000000000001',true);
select set_config('request.jwt.claims','{"sub":"10000000-0000-4000-8000-000000000001","role":"authenticated"}',true);

do $test$
declare
  changed integer;
begin
  if (select count(*) from storage.objects where name like '10000000-0000-4000-8000-000000000001/%') <> 3
     or not exists (select 1 from public.artifacts where id='80000000-0000-4000-8000-000000000001')
  then raise exception 'FAIL: owner cannot read generated outputs'; end if;

  update storage.objects set name='10000000-0000-4000-8000-000000000001/changed.json'
  where bucket_id='artifacts' and name='10000000-0000-4000-8000-000000000001/qa.json';
  get diagnostics changed = row_count;
  if changed <> 0 then raise exception 'FAIL: generated artifact writable by user'; end if;
end;
$test$;

select set_config('request.jwt.claim.sub','10000000-0000-4000-8000-000000000002',true);
select set_config('request.jwt.claims','{"sub":"10000000-0000-4000-8000-000000000002","role":"authenticated"}',true);

do $test$
begin
  if exists (select 1 from public.artifacts where id='80000000-0000-4000-8000-000000000001')
     or exists (select 1 from storage.objects where name like '10000000-0000-4000-8000-000000000001/%')
  then raise exception 'FAIL: another user can read generated outputs'; end if;
  raise notice 'PASS: generated storage isolation';
end;
$test$;

reset role;
set local role anon;
select set_config('request.jwt.claim.sub','',true);
select set_config('request.jwt.claims','{"role":"anon"}',true);

do $test$
begin
  if has_function_privilege(current_user,'public.lock_next_job(text)','EXECUTE') then
    raise exception 'FAIL: anonymous role can execute job lock';
  end if;
  if exists (
    select 1 from unnest(array['workspace','user_workspaces','projects','runs','jobs','artifacts',
      'datasets','ingestions','usage_limits','security_events','worker_metrics']) t(name)
    where has_table_privilege(current_user,'public.' || t.name,'TRUNCATE')
  ) then raise exception 'FAIL: anonymous role retains TRUNCATE'; end if;
  raise notice 'PASS: anonymous worker and truncate privileges denied';
end;
$test$;

reset role;
rollback;
\echo 'R07D.2 security contract tests passed; fixtures rolled back.'
