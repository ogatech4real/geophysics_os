-- Disposable SQL gate. No real bytes in catalog fixtures.
\set ON_ERROR_STOP on
begin;
do $$
begin
  if has_function_privilege('authenticated','public.register_verified_ert_dataset(uuid,uuid,uuid,text,text,text,text,bigint,jsonb)','EXECUTE')
    or has_function_privilege('anon','public.register_verified_ert_dataset(uuid,uuid,uuid,text,text,text,text,bigint,jsonb)','EXECUTE')
    or not has_function_privilege('service_role','public.register_verified_ert_dataset(uuid,uuid,uuid,text,text,text,text,bigint,jsonb)','EXECUTE')
    or has_table_privilege('authenticated','public.dataset_input_revisions','INSERT,UPDATE,DELETE,TRUNCATE')
    or has_table_privilege('service_role','public.dataset_input_revisions','UPDATE,DELETE,TRUNCATE')
  then raise exception 'Unexpected input snapshot privileges'; end if;
  -- Supabase Storage forbids direct SQL DELETE, including statements that
  -- would match zero rows under RLS. Check the installed restriction here;
  -- the real Storage API remove() + byte readback is tested in R09B.
  if not exists (
    select 1 from pg_policies
    where schemaname='storage' and tablename='objects'
      and policyname='geo_guard_input_delete'
      and permissive='RESTRICTIVE' and cmd='DELETE'
      and 'authenticated'::name=any(roles)
      and qual='(bucket_id <> ''datasets-input''::text)'
  ) then raise exception 'Missing or invalid input snapshot deletion guard'; end if;
end;
$$;
insert into auth.users(id,instance_id,aud,role,email,created_at,updated_at) values
 ('11000000-0000-4000-8000-000000000027','00000000-0000-0000-0000-000000000000',
 'authenticated','authenticated','r09c0b2-a@example.invalid',now(),now()),
 ('12000000-0000-4000-8000-000000000027','00000000-0000-0000-0000-000000000000',
 'authenticated','authenticated','r09c0b2-b@example.invalid',now(),now());

set local role authenticated;
select set_config('request.jwt.claim.sub','11000000-0000-4000-8000-000000000027',true);
select set_config('request.jwt.claims','{"sub":"11000000-0000-4000-8000-000000000027","role":"authenticated"}',true);
insert into public.projects(id,name) values ('31000000-0000-4000-8000-000000000027','Input fixture');
insert into public.datasets(id,project_id,method,format,raw_uri) values
 ('42000000-0000-4000-8000-000000000027','31000000-0000-4000-8000-000000000027','ert','csv',
 'supabase://datasets-raw/11000000-0000-4000-8000-000000000027/legacy.csv');
do $$
begin
  begin
    perform public.enqueue_workflow_run('31000000-0000-4000-8000-000000000027',
      '42000000-0000-4000-8000-000000000027','ert_qc','ert_qc@0.1.0',
      '{"dataset_id":"42000000-0000-4000-8000-000000000027"}',repeat('a',64));
    raise exception 'Unverified input was queued';
  exception when invalid_parameter_value then null; end;
  if exists(select 1 from public.runs) or exists(select 1 from public.jobs) then
    raise exception 'Unverified enqueue left partial state';
  end if;
end;
$$;
reset role;
-- One registered, one unregistered staged object.
insert into storage.objects(bucket_id,name) values
 ('datasets-input','11000000-0000-4000-8000-000000000027/41000000-0000-4000-8000-000000000027/'||repeat('c',64)||'/raw'),
 ('datasets-input','11000000-0000-4000-8000-000000000027/unregistered/raw');
set local role service_role;
select set_config('request.jwt.claim.sub','',true);
select set_config('request.jwt.claims','{"role":"service_role"}',true);
do $$
declare
  u constant uuid:='11000000-0000-4000-8000-000000000027';
  d constant uuid:='41000000-0000-4000-8000-000000000027';
  p constant uuid:='31000000-0000-4000-8000-000000000027';
  source constant text:='supabase://datasets-raw/'||u||'/sample.csv';
  outrow jsonb;
begin
  begin
    perform public.register_verified_ert_dataset(d,u,p,'ert','csv',source,repeat('d',64),100,'{}');
    raise exception 'Unstaged input accepted';
  exception when invalid_parameter_value then null; end;
  if exists(select 1 from public.datasets where id=d) then
    raise exception 'Failed registration left dataset';
  end if;
  outrow:=public.register_verified_ert_dataset(d,u,p,'ert','csv',source,repeat('c',64),100,'{}');
  if outrow->'input_revision'->>'raw_sha256' is distinct from repeat('c',64)
    or outrow->>'raw_dataset_sha256' is distinct from repeat('c',64)
  then raise exception 'Registration hash contract wrong'; end if;
  begin
    update public.dataset_input_revisions set raw_sha256=repeat('d',64) where dataset_id=d;
    raise exception 'Service modified revision';
  exception when insufficient_privilege then null; end;
end;
$$;
reset role;
set local role authenticated;
select set_config('request.jwt.claim.sub','11000000-0000-4000-8000-000000000027',true);
select set_config('request.jwt.claims','{"sub":"11000000-0000-4000-8000-000000000027","role":"authenticated"}',true);
do $$
declare n integer;
begin
  if (select count(*) from public.dataset_input_revisions)<>1
    or (select count(*) from storage.objects where bucket_id='datasets-input')<>1 then
    raise exception 'Owner visibility / staging isolation failed';
  end if;
  begin
    insert into storage.objects(bucket_id,name) values ('datasets-input','11000000-0000-4000-8000-000000000027/forged');
    raise exception 'Owner staged input';
  exception when insufficient_privilege then null; end;
  -- Do not issue SQL DELETE against Storage: even a no-op DELETE invokes
  -- the native platform guard. The live SDK test attempts removal and checks
  -- that the registered bytes are unchanged afterwards.
  update storage.objects set name=name||'.changed' where bucket_id='datasets-input';
  get diagnostics n=row_count;
  if n<>0 then raise exception 'Owner changed snapshot'; end if;
end;
$$;
-- Existing authenticated RPC pins the verified identity; even a trusted
-- role cannot subsequently detach it from the run.
select public.enqueue_workflow_run('31000000-0000-4000-8000-000000000027',
  '41000000-0000-4000-8000-000000000027','ert_qc','ert_qc@0.1.0',
  '{"dataset_id":"41000000-0000-4000-8000-000000000027"}',repeat('a',64));
reset role;
set local role service_role;
select set_config('request.jwt.claim.sub','',true);
select set_config('request.jwt.claims','{"role":"service_role"}',true);
do $$
begin
  if not exists(select 1 from public.runs where input_revision_id=dataset_id
    and dataset_id='41000000-0000-4000-8000-000000000027') then
    raise exception 'Run input not pinned';
  end if;
  begin
    update public.runs set input_revision_id=null;
    raise exception 'Run input pin was detached';
  exception when insufficient_privilege then null; end;
end;
$$;
reset role;
set local role authenticated;
select set_config('request.jwt.claim.sub','12000000-0000-4000-8000-000000000027',true);
select set_config('request.jwt.claims','{"sub":"12000000-0000-4000-8000-000000000027","role":"authenticated"}',true);
do $$
begin
  if exists(select 1 from public.dataset_input_revisions)
    or exists(select 1 from storage.objects where bucket_id='datasets-input')
  then raise exception 'Cross-tenant snapshot exposed'; end if;
end;
$$;
reset role;
rollback;
\echo R09C0B2 verified registration, unverified enqueue denial, immutable tenant snapshots passed.
