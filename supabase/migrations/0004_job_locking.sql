-- 0004_job_locking.sql
-- Atomically lock one queued job (SKIP LOCKED) for a worker.

create or replace function public.lock_next_job(worker_id text)
returns table (
  id uuid,
  run_id uuid,
  payload jsonb
)
language plpgsql
as $$
begin
  return query
  with cte as (
    select j.id
    from public.jobs j
    where j.status = 'queued'
    order by j.created_at asc
    for update skip locked
    limit 1
  )
  update public.jobs j
  set status = 'running',
      locked_at = now(),
      locked_by = worker_id,
      attempts = j.attempts + 1
  from cte
  where j.id = cte.id
  returning j.id, j.run_id, j.payload;
end;
$$;
