-- Comprehensive diagnostic script to check workspace assignments
-- Run this in Supabase SQL Editor to diagnose issues

-- ===== 1. Users without workspaces =====
SELECT 
  '❌ Users without workspaces' as check_type,
  COUNT(*) as count,
  array_agg(id::text ORDER BY created_at DESC) as user_ids
FROM auth.users u
WHERE NOT EXISTS (
  SELECT 1 FROM public.user_workspaces uw WHERE uw.user_id = u.id
);

-- ===== 2. All user-workspace mappings =====
SELECT 
  '✅ User-Workspace Mappings' as check_type,
  uw.user_id,
  uw.workspace_id,
  w.name as workspace_name,
  u.email,
  u.created_at as user_created_at
FROM public.user_workspaces uw
JOIN public.workspace w ON w.id = uw.workspace_id
LEFT JOIN auth.users u ON u.id = uw.user_id
ORDER BY uw.created_at DESC;

-- ===== 3. Projects with wrong workspace_id =====
SELECT 
  '❌ Projects with wrong workspace_id' as check_type,
  p.id as project_id,
  p.name,
  p.created_by,
  p.workspace_id as project_workspace_id,
  uw.workspace_id as user_workspace_id,
  CASE 
    WHEN uw.workspace_id IS NULL THEN 'User has no workspace'
    WHEN p.workspace_id != uw.workspace_id THEN 'Workspace mismatch'
    ELSE 'OK'
  END as status,
  p.created_at
FROM public.projects p
LEFT JOIN public.user_workspaces uw ON uw.user_id = p.created_by
WHERE uw.workspace_id IS NULL OR p.workspace_id != uw.workspace_id
ORDER BY p.created_at DESC;

-- ===== 4. Runs with wrong workspace_id =====
SELECT 
  '❌ Runs with wrong workspace_id' as check_type,
  r.id as run_id,
  r.project_id,
  r.created_by,
  r.workspace_id as run_workspace_id,
  uw.workspace_id as user_workspace_id,
  CASE 
    WHEN uw.workspace_id IS NULL THEN 'User has no workspace'
    WHEN r.workspace_id != uw.workspace_id THEN 'Workspace mismatch'
    ELSE 'OK'
  END as status
FROM public.runs r
LEFT JOIN public.user_workspaces uw ON uw.user_id = r.created_by
WHERE uw.workspace_id IS NULL OR r.workspace_id != uw.workspace_id
ORDER BY r.created_at DESC
LIMIT 20;

-- ===== 5. Summary: Count of issues =====
SELECT 
  '📊 Summary' as check_type,
  (SELECT COUNT(*) FROM auth.users u WHERE NOT EXISTS (SELECT 1 FROM public.user_workspaces uw WHERE uw.user_id = u.id)) as users_without_workspace,
  (SELECT COUNT(*) FROM public.projects p LEFT JOIN public.user_workspaces uw ON uw.user_id = p.created_by WHERE uw.workspace_id IS NULL OR p.workspace_id != uw.workspace_id) as projects_mismatched,
  (SELECT COUNT(*) FROM public.runs r LEFT JOIN public.user_workspaces uw ON uw.user_id = r.created_by WHERE uw.workspace_id IS NULL OR r.workspace_id != uw.workspace_id) as runs_mismatched,
  (SELECT COUNT(*) FROM public.artifacts a LEFT JOIN public.user_workspaces uw ON uw.user_id = a.created_by WHERE uw.workspace_id IS NULL OR a.workspace_id != uw.workspace_id) as artifacts_mismatched,
  (SELECT COUNT(*) FROM public.jobs j LEFT JOIN public.user_workspaces uw ON uw.user_id = j.created_by WHERE uw.workspace_id IS NULL OR j.workspace_id != uw.workspace_id) as jobs_mismatched;

-- ===== 6. Projects per workspace (should be 1:1 user:workspace) =====
SELECT 
  '📦 Projects per workspace' as check_type,
  w.id as workspace_id,
  w.name as workspace_name,
  COUNT(DISTINCT p.id) as project_count,
  COUNT(DISTINCT uw.user_id) as user_count,
  array_agg(DISTINCT uw.user_id::text) as user_ids,
  array_agg(DISTINCT p.id::text) as project_ids
FROM public.workspace w
LEFT JOIN public.user_workspaces uw ON uw.workspace_id = w.id
LEFT JOIN public.projects p ON p.workspace_id = w.id
GROUP BY w.id, w.name
ORDER BY project_count DESC, user_count DESC;

-- ===== 7. Verify RLS policies are active =====
SELECT 
  '🔒 RLS Status' as check_type,
  schemaname,
  tablename,
  rowsecurity as rls_enabled
FROM pg_tables
WHERE schemaname = 'public'
  AND tablename IN ('projects', 'runs', 'artifacts', 'jobs', 'user_workspaces', 'workspace')
ORDER BY tablename;

-- ===== 8. Check trigger exists =====
SELECT 
  '⚙️ Trigger Status' as check_type,
  trigger_name,
  event_object_table,
  action_timing,
  event_manipulation
FROM information_schema.triggers
WHERE trigger_schema = 'public'
  AND event_object_table = 'projects'
  AND trigger_name LIKE '%tenant%';
