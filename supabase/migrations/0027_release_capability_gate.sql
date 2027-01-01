-- R10A: align public workflow admission with the current ERT QC product.
-- Non-destructive: existing rows and publications are not modified.
-- Legacy direct ERT rows remain readable/insertable for compatibility; they
-- cannot publish without the R09C verified pin, nor dispatch other methods.
create policy geo_release_dataset_insert on public.datasets as restrictive for insert to authenticated
with check (
  (method in ('ert','ert_ip') and format in ('csv','auto-detect','syscal'))
  or (method='ert' and format='ert-observation-package/v1')
);
create policy geo_release_run_insert on public.runs as restrictive for insert to authenticated
with check (workflow_name='ert_qc');
create policy geo_release_job_insert on public.jobs as restrictive for insert to authenticated
with check (kind='workflow' and exists (
  select 1 from public.runs r where r.id=run_id and r.workflow_name='ert_qc'
    and r.created_by=auth.uid() and r.workspace_id=public.get_user_workspace_id()
));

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
  if p_workflow_name is null or p_workflow_name <> 'ert_qc'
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

  if v_run.input_revision_id is null then
    raise exception using errcode='22023',message='ERT QC requires a verified input revision; register the source again';
  end if;

  if not exists (
    select 1 from public.dataset_input_revisions i
    where i.dataset_id=v_run.input_revision_id and i.created_by=v_user
      and i.workspace_id=v_workspace and i.project_id=p_project_id
      and ((i.method in ('ert','ert_ip') and i.format in ('csv','auto-detect','syscal')
          and lower(i.source_filename) like '%.csv')
        or (i.method='ert' and i.format='ert-observation-package/v1'
          and lower(i.source_filename) like '%.json'))
  ) then
    raise exception using errcode='22023', message='Input format not enabled';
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
