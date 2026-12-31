-- Disposable Supabase only. Roll back all fixtures and test triggers.
\set ON_ERROR_STOP on
begin;
do $test$
begin
  if exists (select 1 from auth.users) or exists (select 1 from public.runs)
     or exists (select 1 from public.jobs) then
    raise exception 'Expected empty local fixtures database';
  end if;
  if has_function_privilege('anon', 'public.finish_workflow_job(uuid,text,integer,text,text,timestamptz,text,text)', 'EXECUTE')
     or has_function_privilege('authenticated', 'public.finish_workflow_job(uuid,text,integer,text,text,timestamptz,text,text)', 'EXECUTE')
     or not has_function_privilege('service_role', 'public.finish_workflow_job(uuid,text,integer,text,text,timestamptz,text,text)', 'EXECUTE') then
    raise exception 'Unexpected workflow lifecycle RPC privileges';
  end if;
end;
$test$;

-- Simulate a write failure after the preceding row has already been updated.
create function public.r09b2a_test_reject_transition() returns trigger
language plpgsql set search_path = pg_catalog, pg_temp as $$
begin
  if tg_table_name = 'jobs' and new.status = 'running'
     and current_setting('qa.r09b2a_fail_claim', true) = 'on' then
    raise check_violation using message = 'R09B2A claim failure';
  end if;
  if tg_table_name = 'runs' and new.status = 'failed'
     and current_setting('qa.r09b2a_fail_finish', true) = 'on' then
    raise check_violation using message = 'R09B2A completion failure';
  end if;
  return new;
end;
$$;
create trigger zzz_r09b2a_fail_claim before update on public.jobs
for each row execute function public.r09b2a_test_reject_transition();
create trigger zzz_r09b2a_fail_finish before update on public.runs
for each row execute function public.r09b2a_test_reject_transition();

insert into auth.users(id,instance_id,aud,role,email,created_at,updated_at)
values ('11000000-0000-4000-8000-000000000023','00000000-0000-0000-0000-000000000000',
 'authenticated','authenticated','geophos-r09b2a-fixture@example.invalid',now(),now());

set local role authenticated;
select set_config('request.jwt.claim.sub','11000000-0000-4000-8000-000000000023',true);
select set_config('request.jwt.claims','{"sub":"11000000-0000-4000-8000-000000000023","role":"authenticated"}',true);
insert into public.runs(id,workflow_name,status) values
 ('51000000-0000-4000-8000-000000000023','qc_placeholder','queued');
insert into public.jobs(id,run_id,kind,status,payload) values
 ('61000000-0000-4000-8000-000000000023','51000000-0000-4000-8000-000000000023',
  'workflow','queued','{"workflow_name":"qc_placeholder"}');
do $test$
begin
  begin
    insert into public.jobs(run_id,kind,status,payload) values
      ('51000000-0000-4000-8000-000000000023','workflow','queued','{}');
    raise exception 'Duplicate primary workflow job accepted';
  exception when unique_violation then null;
  end;
end;
$test$;

reset role;
set local role service_role;
select set_config('request.jwt.claim.sub','',true);
select set_config('request.jwt.claims','{"role":"service_role"}',true);

do $test$
declare
  j_id constant uuid := '61000000-0000-4000-8000-000000000023';
  r_id constant uuid := '51000000-0000-4000-8000-000000000023';
  claim record;
  due_at timestamptz;
  original_start timestamptz;
begin
  perform set_config('qa.r09b2a_fail_claim','on',true);
  begin
    perform public.lock_next_job('qa-a');
    raise exception 'Expected claim failure';
  exception when check_violation then
    if sqlerrm <> 'R09B2A claim failure' then raise; end if;
  end;
  perform set_config('qa.r09b2a_fail_claim','off',true);
  if not exists (select 1 from public.jobs where id=j_id and status='queued' and attempts=0)
     or not exists (select 1 from public.runs where id=r_id and status='queued' and started_at is null) then
    raise exception 'Claim rollback failed';
  end if;

  select * into claim from public.lock_next_job('qa-a');
  if claim.id is distinct from j_id or claim.attempts is distinct from 1
     or not exists (select 1 from public.runs where id=r_id and status='running' and started_at is not null)
     or exists (select 1 from public.lock_next_job('qa-b')) then
    raise exception 'Claim did not atomically transition run and job';
  end if;
  select started_at into original_start from public.runs where id=r_id;
  if public.finish_workflow_job(j_id,'qa-b',1,'failed','wrong worker',null,'w','e') then
    raise exception 'Wrong worker finalized a claim';
  end if;

  perform set_config('qa.r09b2a_fail_finish','on',true);
  begin
    perform public.finish_workflow_job(j_id,'qa-a',1,'failed','test rollback',null,'w','e');
    raise exception 'Expected completion failure';
  exception when check_violation then
    if sqlerrm <> 'R09B2A completion failure' then raise; end if;
  end;
  perform set_config('qa.r09b2a_fail_finish','off',true);
  if not exists (select 1 from public.jobs where id=j_id and status='running' and locked_by='qa-a')
     or not exists (select 1 from public.runs where id=r_id and status='running' and finished_at is null) then
    raise exception 'Completion rollback failed';
  end if;

  for i in 1..2 loop
    due_at := now() + interval '1 hour';
    if not public.finish_workflow_job(j_id,'qa-a',i,'queued','temporary',due_at,'w','e') then
      raise exception 'Retry transition failed';
    end if;
    if not public.finish_workflow_job(j_id,'qa-a',i,'queued','temporary',due_at,'w','e') then
      raise exception 'Retry transition or replay failed';
    end if;
    if not exists (select 1 from public.jobs where id=j_id and status='queued' and attempts=i
      and next_run_at=due_at and locked_by is null and locked_at is null)
       or not exists (select 1 from public.runs where id=r_id and status='queued' and finished_at is null)
       or exists (select 1 from public.lock_next_job('qa-b')) then
      raise exception 'Retry state or delayed eligibility failed';
    end if;
    -- Only test fixtures are accelerated to avoid waiting for the backoff.
    update public.jobs set next_run_at=now()-interval '1 second' where id=j_id;
    select * into claim from public.lock_next_job('qa-a');
    if claim.id is distinct from j_id or claim.attempts is distinct from i+1
       or public.finish_workflow_job(j_id,'qa-a',i,'failed','stale',null,'w','e') then
      raise exception 'Attempt fencing failed';
    end if;
  end loop;
  begin
    perform public.finish_workflow_job(j_id,'qa-a',3,'queued','temporary',now(),'w','e');
    raise exception 'Retry budget exceeded';
  exception when invalid_parameter_value then null;
  end;
  if not public.finish_workflow_job(j_id,'qa-a',3,'failed','exhausted',null,'w','e') then
    raise exception 'Terminal transition failed';
  end if;
  if not public.finish_workflow_job(j_id,'qa-a',3,'failed','exhausted',null,'w','e')
     or public.finish_workflow_job(j_id,'qa-a',3,'succeeded',null,null,'w','e') then
    raise exception 'Terminal replay or fencing failed';
  end if;
  if not exists (select 1 from public.jobs where id=j_id and status='failed' and attempts=3
       and locked_by is null and locked_at is null and next_run_at is null)
     or not exists (select 1 from public.runs where id=r_id and status='failed'
       and started_at=original_start and finished_at is not null and worker_version='w' and engine_version='e') then
    raise exception 'Terminal state, fencing or replay failed';
  end if;
  raise notice 'PASS R09B2A claim/finish rollback, unique job, retry timing, budget and stale-attempt rejection';
end;
$test$;
reset role;
rollback;
\echo R09B2A atomic workflow lifecycle contracts passed.
