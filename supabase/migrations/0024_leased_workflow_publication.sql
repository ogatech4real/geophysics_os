-- R09B.2B: expiring worker leases and transactional publication.
-- Stop ALL old workers before applying. Only the recovered workflow allowlist
-- can publish. Storage writes are attempt-scoped; unreferenced objects may
-- remain after crashes and must not be served by the application.
do $migration$
begin
  if exists (select 1 from public.jobs where kind='workflow' and status='running') then
    raise exception 'Stop workers and resolve running workflow jobs before migration 0024';
  end if;
end;
$migration$;

alter table public.jobs add column lease_expires_at timestamptz,
  add column completion_worker_id text,
  add column completion_manifest jsonb;
alter table public.jobs add constraint workflow_lease_state check
  (kind <> 'workflow' or ((status='running') = (lease_expires_at is not null)));
create index idx_jobs_expired_workflow_lease on public.jobs(lease_expires_at, id)
  where kind='workflow' and status='running';

create or replace function public.lock_next_job(worker_id text)
returns table(id uuid, run_id uuid, payload jsonb, attempts integer)
language plpgsql security invoker
set search_path = pg_catalog, pg_temp
as $function$
declare expired record; v_job_id uuid; v_run_id uuid;
begin
  if current_user <> 'service_role' or coalesce(btrim(worker_id),'')='' then
    raise exception using errcode='42501', message='Worker identity required';
  end if;

  -- Recover a bounded batch. Both rows are locked; concurrent pollers skip
  -- them. The expired attempt is never renewed or reused.
  for expired in
    select j.id, j.run_id, j.attempts
    from public.jobs j join public.runs r on r.id=j.run_id
    where j.kind='workflow' and j.status='running' and r.status='running'
      and j.lease_expires_at <= clock_timestamp()
    order by j.lease_expires_at, j.id limit 10
    for update of j, r skip locked
  loop
    update public.jobs j set
      status=case when expired.attempts < 3 then 'queued' else 'failed' end,
      last_error='Worker lease expired before publication',
      next_run_at=case when expired.attempts < 3
        then clock_timestamp() + make_interval(secs=>10*expired.attempts) else null end,
      locked_at=null, locked_by=null, lease_expires_at=null,
      completion_worker_id=null, completion_manifest=null
    where j.id=expired.id;
    update public.runs r set
      status=case when expired.attempts < 3 then 'queued' else 'failed' end,
      finished_at=case when expired.attempts < 3 then null else clock_timestamp() end
    where r.id=expired.run_id;
  end loop;

  select j.id,j.run_id into v_job_id,v_run_id
  from public.jobs j join public.runs r on r.id=j.run_id
  where j.kind='workflow' and j.status='queued' and r.status='queued'
    and j.attempts < 3 and (j.next_run_at is null or j.next_run_at <= clock_timestamp())
  order by j.created_at,j.id limit 1 for update of j,r skip locked;
  if not found then return; end if;
  update public.runs r set status='running',
    started_at=coalesce(r.started_at,clock_timestamp()), finished_at=null
  where r.id=v_run_id;
  return query update public.jobs j set
    status='running', locked_at=clock_timestamp(), locked_by=worker_id,
    lease_expires_at=clock_timestamp()+interval '5 minutes',
    attempts=j.attempts+1, next_run_at=null,
    completion_worker_id=null, completion_manifest=null
  where j.id=v_job_id returning j.id,j.run_id,j.payload,j.attempts;
end;
$function$;

create function public.renew_workflow_lease(p_job_id uuid,p_worker_id text,p_attempt integer)
returns boolean language plpgsql security invoker
set search_path=pg_catalog,pg_temp
as $function$
declare v_job public.jobs%rowtype;
begin
  if current_user <> 'service_role' then
    raise exception using errcode='42501',message='Worker role required';
  end if;
  select * into v_job from public.jobs where id=p_job_id for update;
  if not found or v_job.kind<>'workflow' or v_job.status<>'running'
    or v_job.locked_by is distinct from p_worker_id
    or v_job.attempts is distinct from p_attempt
    or v_job.lease_expires_at is null or v_job.lease_expires_at<=clock_timestamp()
    or not exists(select 1 from public.runs r where r.id=v_job.run_id and r.status='running')
  then return false; end if;
  update public.jobs set lease_expires_at=clock_timestamp()+interval '5 minutes'
    where id=p_job_id;
  return true;
end;
$function$;

-- Only retries/failures may be finalized without an output manifest. A
-- successful completion must pass publish_workflow_outputs instead.
create or replace function public.finish_workflow_job(
  p_job_id uuid,p_worker_id text,p_attempt integer,p_status text,
  p_last_error text,p_next_run_at timestamptz,p_worker_version text,p_engine_version text
)
returns boolean language plpgsql security invoker
set search_path=pg_catalog,pg_temp
as $function$
declare v_job public.jobs%rowtype; v_run public.runs%rowtype;
begin
  if current_user <> 'service_role' then
    raise exception using errcode='42501',message='Worker role required';
  end if;
  if p_status='succeeded' then return false; end if;
  if coalesce(btrim(p_worker_id),'')='' or p_attempt is null or p_attempt not between 1 and 3
    or p_status is null or p_status not in ('queued','failed')
    or (p_status='queued' and (p_attempt>=3 or p_next_run_at is null))
    or (p_status='failed' and p_next_run_at is not null)
    or coalesce(btrim(p_last_error),'')=''
  then raise exception using errcode='22023',message='Invalid workflow transition'; end if;
  select * into v_job from public.jobs where id=p_job_id for update;
  if not found or v_job.kind<>'workflow' or v_job.attempts<>p_attempt then return false; end if;
  select * into v_run from public.runs where id=v_job.run_id for update;
  if not found then return false; end if;
  if v_job.status=p_status and v_run.status=p_status
    and v_job.completion_worker_id=p_worker_id and v_job.locked_by is null
    and v_job.last_error is not distinct from p_last_error
    and v_job.next_run_at is not distinct from p_next_run_at
    and v_run.worker_version is not distinct from p_worker_version
    and v_run.engine_version is not distinct from p_engine_version
  then return true; end if;
  if v_job.status<>'running' or v_run.status<>'running'
    or v_job.locked_by is distinct from p_worker_id
    or v_job.lease_expires_at is null or v_job.lease_expires_at<=clock_timestamp()
  then return false; end if;
  update public.jobs set status=p_status,last_error=p_last_error,next_run_at=p_next_run_at,
    locked_by=null,locked_at=null,lease_expires_at=null,
    completion_worker_id=p_worker_id,completion_manifest=null where id=p_job_id;
  update public.runs set status=p_status,
    finished_at=case when p_status='queued' then null else clock_timestamp() end,
    worker_version=p_worker_version,engine_version=p_engine_version where id=v_run.id;
  return true;
end;
$function$;

-- The worker has already created and read back immutable objects. SQL checks
-- their registered Storage locations and exact tenant/attempt/hash paths.
-- No artifact row or normalized dataset pointer becomes visible until the
-- entire manifest and successful state transition commit together.
create function public.publish_workflow_outputs(
  p_job_id uuid,p_worker_id text,p_attempt integer,
  p_artifacts jsonb,p_dataset jsonb,p_worker_version text,p_engine_version text
)
returns boolean language plpgsql security invoker
set search_path=pg_catalog,pg_temp
as $function$
declare
  v_job public.jobs%rowtype; v_run public.runs%rowtype; a jsonb;
  v_base text; v_path text; v_hash text; v_uri text; v_manifest jsonb;
  v_dataset_path text; v_summary_count integer:=0;
begin
  if current_user <> 'service_role' then
    raise exception using errcode='42501',message='Worker role required';
  end if;
  if coalesce(btrim(p_worker_id),'')='' or p_attempt is null or p_attempt not between 1 and 3
    or jsonb_typeof(p_artifacts) is distinct from 'array'
    or coalesce(btrim(p_worker_version),'')='' or coalesce(btrim(p_engine_version),'')=''
  then raise exception using errcode='22023',message='Invalid publication request'; end if;
  if jsonb_array_length(p_artifacts) not between 1 and 100 then
    raise exception using errcode='22023',message='Invalid artifact count';
  end if;
  v_manifest:=jsonb_build_object('artifacts',p_artifacts,'dataset',p_dataset);
  select * into v_job from public.jobs where id=p_job_id for update;
  if not found or v_job.kind<>'workflow' or v_job.attempts<>p_attempt then return false; end if;
  select * into v_run from public.runs where id=v_job.run_id for update;
  if not found then return false; end if;
  -- Exact acknowledgement after a committed response was lost.
  if v_job.status='succeeded' and v_run.status='succeeded'
    and v_job.completion_worker_id=p_worker_id and v_job.completion_manifest=v_manifest
    and v_run.worker_version=p_worker_version and v_run.engine_version=p_engine_version
  then return true; end if;
  if v_job.status<>'running' or v_run.status<>'running'
    or v_job.locked_by is distinct from p_worker_id
    or v_job.lease_expires_at is null or v_job.lease_expires_at<=clock_timestamp()
  then return false; end if;
  if v_run.workflow_name not in ('ert_qc','qc_placeholder','ert_ip_placeholder') then
    raise exception using errcode='22023',message='Workflow publication not enabled';
  end if;
  if exists(select 1 from public.artifacts where run_id=v_run.id) then
    raise exception using errcode='23505',message='Unexpected pre-existing artifact rows';
  end if;
  v_base:=v_run.created_by::text||'/'||v_run.id::text||'/attempt-'||p_attempt||'/';
  for a in select value from jsonb_array_elements(p_artifacts) loop
    v_path:=a->>'path'; v_hash:=a->>'content_sha256';
    if jsonb_typeof(a) is distinct from 'object'
      or a->>'type' is null or a->>'type' not in ('qc_summary','qc_plot')
      or coalesce(v_hash,'') !~ '^[0-9a-f]{64}$'
      or v_path is null or length(v_path)>500
      or not starts_with(v_path,v_base||v_hash||'/')
      or substring(v_path from length(v_base||v_hash||'/')+1)
        !~ '^[A-Za-z0-9_.-]+(/[A-Za-z0-9_.-]+)*$'
      or position('..' in v_path)>0 or v_path ~ '(^|/)\.(/|$)'
      or jsonb_typeof(a->'metadata') is distinct from 'object'
      or not exists(select 1 from storage.objects o where o.bucket_id='artifacts' and o.name=v_path)
    then raise exception using errcode='22023',message='Invalid or missing staged artifact'; end if;
    if a->>'type'='qc_summary' then v_summary_count:=v_summary_count+1; end if;
    insert into public.artifacts(workspace_id,created_by,run_id,type,uri,bucket,path,content_sha256,metadata)
    values(v_run.workspace_id,v_run.created_by,v_run.id,a->>'type','supabase://artifacts/'||v_path,
      'artifacts',v_path,v_hash,(a->'metadata')||jsonb_build_object(
        'worker_version',p_worker_version,'engine_version',p_engine_version,'attempt',p_attempt));
  end loop;
  if v_summary_count<>1 then
    raise exception using errcode='22023',message='Exactly one QC summary required';
  end if;
  if v_run.workflow_name='ert_qc' then
    if jsonb_typeof(p_dataset) is distinct from 'object'
      or v_run.dataset_id is null or p_dataset->>'id' is distinct from v_run.dataset_id::text
      or coalesce(p_dataset->>'raw_dataset_sha256','') !~ '^[0-9a-f]{64}$'
      or coalesce(p_dataset->>'normalized_dataset_sha256','') !~ '^[0-9a-f]{64}$'
    then raise exception using errcode='22023',message='Invalid normalized dataset manifest'; end if;
    v_dataset_path:=v_run.created_by::text||'/'||v_run.dataset_id::text||'/'||v_run.id::text
      ||'/attempt-'||p_attempt||'/'||(p_dataset->>'normalized_dataset_sha256')||'/normalized.json';
    v_uri:='supabase://datasets-norm/'||v_dataset_path;
    if p_dataset->>'normalized_uri' is distinct from v_uri
      or not exists(select 1 from storage.objects o where o.bucket_id='datasets-norm' and o.name=v_dataset_path)
    then raise exception using errcode='22023',message='Invalid or missing staged normalized dataset'; end if;
    update public.datasets set normalized_uri=v_uri,
      normalized_dataset_sha256=p_dataset->>'normalized_dataset_sha256',
      raw_dataset_sha256=p_dataset->>'raw_dataset_sha256'
    where id=v_run.dataset_id and workspace_id=v_run.workspace_id and created_by=v_run.created_by
      and project_id=v_run.project_id;
    if not found then raise exception using errcode='22023',message='Dataset tenant mismatch'; end if;
  elsif p_dataset is not null and p_dataset<>'null'::jsonb then
    raise exception using errcode='22023',message='Unexpected dataset publication';
  end if;
  update public.jobs set status='succeeded',last_error=null,next_run_at=null,
    locked_at=null,locked_by=null,lease_expires_at=null,
    completion_worker_id=p_worker_id,completion_manifest=v_manifest where id=p_job_id;
  update public.runs set status='succeeded',finished_at=clock_timestamp(),
    worker_version=p_worker_version,engine_version=p_engine_version where id=v_run.id;
  return true;
end;
$function$;

revoke execute on function public.renew_workflow_lease(uuid,text,integer),
  public.publish_workflow_outputs(uuid,text,integer,jsonb,jsonb,text,text)
from public,anon,authenticated;
grant execute on function public.renew_workflow_lease(uuid,text,integer),
  public.publish_workflow_outputs(uuid,text,integer,jsonb,jsonb,text,text)
to service_role;

-- New attempt-scoped objects are unreadable through the tenant Storage SDK
-- until their exact database reference is committed. Legacy paths retain
-- existing policy semantics. The trusted service role can stage/read back.
create policy geo_guard_published_attempts on storage.objects as restrictive
for select to authenticated
using (
  (bucket_id <> 'artifacts' or split_part(name,'/',3) !~ '^attempt-[1-3]$'
    or exists(select 1 from public.artifacts a join public.runs r on r.id=a.run_id
      where a.bucket='artifacts' and a.path=storage.objects.name and r.status='succeeded'))
  and
  (bucket_id <> 'datasets-norm' or split_part(name,'/',4) !~ '^attempt-[1-3]$'
    or exists(select 1 from public.datasets d
      where d.normalized_uri='supabase://datasets-norm/'||storage.objects.name))
);
