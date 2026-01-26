-- 0018_worker_metrics.sql
-- Worker metrics table for observability and monitoring

create table if not exists public.worker_metrics (
  id uuid primary key default uuid_generate_v4(),
  worker_id text not null,
  timestamp_utc timestamptz not null default now(),
  
  -- Queue metrics
  queue_age_seconds integer,  -- Age of oldest queued job in seconds
  queued_jobs_count integer default 0,  -- Number of jobs in queue
  running_jobs_count integer default 0,  -- Number of jobs currently running
  
  -- Job processing metrics (since last heartbeat)
  jobs_locked_count integer default 0,  -- Jobs locked/attempted
  jobs_succeeded_count integer default 0,  -- Jobs succeeded
  jobs_failed_count integer default 0,  -- Jobs failed
  jobs_retried_count integer default 0,  -- Jobs scheduled for retry
  
  -- Artifact metrics
  artifact_upload_failures integer default 0,  -- Artifact upload failures
  artifacts_created_count integer default 0,  -- Artifacts created successfully
  
  -- Worker health
  worker_uptime_seconds integer,  -- Worker uptime in seconds
  last_job_processed_at timestamptz,  -- Timestamp of last job processed
  
  -- Additional context
  engine_version text,
  details jsonb  -- Additional metrics/details
);

-- Indexes for efficient querying
create index if not exists idx_worker_metrics_worker_id on public.worker_metrics(worker_id);
create index if not exists idx_worker_metrics_timestamp on public.worker_metrics(timestamp_utc);
create index if not exists idx_worker_metrics_worker_timestamp on public.worker_metrics(worker_id, timestamp_utc desc);

-- Enable RLS (workers use service role, but RLS provides defense in depth)
alter table public.worker_metrics enable row level security;

-- Service role can do everything (workers use service role)
create policy "worker_metrics_service_role_all"
on public.worker_metrics
for all
to service_role
using (true)
with check (true);

-- Authenticated users can read metrics (for monitoring dashboards)
create policy "worker_metrics_authenticated_read"
on public.worker_metrics
for select
to authenticated
using (true);

-- Function to get latest metrics for a worker
create or replace function public.get_latest_worker_metrics(target_worker_id text default null)
returns table (
  worker_id text,
  timestamp_utc timestamptz,
  queue_age_seconds integer,
  queued_jobs_count integer,
  running_jobs_count integer,
  jobs_locked_count integer,
  jobs_succeeded_count integer,
  jobs_failed_count integer,
  artifact_upload_failures integer,
  artifacts_created_count integer
)
language plpgsql
as $$
begin
  return query
  select
    wm.worker_id,
    wm.timestamp_utc,
    wm.queue_age_seconds,
    wm.queued_jobs_count,
    wm.running_jobs_count,
    wm.jobs_locked_count,
    wm.jobs_succeeded_count,
    wm.jobs_failed_count,
    wm.artifact_upload_failures,
    wm.artifacts_created_count
  from public.worker_metrics wm
  where (target_worker_id is null or wm.worker_id = target_worker_id)
  order by wm.timestamp_utc desc
  limit 1;
end;
$$;

-- Function to get queue age alert (for monitoring)
create or replace function public.get_queue_age_alert(threshold_seconds integer default 300)
returns table (
  queued_jobs_count bigint,
  oldest_queue_age_seconds numeric,
  alert boolean
)
language plpgsql
as $$
begin
  return query
  select
    count(*)::bigint as queued_jobs_count,
    extract(epoch from (now() - min(created_at)))::numeric as oldest_queue_age_seconds,
    (extract(epoch from (now() - min(created_at))) > threshold_seconds) as alert
  from public.jobs
  where status = 'queued'
    and (next_run_at is null or next_run_at <= now());
end;
$$;
