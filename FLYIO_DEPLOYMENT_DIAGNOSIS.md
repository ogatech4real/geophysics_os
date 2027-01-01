# Fly.io Deployment Diagnosis & Action Plan

> **Historical reference only.** Do not run the deployment, credential or database commands below. The current [R10C1 release preflight](docs/recovery/R10C1_release_preflight.md) supersedes this guide. External staging and public release are blocked pending separate security and operational clearance.


**Date:** January 25, 2025  
**Issue:** "Proxy not finding machines to route requests" + "timeout trying to get your app"  
**Status:** Machines deploying but failing health checks

---

## 🔍 Root Cause Analysis

### Most Likely Cause: Missing Environment Variables

The worker crashes **immediately on startup** if required environment variables are not set:

1. **`config.py` validates at import time** (lines 70-74):
   ```python
   SUPABASE_URL = get_required_env("SUPABASE_URL").rstrip("/")
   SERVICE_ROLE_KEY = get_required_env("SUPABASE_SERVICE_ROLE_KEY")
   ```

2. **If variables are missing**, the worker crashes **before**:
   - Health server starts
   - Main loop starts
   - Any logs are written

3. **Result:** Fly.io sees the container start, but health checks fail because:
   - Worker process crashes immediately
   - Health server never starts
   - `/health` endpoint never responds
   - Fly.io marks machine as unhealthy

---

## ✅ Verification Checklist

### Step 1: Verify Secrets Are Set

```bash
# Check if secrets are configured
fly secrets list

# Expected output should show:
# SUPABASE_URL
# SUPABASE_SERVICE_ROLE_KEY
# (Optional: WORKER_ID, WORKER_VERSION, ENGINE_VERSION)
```

**If secrets are missing**, set them:

```bash
cd workers/python

fly secrets set SUPABASE_URL="https://snajxfxwhheasrixzlul.supabase.co"
fly secrets set SUPABASE_SERVICE_ROLE_KEY="eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InNuYWp4Znh3aGhlYXNyaXh6bHVsIiwicm9sZSI6InNlcnZpY2Vfcm9sZSIsImlhdCI6MTc2NzAwNDQyNywiZXhwIjoyMDgyNTgwNDI3fQ.1XD6xqoLQV8DhvnDVQiV6A3mcIdNrq_YJwYePR1sUOE"

# Optional but recommended:
fly secrets set WORKER_VERSION="0.1.0"
fly secrets set ENGINE_VERSION="dev"
```

### Step 2: Check Worker Logs

```bash
# View real-time logs
fly logs

# Check for errors:
fly logs | grep -i "error\|failed\|exception"
```

**Look for:**
- `environment_validation_failed` → Missing secrets
- `health_server_started` → Health server started successfully
- `worker_started` → Worker main loop started
- Any Python tracebacks → Code errors

### Step 3: Check Machine Status

```bash
# Check machine status
fly status

# Check machine health
fly machine list
```

**Expected:**
- At least 1 machine in `started` state
- Health checks passing
- No crash loops

### Step 4: Test Health Endpoint Manually

```bash
# SSH into machine
fly ssh console

# Inside the machine, test health endpoint
curl http://localhost:8080/health

# Expected response:
# {"status":"healthy","timestamp":"...","service":"geophysics-os-worker"}
```

---

## 🔧 Immediate Fix Actions

### Action 1: Set Required Secrets (CRITICAL)

```bash
cd workers/python

# Set required secrets
fly secrets set SUPABASE_URL="https://snajxfxwhheasrixzlul.supabase.co"
fly secrets set SUPABASE_SERVICE_ROLE_KEY="eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InNuYWp4Znh3aGhlYXNyaXh6bHVsIiwicm9sZSI6InNlcnZpY2Vfcm9sZSIsImlhdCI6MTc2NzAwNDQyNywiZXhwIjoyMDgyNTgwNDI3fQ.1XD6xqoLQV8DhvnDVQiV6A3mcIdNrq_YJwYePR1sUOE"
```

### Action 2: Restart Machines

```bash
# Restart all machines to pick up new secrets
fly machine restart --app geophysics-os-worker

# Or restart specific machine
fly machine restart <machine-id>
```

### Action 3: Verify Deployment

```bash
# Check status
fly status

# Watch logs
fly logs --tail

# Test health endpoint
curl https://geophysics-os-worker.fly.dev/health
```

---

## 🐛 Alternative Issues (If Secrets Are Set)

### Issue A: Health Server Port Binding Failure

**Symptoms:**
- Logs show `health_server_start_failed`
- Worker continues but health checks fail

**Fix:**
- Check if port 8080 is available
- Verify `HEALTH_PORT` env var matches `fly.toml` (should be 8080)

### Issue B: Worker Crashes After Startup

**Symptoms:**
- Logs show `worker_started` but then crashes
- Python exceptions in logs

**Fix:**
- Check logs for specific error
- Verify Supabase connection
- Test RPC functions in Supabase SQL editor

### Issue C: Fly.io Config Mismatch

**Symptoms:**
- Deployment succeeds but machines don't start
- Health checks configured incorrectly

**Fix:**
- Verify `fly.toml` matches current codebase
- Check `internal_port` matches health server port (8080)
- Verify `http_checks` path is `/health`

---

## 📋 Deployment Verification Checklist

After setting secrets and restarting:

- [ ] Secrets are set (`fly secrets list`)
- [ ] Machines are running (`fly status`)
- [ ] Health checks passing (`fly status` shows healthy)
- [ ] Logs show `environment_validated`
- [ ] Logs show `health_server_started`
- [ ] Logs show `worker_started`
- [ ] Health endpoint responds (`curl https://geophysics-os-worker.fly.dev/health`)
- [ ] No crash loops in `fly machine list`

---

## 🚀 Next Steps After Fix

1. **Monitor logs** for first few minutes:
   ```bash
   fly logs --tail
   ```

2. **Test job processing**:
   - Create a test project in the web app
   - Upload a dataset
   - Create a run
   - Verify job is processed

3. **Check metrics**:
   - Query `worker_metrics` table in Supabase
   - Verify jobs are being processed
   - Check queue age

4. **Set up monitoring**:
   - Configure alerts for queue age
   - Monitor worker uptime
   - Track job success/failure rates

---

## 📝 Notes on Fly.io File Changes

Fly.io may have modified `fly.toml` during deployment. The current version in the repo should be correct, but verify:

1. **Merge Fly.io changes** if they're different:
   - Review what Fly.io changed
   - Keep our health check configuration
   - Ensure `min_machines_running = 1`

2. **Verify deployment directory**:
   - Always deploy from `workers/python/` directory
   - Or use: `fly deploy --config workers/python/fly.toml`

---

## 🔗 Quick Reference Commands

```bash
# Set secrets
fly secrets set KEY="value"

# List secrets
fly secrets list

# View logs
fly logs --tail

# Check status
fly status

# Restart machines
fly machine restart

# SSH into machine
fly ssh console

# Test health endpoint
curl https://geophysics-os-worker.fly.dev/health
```

---

## ✅ Expected Working State

When everything is working:

1. **Machine Status:**
   ```
   Machine ID: abc123...
   State: started
   Health: passing
   ```

2. **Logs:**
   ```
   INFO: environment_validated
   INFO: health_server_started port=8080
   INFO: worker_started engine_version=dev
   INFO: heartbeat (periodic)
   ```

3. **Health Endpoint:**
   ```json
   {
     "status": "healthy",
     "timestamp": "2025-01-25T...",
     "service": "geophysics-os-worker"
   }
   ```

---

**Most likely fix:** Set the required secrets and restart machines. The worker is crashing on startup due to missing environment variables.
