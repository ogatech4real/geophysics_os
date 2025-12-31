-- 0009_datasets_table.sql
-- Create datasets table to store uploaded geophysical data metadata
-- This table was referenced in API routes but was missing from migrations

create table if not exists public.datasets (
  id uuid primary key default uuid_generate_v4(),
  workspace_id uuid not null references public.workspace(id) on delete cascade,
  created_by uuid not null default auth.uid(),
  project_id uuid references public.projects(id) on delete set null,
  method text not null,  -- e.g., 'ert', 'seismic', 'magnetics', 'gpr', 'gravity'
  format text not null,  -- e.g., 'csv', 'syscal', 'segy', 'auto-detect'
  raw_uri text not null,  -- Storage URI for raw uploaded file (supabase://bucket/path)
  normalized_uri text,  -- Storage URI for normalized/canonical data (populated by worker)
  metadata jsonb not null default '{}'::jsonb,  -- filename, size, content_type, etc.
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- Indexes for common queries
create index if not exists idx_datasets_project on public.datasets(project_id);
create index if not exists idx_datasets_created_by on public.datasets(created_by);
create index if not exists idx_datasets_method on public.datasets(method);
create index if not exists idx_datasets_workspace on public.datasets(workspace_id);
create index if not exists idx_datasets_created_at on public.datasets(created_at desc);

-- Updated_at trigger (reuse existing function)
drop trigger if exists trg_datasets_updated on public.datasets;
create trigger trg_datasets_updated
before update on public.datasets
for each row execute function public.set_updated_at();

-- RLS policies (matching existing pattern from 0003_created_by_force.sql)
alter table public.datasets enable row level security;

drop policy if exists "datasets_own_select" on public.datasets;
create policy "datasets_own_select" on public.datasets
for select to authenticated
using (
  workspace_id = public.current_workspace_id()
  and created_by = auth.uid()
);

drop policy if exists "datasets_own_insert" on public.datasets;
create policy "datasets_own_insert" on public.datasets
for insert to authenticated
with check (
  workspace_id = public.current_workspace_id()
  and created_by = auth.uid()
);

drop policy if exists "datasets_own_update" on public.datasets;
create policy "datasets_own_update" on public.datasets
for update to authenticated
using (
  workspace_id = public.current_workspace_id()
  and created_by = auth.uid()
)
with check (
  workspace_id = public.current_workspace_id()
  and created_by = auth.uid()
);

drop policy if exists "datasets_own_delete" on public.datasets;
create policy "datasets_own_delete" on public.datasets
for delete to authenticated
using (
  workspace_id = public.current_workspace_id()
  and created_by = auth.uid()
);

-- Add comment for documentation
comment on table public.datasets is 'Stores metadata for uploaded geophysical datasets. Raw files are in Storage, normalized versions created by workers.';
comment on column public.datasets.method is 'Geophysical method: ert, seismic, magnetics, gpr, gravity';
comment on column public.datasets.format is 'File format: csv, syscal, segy, or auto-detect';
comment on column public.datasets.raw_uri is 'Storage URI for original uploaded file';
comment on column public.datasets.normalized_uri is 'Storage URI for canonical/normalized dataset (populated by worker after ingestion)';

