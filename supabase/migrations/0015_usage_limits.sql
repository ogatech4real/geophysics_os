-- 0015_usage_limits.sql
-- Usage limits table for cost containment (AI endpoints, storage, etc.)
-- Composite primary key (user_id, day) allows multiple days per user

create table if not exists public.usage_limits (
  user_id uuid not null references auth.users(id) on delete cascade,
  day date not null default current_date,
  ai_requests int not null default 0,
  ai_tokens_used bigint not null default 0,
  run_creations int not null default 0,
  storage_uploads_mb bigint not null default 0,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  primary key (user_id, day)
);

create index if not exists idx_usage_limits_user_day on public.usage_limits(user_id, day);
create index if not exists idx_usage_limits_day on public.usage_limits(day);

-- Function to update updated_at
create or replace function public.update_usage_limits_updated_at()
returns trigger
language plpgsql
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

create trigger trg_usage_limits_updated_at
before update on public.usage_limits
for each row
execute function public.update_usage_limits_updated_at();

-- Enable RLS
alter table public.usage_limits enable row level security;

-- Users can only see their own usage limits
create policy "usage_limits_own_select"
on public.usage_limits
for select to authenticated
using (user_id = auth.uid());

-- Users can insert their own usage limits (for initialization)
create policy "usage_limits_own_insert"
on public.usage_limits
for insert to authenticated
with check (user_id = auth.uid());

-- Users can update their own usage limits
create policy "usage_limits_own_update"
on public.usage_limits
for update to authenticated
using (user_id = auth.uid())
with check (user_id = auth.uid());

