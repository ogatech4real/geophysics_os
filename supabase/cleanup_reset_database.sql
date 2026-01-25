-- cleanup_reset_database.sql
-- Comprehensive database cleanup script - removes ALL data while preserving schema
-- WARNING: This will delete ALL data from all tables. Use with caution!
-- Run this in Supabase SQL Editor with service role key or as superuser

-- ===== 1. Disable RLS temporarily for cleanup =====
-- Note: Service role key bypasses RLS, but we'll disable for safety
ALTER TABLE public.artifacts DISABLE ROW LEVEL SECURITY;
ALTER TABLE public.jobs DISABLE ROW LEVEL SECURITY;
ALTER TABLE public.runs DISABLE ROW LEVEL SECURITY;
ALTER TABLE public.projects DISABLE ROW LEVEL SECURITY;
ALTER TABLE public.datasets DISABLE ROW LEVEL SECURITY;
ALTER TABLE public.ingestions DISABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_workspaces DISABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspace DISABLE ROW LEVEL SECURITY;

-- Disable security_events RLS if it exists
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'security_events') THEN
    EXECUTE 'ALTER TABLE public.security_events DISABLE ROW LEVEL SECURITY';
  END IF;
END $$;

-- ===== 2. Delete data in correct order (respecting foreign key constraints) =====
-- Delete child tables first, then parent tables

-- Delete artifacts (references runs)
TRUNCATE TABLE public.artifacts RESTART IDENTITY CASCADE;

-- Delete jobs (references runs)
TRUNCATE TABLE public.jobs RESTART IDENTITY CASCADE;

-- Delete ingestions (references datasets)
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'ingestions') THEN
    EXECUTE 'TRUNCATE TABLE public.ingestions RESTART IDENTITY CASCADE';
  END IF;
END $$;

-- Delete runs (references projects)
TRUNCATE TABLE public.runs RESTART IDENTITY CASCADE;

-- Delete datasets (references projects)
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'datasets') THEN
    EXECUTE 'TRUNCATE TABLE public.datasets RESTART IDENTITY CASCADE';
  END IF;
END $$;

-- Delete projects
TRUNCATE TABLE public.projects RESTART IDENTITY CASCADE;

-- Delete user_workspaces (references workspace and auth.users)
TRUNCATE TABLE public.user_workspaces RESTART IDENTITY CASCADE;

-- Delete workspace
TRUNCATE TABLE public.workspace RESTART IDENTITY CASCADE;

-- Delete security_events if exists
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'security_events') THEN
    EXECUTE 'TRUNCATE TABLE public.security_events RESTART IDENTITY CASCADE';
  END IF;
END $$;

-- ===== 3. Delete all auth users (optional - uncomment if you want to remove users too) =====
-- WARNING: This will delete ALL authentication users. Only uncomment if you want a completely fresh start.
-- Note: This requires superuser privileges or service role key
-- DELETE FROM auth.users;

-- ===== 4. Re-enable RLS =====
ALTER TABLE public.artifacts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.projects ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.datasets ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.ingestions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_workspaces ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspace ENABLE ROW LEVEL SECURITY;

-- Re-enable security_events RLS if it exists
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'security_events') THEN
    EXECUTE 'ALTER TABLE public.security_events ENABLE ROW LEVEL SECURITY';
  END IF;
END $$;

-- ===== 5. Verify cleanup =====
DO $$
DECLARE
  project_count int;
  run_count int;
  artifact_count int;
  job_count int;
  dataset_count int;
  workspace_count int;
  user_workspace_count int;
BEGIN
  SELECT COUNT(*) INTO project_count FROM public.projects;
  SELECT COUNT(*) INTO run_count FROM public.runs;
  SELECT COUNT(*) INTO artifact_count FROM public.artifacts;
  SELECT COUNT(*) INTO job_count FROM public.jobs;
  SELECT COUNT(*) INTO workspace_count FROM public.workspace;
  SELECT COUNT(*) INTO user_workspace_count FROM public.user_workspaces;
  
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'datasets') THEN
    EXECUTE 'SELECT COUNT(*) FROM public.datasets' INTO dataset_count;
  ELSE
    dataset_count := 0;
  END IF;
  
  RAISE NOTICE 'Cleanup complete. Remaining records:';
  RAISE NOTICE '  Projects: %', project_count;
  RAISE NOTICE '  Runs: %', run_count;
  RAISE NOTICE '  Artifacts: %', artifact_count;
  RAISE NOTICE '  Jobs: %', job_count;
  RAISE NOTICE '  Datasets: %', dataset_count;
  RAISE NOTICE '  Workspaces: %', workspace_count;
  RAISE NOTICE '  User-Workspace mappings: %', user_workspace_count;
  
  IF project_count = 0 AND run_count = 0 AND artifact_count = 0 AND job_count = 0 AND dataset_count = 0 AND workspace_count = 0 AND user_workspace_count = 0 THEN
    RAISE NOTICE '✅ Database is now clean and ready for fresh data!';
  ELSE
    RAISE WARNING '⚠️ Some data still remains. Check the counts above.';
  END IF;
END $$;
