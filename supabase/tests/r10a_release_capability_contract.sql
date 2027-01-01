\set ON_ERROR_STOP on
begin;
insert into auth.users(id,instance_id,aud,role,email,created_at,updated_at)
values ('11000000-0000-4000-8000-000000000028','00000000-0000-0000-0000-000000000000',
 'authenticated','authenticated','r10a-capability@example.invalid',now(),now());
set local role authenticated;
select set_config('request.jwt.claim.sub','11000000-0000-4000-8000-000000000028',true);
select set_config('request.jwt.claims','{"sub":"11000000-0000-4000-8000-000000000028","role":"authenticated"}',true);
insert into public.projects(id,name) values ('31000000-0000-4000-8000-000000000028','Release capability fixture');
do $test$
declare w text;
begin
  foreach w in array array['qc_placeholder','ert_ip_placeholder','ert_inversion','seismic_qc','bundle_zip'] loop
    begin
      perform public.enqueue_workflow_run('31000000-0000-4000-8000-000000000028',null,w,w||'@0.1.0','{}',repeat('a',64));
      raise exception 'Unsupported public workflow accepted by enqueue';
    exception when invalid_parameter_value then null;
    end;
    begin
      insert into public.runs(project_id,workflow_name) values('31000000-0000-4000-8000-000000000028',w);
      raise exception 'Unsupported public direct run accepted';
    exception when insufficient_privilege then null;
    end;
  end loop;
  begin
    insert into public.datasets(project_id,method,format)
      values('31000000-0000-4000-8000-000000000028','seismic','csv');
    raise exception 'Unsupported method accepted';
  exception when insufficient_privilege then null;
  end;
  begin
    insert into public.datasets(project_id,method,format)
      values('31000000-0000-4000-8000-000000000028','ert','xlsx');
    raise exception 'Unqualified format accepted';
  exception when insufficient_privilege then null;
  end;
  if exists(select 1 from public.runs) or exists(select 1 from public.jobs)
  then raise exception 'Denied request created work'; end if;
end;
$test$;
insert into public.runs(id,project_id,workflow_name)
values ('51000000-0000-4000-8000-000000000028','31000000-0000-4000-8000-000000000028','ert_qc');
do $test$
begin
  begin
    insert into public.jobs(run_id,kind,payload)
      values ('51000000-0000-4000-8000-000000000028','bundle_zip','{}');
    raise exception 'Unsupported direct job kind accepted';
  exception when insufficient_privilege then null;
  end;
  if exists(select 1 from public.jobs) then raise exception 'Denied job persisted'; end if;
end;
$test$;
reset role;
rollback;
\echo R10A release capability contract passed.
