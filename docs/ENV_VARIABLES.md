# Environment Variables Configuration

## Required Environment Variables

### For Next.js Web Application

Create a `.env.local` file in `apps/web/nextjs-app/` with:

```bash
# Supabase Configuration
NEXT_PUBLIC_SUPABASE_URL=https://your-project-id.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=your-anon-key-here
SUPABASE_SERVICE_ROLE_KEY=your-service-role-key-here
```

### For Python Workers

Set these environment variables in your worker execution environment:

```bash
SUPABASE_URL=https://your-project-id.supabase.co
SUPABASE_SERVICE_ROLE_KEY=your-service-role-key-here
WORKER_ID=worker-001  # Optional
```

## Where to Find Credentials

1. Go to [Supabase Dashboard](https://app.supabase.com)
2. Select your project
3. Go to **Project Settings** → **API**
4. Copy:
   - **Project URL** → `NEXT_PUBLIC_SUPABASE_URL`
   - **anon public** key → `NEXT_PUBLIC_SUPABASE_ANON_KEY`
   - **service_role secret** key → `SUPABASE_SERVICE_ROLE_KEY` ⚠️ **KEEP SECRET**

## Security Notes

- ⚠️ **NEVER** commit `.env.local` to git
- ⚠️ **NEVER** expose `SUPABASE_SERVICE_ROLE_KEY` in client-side code
- ✅ The `anon` key is safe for client-side use (RLS protects data)
- ✅ Use service role key only for server-side operations and workers

