# Production Deployment Guide

> **Historical reference only.** Do not run the deployment, credential or database commands below. The current [R10C1 release preflight](recovery/R10C1_release_preflight.md) supersedes this guide. External staging and public release are blocked pending separate security and operational clearance.


**Last Updated:** January 25, 2025  
**Status:** Production Ready

---

## 📋 Prerequisites

### Required Accounts & Services
- ✅ Supabase account and project
- ✅ Vercel account (or alternative Next.js hosting)
- ✅ Fly.io account (or alternative worker hosting)
- ✅ GitHub repository (for CI/CD)

### Required Credentials
- Supabase Project URL
- Supabase Anon Key
- Supabase Service Role Key
- OpenAI API Key (for AI features)
- Upstash Redis credentials (optional, for rate limiting)

---

## 🚀 Deployment Steps

### Step 1: Supabase Setup

#### 1.1 Create Supabase Project
1. Go to https://supabase.com
2. Create new project
3. Note your Project URL and API keys

#### 1.2 Apply Migrations
1. Go to Supabase Dashboard → SQL Editor
2. Apply migrations in order (0001 through 0019):
   ```sql
   -- Apply each migration file in order
   -- Files are in: supabase/migrations/
   ```
3. Verify migrations:
   ```sql
   -- Check tables exist
   SELECT table_name FROM information_schema.tables 
   WHERE table_schema = 'public' 
   ORDER BY table_name;
   
   -- Should see: projects, runs, jobs, artifacts, datasets, etc.
   ```

#### 1.3 Configure Storage Buckets
1. Go to Storage → Buckets
2. Verify buckets exist:
   - `datasets-raw` (private)
   - `datasets-norm` (private)
   - `artifacts` (private)
3. If missing, create them (migrations should have created them)

#### 1.4 Set Up RLS Policies
- RLS policies are applied via migrations
- Verify policies are active:
  ```sql
  SELECT tablename, policyname 
  FROM pg_policies 
  WHERE schemaname = 'public';
  ```

---

### Step 2: Deploy Next.js Web App (Vercel)

#### 2.1 Connect Repository
1. Go to Vercel Dashboard
2. Import your GitHub repository
3. Set root directory: `apps/web/nextjs-app`

#### 2.2 Configure Environment Variables
Set these in Vercel Dashboard → Settings → Environment Variables:

**Required:**
```
NEXT_PUBLIC_SUPABASE_URL=https://your-project.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=your-anon-key
SUPABASE_SERVICE_ROLE_KEY=your-service-role-key
```

**Optional (for AI features):**
```
OPENAI_API_KEY=your-openai-key
```

**Optional (for rate limiting):**
```
UPSTASH_REDIS_REST_URL=your-upstash-url
UPSTASH_REDIS_REST_TOKEN=your-upstash-token
```

**Optional (for CAPTCHA):**
```
TURNSTILE_SECRET_KEY=your-turnstile-secret
NEXT_PUBLIC_TURNSTILE_SITE_KEY=your-turnstile-site-key
```

#### 2.3 Deploy
1. Vercel will auto-deploy on push to main branch
2. Or manually trigger deployment
3. Verify deployment: Check build logs for errors

#### 2.4 Verify Deployment
- Visit your Vercel URL
- Test login flow
- Test project creation
- Check browser console for errors

---

### Step 3: Deploy Python Worker (Fly.io)

#### 3.1 Install Fly.io CLI
```bash
# Windows (PowerShell)
iwr https://fly.io/install.ps1 -useb | iex

# Mac/Linux
curl -L https://fly.io/install.sh | sh
```

#### 3.2 Login to Fly.io
```bash
fly auth login
```

#### 3.3 Initialize Worker App
```bash
cd workers/python
fly launch
```

**When prompted:**
- App name: `geophysics-os-worker` (or your choice)
- Region: Choose closest to your Supabase region
- PostgreSQL: No (we use Supabase)
- Redis: No (optional, not required)

#### 3.4 Set Secrets
```bash
fly secrets set SUPABASE_URL="https://your-project.supabase.co"
fly secrets set SUPABASE_SERVICE_ROLE_KEY="your-service-role-key"
fly secrets set WORKER_VERSION="0.1.0"
fly secrets set ENGINE_VERSION="1.0.0"
fly secrets set WORKER_ID="worker-001"  # Optional
```

#### 3.5 Deploy
```bash
fly deploy
```

#### 3.6 Verify Deployment
```bash
# Check status
fly status

# Check health
curl http://geophysics-os-worker.fly.dev/health

# Check logs
fly logs

# Should see:
# "environment_validated"
# "health_server_started"
# "worker_started"
```

---

## 🔄 Rollback Procedures

### Rollback Web App (Vercel)
1. Go to Vercel Dashboard → Deployments
2. Find previous successful deployment
3. Click "..." → "Promote to Production"
4. Verify rollback successful

### Rollback Worker (Fly.io)
```bash
# List releases
fly releases

# Rollback to previous release
fly releases rollback <release-id>

# Or redeploy previous version
git checkout <previous-commit>
cd workers/python
fly deploy
```

### Rollback Database Migrations
**⚠️ WARNING:** Only rollback if absolutely necessary

1. Identify migration to rollback
2. Create reverse migration script
3. Apply reverse migration in Supabase SQL Editor
4. Document rollback in migration history

**Example:**
```sql
-- Reverse of 0019_worker_version_tracking.sql
ALTER TABLE public.runs DROP COLUMN IF EXISTS worker_version;
DROP FUNCTION IF EXISTS public.get_runs_by_worker_version(text);
```

---

## 🚨 Disaster Recovery

### Scenario 1: Worker Down

**Symptoms:**
- Jobs stuck in "queued" status
- No artifacts being created
- Runs never complete

**Recovery:**
1. Check worker status: `fly status`
2. Check worker logs: `fly logs`
3. Restart worker: `fly apps restart geophysics-os-worker`
4. If persistent, redeploy: `fly deploy`
5. Verify jobs start processing

### Scenario 2: Database Corruption

**Symptoms:**
- Queries fail
- Data inconsistencies
- RLS policies not working

**Recovery:**
1. **Immediate:** Check Supabase Dashboard → Database → Health
2. **Backup:** Export data (if possible)
3. **Restore:** Use Supabase point-in-time recovery (if available)
4. **Re-apply:** Run migrations if needed
5. **Verify:** Test critical queries

### Scenario 3: Storage Bucket Issues

**Symptoms:**
- File uploads fail
- Artifacts not accessible
- Storage errors

**Recovery:**
1. Check bucket permissions in Supabase Dashboard
2. Verify RLS policies on `storage.objects`
3. Check bucket exists and is configured correctly
4. Test upload/download manually
5. Re-apply storage policies if needed:
   ```sql
   -- Re-run migration 0007_storage_policies.sql
   ```

### Scenario 4: Rate Limiting Service Down

**Symptoms:**
- Rate limits not enforced
- Upstash Redis errors (if using)

**Recovery:**
1. System falls back to in-memory rate limiting (non-persistent)
2. Check Upstash Redis status
3. Verify environment variables
4. If persistent, consider alternative rate limiting service

---

## 📊 Monitoring & Health Checks

### Web App Health
- **Endpoint:** `GET /api/health`
- **Check:** Database connection, auth status
- **Monitoring:** Vercel Dashboard → Analytics

### Worker Health
- **Endpoint:** `GET http://worker-url/health`
- **Check:** Worker status, timestamp
- **Monitoring:** `fly logs` or Fly.io Dashboard

### Database Health
- **Supabase Dashboard:** Database → Health
- **Metrics:** Connection pool, query performance
- **Alerts:** Set up Supabase alerts for high connection usage

### Queue Monitoring
```sql
-- Check queue age
SELECT * FROM get_queue_age_alert(300);  -- Alert if > 5 minutes

-- Check worker metrics
SELECT * FROM get_latest_worker_metrics('worker-001');

-- Check queued jobs
SELECT COUNT(*) FROM jobs WHERE status = 'queued';
```

---

## 🔒 Security Checklist

### Pre-Deployment
- [ ] All environment variables set (no defaults in production)
- [ ] Service role key never exposed to client
- [ ] RLS policies verified
- [ ] Storage bucket policies verified
- [ ] Rate limiting configured
- [ ] CAPTCHA enabled (if using)

### Post-Deployment
- [ ] Test authentication flow
- [ ] Verify RLS prevents cross-user data access
- [ ] Test rate limiting (should block after limit)
- [ ] Verify storage paths are user-scoped
- [ ] Check security events table for anomalies

---

## 📈 Scaling Considerations

### Web App (Vercel)
- Auto-scales based on traffic
- No manual scaling needed
- Monitor usage in Vercel Dashboard

### Worker (Fly.io)
```bash
# Scale to multiple workers
fly scale count 3

# Scale resources
fly scale vm shared-cpu-1x --memory 1024

# Check current scale
fly scale show
```

### Database (Supabase)
- Auto-scales within plan limits
- Monitor connection pool usage
- Upgrade plan if needed

---

## 🧪 Post-Deployment Testing

### 1. Authentication Flow
1. Visit login page
2. Request magic link
3. Click link in email
4. Verify redirect to projects page
5. Verify workspace created

### 2. Project Creation
1. Create new project
2. Verify project appears in list
3. Navigate to project detail page
4. Verify project data loads

### 3. Dataset Upload & Analysis
1. Upload dataset file
2. Select method and format
3. Click "Run Analysis"
4. Verify run created
5. Wait for worker to process
6. Verify artifacts created
7. Verify run status = "succeeded"

### 4. Artifact Access
1. Navigate to run detail page
2. Verify artifacts list
3. Click artifact to view
4. Verify artifact preview works

### 5. ZIP Download
1. Click "Download ZIP"
2. Verify ZIP downloads
3. Verify ZIP contains artifacts

### 6. AI Interpretation
1. Click "Generate Interpretation"
2. Verify interpretation generated
3. Verify interpretation displayed

---

## 🔧 Troubleshooting

### Common Issues

#### Issue: "User workspace not found"
**Cause:** Workspace not created during signup  
**Fix:** Check `auth/callback/route.ts` logs, verify workspace creation

#### Issue: Jobs stuck in "queued"
**Cause:** Worker not running  
**Fix:** Check `fly status`, restart worker, check logs

#### Issue: Artifacts not appearing
**Cause:** Worker failed or storage issue  
**Fix:** Check worker logs, verify storage bucket permissions

#### Issue: Rate limit errors
**Cause:** Too many requests  
**Fix:** Wait for rate limit window to reset, or adjust limits

#### Issue: CSP violations
**Cause:** External resource blocked  
**Fix:** Check `next.config.mjs` CSP settings

---

## 📝 Maintenance

### Daily
- Check worker logs for errors
- Monitor queue age
- Review security events

### Weekly
- Review worker metrics
- Check database performance
- Review error rates

### Monthly
- Review and update dependencies
- Check for security updates
- Review usage patterns

---

## 🎯 Production Readiness Checklist

- [x] All migrations applied
- [x] Environment variables configured
- [x] Worker deployed and running
- [x] Health checks responding
- [x] Rate limiting working
- [x] RLS policies verified
- [x] Storage buckets configured
- [x] Monitoring set up
- [x] Rollback procedures documented
- [x] Disaster recovery plan documented

---

## 📚 Additional Resources

- **Supabase Docs:** https://supabase.com/docs
- **Vercel Docs:** https://vercel.com/docs
- **Fly.io Docs:** https://fly.io/docs
- **Worker Deployment:** `workers/python/README_DEPLOYMENT.md`
- **Migration Guide:** `supabase/MIGRATIONS_README.md`

---

**Status:** ✅ **Production Ready**
