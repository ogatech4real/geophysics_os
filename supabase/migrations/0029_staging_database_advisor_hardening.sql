-- R10D-A: resolve hosted security advisor warnings discovered after 0028.
-- Forward-only, no data changes, no grants, no gate toggles.
-- Each existing body uses only pg_catalog builtins, trigger records, or
-- explicitly schema-qualified relations. pg_temp remains last.
alter function public.set_updated_at() set search_path = pg_catalog, pg_temp;
alter function public.prevent_tenant_field_updates() set search_path = pg_catalog, pg_temp;
alter function public.update_usage_limits_updated_at() set search_path = pg_catalog, pg_temp;
alter function public.get_latest_worker_metrics(text) set search_path = pg_catalog, pg_temp;
alter function public.get_queue_age_alert(integer) set search_path = pg_catalog, pg_temp;
alter function public.get_runs_by_worker_version(text) set search_path = pg_catalog, pg_temp;
alter function public.get_daily_security_digest(date) set search_path = pg_catalog, pg_temp;

-- Since 0021, authenticated has SELECT on user_workspaces and its only
-- SELECT policy limits visibility to user_id = auth.uid(), without invoking
-- this helper. Therefore caller privileges and RLS suffice; no definer
-- bypass is necessary. Preserve its signature, body, pinned search path,
-- caller identity predicate, grants and all downstream ownership checks.
alter function public.get_user_workspace_id() security invoker;
