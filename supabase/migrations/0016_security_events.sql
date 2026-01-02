-- 0016_security_events.sql
-- Security events table for audit logging and observability

create table if not exists public.security_events (
  id uuid primary key default uuid_generate_v4(),
  event_type text not null, -- 'rate_limit_hit', 'blocked_request', 'suspicious_signup', etc.
  user_id uuid references auth.users(id) on delete set null,
  workspace_id uuid references public.workspace(id) on delete set null,
  ip_address inet,
  user_agent text,
  endpoint text,
  action text, -- 'signup', 'login', 'initiate_ai', 'signed_upload', etc.
  rate_limit_bucket text, -- Which limiter triggered (e.g., 'auth_ip', 'ai_user')
  request_id text, -- Correlation ID for tracing
  details jsonb,
  created_at timestamptz not null default now()
);

create index if not exists idx_security_events_type on public.security_events(event_type);
create index if not exists idx_security_events_user on public.security_events(user_id);
create index if not exists idx_security_events_workspace on public.security_events(workspace_id);
create index if not exists idx_security_events_created on public.security_events(created_at);
create index if not exists idx_security_events_action on public.security_events(action);
create index if not exists idx_security_events_request_id on public.security_events(request_id);

-- Enable RLS
alter table public.security_events enable row level security;

-- Users can only see their own security events (for transparency)
create policy "security_events_own_select"
on public.security_events
for select to authenticated
using (user_id = auth.uid());

-- Only service role can insert (via API routes with service role client)
-- Regular users cannot insert security events directly
-- This is handled by API routes using service role client

-- Function for daily security digest query
create or replace function public.get_daily_security_digest(target_date date default current_date)
returns table (
  event_type text,
  action text,
  count bigint,
  unique_ips bigint,
  unique_users bigint
)
language sql
stable
as $$
  select 
    event_type,
    action,
    count(*) as count,
    count(distinct ip_address) as unique_ips,
    count(distinct user_id) as unique_users
  from public.security_events
  where created_at >= target_date
    and created_at < target_date + interval '1 day'
  group by event_type, action
  order by count desc;
$$;

