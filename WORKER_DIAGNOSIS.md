# Worker Processing Diagnosis - Complete Analysis

## 🔍 Problem Summary

**Symptoms:**
1. Runs stay in "queued" status indefinitely
2. Jobs remain in "queued" status and never progress
3. "Generate interpretation" fails: "qc_summary artifact not available yet"
4. "Download ZIP" fails: "Zip not available yet. Object not found"

**Root Cause:** The Python worker is **not running/deployed**

---

## 📊 System Architecture

### Expected Flow

```
1. User uploads dataset → Creates run → Creates job (status: "queued")
2. Python Worker (running continuously):
   - Polls database via `lock_next_job()` RPC function
   - Locks job atomically (SKIP LOCKED)
   - Executes workflow handler
   - Creates artifacts (qc_summary.json, plots, etc.)
   - Updates job status to "succeeded"
   - Updates run status to "succeeded"
3. Frontend can then:
   - Display artifacts
   - Generate interpretation (requires qc_summary)
   - Download ZIP (requires bundle/results.zip)
```

### Current State

```
1. ✅ User uploads dataset → Creates run → Creates job (status: "queued")
2. ❌ Python Worker: **NOT RUNNING**
   - Jobs remain in "queued" status
   - No artifacts are created
   - Runs never progress
3. ❌ Frontend:
   - Can't find qc_summary artifact
   - Can't find ZIP bundle
```

---

## 🔎 Detailed Diagnosis

### 1. Job Creation ✅ WORKING

**Location:** `apps/web/nextjs-app/src/app/api/runs/route.ts`

**What happens:**
- Run created with `status: "queued"`
- Job created with `status: "queued"`, `kind: "workflow"`
- Job payload contains: `{workflow_name, config}`

**Status:** ✅ Working correctly

---

### 2. Worker Polling ❌ NOT RUNNING

**Location:** `workers/python/worker/main.py`

**What should happen:**
```python
def main():
    while True:
        job = rpc_lock_next_job()  # Calls Supabase RPC function
        if job:
            process_job(job, attempt)
        time.sleep(2)
```

**What's actually happening:**
- Worker script is **not executing anywhere**
- No process is calling `lock_next_job()` RPC function
- Jobs remain locked in "queued" status

**Status:** ❌ Worker not deployed/running

---

### 3. Database RPC Function ✅ EXISTS

**Location:** `supabase/migrations/0013_retry_scheduling.sql`

**Function:** `lock_next_job(worker_id text)`

**What it does:**
- Finds next queued job
- Atomically locks it (FOR UPDATE SKIP LOCKED)
- Updates status to "running"
- Returns job with `id`, `run_id`, `payload`, `attempts`

**Status:** ✅ Function exists and should work

---

### 4. Workflow Handlers ✅ REGISTERED

**Location:** `workers/python/worker/workflows/__init__.py`

**Registered workflows:**
- `ert_qc` → `ert_qc.handle_ert_qc`
- `seismic_qc` → `qc_generic.handle_qc_generic`
- `mag_qc` → `qc_generic.handle_qc_generic`
- `gpr_qc` → `qc_generic.handle_qc_generic`
- `grav_qc` → `qc_generic.handle_qc_generic`

**Status:** ✅ Workflows are registered correctly

---

### 5. Artifact Creation ✅ IMPLEMENTED

**Location:** `workers/python/worker/main.py` → `create_artifacts_batch()`

**What should happen:**
- Worker executes workflow
- Workflow returns `WorkflowResult` with artifacts
- Artifacts uploaded to Supabase Storage: `artifacts/{user_id}/{run_id}/qc_summary/qc_summary.json`
- Artifact records created in `artifacts` table

**Status:** ✅ Code exists, but never executes (worker not running)

---

### 6. ZIP Bundle Creation ⚠️ PARTIALLY IMPLEMENTED

**Location:** `workers/python/worker/workflows/bundle_zip.py`

**What should happen:**
- Worker creates ZIP bundle of all artifacts
- Uploads to: `artifacts/{user_id}/{run_id}/bundle/results.zip`
- Creates artifact record with `type: "bundle_zip"`

**Status:** ⚠️ Code exists, but requires worker to be running

---

## 🎯 Root Cause Analysis

### Primary Issue: Worker Not Deployed

**The Python worker must be running continuously to process jobs.**

**Evidence:**
1. Jobs created successfully ✅
2. Database RPC function exists ✅
3. Workflow handlers registered ✅
4. But jobs never get locked/processed ❌

**Conclusion:** Worker process is not running anywhere.

---

## 🔧 Required Fixes

### Fix 1: Deploy Python Worker (CRITICAL)

**Options:**

#### Option A: Deploy to Cloud Platform (Recommended)

**Fly.io:**
```bash
cd workers/python
fly launch
# Set environment variables:
# - SUPABASE_URL
# - SUPABASE_SERVICE_ROLE_KEY
# - WORKER_ID (optional, auto-generated)
```

**Render:**
- Create new Web Service
- Build command: `pip install -r requirements.txt`
- Start command: `python -m worker.main`
- Set environment variables

**Railway:**
- Connect GitHub repo
- Set root directory: `workers/python`
- Set start command: `python -m worker.main`
- Add environment variables

#### Option B: Run Locally (Development)

```bash
cd workers/python
pip install -r requirements.txt
export SUPABASE_URL="https://your-project.supabase.co"
export SUPABASE_SERVICE_ROLE_KEY="your-service-role-key"
export WORKER_ID="local-dev-001"
python -m worker.main
```

#### Option C: Docker Container

Create `workers/python/Dockerfile`:
```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["python", "-m", "worker.main"]
```

---

### Fix 2: Verify Environment Variables

**Required:**
- `SUPABASE_URL` - Your Supabase project URL
- `SUPABASE_SERVICE_ROLE_KEY` - Service role key (bypasses RLS)
- `WORKER_ID` - Optional, auto-generated if not set

**Check:** Worker logs should show "environment_validated" on startup

---

### Fix 3: Verify Database Access

**Test RPC function:**
```sql
-- In Supabase SQL Editor
SELECT * FROM lock_next_job('test-worker');
```

**Expected:** Returns a queued job or empty result

---

### Fix 4: Check Workflow Mapping

**Current mapping in ProjectHubClient:**
- `ert` → `ert_qc` ✅ (registered)
- `seismic` → `seismic_qc` ✅ (registered)
- `magnetics` → `mag_qc` ✅ (registered)
- `gpr` → `gpr_qc` ✅ (registered)
- `gravity` → `gravity_qc` ❌ **NOT REGISTERED**

**Issue:** `gravity_qc` workflow is not registered!

**Fix:** Either:
1. Register `gravity_qc` → `qc_generic.handle_qc_generic`
2. Or change mapping to use `grav_qc` (which IS registered)

---

## 📋 Verification Checklist

### Before Deployment
- [ ] Worker code exists: `workers/python/worker/main.py`
- [ ] Requirements file exists: `workers/python/requirements.txt`
- [ ] Environment variables documented
- [ ] Database RPC function exists: `lock_next_job()`

### After Deployment
- [ ] Worker process is running
- [ ] Worker logs show "worker_started"
- [ ] Worker logs show "environment_validated"
- [ ] Worker can connect to Supabase (check logs)
- [ ] Worker can call `lock_next_job()` (check logs)
- [ ] Jobs get locked and processed
- [ ] Artifacts are created in storage
- [ ] Artifact records appear in database

### Test Flow
1. Create a test run
2. Check job is created with status "queued"
3. Wait 5-10 seconds
4. Check job status changed to "running" then "succeeded"
5. Check run status changed to "succeeded"
6. Check artifacts table has `qc_summary` record
7. Check storage bucket has `qc_summary.json` file

---

## 🚨 Immediate Actions Required

### 1. Deploy Worker (Priority 1)

**Choose deployment method:**
- Fly.io (recommended for simplicity)
- Render (good for quick setup)
- Railway (good for GitHub integration)
- Local development (for testing)

### 2. Fix Workflow Mapping (Priority 2)

**File:** `apps/web/nextjs-app/src/app/projects/[id]/ProjectHubClient.tsx`

**Change:**
```typescript
// Current (line 16):
return "gravity_qc";

// Should be:
return "grav_qc";  // This workflow IS registered
```

### 3. Verify Worker Environment

**Check worker logs for:**
- Environment validation success
- Database connection success
- Job polling activity
- Workflow execution
- Artifact creation

---

## 📝 Expected Behavior After Fix

### When Worker is Running:

1. **Job Processing:**
   - Job status: `queued` → `running` → `succeeded` (within seconds)
   - Run status: `queued` → `running` → `succeeded`

2. **Artifact Creation:**
   - `qc_summary` artifact appears in `artifacts` table
   - File uploaded to: `artifacts/{user_id}/{run_id}/qc_summary/qc_summary.json`

3. **Frontend Features:**
   - "Generate interpretation" works (finds qc_summary)
   - Artifacts display on run detail page
   - ZIP download works (if bundle_zip workflow runs)

---

## 🔍 Debugging Commands

### Check Job Status
```sql
-- See all queued jobs
SELECT id, run_id, status, created_at, locked_at, locked_by
FROM public.jobs
WHERE status = 'queued'
ORDER BY created_at DESC;

-- See all jobs for a run
SELECT * FROM public.jobs WHERE run_id = 'your-run-id';
```

### Check Run Status
```sql
-- See all runs
SELECT id, status, workflow_name, created_at, started_at, finished_at
FROM public.runs
ORDER BY created_at DESC;
```

### Check Artifacts
```sql
-- See all artifacts for a run
SELECT id, type, bucket, path, created_at
FROM public.artifacts
WHERE run_id = 'your-run-id';
```

### Test RPC Function
```sql
-- Manually test job locking
SELECT * FROM lock_next_job('test-worker-id');
```

---

## 📚 Additional Notes

### Worker Requirements

**Dependencies:** See `workers/python/requirements.txt`
- `supabase==2.6.0`
- `requests==2.32.3`
- Plus workflow-specific dependencies

### Worker Logging

Worker logs to stdout/stderr. Check deployment platform logs:
- Fly.io: `fly logs`
- Render: Dashboard → Logs
- Railway: Dashboard → Deployments → Logs

### Worker Scaling

- **Single worker:** Processes one job at a time
- **Multiple workers:** Can run in parallel (SKIP LOCKED prevents conflicts)
- **Recommended:** Start with 1 worker, scale if needed

---

## ✅ Summary

**Problem:** Python worker is not running, so jobs never get processed.

**Solution:** Deploy the Python worker to a cloud platform or run it locally.

**Priority:** CRITICAL - Without the worker, the entire job processing system is non-functional.

**Next Steps:**
1. Choose deployment platform
2. Deploy worker with environment variables
3. Verify worker is processing jobs
4. Fix `gravity_qc` → `grav_qc` mapping
5. Test end-to-end flow

---

## 🎯 Quick Fix Summary

1. **Deploy worker** (Fly.io/Render/Railway)
2. **Set environment variables** (SUPABASE_URL, SERVICE_ROLE_KEY)
3. **Fix workflow name** (`gravity_qc` → `grav_qc`)
4. **Verify jobs process** (check logs and database)

Once the worker is running, all issues should resolve automatically! 🚀
