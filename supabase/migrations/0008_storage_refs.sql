alter table public.artifacts
  add column if not exists bucket text not null default 'artifacts',
  add column if not exists path text not null default '';

-- Strongly recommended for idempotency
alter table public.artifacts
  add column if not exists content_sha256 text not null default '';

create index if not exists idx_artifacts_run_type on public.artifacts(run_id, type);
create index if not exists idx_artifacts_content_sha on public.artifacts(content_sha256);
