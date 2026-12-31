-- R09C.0B2: verified ERT input snapshots. No legacy data is reclassified.
-- Trusted registration verifies actual bytes outside PostgreSQL; the RPC
-- commits the dataset and its immutable identity together.
insert into storage.buckets(id,name,public) values ('datasets-input','datasets-input',false);

create table public.dataset_input_revisions (
  dataset_id uuid primary key,
  project_id uuid not null,
  workspace_id uuid not null,
  created_by uuid not null,
  source_uri text not null,
  source_filename text not null check (source_filename<>'' and source_filename not in ('.','..')),
  snapshot_uri text not null unique,
  raw_sha256 text not null check (raw_sha256 ~ '^[0-9a-f]{64}$'),
  size_bytes bigint not null check (size_bytes between 1 and 20971520),
  method text not null check (method in ('ert','ert_ip')),
  format text not null check (length(btrim(format)) between 1 and 64),
  registration_version text not null default 'ert-input/v1' check (registration_version='ert-input/v1'),
  registered_at timestamptz not null default clock_timestamp(),
  unique(dataset_id,project_id,workspace_id,created_by),
  foreign key(dataset_id,project_id,workspace_id,created_by)
    references public.datasets(id,project_id,workspace_id,created_by) on delete restrict,
  check (snapshot_uri='supabase://datasets-input/'||created_by||'/'||dataset_id||'/'||raw_sha256||'/raw'),
  check (starts_with(source_uri,'supabase://datasets-raw/'||created_by||'/'))
);
alter table public.dataset_input_revisions enable row level security;
revoke all privileges on public.dataset_input_revisions from public,anon,authenticated,service_role;
grant select on public.dataset_input_revisions to authenticated,service_role;
grant insert on public.dataset_input_revisions to service_role;
create policy geo_read_own_input_revisions on public.dataset_input_revisions
  for select to authenticated using (created_by=auth.uid() and workspace_id=public.get_user_workspace_id());
create function public.prevent_input_revision_mutation() returns trigger
language plpgsql security invoker set search_path=pg_catalog,pg_temp as $$
begin
  raise exception using errcode='42501',message='Registered input revision is append-only';
end;
$$;
revoke execute on function public.prevent_input_revision_mutation() from public,anon,authenticated;
grant execute on function public.prevent_input_revision_mutation() to service_role;
create trigger zz_input_revision_immutable before update or delete on public.dataset_input_revisions
  for each row execute function public.prevent_input_revision_mutation();

-- Only exact committed snapshots may be read by their owner. Ordinary users
-- cannot stage, modify, move or delete snapshots even via future broad policies.
create policy geo_read_registered_input on storage.objects for select to authenticated
using (bucket_id='datasets-input' and exists(select 1 from public.dataset_input_revisions i
  where i.snapshot_uri='supabase://datasets-input/'||storage.objects.name));
create policy geo_guard_input_read on storage.objects as restrictive for select to authenticated
using (bucket_id<>'datasets-input' or exists(select 1 from public.dataset_input_revisions i
  where i.snapshot_uri='supabase://datasets-input/'||storage.objects.name));
create policy geo_guard_input_insert on storage.objects as restrictive for insert to authenticated
with check (bucket_id<>'datasets-input');
create policy geo_guard_input_update on storage.objects as restrictive for update to authenticated
using (bucket_id<>'datasets-input') with check (bucket_id<>'datasets-input');
create policy geo_guard_input_delete on storage.objects as restrictive for delete to authenticated
using (bucket_id<>'datasets-input');
create policy geo_guard_input_anon on storage.objects as restrictive for all to anon
using (bucket_id<>'datasets-input') with check (bucket_id<>'datasets-input');

create function public.register_verified_ert_dataset(
  p_dataset_id uuid,p_user_id uuid,p_project_id uuid,p_method text,p_format text,
  p_source_uri text,p_raw_sha256 text,p_size_bytes bigint,p_metadata jsonb
) returns jsonb language plpgsql security invoker
set search_path=pg_catalog,pg_temp as $$
declare
  v_workspace uuid; v_path text; v_source_path text; v_filename text;
  v_dataset public.datasets%rowtype; v_revision public.dataset_input_revisions%rowtype;
begin
  if current_user<>'service_role' then
    raise exception using errcode='42501',message='Trusted registration required';
  end if;
  if p_dataset_id is null or p_user_id is null or p_project_id is null
    or coalesce(p_method,'') not in ('ert','ert_ip')
    or coalesce(length(btrim(p_format)),0) not between 1 and 64
    or coalesce(p_raw_sha256,'') !~ '^[0-9a-f]{64}$'
    or p_size_bytes is null or p_size_bytes not between 1 and 20971520
    or jsonb_typeof(p_metadata) is distinct from 'object'
    or not coalesce(starts_with(p_source_uri,'supabase://datasets-raw/'||p_user_id||'/'),false)
  then raise exception using errcode='22023',message='Invalid input registration'; end if;
  v_source_path:=substring(p_source_uri from length('supabase://datasets-raw/')+1);
  v_filename:=reverse(split_part(reverse(v_source_path),'/',1));
  if length(v_source_path)>500 or v_filename='' or position('..' in v_source_path)>0
    or position('//' in v_source_path)>0 or position(chr(92) in v_source_path)>0
    or v_source_path ~ '(^|/)\.(/|$)' or v_source_path ~ '[[:cntrl:]]'
  then raise exception using errcode='22023',message='Invalid source path'; end if;
  select workspace_id into v_workspace from public.user_workspaces where user_id=p_user_id;
  if v_workspace is null or not exists(select 1 from public.projects
    where id=p_project_id and workspace_id=v_workspace and created_by=p_user_id)
  then raise exception using errcode='42501',message='Invalid registration tenant'; end if;
  v_path:=p_user_id||'/'||p_dataset_id||'/'||p_raw_sha256||'/raw';
  if not exists(select 1 from storage.objects where bucket_id='datasets-input' and name=v_path)
  then raise exception using errcode='22023',message='Missing staged input snapshot'; end if;
  insert into public.datasets(id,workspace_id,created_by,project_id,method,format,raw_uri,metadata,raw_dataset_sha256)
  values(p_dataset_id,v_workspace,p_user_id,p_project_id,p_method,p_format,p_source_uri,p_metadata,p_raw_sha256)
  returning * into v_dataset;
  insert into public.dataset_input_revisions(dataset_id,project_id,workspace_id,created_by,
    source_uri,source_filename,snapshot_uri,raw_sha256,size_bytes,method,format)
  values(p_dataset_id,p_project_id,v_workspace,p_user_id,p_source_uri,v_filename,
    'supabase://datasets-input/'||v_path,p_raw_sha256,p_size_bytes,p_method,p_format)
  returning * into v_revision;
  return to_jsonb(v_dataset)||jsonb_build_object('input_revision',to_jsonb(v_revision));
end;
$$;
revoke execute on function public.register_verified_ert_dataset(uuid,uuid,uuid,text,text,text,text,bigint,jsonb)
  from public,anon,authenticated;
grant execute on function public.register_verified_ert_dataset(uuid,uuid,uuid,text,text,text,text,bigint,jsonb)
  to service_role;

-- Direct legacy inserts remain possible, but cannot execute/publish qualified
-- ERT work without a verified pin. Set pin from trusted registration after
-- tenant stamping, not from client fields. Updates cannot change the pin.
alter table public.runs add column input_revision_id uuid;
alter table public.runs add constraint r09c0b2_run_input_identity
  check (input_revision_id is null or
    (workflow_name='ert_qc' and dataset_id is not null and project_id is not null and input_revision_id=dataset_id));
alter table public.runs add constraint r09c0b2_run_input_fk
  foreign key(input_revision_id,project_id,workspace_id,created_by)
  references public.dataset_input_revisions(dataset_id,project_id,workspace_id,created_by);
create function public.pin_run_input_revision() returns trigger language plpgsql security invoker
set search_path=pg_catalog,pg_temp as $$
begin
  if tg_op='UPDATE' then
    if new.input_revision_id is distinct from old.input_revision_id then
      raise exception using errcode='42501',message='Run input revision cannot change';
    end if;
    return new;
  end if;
  new.input_revision_id:=null;
  if new.workflow_name='ert_qc' then
    select i.dataset_id into new.input_revision_id from public.dataset_input_revisions i
    where i.dataset_id=new.dataset_id and i.project_id=new.project_id
      and i.workspace_id=new.workspace_id and i.created_by=new.created_by;
  end if;
  return new;
end;
$$;
revoke execute on function public.pin_run_input_revision() from public,anon;
grant execute on function public.pin_run_input_revision() to authenticated,service_role;
create trigger zzz_r09c0b2_pin_input before insert or update on public.runs
for each row execute function public.pin_run_input_revision();

alter table public.dataset_qc_revisions add column input_revision_id uuid;
alter table public.dataset_qc_revisions add constraint r09c0b2_qc_input_identity
  check (input_revision_id is null or input_revision_id=dataset_id);
alter table public.dataset_qc_revisions add constraint r09c0b2_qc_input_fk
  foreign key(input_revision_id,project_id,workspace_id,created_by)
  references public.dataset_input_revisions(dataset_id,project_id,workspace_id,created_by);

create or replace function public.enqueue_workflow_run(
  p_project_id uuid, p_dataset_id uuid, p_workflow_name text,
  p_workflow_version text, p_config jsonb, p_config_hash text
)
returns jsonb
language plpgsql security invoker
set search_path = pg_catalog, pg_temp
as $function$
declare
  v_user uuid := auth.uid();
  v_workspace uuid;
  v_run public.runs%rowtype;
  v_job_id uuid;
  v_dataset public.datasets%rowtype;
begin
  if current_user <> 'authenticated' or v_user is null then
    raise exception using errcode = '42501', message = 'Authentication required';
  end if;
  v_workspace := public.get_user_workspace_id();
  if v_workspace is null then
    raise exception using errcode = '42501', message = 'Workspace not found';
  end if;
  if p_workflow_name is null or p_workflow_name not in ('ert_qc','qc_placeholder','ert_ip_placeholder')
    or p_workflow_version is distinct from p_workflow_name || '@0.1.0'
    or jsonb_typeof(p_config) is distinct from 'object'
    or p_config_hash is null or p_config_hash !~ '^[a-f0-9]{64}$' then
    raise exception using errcode = '22023', message = 'Invalid workflow parameters';
  end if;
  if p_project_id is not null and not exists (
    select 1 from public.projects where id = p_project_id
      and created_by = v_user and workspace_id = v_workspace
  ) then
    raise exception using errcode = 'P0002', message = 'Project not found';
  end if;
  if p_workflow_name = 'ert_qc' and (p_project_id is null or p_dataset_id is null) then
    raise exception using errcode = '22023', message = 'ERT QC requires a project and dataset';
  end if;
  if p_dataset_id is not null then
    select * into v_dataset from public.datasets
      where id = p_dataset_id and workspace_id = v_workspace and created_by = v_user;
    if not found then
      raise exception using errcode = 'P0002', message = 'Dataset not found';
    end if;
    if v_dataset.project_id is distinct from p_project_id then
      raise exception using errcode = '22023', message = 'Dataset does not belong to project';
    end if;
    if p_config->>'dataset_id' is distinct from p_dataset_id::text then
      raise exception using errcode = '22023', message = 'Dataset linkage mismatch';
    end if;
    if p_workflow_name = 'ert_qc' and v_dataset.method not in ('ert','ert_ip') then
      raise exception using errcode = '22023', message = 'ERT QC requires ERT/IP data';
    end if;
  elsif p_config->>'dataset_id' is not null then
    raise exception using errcode = '22023', message = 'Dataset linkage mismatch';
  end if;

  insert into public.runs (workspace_id, created_by, project_id, dataset_id,
    workflow_name, workflow_version, config, config_hash, status)
  values (v_workspace, v_user, p_project_id, p_dataset_id,
    p_workflow_name, p_workflow_version, p_config, p_config_hash, 'queued')
  returning * into v_run;

  if p_workflow_name='ert_qc' and v_run.input_revision_id is null then
    raise exception using errcode='22023',message='ERT QC requires a verified input revision; register the source again';
  end if;

  -- A job insert failure rolls back the run insert in the same RPC transaction.
  insert into public.jobs (workspace_id, created_by, run_id, kind, status, payload)
  values (v_workspace, v_user, v_run.id, 'workflow', 'queued',
    jsonb_strip_nulls(jsonb_build_object(
      'workflow_name', p_workflow_name, 'workflow_version', p_workflow_version,
      'run_id', v_run.id, 'dataset_id', p_dataset_id,
      'workspace_id', v_workspace, 'created_by', v_user
    )) || jsonb_build_object('config', p_config))
  returning id into v_job_id;

  return jsonb_build_object('run', to_jsonb(v_run), 'job_id', v_job_id);
end;
$function$;

revoke execute on function public.enqueue_workflow_run(uuid,uuid,text,text,jsonb,text)
  from public, anon, service_role;
grant execute on function public.enqueue_workflow_run(uuid,uuid,text,text,jsonb,text)
  to authenticated;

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
  if v_run.workflow_name='ert_qc' and (v_run.input_revision_id is null or not exists(
    select 1 from public.dataset_input_revisions i where i.dataset_id=v_run.input_revision_id
      and i.project_id=v_run.project_id and i.workspace_id=v_run.workspace_id and i.created_by=v_run.created_by
      and i.raw_sha256=p_dataset->>'raw_dataset_sha256'
  )) then raise exception using errcode='22023',message='Publication does not match verified input'; end if;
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
      qc_summary_sha256,config_hash,workflow_version,worker_version,engine_version,input_revision_id)
    values(v_run.id,v_run.dataset_id,v_run.project_id,v_run.workspace_id,v_run.created_by,
      p_attempt,p_dataset->>'raw_dataset_sha256',p_dataset->>'normalized_dataset_sha256',v_uri,
      v_summary_sha256,v_run.config_hash,v_run.workflow_version,p_worker_version,p_engine_version,v_run.input_revision_id);
  end if;
  return true;
end;
$function$;

-- CREATE OR REPLACE retains privileges; explicitly restate the service gate.
revoke execute on function public.publish_workflow_outputs(uuid,text,integer,jsonb,jsonb,text,text)
  from public,anon,authenticated;
grant execute on function public.publish_workflow_outputs(uuid,text,integer,jsonb,jsonb,text,text)
  to service_role;
