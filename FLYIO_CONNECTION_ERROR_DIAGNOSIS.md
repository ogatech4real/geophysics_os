# Fly.io Connection Error Diagnosis

**Error:** `[PM05] failed to connect to machine: gave up after 15 attempts`  
**Meaning:** The proxy can't connect to the machine, which usually means the worker is crashing or not responding.

---

## 🔍 Root Cause Analysis

This error typically means:

1. **Machine starts** → Container boots successfully
2. **Worker crashes immediately** → Before health server starts or responds
3. **Proxy can't connect** → No process listening on port 8080

**Most likely causes:**
- ❌ Missing environment variables (worker crashes on import)
- ❌ Health server fails to start
- ❌ Worker crashes after startup
- ❌ Port binding issue

---

## ✅ Step-by-Step Diagnosis

### Step 1: Check Machine Status

```bash
# Check machine status
fly status

# List all machines
fly machine list

# Check machine details
fly machine status <machine-id>
```

**Look for:**
- Machine state: `started`, `stopped`, or `destroyed`
- Health status: `passing`, `failing`, or `unknown`
- Restart count: High numbers indicate crash loops

### Step 2: Check Worker Logs (CRITICAL)

```bash
# View all logs
fly logs

# View logs with timestamps
fly logs --timestamps

# Follow logs in real-time
fly logs --tail

# Filter for errors
fly logs | grep -i "error\|failed\|exception\|traceback"
```

**What to look for:**

#### ✅ Good Signs:
```
INFO: environment_validated
INFO: health_server_started port=8080
INFO: worker_started engine_version=dev
```

#### ❌ Bad Signs:
```
ERROR: environment_validation_failed
ERROR: Required environment variable 'SUPABASE_URL' is not set
Traceback (most recent call last):
RuntimeError: ...
```

### Step 3: Check Environment Variables

```bash
# List all secrets
fly secrets list

# Verify secrets are set
fly ssh console -C "env | grep SUPABASE"
```

**Required secrets:**
- ✅ `SUPABASE_URL`
- ✅ `SUPABASE_SERVICE_ROLE_KEY`

**Optional but recommended:**
- `WORKER_VERSION` (defaults to "0.1.0")
- `ENGINE_VERSION` (defaults to "dev")
- `WORKER_ID` (auto-generated if not set)

### Step 4: Test Health Endpoint Manually

```bash
# SSH into the machine
fly ssh console

# Inside the machine, test health endpoint
curl http://localhost:8080/health

# Check if Python process is running
ps aux | grep python

# Check if port 8080 is listening
netstat -tlnp | grep 8080
# or
ss -tlnp | grep 8080
```

**Expected:**
- Health endpoint returns: `{"status":"healthy",...}`
- Python process running: `python -m worker.main`
- Port 8080 listening

### Step 5: Check Container Logs Directly

```bash
# Get machine ID
fly machine list

# Check logs for specific machine
fly machine logs <machine-id>

# Or use SSH to check logs
fly ssh console -C "cat /var/log/*.log" 2>/dev/null || echo "No log files"
```

---

## 🔧 Immediate Fix Actions

### Fix 1: Verify Secrets Are Set (Most Common Issue)

```bash
cd workers/python

# Set required secrets
fly secrets set SUPABASE_URL="https://snajxfxwhheasrixzlul.supabase.co"
fly secrets set SUPABASE_SERVICE_ROLE_KEY="eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InNuYWp4Znh3aGhlYXNyaXh6bHVsIiwicm9sZSI6InNlcnZpY2Vfcm9sZSIsImlhdCI6MTc2NzAwNDQyNywiZXhwIjoyMDgyNTgwNDI3fQ.1XD6xqoLQV8DhvnDVQiV6A3mcIdNrq_YJwYePR1sUOE"

# Verify
fly secrets list
```

### Fix 2: Restart Machine After Setting Secrets

```bash
# Restart all machines
fly machine restart --app geophysics-os-worker

# Or restart specific machine
fly machine restart <machine-id>
```

### Fix 3: Check for Import Errors

The worker validates environment variables at **import time** (when `config.py` loads). If variables are missing, it crashes immediately.

**Check logs for:**
```
RuntimeError: Required environment variable 'SUPABASE_URL' is not set
```

If you see this, secrets are not set correctly.

### Fix 4: Verify Health Server Starts

Check logs for:
```
INFO: health_server_started port=8080
```

If this is missing, the health server failed to start. Check for:
- Port binding errors
- Permission issues
- Threading errors

---

## 🐛 Common Issues & Solutions

### Issue A: Environment Variables Not Set

**Symptoms:**
- Logs show: `environment_validation_failed`
- Logs show: `Required environment variable '...' is not set`
- Worker crashes immediately

**Fix:**
```bash
fly secrets set SUPABASE_URL="..."
fly secrets set SUPABASE_SERVICE_ROLE_KEY="..."
fly machine restart
```

### Issue B: Health Server Fails to Start

**Symptoms:**
- Logs show: `health_server_start_failed`
- Port 8080 not listening
- Health checks fail

**Fix:**
- Check if port 8080 is available
- Verify `HEALTH_PORT` env var is set to "8080"
- Check for port binding errors in logs

### Issue C: Worker Crashes After Startup

**Symptoms:**
- Logs show: `worker_started` but then crashes
- Python exceptions in logs
- High restart count

**Fix:**
- Check logs for specific error
- Verify Supabase connection
- Test RPC functions in Supabase SQL editor

### Issue D: Machine Not Starting

**Symptoms:**
- Machine state: `stopped` or `destroyed`
- No logs at all
- Machine keeps restarting

**Fix:**
```bash
# Check machine status
fly machine status <machine-id>

# Restart machine
fly machine restart <machine-id>

# If still failing, destroy and recreate
fly machine destroy <machine-id>
fly deploy
```

---

## 📋 Diagnostic Checklist

Run through this checklist:

- [ ] Secrets are set (`fly secrets list`)
- [ ] Machine is in `started` state (`fly status`)
- [ ] Logs show `environment_validated`
- [ ] Logs show `health_server_started port=8080`
- [ ] Logs show `worker_started`
- [ ] Health endpoint responds (`curl http://localhost:8080/health` from inside machine)
- [ ] Port 8080 is listening (`netstat -tlnp | grep 8080`)
- [ ] Python process is running (`ps aux | grep python`)
- [ ] No crash loops (restart count is low)

---

## 🔍 Advanced Debugging

### Check Worker Process

```bash
# SSH into machine
fly ssh console

# Check if worker is running
ps aux | grep "worker.main"

# Check Python version
python --version

# Check if modules can be imported
python -c "from worker.config import SUPABASE_URL; print('OK')"
```

### Test Environment Variables

```bash
# SSH into machine
fly ssh console

# Check environment variables
env | grep SUPABASE

# Test if config loads
python -c "from worker.config import validate_environment; validate_environment(); print('OK')"
```

### Check Network Connectivity

```bash
# SSH into machine
fly ssh console

# Test Supabase connection
curl -I https://snajxfxwhheasrixzlul.supabase.co

# Test health endpoint from inside
curl http://localhost:8080/health
```

---

## 🚀 Next Steps

1. **Run diagnostics:**
   ```bash
   fly status
   fly logs --tail
   fly secrets list
   ```

2. **Set secrets if missing:**
   ```bash
   fly secrets set SUPABASE_URL="..."
   fly secrets set SUPABASE_SERVICE_ROLE_KEY="..."
   ```

3. **Restart machine:**
   ```bash
   fly machine restart
   ```

4. **Monitor logs:**
   ```bash
   fly logs --tail
   ```

5. **Verify health:**
   ```bash
   curl https://geophysics-os-worker.fly.dev/health
   ```

---

## 📝 Expected Working State

When everything works:

1. **Machine Status:**
   ```
   State: started
   Health: passing
   ```

2. **Logs:**
   ```
   INFO: environment_validated
   INFO: health_server_started port=8080
   INFO: worker_started engine_version=dev
   ```

3. **Health Endpoint:**
   ```json
   {
     "status": "healthy",
     "timestamp": "2026-01-26T...",
     "service": "geophysics-os-worker"
   }
   ```

---

**Most likely fix:** Check `fly logs` for the actual error. The connection error is a symptom - the real issue is in the worker logs.
