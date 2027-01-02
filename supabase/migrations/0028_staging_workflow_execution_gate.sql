-- R10D-A: independent, fail-closed processing admission for new staging.
-- Preserve all prior migrations, RLS and scientific admission checks.
-- This is NOT a live worker stop/kill switch. Quiesce and drain any existing
-- workers before migration or changing this gate. Never apply to legacy.
do $guard$
begin
  if exists (select 1 from public.runs where status not in ('succeeded','failed','cancelled'))
     or exists (select 1 from public.jobs where status not in ('succeeded','failed','cancelled'))
     or exists (select 1 from public.ingestions where status not in ('succeeded','failed','cancelled')) then
    raise exception 'Workflow execution gate requires a quiescent environment';
  end if;
end
$guard$;

create table public.workflow_execution_gate (
  singleton boolean primary key default true check (singleton),
  enabled boolean not null default false
);
insert into public.workflow_execution_gate(singleton,enabled) values (true,false);
alter table public.workflow_execution_gate enable row level security;
revoke all on table public.workflow_execution_gate from public,anon,authenticated,service_role;
grant select on table public.workflow_execution_gate to authenticated,service_role;
create policy geo_workflow_gate_read on public.workflow_execution_gate
  for select to authenticated,service_role using (true);

-- Statement-level guard runs even on direct table INSERT, including privileged
-- service_role calls. Missing state or SELECT privilege fails closed.
create function public.require_workflow_execution_enabled()
returns trigger language plpgsql security invoker
set search_path = pg_catalog, pg_temp
as $guard$
begin
  if not exists (select 1 from public.workflow_execution_gate where singleton and enabled) then
    raise exception using errcode='55000', message='Workflow execution is not enabled';
  end if;
  return null;
end;
$guard$;
revoke execute on function public.require_workflow_execution_enabled()
  from public,anon,authenticated,service_role;
create trigger geo_gate_run_insert before insert on public.runs
  for each statement execute function public.require_workflow_execution_enabled();
create trigger geo_gate_job_insert before insert on public.jobs
  for each statement execute function public.require_workflow_execution_enabled();
create trigger geo_gate_ingestion_insert before insert on public.ingestions
  for each statement execute function public.require_workflow_execution_enabled();
