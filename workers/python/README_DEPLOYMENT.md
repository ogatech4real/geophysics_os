# Worker Deployment Guide

> **Historical reference only.** Do not run the deployment, credential or database commands below. The current [R10C1 release preflight](../../docs/recovery/R10C1_release_preflight.md) supersedes this guide. External staging and public release are blocked pending separate security and operational clearance.


## Quick Start: Fly.io Deployment

### Prerequisites
- Fly.io CLI installed: `curl -L https://fly.io/install.sh | sh`
- Fly.io account: Sign up at https://fly.io
- Logged in: `fly auth login`

### Step 1: Initialize Fly.io App

```bash
cd workers/python
fly launch
```

**When prompted:**
- App name: `geophysics-os-worker` (or your preferred name)
- Region: Choose closest to your Supabase region
- PostgreSQL: No (we use Supabase)
- Redis: No (not needed)

This will create `fly.toml` if it doesn't exist.

### Step 2: Set Environment Variables

```bash
# Set required environment variables
fly secrets set SUPABASE_URL="https://your-project.supabase.co"
fly secrets set SUPABASE_SERVICE_ROLE_KEY="your-service-role-key"

# Optional: Set worker ID
fly secrets set WORKER_ID="worker-001"

# Optional: Set engine version
fly secrets set ENGINE_VERSION="1.0.0"
```

**Where to find these:**
- `SUPABASE_URL`: Supabase Dashboard → Project Settings → API → Project URL
- `SUPABASE_SERVICE_ROLE_KEY`: Supabase Dashboard → Project Settings → API → `service_role` `secret` key

### Step 3: Deploy

**Important:** Deploy from the **repository root** (not from `workers/python`) so the Dockerfile can access the engine code:

```bash
# From repository root
cd ../..  # If you're in workers/python, go to repo root
fly deploy --config workers/python/fly.toml --dockerfile workers/python/Dockerfile
```

Or if you're already in the repo root:
```bash
fly deploy --config workers/python/fly.toml
```

### Step 4: Verify

```bash
# Check worker logs
fly logs

# Check worker status
fly status

# SSH into worker (for debugging)
fly ssh console
```

---

## Alternative: Render Deployment

### Step 1: Create New Web Service

1. Go to Render Dashboard
2. Click "New +" → "Web Service"
3. Connect your GitHub repository
4. Set:
   - **Name:** `geophysics-os-worker`
   - **Root Directory:** `workers/python`
   - **Environment:** `Python 3`
   - **Build Command:** `pip install -r requirements.txt && pip install -r worker/requirements.txt`
   - **Start Command:** `python -m worker.main`

### Step 2: Set Environment Variables

In Render Dashboard → Environment:
- `SUPABASE_URL`
- `SUPABASE_SERVICE_ROLE_KEY`
- `WORKER_ID` (optional)
- `ENGINE_VERSION` (optional)

### Step 3: Deploy

Render will auto-deploy on git push, or click "Manual Deploy"

---

## Alternative: Railway Deployment

### Step 1: Create New Service

1. Go to Railway Dashboard
2. Click "New Project" → "Deploy from GitHub repo"
3. Select your repository
4. Set:
   - **Root Directory:** `workers/python`
   - **Start Command:** `python -m worker.main`

### Step 2: Set Environment Variables

In Railway Dashboard → Variables:
- `SUPABASE_URL`
- `SUPABASE_SERVICE_ROLE_KEY`
- `WORKER_ID` (optional)
- `ENGINE_VERSION` (optional)

### Step 3: Deploy

Railway auto-deploys on git push

---

## Local Development

### Run Locally

```bash
cd workers/python

# Install dependencies
pip install -r requirements.txt
pip install -r worker/requirements.txt

# Set environment variables
export SUPABASE_URL="https://your-project.supabase.co"
export SUPABASE_SERVICE_ROLE_KEY="your-service-role-key"
export WORKER_ID="local-dev-001"

# Run worker
python -m worker.main
```

### Verify Worker is Running

You should see logs like:
```
INFO: environment_validated
INFO: worker_started engine_version=dev
INFO: heartbeat (every 10 iterations when no jobs)
```

When a job is processed:
```
INFO: job_processing_started job_id=... run_id=...
INFO: workflow_execution_started workflow_name=ert_qc
INFO: artifact_created artifact_id=... type=qc_summary
INFO: job_processing_succeeded job_id=...
```

---

## Troubleshooting

### Worker Not Processing Jobs

1. **Check logs:**
   ```bash
   fly logs  # or Render/Railway logs
   ```

2. **Verify environment variables:**
   ```bash
   fly ssh console
   env | grep SUPABASE
   ```

3. **Test RPC function:**
   ```sql
   -- In Supabase SQL Editor
   SELECT * FROM lock_next_job('test-worker');
   ```

4. **Check job status:**
   ```sql
   SELECT id, status, created_at, locked_at, locked_by
   FROM public.jobs
   WHERE status = 'queued'
   ORDER BY created_at DESC;
   ```

### Worker Crashes on Startup

1. **Check environment variables are set:**
   - `SUPABASE_URL` must be set
   - `SUPABASE_SERVICE_ROLE_KEY` must be set

2. **Check logs for validation errors:**
   - Look for "environment_validation_failed"

3. **Verify Supabase connection:**
   - Test URL is accessible
   - Service role key is valid

### Jobs Stay Queued

1. **Worker not running:** Check `fly status` or platform dashboard
2. **RPC function issue:** Test `lock_next_job()` in SQL editor
3. **RLS blocking:** Service role key should bypass RLS
4. **Network issue:** Worker can't reach Supabase

---

## Scaling

### Single Worker (Default)
- Processes one job at a time
- Good for development and low volume

### Multiple Workers
- Run multiple instances in parallel
- `SKIP LOCKED` prevents conflicts
- Scale via Fly.io: `fly scale count 3`

---

## Monitoring

### Check Worker Health

```bash
# Fly.io
fly status
fly logs --tail

# Render
Dashboard → Logs

# Railway
Dashboard → Deployments → Logs
```

### Database Queries

```sql
-- See all queued jobs
SELECT COUNT(*) FROM public.jobs WHERE status = 'queued';

-- See jobs being processed
SELECT id, locked_by, locked_at, status
FROM public.jobs
WHERE status = 'running'
ORDER BY locked_at DESC;

-- See recent job activity
SELECT id, status, created_at, locked_at, last_error
FROM public.jobs
ORDER BY created_at DESC
LIMIT 20;
```

---

## Cost Estimates

### Fly.io
- **Shared CPU, 512MB RAM:** ~$2-5/month
- **Dedicated CPU, 1GB RAM:** ~$10-15/month

### Render
- **Free tier:** Available (with limitations)
- **Starter:** ~$7/month

### Railway
- **Hobby:** ~$5/month
- **Pro:** ~$20/month

---

## Next Steps

1. Deploy worker using one of the methods above
2. Verify jobs are processing
3. Check artifacts are being created
4. Test end-to-end flow
5. Monitor logs for any errors

Once deployed, your jobs should start processing automatically! 🚀
