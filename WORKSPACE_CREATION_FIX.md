# Workspace Creation Fix

## Problem
After magic link signup, user ID is created in Supabase auth table, but workspace is NOT created. When user tries to create a project, they get:
- Frontend error: "Workspace not found. Please refresh the page and try again."
- Console: "Failed to load resource: the server responded with a status of 404"

## Root Cause
The workspace creation was using the regular Supabase client (`supabaseServer()`) which respects Row Level Security (RLS) policies. The user doesn't have INSERT permissions on the `workspace` and `user_workspaces` tables due to RLS, causing silent failures.

## Solution
Updated both the auth callback and post-signup endpoint to use the **admin client** (`supabaseAdmin()`) which bypasses RLS and has full database access.

### Files Fixed

1. **`apps/web/nextjs-app/src/app/auth/callback/route.ts`**
   - Now uses `supabaseAdmin()` for workspace creation
   - Bypasses RLS to ensure workspace is created
   - Inline workspace creation logic (no dependency on create-workspace helper)

2. **`apps/web/nextjs-app/src/app/api/auth/post-signup/route.ts`**
   - Now uses `supabaseAdmin()` for workspace creation
   - Bypasses RLS to ensure workspace is created
   - Removed dependency on `createUserWorkspace` helper (which used regular client)

## How It Works Now

### Auth Callback Flow
1. User clicks magic link → Redirected to `/auth/callback`
2. Code exchanged for session
3. **NEW:** Admin client checks if workspace exists
4. **NEW:** If not, creates workspace using admin client (bypasses RLS)
5. User redirected to `/projects`

### Post-Signup Endpoint (Alternative)
If workspace creation fails in callback, the `/api/auth/post-signup` endpoint can be called:
1. Uses admin client to check/create workspace
2. Returns workspace ID
3. Logs security event

## Environment Variable Required

Make sure `SUPABASE_SERVICE_ROLE_KEY` is set in your environment:

```bash
# .env.local or Vercel environment variables
SUPABASE_SERVICE_ROLE_KEY=your-service-role-key-here
```

**Where to find:**
- Supabase Dashboard → Project Settings → API
- Copy the `service_role` `secret` key

⚠️ **Security Note:** Service role key bypasses all RLS policies. Only use it server-side, never expose in client code.

## Testing

1. **Sign up with new email**
   - Magic link sent
   - Click link → Redirected to `/auth/callback`
   - Workspace should be created automatically
   - Redirected to `/projects`

2. **Create project**
   - Should work without "Workspace not found" error
   - Project created with correct workspace_id

3. **Verify in Supabase**
   - Check `public.workspace` table - should have new workspace
   - Check `public.user_workspaces` table - should have mapping

## Verification Query

Run this in Supabase SQL Editor to verify workspace exists:

```sql
-- Check if user has workspace
SELECT 
  u.id as user_id,
  u.email,
  uw.workspace_id,
  w.name as workspace_name
FROM auth.users u
LEFT JOIN public.user_workspaces uw ON u.id = uw.user_id
LEFT JOIN public.workspace w ON uw.workspace_id = w.id
WHERE u.email = 'your-email@example.com';
```

## If Issues Persist

1. **Check environment variable:**
   ```bash
   # Verify SUPABASE_SERVICE_ROLE_KEY is set
   echo $SUPABASE_SERVICE_ROLE_KEY
   ```

2. **Check server logs:**
   - Look for "Workspace creation error in callback" messages
   - Check for any database constraint violations

3. **Manual workspace creation (temporary fix):**
   ```sql
   -- Run in Supabase SQL Editor (replace USER_ID)
   INSERT INTO public.workspace (name)
   VALUES ('user-workspace-USER_ID')
   RETURNING id;
   
   -- Then link user (replace USER_ID and WORKSPACE_ID)
   INSERT INTO public.user_workspaces (user_id, workspace_id)
   VALUES ('USER_ID', 'WORKSPACE_ID');
   ```

## Summary

✅ **Fixed:** Workspace creation now uses admin client to bypass RLS  
✅ **Result:** Workspaces are automatically created on signup  
✅ **Impact:** Users can now create projects immediately after signup  
