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


## R10C1 release configuration

See [R10C1 release preflight](recovery/R10C1_release_preflight.md). The
offline repository-mode check does not read credentials. Disposable CI
uses the exact guarded loopback endpoint. A future hosted plan must use
the same standard HTTPS Supabase origin for web and worker, use distinct
public/server-only keys, leave AI and QA flags disabled, and use the
configured worker health port 8080. Custom Supabase domains require
separate CSP and integration qualification. An optional WORKER_ID must
be unique to the worker instance; prefer the generated ID. The built
worker derives version provenance from its embedded revision; do not use
environment overrides as release identity.

Use the deployment providers' secret configuration, not Git,
Fly build arguments or the example file, for privileged credentials.
The offline check does not authenticate a key, access a hosted instance,
or prove that separate deployment secret stores match. Do not deploy
until the independent image-security and hosted-staging gates are cleared.

### R10C3.1 fresh staging

Use the existing NEXT_PUBLIC_SUPABASE_ANON_KEY variable for a new publishable key and SUPABASE_SERVICE_ROLE_KEY for a new server-only secret key. Use different named server-only secrets for web and worker. The new worker handles opaque secret keys without a JWT Bearer header. Existing disposable legacy JWT behavior remains. The cloud jobs mode is selected via command arguments, not by environment flags. See [fresh target and deployment contract](recovery/R10C31_cloud_transition.md); no hosted compatibility is established until actual staging tests pass.
