# Worker Deployment Testing Checklist

> **Historical reference only.** Do not run the deployment, credential or database commands below. The current [R10C1 release preflight](docs/recovery/R10C1_release_preflight.md) supersedes this guide. External staging and public release are blocked pending separate security and operational clearance.


**Date:** January 26, 2025  
**Status:** Testing deployment after secrets configuration

---

## ✅ Quick Test Commands

Run these commands to verify the deployment:

### 1. Check Machine Status

```bash
fly status
```

**Expected:**
- App: `geophysics-os-worker`
- Status: `running` or `started`
- Health: `passing` ✅
- At least 1 machine running

### 2. Check Worker Logs

```bash
# View recent logs
fly logs

# Follow logs in real-time
fly logs --tail

# Filter for startup messages
fly logs | grep -i "environment_validated\|health_server_started\|worker_started"
```

**Expected logs:**
```
INFO: environment_validated
INFO: health_server_started port=8080
INFO: worker_started engine_version=dev
```

**If you see errors:**
- `environment_validation_failed` → Secrets not set correctly
- `health_server_start_failed` → Port binding issue
- Python tracebacks → Code errors

### 3. Test Health Endpoint

```bash
# Test from your local machine
curl https://geophysics-os-worker.fly.dev/health

# Or test from inside the machine
fly ssh console -C "curl http://localhost:8080/health"
```

**Expected response:**
```json
{
  "status": "healthy",
  "timestamp": "2026-01-26T...",
  "service": "geophysics-os-worker"
}
```

### 4. Verify Secrets Are Set

```bash
# List all secrets
fly secrets list

# Should show:
# SUPABASE_URL
# SUPABASE_SERVICE_ROLE_KEY
# (Optional: WORKER_VERSION, ENGINE_VERSION, WORKER_ID)
```

### 5. Check Machine Details

```bash
# List all machines
fly machine list

# Check specific machine status
fly machine status <machine-id>
```

**Expected:**
- State: `started`
- Health: `passing`
- Restart count: Low (0-1, not high numbers)

---

## 🔍 Detailed Verification

### Test 1: Worker Startup Sequence

Check logs for this sequence:

1. ✅ `environment_validated` - Environment variables loaded
2. ✅ `health_server_started port=8080` - Health server running
3. ✅ `worker_started engine_version=dev` - Main loop started
4. ✅ Periodic `heartbeat` messages (every 10 iterations when idle)

**If any step is missing, that's where the issue is.**

### Test 2: Health Endpoint Response

```bash
curl -v https://geophysics-os-worker.fly.dev/health
```

**Expected:**
- HTTP 200 OK
- JSON response with `status: "healthy"`
- Response time < 2 seconds

**If timeout or connection refused:**
- Worker may not be running
- Health server may not have started
- Check logs for errors

### Test 3: Worker Processing Capability

To test if the worker can process jobs:

1. **Create a test job in Supabase:**
   ```sql
   -- In Supabase SQL Editor
   INSERT INTO public.jobs (
     run_id,
     workflow_name,
     payload,
     status,
     created_at
   ) VALUES (
     '00000000-0000-0000-0000-000000000000', -- Use a real run_id
     'qc_placeholder',
     '{"test": true}'::jsonb,
     'queued',
     now()
   );
   ```

2. **Watch logs for job processing:**
   ```bash
   fly logs --tail | grep -i "job_processing"
   ```

3. **Check job status in Supabase:**
   ```sql
   SELECT id, status, locked_by, locked_at, last_error
   FROM public.jobs
   WHERE status IN ('queued', 'running', 'succeeded', 'failed')
   ORDER BY created_at DESC
   LIMIT 10;
   ```

---

## 🐛 Troubleshooting

### Issue: Health Endpoint Times Out

**Possible causes:**
1. Worker crashed on startup
2. Health server didn't start
3. Port 8080 not accessible

**Fix:**
```bash
# Check logs for errors
fly logs | grep -i "error\|failed\|exception"

# Check if worker process is running
fly ssh console -C "ps aux | grep python"

# Check if port is listening
fly ssh console -C "netstat -tlnp | grep 8080"
```

### Issue: Logs Show "environment_validation_failed"

**Cause:** Secrets not set or incorrect

**Fix:**
```bash
# Verify secrets
fly secrets list

# Set secrets if missing
fly secrets set SUPABASE_URL="https://snajxfxwhheasrixzlul.supabase.co"
fly secrets set SUPABASE_SERVICE_ROLE_KEY="your-key-here"

# Restart machine
fly machine restart
```

### Issue: Machine Keeps Restarting

**Cause:** Worker crashes immediately after startup

**Fix:**
```bash
# Check logs for crash reason
fly logs | tail -50

# Check restart count
fly machine list

# If restart count is high, check for:
# - Missing environment variables
# - Import errors
# - Port binding failures
```

### Issue: Health Checks Failing

**Cause:** Health server not responding

**Fix:**
```bash
# Check if health server started
fly logs | grep "health_server"

# Test from inside machine
fly ssh console -C "curl http://localhost:8080/health"

# If it works inside but not outside, check fly.toml service configuration
```

---

## ✅ Success Criteria

Your deployment is working if:

- [x] `fly status` shows machine in `started` state
- [x] `fly status` shows health as `passing`
- [x] Logs show `environment_validated`
- [x] Logs show `health_server_started port=8080`
- [x] Logs show `worker_started engine_version=dev`
- [x] Health endpoint responds: `curl https://geophysics-os-worker.fly.dev/health`
- [x] No crash loops (restart count is low)
- [x] Periodic heartbeat messages in logs

---

## 📊 Expected Log Output

When everything is working, you should see logs like:

```
INFO: environment_validated
INFO: health_server_started port=8080
INFO: worker_started engine_version=dev
INFO: heartbeat queue_age_seconds=0 queued_jobs_count=0 running_jobs_count=0
INFO: heartbeat queue_age_seconds=0 queued_jobs_count=0 running_jobs_count=0
...
```

When a job is processed:
```
INFO: job_processing_started job_id=... run_id=...
INFO: workflow_execution_started workflow_name=ert_qc
INFO: artifact_created artifact_id=... type=qc_summary
INFO: job_processing_succeeded job_id=...
```

---

## 🚀 Next Steps After Verification

Once deployment is verified:

1. **Monitor for a few minutes:**
   ```bash
   fly logs --tail
   ```

2. **Test end-to-end:**
   - Create a project in the web app
   - Upload a dataset
   - Create a run
   - Verify job is processed
   - Check artifacts are created

3. **Set up monitoring:**
   - Query `worker_metrics` table in Supabase
   - Set up alerts for queue age
   - Monitor job success/failure rates

---

## 📝 Quick Reference

```bash
# Status check
fly status

# View logs
fly logs --tail

# Test health
curl https://geophysics-os-worker.fly.dev/health

# List secrets
fly secrets list

# Restart machine
fly machine restart

# SSH into machine
fly ssh console
```

---

**Run these tests and share the results!** The most important checks are:
1. `fly status` - Should show healthy
2. `fly logs` - Should show startup sequence
3. Health endpoint - Should return 200 OK
