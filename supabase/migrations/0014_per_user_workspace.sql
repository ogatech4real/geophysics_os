-- 0014_per_user_workspace.sql
-- Per-user workspace model: migrate from single global workspace to per-user isolation
-- This is the foundation for public sign-up security hardening

-- ===== 1. Create user_workspaces mapping table =====
create table if not exists public.user_workspaces (
  user_id uuid primary key references auth.users(id) on delete cascade,
  workspace_id uuid not null references public.workspace(id) on delete cascade,
  created_at timestamptz not null default now(),
  unique(workspace_id)
);

-- Enable RLS on user_workspaces (prevent enumeration)
alter table public.user_workspaces enable row level security;

create policy "user_workspaces_self_select"
on public.user_workspaces
for select to authenticated
using (user_id = auth.uid());

-- ===== 2. Create get_user_workspace_id() function (SECURITY DEFINER with safe search_path) =====
-- CRITICAL: SECURITY DEFINER functions must set search_path to prevent object shadowing attacks
create or replace function public.get_user_workspace_id()
returns uuid
language sql
stable
security definer
set search_path = public
as $$
  select workspace_id
  from public.user_workspaces
  where user_id = auth.uid()
$$;

-- ===== 3. Migrate existing users: create workspace per user =====
-- For each existing user, create a unique workspace and link it
do $$
declare
  user_record record;
  new_workspace_id uuid;
begin
  for user_record in select id from auth.users loop
    -- Create unique workspace for this user
    insert into public.workspace (name)
    values ('user-workspace-' || user_record.id::text)
    returning id into new_workspace_id;
    
    -- Link user to workspace
    insert into public.user_workspaces (user_id, workspace_id)
    values (user_record.id, new_workspace_id)
    on conflict (user_id) do nothing;
    
    -- Migrate user's existing data to their workspace
    -- Projects
    update public.projects
    set workspace_id = new_workspace_id
    where created_by = user_record.id
      and workspace_id != new_workspace_id;
    
    -- Runs
    update public.runs
    set workspace_id = new_workspace_id
    where created_by = user_record.id
      and workspace_id != new_workspace_id;
    
    -- Artifacts
    update public.artifacts
    set workspace_id = new_workspace_id
    where created_by = user_record.id
      and workspace_id != new_workspace_id;
    
    -- Jobs
    update public.jobs
    set workspace_id = new_workspace_id
    where created_by = user_record.id
      and workspace_id != new_workspace_id;
    
    -- Datasets (if exists)
    if exists (select 1 from information_schema.tables where table_schema = 'public' and table_name = 'datasets') then
      update public.datasets
      set workspace_id = new_workspace_id
      where created_by = user_record.id
        and workspace_id != new_workspace_id;
    end if;
    
    -- Ingestions (if exists)
    if exists (select 1 from information_schema.tables where table_schema = 'public' and table_name = 'ingestions') then
      update public.ingestions
      set workspace_id = new_workspace_id
      where created_by = user_record.id
        and workspace_id != new_workspace_id;
    end if;
  end loop;
end $$;

-- ===== 4. Trigger function to stamp tenant fields on INSERT =====
-- CRITICAL: Prevents client-side spoofing of created_by and workspace_id
-- SECURITY DEFINER with safe search_path
create or replace function public.stamp_tenant_fields()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
begin
  -- Always stamp from server-side (prevents client spoofing)
  new.created_by := auth.uid();
  new.workspace_id := public.get_user_workspace_id();
  return new;
end;
$$;

-- Apply triggers to all tenant tables
drop trigger if exists stamp_projects_tenant_fields on public.projects;
create trigger stamp_projects_tenant_fields
  before insert on public.projects
  for each row
  execute function public.stamp_tenant_fields();

drop trigger if exists stamp_runs_tenant_fields on public.runs;
create trigger stamp_runs_tenant_fields
  before insert on public.runs
  for each row
  execute function public.stamp_tenant_fields();

drop trigger if exists stamp_artifacts_tenant_fields on public.artifacts;
create trigger stamp_artifacts_tenant_fields
  before insert on public.artifacts
  for each row
  execute function public.stamp_tenant_fields();

drop trigger if exists stamp_jobs_tenant_fields on public.jobs;
create trigger stamp_jobs_tenant_fields
  before insert on public.jobs
  for each row
  execute function public.stamp_tenant_fields();

-- Datasets (if exists)
do $$
begin
  if exists (select 1 from information_schema.tables where table_schema = 'public' and table_name = 'datasets') then
    drop trigger if exists stamp_datasets_tenant_fields on public.datasets;
    execute 'create trigger stamp_datasets_tenant_fields
      before insert on public.datasets
      for each row
      execute function public.stamp_tenant_fields()';
  end if;
end $$;

-- Ingestions (if exists)
do $$
begin
  if exists (select 1 from information_schema.tables where table_schema = 'public' and table_name = 'ingestions') then
    drop trigger if exists stamp_ingestions_tenant_fields on public.ingestions;
    execute 'create trigger stamp_ingestions_tenant_fields
      before insert on public.ingestions
      for each row
      execute function public.stamp_tenant_fields()';
  end if;
end $$;

-- ===== 5. Trigger function to prevent UPDATE of ownership fields =====
-- CRITICAL: Prevents tampering with created_by and workspace_id
create or replace function public.prevent_tenant_field_updates()
returns trigger
language plpgsql
as $$
begin
  if old.created_by is distinct from new.created_by then
    raise exception 'Cannot update created_by';
  end if;
  if old.workspace_id is distinct from new.workspace_id then
    raise exception 'Cannot update workspace_id';
  end if;
  return new;
end;
$$;

-- Apply update prevention triggers
drop trigger if exists prevent_projects_tenant_updates on public.projects;
create trigger prevent_projects_tenant_updates
  before update on public.projects
  for each row
  execute function public.prevent_tenant_field_updates();

drop trigger if exists prevent_runs_tenant_updates on public.runs;
create trigger prevent_runs_tenant_updates
  before update on public.runs
  for each row
  execute function public.prevent_tenant_field_updates();

drop trigger if exists prevent_artifacts_tenant_updates on public.artifacts;
create trigger prevent_artifacts_tenant_updates
  before update on public.artifacts
  for each row
  execute function public.prevent_tenant_field_updates();

drop trigger if exists prevent_jobs_tenant_updates on public.jobs;
create trigger prevent_jobs_tenant_updates
  before update on public.jobs
  for each row
  execute function public.prevent_tenant_field_updates();

-- Datasets (if exists)
do $$
begin
  if exists (select 1 from information_schema.tables where table_schema = 'public' and table_name = 'datasets') then
    drop trigger if exists prevent_datasets_tenant_updates on public.datasets;
    execute 'create trigger prevent_datasets_tenant_updates
      before update on public.datasets
      for each row
      execute function public.prevent_tenant_field_updates()';
  end if;
end $$;

-- Ingestions (if exists)
do $$
begin
  if exists (select 1 from information_schema.tables where table_schema = 'public' and table_name = 'ingestions') then
    drop trigger if exists prevent_ingestions_tenant_updates on public.ingestions;
    execute 'create trigger prevent_ingestions_tenant_updates
      before update on public.ingestions
      for each row
      execute function public.prevent_tenant_field_updates()';
  end if;
end $$;

-- ===== 6. Add indexes for RLS performance =====
-- CRITICAL: RLS queries filter on workspace_id and created_by - indexes are essential for performance

-- Projects
create index if not exists idx_projects_workspace_id on public.projects(workspace_id);
create index if not exists idx_projects_workspace_created on public.projects(workspace_id, created_by);

-- Runs
create index if not exists idx_runs_workspace_id on public.runs(workspace_id);
create index if not exists idx_runs_workspace_created on public.runs(workspace_id, created_by);

-- Artifacts
create index if not exists idx_artifacts_workspace_id on public.artifacts(workspace_id);
create index if not exists idx_artifacts_workspace_created on public.artifacts(workspace_id, created_by);

-- Jobs
create index if not exists idx_jobs_workspace_id on public.jobs(workspace_id);
create index if not exists idx_jobs_workspace_created on public.jobs(workspace_id, created_by);

-- Datasets (if exists)
do $$
begin
  if exists (select 1 from information_schema.tables where table_schema = 'public' and table_name = 'datasets') then
    execute 'create index if not exists idx_datasets_workspace_id on public.datasets(workspace_id)';
    execute 'create index if not exists idx_datasets_workspace_created on public.datasets(workspace_id, created_by)';
  end if;
end $$;

-- Ingestions (if exists)
do $$
begin
  if exists (select 1 from information_schema.tables where table_schema = 'public' and table_name = 'ingestions') then
    execute 'create index if not exists idx_ingestions_workspace_id on public.ingestions(workspace_id)';
    execute 'create index if not exists idx_ingestions_workspace_created on public.ingestions(workspace_id, created_by)';
  end if;
end $$;

-- ===== 7. Update RLS policies to use per-user workspace =====
-- Replace current_workspace_id() with get_user_workspace_id()
-- Short-term: check both workspace_id and created_by (1:1 user-workspace)
-- Future: workspace_id alone will be sufficient for team workspaces

-- Projects
drop policy if exists "projects_own_select" on public.projects;
drop policy if exists "projects_own_insert" on public.projects;
drop policy if exists "projects_own_update" on public.projects;
drop policy if exists "projects_own_delete" on public.projects;

create policy "projects_own_select" on public.projects
for select to authenticated
using (
  workspace_id = public.get_user_workspace_id()
  and created_by = auth.uid()
);

create policy "projects_own_insert" on public.projects
for insert to authenticated
with check (
  workspace_id = public.get_user_workspace_id()
  and created_by = auth.uid()
);

create policy "projects_own_update" on public.projects
for update to authenticated
using (
  workspace_id = public.get_user_workspace_id()
  and created_by = auth.uid()
)
with check (
  workspace_id = public.get_user_workspace_id()
  and created_by = auth.uid()
);

create policy "projects_own_delete" on public.projects
for delete to authenticated
using (
  workspace_id = public.get_user_workspace_id()
  and created_by = auth.uid()
);

-- Runs
drop policy if exists "runs_own_select" on public.runs;
drop policy if exists "runs_own_insert" on public.runs;
drop policy if exists "runs_own_update" on public.runs;
drop policy if exists "runs_own_delete" on public.runs;

create policy "runs_own_select" on public.runs
for select to authenticated
using (
  workspace_id = public.get_user_workspace_id()
  and created_by = auth.uid()
);

create policy "runs_own_insert" on public.runs
for insert to authenticated
with check (
  workspace_id = public.get_user_workspace_id()
  and created_by = auth.uid()
);

create policy "runs_own_update" on public.runs
for update to authenticated
using (
  workspace_id = public.get_user_workspace_id()
  and created_by = auth.uid()
)
with check (
  workspace_id = public.get_user_workspace_id()
  and created_by = auth.uid()
);

create policy "runs_own_delete" on public.runs
for delete to authenticated
using (
  workspace_id = public.get_user_workspace_id()
  and created_by = auth.uid()
);

-- Artifacts
drop policy if exists "artifacts_own_select" on public.artifacts;
drop policy if exists "artifacts_own_insert" on public.artifacts;
drop policy if exists "artifacts_own_update" on public.artifacts;
drop policy if exists "artifacts_own_delete" on public.artifacts;

create policy "artifacts_own_select" on public.artifacts
for select to authenticated
using (
  workspace_id = public.get_user_workspace_id()
  and created_by = auth.uid()
);

create policy "artifacts_own_insert" on public.artifacts
for insert to authenticated
with check (
  workspace_id = public.get_user_workspace_id()
  and created_by = auth.uid()
);

create policy "artifacts_own_update" on public.artifacts
for update to authenticated
using (
  workspace_id = public.get_user_workspace_id()
  and created_by = auth.uid()
)
with check (
  workspace_id = public.get_user_workspace_id()
  and created_by = auth.uid()
);

create policy "artifacts_own_delete" on public.artifacts
for delete to authenticated
using (
  workspace_id = public.get_user_workspace_id()
  and created_by = auth.uid()
);

-- Jobs
drop policy if exists "jobs_own_select" on public.jobs;
drop policy if exists "jobs_own_insert" on public.jobs;
drop policy if exists "jobs_own_update" on public.jobs;

create policy "jobs_own_select" on public.jobs
for select to authenticated
using (
  workspace_id = public.get_user_workspace_id()
  and created_by = auth.uid()
);

create policy "jobs_own_insert" on public.jobs
for insert to authenticated
with check (
  workspace_id = public.get_user_workspace_id()
  and created_by = auth.uid()
);

create policy "jobs_own_update" on public.jobs
for update to authenticated
using (
  workspace_id = public.get_user_workspace_id()
  and created_by = auth.uid()
)
with check (
  workspace_id = public.get_user_workspace_id()
  and created_by = auth.uid()
);

-- Datasets (if exists)
do $$
begin
  if exists (select 1 from information_schema.tables where table_schema = 'public' and table_name = 'datasets') then
    -- Drop existing policies first
    drop policy if exists "datasets_rw" on public.datasets;
    drop policy if exists "datasets_own_select" on public.datasets;
    drop policy if exists "datasets_own_insert" on public.datasets;
    drop policy if exists "datasets_own_update" on public.datasets;
    drop policy if exists "datasets_own_delete" on public.datasets;
    
    -- Create new policies
    execute 'create policy "datasets_own_select" on public.datasets
      for select to authenticated
      using (
        workspace_id = public.get_user_workspace_id()
        and created_by = auth.uid()
      )';
    execute 'create policy "datasets_own_insert" on public.datasets
      for insert to authenticated
      with check (
        workspace_id = public.get_user_workspace_id()
        and created_by = auth.uid()
      )';
    execute 'create policy "datasets_own_update" on public.datasets
      for update to authenticated
      using (
        workspace_id = public.get_user_workspace_id()
        and created_by = auth.uid()
      )
      with check (
        workspace_id = public.get_user_workspace_id()
        and created_by = auth.uid()
      )';
    execute 'create policy "datasets_own_delete" on public.datasets
      for delete to authenticated
      using (
        workspace_id = public.get_user_workspace_id()
        and created_by = auth.uid()
      )';
  end if;
end $$;

-- Ingestions (if exists)
do $$
begin
  if exists (select 1 from information_schema.tables where table_schema = 'public' and table_name = 'ingestions') then
    -- Drop existing policies first
    drop policy if exists "ingestions_rw" on public.ingestions;
    drop policy if exists "ingestions_own_select" on public.ingestions;
    drop policy if exists "ingestions_own_insert" on public.ingestions;
    drop policy if exists "ingestions_own_update" on public.ingestions;
    
    -- Create new policies
    execute 'create policy "ingestions_own_select" on public.ingestions
      for select to authenticated
      using (
        workspace_id = public.get_user_workspace_id()
        and created_by = auth.uid()
      )';
    execute 'create policy "ingestions_own_insert" on public.ingestions
      for insert to authenticated
      with check (
        workspace_id = public.get_user_workspace_id()
        and created_by = auth.uid()
      )';
    execute 'create policy "ingestions_own_update" on public.ingestions
      for update to authenticated
      using (
        workspace_id = public.get_user_workspace_id()
        and created_by = auth.uid()
      )
      with check (
        workspace_id = public.get_user_workspace_id()
        and created_by = auth.uid()
      )';
  end if;
end $$;

-- ===== 8. Trigger for new user signup: auto-create workspace =====
-- When a new user signs up, automatically create a workspace and link it
create or replace function public.handle_new_user()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
declare
  new_workspace_id uuid;
begin
  -- Create unique workspace for new user
  insert into public.workspace (name)
  values ('user-workspace-' || new.id::text)
  returning id into new_workspace_id;
  
  -- Link user to workspace
  insert into public.user_workspaces (user_id, workspace_id)
  values (new.id, new_workspace_id);
  
  return new;
end;
$$;

-- Create trigger on auth.users (if trigger doesn't exist)
-- Note: This requires Supabase to allow triggers on auth.users
-- Alternative: handle in application code (signup API route)
drop trigger if exists on_auth_user_created on auth.users;
-- Commented out: Supabase may not allow triggers on auth.users
-- create trigger on_auth_user_created
--   after insert on auth.users
--   for each row
--   execute function public.handle_new_user();

-- Note: Instead, handle workspace creation in the signup API route
-- See: apps/web/nextjs-app/src/app/api/auth/signup/route.ts

