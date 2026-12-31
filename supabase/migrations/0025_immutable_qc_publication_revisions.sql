-- R09C.0B1: immutable per-run QC publication records.
-- The existing dataset row is only a latest-publication compatibility pointer.
-- No historical rows are deleted or backfilled: a legacy pointer alone is not
-- proof of the actual input, attempt or normalized bytes of an earlier run.
-- Apply only to disposable CI until the full recovery release is accepted.

-- Match both parents' dataset/project/tenant identity declaratively.
-- Once a QC revision exists, routine deletion or reassignment of its parent
-- records is deliberately restricted; a future administrative lifecycle
-- must handle retained bytes and database records together.
alter table public.runs
  add constraint r09c0b1_run_revision_key
    unique(id,dataset_id,project_id,workspace_id,created_by);
alter table public.datasets
  add constraint r09c0b1_dataset_revision_key
    unique(id,project_id,workspace_id,created_by);

create table public.dataset_qc_revisions (
  run_id uuid primary key,
  dataset_id uuid not null,
  project_id uuid not null,
  workspace_id uuid not null,
  created_by uuid not null,
  attempt integer not null check (attempt between 1 and 3),
  raw_dataset_sha256 text not null check (raw_dataset_sha256 ~ '^[0-9a-f]{64}$'),
  normalized_dataset_sha256 text not null check (normalized_dataset_sha256 ~ '^[0-9a-f]{64}$'),
  normalized_uri text not null unique,
  qc_summary_sha256 text not null check (qc_summary_sha256 ~ '^[0-9a-f]{64}$'),
  config_hash text not null,
  workflow_version text,
  worker_version text not null check (btrim(worker_version)<>''),
  engine_version text not null check (btrim(engine_version)<>''),
  published_at timestamptz not null default clock_timestamp(),
  constraint r09c0b1_revision_run_fk foreign key(run_id,dataset_id,project_id,workspace_id,created_by)
    references public.runs(id,dataset_id,project_id,workspace_id,created_by) on delete restrict,
  constraint r09c0b1_revision_dataset_fk foreign key(dataset_id,project_id,workspace_id,created_by)
    references public.datasets(id,project_id,workspace_id,created_by) on delete restrict,
  constraint r09c0b1_revision_uri check (
    normalized_uri='supabase://datasets-norm/'||created_by::text||'/'||dataset_id::text||'/'||
      run_id::text||'/attempt-'||attempt||'/'||normalized_dataset_sha256||'/normalized.json')
);
create index idx_dataset_qc_revisions_dataset on public.dataset_qc_revisions(dataset_id,published_at,run_id);

alter table public.dataset_qc_revisions enable row level security;
revoke all privileges on table public.dataset_qc_revisions from public,anon,authenticated,service_role;
grant select on table public.dataset_qc_revisions to authenticated,service_role;
grant insert on table public.dataset_qc_revisions to service_role;
create policy geo_read_own_qc_revisions on public.dataset_qc_revisions
  for select to authenticated using (
    created_by=auth.uid() and workspace_id=public.get_user_workspace_id()
    and exists(select 1 from public.runs r where r.id=dataset_qc_revisions.run_id
      and r.status='succeeded'));

-- Append-only protection for ordinary DML even if future grants are widened.
create function public.prevent_qc_revision_mutation()
returns trigger language plpgsql security invoker
set search_path=pg_catalog,pg_temp
as $function$
begin
  raise exception using errcode='42501',message='Published QC revision is append-only';
end;
$function$;
revoke execute on function public.prevent_qc_revision_mutation() from public,anon,authenticated;
grant execute on function public.prevent_qc_revision_mutation() to service_role;
create trigger zz_qc_revision_immutable before update or delete on public.dataset_qc_revisions
for each row execute function public.prevent_qc_revision_mutation();

-- Preserve the deployed RPC signature, attempt fence, manifest validation,
-- storage readback trust boundary and idempotent acknowledgement.
create or replace function public.publish_workflow_outputs(
  p_job_id uuid,p_worker_id text,p_attempt integer,
  p_artifacts jsonb,p_dataset jsonb,p_worker_version text,p_engine_version text
)
returns boolean language plpgsql security invoker
set search_path=pg_catalog,pg_temp
as $function$
declare
  v_job public.jobs%rowtype; v_run public.runs%rowtype; a jsonb;
  v_base text; v_path text; v_hash text; v_uri text; v_manifest jsonb;
  v_dataset_path text; v_summary_count integer:=0; v_summary_sha256 text;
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
    if a->>'type'='qc_summary' then
      v_summary_count:=v_summary_count+1;
      v_summary_sha256:=v_hash;
    end if;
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
  -- The revision is part of the same transaction as the artifact rows,
  -- compatibility pointer and succeeded job/run. No retry can insert a
  -- second revision for this run (the exact replay returns above).
  if v_run.workflow_name='ert_qc' then
    insert into public.dataset_qc_revisions(
      run_id,dataset_id,project_id,workspace_id,created_by,
      attempt,raw_dataset_sha256,normalized_dataset_sha256,normalized_uri,
      qc_summary_sha256,config_hash,workflow_version,worker_version,engine_version)
    values(v_run.id,v_run.dataset_id,v_run.project_id,v_run.workspace_id,v_run.created_by,
      p_attempt,p_dataset->>'raw_dataset_sha256',p_dataset->>'normalized_dataset_sha256',v_uri,
      v_summary_sha256,v_run.config_hash,v_run.workflow_version,p_worker_version,p_engine_version);
  end if;
  return true;
end;
$function$;

-- CREATE OR REPLACE retains privileges; explicitly restate the service gate.
revoke execute on function public.publish_workflow_outputs(uuid,text,integer,jsonb,jsonb,text,text)
  from public,anon,authenticated;
grant execute on function public.publish_workflow_outputs(uuid,text,integer,jsonb,jsonb,text,text)
  to service_role;

-- Retain exact references from *all* committed QC runs, not just the latest
-- pointer. The pointer branch preserves access for existing pre-0025 data.
-- Both branches remain subject to the existing tenant Storage prefix guard.
alter policy geo_guard_published_attempts on storage.objects using (
  (bucket_id <> 'artifacts' or split_part(name,'/',3) !~ '^attempt-[1-3]$'
    or exists(select 1 from public.artifacts a join public.runs r on r.id=a.run_id
      where a.bucket='artifacts' and a.path=storage.objects.name and r.status='succeeded'))
  and
  (bucket_id <> 'datasets-norm' or split_part(name,'/',4) !~ '^attempt-[1-3]$'
    or exists(select 1 from public.dataset_qc_revisions q
      where q.normalized_uri='supabase://datasets-norm/'||storage.objects.name)
    or exists(select 1 from public.datasets d
      where d.normalized_uri='supabase://datasets-norm/'||storage.objects.name))
);
