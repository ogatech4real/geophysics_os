-- R09B.2A: atomic primary-workflow claim and completion.
-- Forward-only; duplicate legacy workflow jobs intentionally block the migration.
-- Deploy the migration and updated worker together, after stopping old workers.
-- No automatic expired-lock recovery in this gate: that needs write fencing.
create unique index if not exists idx_jobs_one_workflow_per_run
  on public.jobs(run_id) where kind = 'workflow';

create or replace function public.lock_next_job(worker_id text)
returns table(id uuid, run_id uuid, payload jsonb, attempts integer)
language plpgsql security invoker
set search_path = pg_catalog, pg_temp
as $function$
declare
  v_job_id uuid;
  v_run_id uuid;
begin
  if current_user <> 'service_role' or worker_id is null or btrim(worker_id) = '' then
    raise exception using errcode = '42501', message = 'Worker identity required';
  end if;

  -- Only primary workflow jobs are supported by the recovered orchestrator.
  -- Lock both rows, so any failure rolls back the pair.
  select j.id, j.run_id into v_job_id, v_run_id
    from public.jobs j join public.runs r on r.id = j.run_id
    where j.kind = 'workflow' and j.status = 'queued' and r.status = 'queued'
      and j.attempts < 3
      and (j.next_run_at is null or j.next_run_at <= now())
    order by j.created_at, j.id
    limit 1
    for update of j, r skip locked;
  if not found then
    return;
  end if;

  update public.runs r
    set status = 'running', started_at = coalesce(r.started_at, now()), finished_at = null
    where r.id = v_run_id;
  return query
    update public.jobs j
      set status = 'running', locked_at = now(), locked_by = worker_id,
          attempts = j.attempts + 1, next_run_at = null
      where j.id = v_job_id
      returning j.id, j.run_id, j.payload, j.attempts;
end;
$function$;

-- A claim identity is the job, worker and monotonically increasing attempt.
-- An exact replay of an already applied result is harmless (lost HTTP response);
-- a late worker cannot change the state of a newer attempt.
create or replace function public.finish_workflow_job(
  p_job_id uuid, p_worker_id text, p_attempt integer, p_status text,
  p_last_error text, p_next_run_at timestamptz,
  p_worker_version text, p_engine_version text
)
returns boolean
language plpgsql security invoker
set search_path = pg_catalog, pg_temp
as $function$
declare
  v_job public.jobs%rowtype;
  v_run public.runs%rowtype;
begin
  if current_user <> 'service_role' then
    raise exception using errcode = '42501', message = 'Worker role required';
  end if;
  if p_worker_id is null or btrim(p_worker_id) = '' or p_attempt is null
     or p_attempt < 1 or p_attempt > 3
     or p_status is null or p_status not in ('queued', 'succeeded', 'failed')
     or (p_status = 'queued' and (p_attempt >= 3 or p_next_run_at is null))
     or (p_status <> 'queued' and p_next_run_at is not null)
     or (p_status = 'succeeded' and p_last_error is not null)
     or (p_status <> 'succeeded' and coalesce(btrim(p_last_error), '') = '') then
    raise exception using errcode = '22023', message = 'Invalid workflow transition';
  end if;

  select j.* into v_job from public.jobs j where j.id = p_job_id for update;
  if not found or v_job.kind <> 'workflow' or v_job.attempts <> p_attempt then
    return false;
  end if;
  select r.* into v_run from public.runs r where r.id = v_job.run_id for update;
  if not found then
    return false;
  end if;

  -- Idempotent acknowledgement only; no data is changed on this path.
  if v_job.status = p_status and v_run.status = p_status
     and v_job.locked_by is null and v_job.locked_at is null
     and v_job.last_error is not distinct from p_last_error
     and v_job.next_run_at is not distinct from p_next_run_at
     and v_run.worker_version is not distinct from p_worker_version
     and v_run.engine_version is not distinct from p_engine_version then
    return true;
  end if;
  if v_job.status <> 'running' or v_run.status <> 'running'
     or v_job.locked_by is distinct from p_worker_id or v_job.locked_at is null then
    return false;
  end if;

  update public.jobs j set status = p_status, last_error = p_last_error,
    next_run_at = p_next_run_at, locked_by = null, locked_at = null
    where j.id = v_job.id;
  update public.runs r set status = p_status,
    finished_at = case when p_status = 'queued' then null else now() end,
    worker_version = p_worker_version, engine_version = p_engine_version
    where r.id = v_run.id;
  return true;
end;
$function$;

revoke execute on function public.lock_next_job(text) from public, anon, authenticated;
grant execute on function public.lock_next_job(text) to service_role;
revoke execute on function public.finish_workflow_job(uuid,text,integer,text,text,timestamptz,text,text)
  from public, anon, authenticated;
grant execute on function public.finish_workflow_job(uuid,text,integer,text,text,timestamptz,text,text)
  to service_role;
