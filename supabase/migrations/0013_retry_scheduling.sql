-- 0013_retry_scheduling.sql
-- Update lock_next_job to respect next_run_at for retry scheduling

-- Drop existing function first (return type is changing)
drop function if exists public.lock_next_job(text);

-- Create function with new return type including attempts
create function public.lock_next_job(worker_id text)
returns table (
  id uuid,
  run_id uuid,
  payload jsonb,
  attempts integer
)
language plpgsql
as $$
begin
  return query
  with cte as (
    select j.id
    from public.jobs j
    where j.status = 'queued'
      and (j.next_run_at is null or j.next_run_at <= now())
    order by 
      case when j.next_run_at is null then 0 else 1 end,  -- Prioritize jobs without delay
      j.created_at asc
    for update skip locked
    limit 1
  )
  update public.jobs j
  set status = 'running',
      locked_at = now(),
      locked_by = worker_id,
      attempts = coalesce(j.attempts, 0) + 1,
      next_run_at = null  -- Clear scheduled time when processing
  from cte
  where j.id = cte.id
  returning j.id, j.run_id, j.payload, coalesce(j.attempts, 1);
end;
$$;

