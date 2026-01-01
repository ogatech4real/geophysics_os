# Phase 8: Production Hardening Action Plan

## Overview

Phase 8 addresses critical production readiness gaps identified in the quality audit. This phase focuses on operational hardening, not new features.

## Timeline: 4-5 weeks

---



## Priority 1: Critical Fixes (Week 1-2)

### Task 1.1: Environment Variable Validation ⚠️ CRITICAL

**Problem**: Worker crashes on startup if environment variables are missing.

**Solution**:
1. Create `workers/python/worker/config.py`:
   ```python
   """Configuration management with validation."""
   import os
   from typing import Optional
   
   def get_required_env(key: str) -> str:
       """Get required environment variable or raise clear error."""
       value = os.environ.get(key)
       if not value:
           raise RuntimeError(
               f"Required environment variable '{key}' is not set. "
               f"Please set it before starting the worker."
           )
       return value
   
   def get_optional_env(key: str, default: str) -> str:
       """Get optional environment variable with default."""
       return os.environ.get(key, default)
   
   # Centralized config
   SUPABASE_URL = get_required_env("SUPABASE_URL").rstrip("/")
   SERVICE_ROLE_KEY = get_required_env("SUPABASE_SERVICE_ROLE_KEY")
   WORKER_ID = get_optional_env("WORKER_ID", f"worker-{uuid.uuid4()}")
   ENGINE_VERSION = get_optional_env("ENGINE_VERSION", "dev")
   ```

2. Update all files to import from `config.py`:
   - `main.py`
   - `utils/storage.py`
   - All workflow files

3. Add startup validation in `main.py`:
   ```python
   def validate_environment():
       """Validate all required environment variables."""
       try:
           from .config import SUPABASE_URL, SERVICE_ROLE_KEY
           logger.info("environment_validated")
       except RuntimeError as e:
           logger.error("environment_validation_failed", error=str(e))
           raise
   ```

**Files to Modify**:
- Create: `workers/python/worker/config.py`
- Update: `workers/python/worker/main.py`
- Update: `workers/python/worker/utils/storage.py`
- Update: All workflow files (7 files)

**Testing**:
- Test worker startup with missing env vars (should fail with clear error)
- Test worker startup with all env vars (should succeed)

---

### Task 1.2: End-to-End Testing ⚠️ HIGH

**Problem**: No tests verify full workflow execution from API to artifacts.

**Solution**:
1. Create `workers/python/tests/test_e2e.py`:
   ```python
   """End-to-end workflow tests."""
   import pytest
   from worker.main import process_job
   from worker.workflows import get_workflow_handler
   
   def test_ert_qc_e2e():
       """Test full ERT QC workflow."""
       # 1. Create test dataset
       # 2. Create run via API (or simulate)
       # 3. Process job
       # 4. Verify artifacts created
       # 5. Verify artifact hashes
       pass
   ```

2. Add E2E test fixtures:
   - Mock Supabase responses
   - Test data files
   - Expected artifact outputs

**Files to Create**:
- `workers/python/tests/test_e2e.py`
- `workers/python/tests/fixtures/e2e/`

**Testing**:
- Run E2E tests in CI
- Verify all workflows can execute end-to-end

---

### Task 1.3: Verify Error Handling ✅ (Actually Complete)

**Status**: Error handling in `execute_workflow` is actually complete. No fix needed.

**Verification**: Code at lines 515-521 correctly classifies and re-raises errors.

---

## Priority 2: Operational Readiness (Week 3-4)

### Task 2.1: Rate Limiting ⚠️ MEDIUM

**Problem**: API endpoints have no rate limiting.

**Solution**:
1. Install rate limiting library: `npm install @upstash/ratelimit`
2. Create `apps/web/nextjs-app/src/lib/rate-limit.ts`:
   ```typescript
   import { Ratelimit } from "@upstash/ratelimit";
   import { Redis } from "@upstash/redis";
   
   export const ratelimit = new Ratelimit({
     redis: Redis.fromEnv(),
     limiter: Ratelimit.slidingWindow(100, "1 m"),
   });
   ```

3. Add middleware to API routes:
   ```typescript
   // In each API route
   const { success } = await ratelimit.limit(identifier);
   if (!success) {
     return NextResponse.json({ error: "Rate limit exceeded" }, { status: 429 });
   }
   ```

**Files to Create/Modify**:
- Create: `apps/web/nextjs-app/src/lib/rate-limit.ts`
- Update: All API route files

**Alternative (Simpler)**: Use Next.js middleware for basic rate limiting.

---

### Task 2.2: Worker Health Check ⚠️ MEDIUM

**Problem**: No way to monitor worker health.

**Solution**:
1. Add health check file write:
   ```python
   # In main.py
   def write_health_check():
       """Write health check file."""
       health_file = os.environ.get("HEALTH_CHECK_FILE", "/tmp/worker-health")
       with open(health_file, "w") as f:
           f.write(json.dumps({
               "status": "healthy",
               "worker_id": WORKER_ID,
               "timestamp": now_iso(),
           }))
   ```

2. Call `write_health_check()` in main loop (every heartbeat)

**Files to Modify**:
- `workers/python/worker/main.py`

**Alternative**: Add HTTP health endpoint if worker runs as web server.

---

### Task 2.3: Deployment Guide ⚠️ MEDIUM

**Problem**: No documentation for production deployment.

**Solution**:
Create `docs/deployment/PRODUCTION_DEPLOYMENT.md`:

1. **Prerequisites**
   - Supabase project setup
   - Environment variables
   - Storage buckets

2. **Database Setup**
   - Apply migrations
   - Verify RLS policies
   - Test RPC functions

3. **Worker Deployment**
   - Environment setup
   - Worker startup
   - Health monitoring

4. **Web App Deployment**
   - Next.js build
   - Environment variables
   - Vercel/other hosting

5. **Monitoring Setup**
   - Error tracking
   - Log aggregation
   - Alerting

**Files to Create**:
- `docs/deployment/PRODUCTION_DEPLOYMENT.md`
- `docs/deployment/ENVIRONMENT_SETUP.md`
- `docs/deployment/MONITORING.md`

---

## Priority 3: Optional Enhancements (Week 5)

### Task 3.1: Centralize Environment Variables (Optional)

**Problem**: Environment variables accessed in multiple places.

**Solution**: Already addressed in Task 1.1 (config.py).

---

### Task 3.2: Metrics Collection (Optional)

**Problem**: No metrics for monitoring.

**Solution**: Add metrics collection (Prometheus, DataDog, etc.).

**Files to Create**:
- `workers/python/worker/metrics.py`

---

## Implementation Order

### Week 1
1. ✅ Task 1.1: Environment variable validation
2. ✅ Task 1.2: End-to-end testing (start)

### Week 2
3. ✅ Task 1.2: End-to-end testing (complete)
4. ✅ Task 2.3: Deployment guide (start)

### Week 3
5. ✅ Task 2.1: Rate limiting
6. ✅ Task 2.2: Worker health check

### Week 4
7. ✅ Task 2.3: Deployment guide (complete)
8. ✅ Final testing and validation

### Week 5 (Optional)
9. ✅ Task 3.2: Metrics collection
10. ✅ Performance testing

---

## Success Criteria

Phase 8 is complete when:

- ✅ Worker validates environment variables at startup
- ✅ E2E tests pass for all workflows
- ✅ Rate limiting is active on API endpoints
- ✅ Worker health check is implemented
- ✅ Deployment guide is complete
- ✅ All critical issues from audit are resolved

---

## Risk Mitigation

### If Time is Limited

**Minimum Viable Production (MVP)**:
1. Environment variable validation (CRITICAL)
2. Basic rate limiting (HIGH)
3. Deployment guide (HIGH)

**Can Defer**:
- E2E tests (can test manually)
- Worker health check (can use logs)
- Metrics collection (can add later)

---

## Next Steps

1. **Review this plan** with team
2. **Prioritize tasks** based on timeline
3. **Start with Task 1.1** (environment validation)
4. **Iterate** through remaining tasks

---

## See Also

- [Production Readiness Audit](./PRODUCTION_READINESS_AUDIT.md) - Full audit details
- [Documentation Index](./INDEX.md) - All documentation

