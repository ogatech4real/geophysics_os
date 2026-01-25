-- 0017_fix_workspace_mismatches.sql
-- Comprehensive fix for workspace_id mismatches caused by using current_workspace_id() instead of get_user_workspace_id()
-- This migration ensures all data is correctly assigned to user workspaces

-- ===== 1. Ensure all users have workspaces =====
-- Create workspaces for any users that don't have one
DO $$
DECLARE
  user_record record;
  new_workspace_id uuid;
BEGIN
  FOR user_record IN 
    SELECT id FROM auth.users 
    WHERE NOT EXISTS (
      SELECT 1 FROM public.user_workspaces WHERE user_id = auth.users.id
    )
  LOOP
    -- Create unique workspace for this user
    INSERT INTO public.workspace (name)
    VALUES ('user-workspace-' || user_record.id::text)
    RETURNING id INTO new_workspace_id;
    
    -- Link user to workspace
    INSERT INTO public.user_workspaces (user_id, workspace_id)
    VALUES (user_record.id, new_workspace_id)
    ON CONFLICT (user_id) DO NOTHING;
  END LOOP;
END $$;

-- ===== 2. Fix projects with wrong workspace_id =====
-- Update all projects to use the correct workspace_id based on created_by
UPDATE public.projects p
SET workspace_id = uw.workspace_id
FROM public.user_workspaces uw
WHERE p.created_by = uw.user_id
  AND p.workspace_id != uw.workspace_id;

-- ===== 3. Fix runs with wrong workspace_id =====
UPDATE public.runs r
SET workspace_id = uw.workspace_id
FROM public.user_workspaces uw
WHERE r.created_by = uw.user_id
  AND r.workspace_id != uw.workspace_id;

-- ===== 4. Fix artifacts with wrong workspace_id =====
UPDATE public.artifacts a
SET workspace_id = uw.workspace_id
FROM public.user_workspaces uw
WHERE a.created_by = uw.user_id
  AND a.workspace_id != uw.workspace_id;

-- ===== 5. Fix jobs with wrong workspace_id =====
UPDATE public.jobs j
SET workspace_id = uw.workspace_id
FROM public.user_workspaces uw
WHERE j.created_by = uw.user_id
  AND j.workspace_id != uw.workspace_id;

-- ===== 6. Fix datasets with wrong workspace_id (if table exists) =====
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'datasets') THEN
    EXECUTE '
      UPDATE public.datasets d
      SET workspace_id = uw.workspace_id
      FROM public.user_workspaces uw
      WHERE d.created_by = uw.user_id
        AND d.workspace_id != uw.workspace_id
    ';
  END IF;
END $$;

-- ===== 7. Fix ingestions with wrong workspace_id (if table exists) =====
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'ingestions') THEN
    EXECUTE '
      UPDATE public.ingestions i
      SET workspace_id = uw.workspace_id
      FROM public.user_workspaces uw
      WHERE i.created_by = uw.user_id
        AND i.workspace_id != uw.workspace_id
    ';
  END IF;
END $$;

-- ===== 8. Verify fix: Check for any remaining mismatches =====
-- This will return 0 rows if everything is fixed correctly
DO $$
DECLARE
  project_mismatches int;
  run_mismatches int;
  artifact_mismatches int;
  job_mismatches int;
BEGIN
  -- Count mismatches
  SELECT COUNT(*) INTO project_mismatches
  FROM public.projects p
  LEFT JOIN public.user_workspaces uw ON uw.user_id = p.created_by
  WHERE uw.workspace_id IS NULL OR p.workspace_id != uw.workspace_id;

  SELECT COUNT(*) INTO run_mismatches
  FROM public.runs r
  LEFT JOIN public.user_workspaces uw ON uw.user_id = r.created_by
  WHERE uw.workspace_id IS NULL OR r.workspace_id != uw.workspace_id;

  SELECT COUNT(*) INTO artifact_mismatches
  FROM public.artifacts a
  LEFT JOIN public.user_workspaces uw ON uw.user_id = a.created_by
  WHERE uw.workspace_id IS NULL OR a.workspace_id != uw.workspace_id;

  SELECT COUNT(*) INTO job_mismatches
  FROM public.jobs j
  LEFT JOIN public.user_workspaces uw ON uw.user_id = j.created_by
  WHERE uw.workspace_id IS NULL OR j.workspace_id != uw.workspace_id;

  -- Log results
  RAISE NOTICE 'Fix complete. Remaining mismatches:';
  RAISE NOTICE '  Projects: %', project_mismatches;
  RAISE NOTICE '  Runs: %', run_mismatches;
  RAISE NOTICE '  Artifacts: %', artifact_mismatches;
  RAISE NOTICE '  Jobs: %', job_mismatches;
END $$;
