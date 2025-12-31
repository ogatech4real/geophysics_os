# Supabase in Geophysics OS — Operating Guide
## Authoritative Rules for All Development

This document defines the **non-negotiable rules** for working with Supabase in Geophysics OS. All code changes must respect these contracts.

**Status:** Authoritative reference for all Supabase operations.

---

## 1. Role of Supabase in This Platform

Supabase is the **backend substrate** for Geophysics OS. It provides:

1. **Postgres database** (system of record): projects, datasets, runs, jobs, artifacts, workspace
2. **Auth** (user identity): browser session and user ID
3. **Storage** (datasets + artifacts): raw uploads, normalized outputs, run artifacts
4. **RLS (Row Level Security)**: isolation boundaries for user/workspace data
5. **RPC functions**: concurrency-safe job locking and helper functions

**Critical Understanding:** Supabase is not a "simple DB." It is part of the platform's **governance and safety model**. Schema, RLS, and RPC contracts are **first-class** and must be treated as such.

---

## 2. Tenancy Model and Scoping Rules

### 2.1 Identity and Ownership

Every row in core tables is scoped by:

* `workspace_id` (uuid, NOT NULL)
* `created_by` (uuid, NOT NULL, default auth.uid())

**Invariant:** Any query or insert must preserve both.

**Rule:** **Never insert rows without explicit `workspace_id` and `created_by` being set correctly**, even if defaults exist.

**Example (CORRECT):**
```python
# Worker code - fetch run to get workspace_id and created_by
run_row = select_one("runs", {"id": run_id}, 
                     columns="id,workspace_id,created_by,workflow_name")

# Insert artifact with explicit scoping
insert("artifacts", {
    "workspace_id": run_row["workspace_id"],  # ✅ Explicit
    "created_by": run_row["created_by"],      # ✅ Explicit
    "run_id": run_id,
    # ... other fields
})
```

**Example (WRONG):**
```python
# ❌ Never trust payload for user_id/workspace_id
insert("artifacts", {
    "workspace_id": payload.get("workspace_id"),  # ❌ Unsafe
    "created_by": payload.get("user_id"),         # ❌ Unsafe
    # ...
})
```

### 2.2 Workspace Model

A `workspace` exists as a top-level tenant boundary. Current implementation behaves like a **single default workspace pattern** but still stores `workspace_id` everywhere.

**Cursor Guidance:**
- ✅ **DO** include `workspace_id` in all queries and inserts
- ✅ **DO** use `current_workspace_id()` RPC when needed
- ❌ **DO NOT** remove `workspace_id` columns
- ❌ **DO NOT** ignore `workspace_id` even if "single workspace"
- ✅ **DO** treat it as required for future multi-tenant correctness

---

## 3. Storage Model and Hard Rules

Supabase Storage is used with **private buckets** and **signed URLs**.

### 3.1 Buckets

Three buckets are defined:

* `datasets-raw`: Raw uploaded files
* `datasets-norm`: Normalized/canonical datasets (worker-written)
* `artifacts`: Workflow outputs (QC summaries, plots, interpretations, bundles)

**Rule:** Only these buckets are allowed. Enforce bucket allowlist in all code.

### 3.2 Path Convention

**All stored objects must be under the owner prefix:**

* Must start with `{user_id}/...`

**Examples:**
```
datasets-raw/{user_id}/{project_id}/{timestamp}-{filename}
datasets-norm/{user_id}/{project_id}/{dataset_id}/normalized.json
artifacts/{user_id}/{run_id}/{artifact_type}/{filename}
```

**Rule:** Paths must **never** contain:
- Traversal patterns: `..`, `%2e%2e`, etc.
- Absolute paths: `/root/...`
- Bucket references: `../other-bucket/...`

### 3.3 Security Constraints (Non-Negotiable)

When generating signed URLs or writing files:

1. **Validate path prefix:**
   ```python
   if not path.startswith(user_id + "/"):
       raise ValueError("Path must start with user_id prefix")
   ```

2. **Normalize paths:**
   ```python
   def normalize_path(path: str) -> str:
       # Remove traversal, double slashes, etc.
       path = path.replace("..", "")
       path = path.replace("//", "/")
       path = path.lstrip("/")
       return path
   ```

3. **Validate after URL decoding:**
   ```python
   decoded = urllib.parse.unquote(path)
   if not decoded.startswith(user_id + "/"):
       raise ValueError("Invalid path after URL decoding")
   ```

4. **Enforce bucket allowlist:**
   ```python
   ALLOWED_BUCKETS = ["datasets-raw", "datasets-norm", "artifacts"]
   if bucket not in ALLOWED_BUCKETS:
       raise ValueError(f"Bucket {bucket} not allowed")
   ```

**Do not relax these checks.** Workers run with service role; the app must enforce soft boundaries.

---

## 4. How the Web App Uses Supabase

### 4.1 Browser-Side Supabase (User Scoped)

In the Next.js app, the browser uses Supabase Auth for sessions and calls Next.js API routes for privileged operations.

**Rule:** Client components must **not** use service role keys. Only user session context.

**Example:**
```typescript
// ✅ CORRECT - Browser client
const supabase = supabaseBrowser();  // Uses anon key
const { data } = await supabase.from("projects").select("*");

// ❌ WRONG - Never expose service role in browser
const supabase = createClient(url, SERVICE_ROLE_KEY);  // ❌
```

### 4.2 API Routes (Server-Side, User Session)

Next.js API routes should:

1. **Identify user** (`auth.uid()` via session)
2. **Apply access checks** (and rely on RLS)
3. **Insert rows** with correct `workspace_id`, `created_by`
4. **Generate signed URLs** for storage uploads/downloads (short-lived, 120s default)

**Example:**
```typescript
// ✅ CORRECT - API route
export async function POST(req: Request) {
  const supabase = supabaseServer();  // Server-side client
  const { data: auth } = await supabase.auth.getUser();
  if (!auth?.user) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });

  const { data: ws } = await supabase.rpc("current_workspace_id");
  
  const { data } = await supabase.from("projects").insert({
    workspace_id: ws,           // ✅ Explicit
    created_by: auth.user.id,  // ✅ Explicit
    name: "My Project",
  });
}
```

---

## 5. How the Worker Uses Supabase

The Python worker uses **service role key** and talks to:

* `/rest/v1` (PostgREST) - Database operations
* `/rest/v1/rpc` (job locking) - RPC functions
* `/storage/v1` (artifact uploads) - Storage operations

### 5.1 Why Service Role is Dangerous

Service role **bypasses RLS**. Therefore:

* ✅ **DO** explicitly scope every operation to correct `created_by` and `workspace_id`
* ✅ **DO** fetch run row from DB to derive user_id/workspace_id
* ❌ **DO NOT** trust arbitrary paths in job payloads
* ❌ **DO NOT** use payload values for user_id/workspace_id

**Example (CORRECT):**
```python
# ✅ Fetch run from DB to get authoritative workspace_id and created_by
run_row = select_one("runs", {"id": run_id}, 
                     columns="id,workspace_id,created_by,workflow_name")

user_id = run_row["created_by"]      # ✅ From DB
workspace_id = run_row["workspace_id"]  # ✅ From DB

# ✅ Use DB-derived values for storage path
path = f"{user_id}/{run_id}/qc_summary/qc_summary.json"

# ✅ Use DB-derived values for artifact insert
insert("artifacts", {
    "workspace_id": workspace_id,  # ✅ From DB
    "created_by": user_id,         # ✅ From DB
    # ...
})
```

**Example (WRONG):**
```python
# ❌ Never trust payload
user_id = payload.get("user_id")  # ❌ Unsafe
workspace_id = payload.get("workspace_id")  # ❌ Unsafe
```

### 5.2 Job Locking Contract (Critical)

Workers must claim jobs via RPC:

* `lock_next_job(worker_id)`

This function must be treated as the **single source of truth** for concurrency control.

**Rule:** Worker must **not** implement homegrown "select queued job" logic outside the RPC, or you will introduce race conditions.

**Example (CORRECT):**
```python
# ✅ Use RPC for atomic locking
job = rpc_lock_next_job()  # Atomic: SELECT + UPDATE + LOCK
if not job:
    time.sleep(2)
    continue
```

**Example (WRONG):**
```python
# ❌ Never do this - race condition!
jobs = select("jobs", {"status": "queued"})  # ❌ Not atomic
job = jobs[0]
update("jobs", {"id": job["id"]}, {"status": "running"})  # ❌ Race condition!
```

### 5.3 Run/Job State Transitions

The worker must:

1. **Mark run `running`** when starting first job
2. **Mark job `running`** when locked (if not already)
3. **Mark job `succeeded/failed`** after execution
4. **Mark run `succeeded`** only when **required artifacts exist**
5. **Mark run `failed`** when required job fails with retries exhausted

**Rule:** **Do not mark run succeeded just because worker code ran.**

**Example (CORRECT):**
```python
# ✅ Check artifacts before marking succeeded
required_artifacts = ["qc_summary", "qc_plot"]
existing_artifacts = select("artifacts", {"run_id": run_id}, columns="type")
existing_types = [a["type"] for a in existing_artifacts]

if all(art_type in existing_types for art_type in required_artifacts):
    patch("runs", {"id": run_id}, {"status": "succeeded", "finished_at": now_iso()})
else:
    patch("runs", {"id": run_id}, {"status": "failed", "finished_at": now_iso()})
```

---

## 6. Artifact Registration Rules

Artifacts are **immutable outputs**. They must be registered in DB and stored in Storage.

### 6.1 DB Row Fields

Every artifact row must include:

* `workspace_id` (uuid, NOT NULL) - From run row
* `created_by` (uuid, NOT NULL) - From run row
* `run_id` (uuid, FK → runs)
* `type` (text, NOT NULL) - e.g., "qc_summary", "qc_plot"
* `bucket` (text, NOT NULL) - e.g., "artifacts"
* `path` (text, NOT NULL) - Must start with `{user_id}/`
* `uri` (text, NOT NULL) - `supabase://{bucket}/{path}`
* `content_sha256` (text, NOT NULL) - SHA-256 hash of content
* `metadata` (jsonb, NOT NULL) - Provenance metadata

### 6.2 Provenance Metadata (Publication-Grade)

Artifact metadata must include:

* `workflow_name` (string) - e.g., "ert_qc"
* `workflow_version` (string) - e.g., "1.0.0"
* `engine_version` (string) - Git commit or semantic version
* `config_hash` (string) - SHA-256 of canonical config JSON
* `raw_sha256` (string) - Hash of raw dataset bytes
* `normalized_sha256` (string) - Hash of normalized dataset (if applicable)
* `worker_id` (string) - Worker that generated artifact
* `generated_at` (string) - UTC ISO timestamp

**Non-Negotiable:** This is required for reproducibility and publication.

**Example:**
```python
metadata = {
    "workflow_name": run_row["workflow_name"],
    "workflow_version": "1.0.0",  # From workflow registry
    "engine_version": get_engine_version(),  # Git commit
    "config_hash": run_row["config_hash"],
    "raw_sha256": dataset_row["raw_dataset_sha256"],
    "normalized_sha256": dataset_row["normalized_dataset_sha256"],
    "worker_id": WORKER_ID,
    "generated_at": now_iso(),
    "content_type": "application/json",
    "bytes": len(content_bytes),
}
```

### 6.3 Idempotency Rule

Jobs may run multiple times. Artifact creation must be **idempotent**:

1. **Compute `content_sha256`** of artifact bytes
2. **Check if artifact already exists:**
   - By `(run_id, type, content_sha256)`, OR
   - By `(run_id, type)` if enforcing "one artifact type per run"
3. **Only insert + upload if missing**

**Example:**
```python
content_hash = sha256_bytes(artifact_bytes)

# Check for existing artifact
existing = select_one(
    "artifacts",
    {"run_id": run_id, "type": artifact_type, "content_sha256": content_hash},
    columns="id,bucket,path"
)

if existing:
    artifact_id = existing["id"]  # ✅ Reuse existing
else:
    # Upload to Storage
    storage_upload(bucket, path, artifact_bytes)
    
    # Insert artifact row
    artifact = insert("artifacts", {
        "workspace_id": workspace_id,
        "created_by": user_id,
        "run_id": run_id,
        "type": artifact_type,
        "bucket": bucket,
        "path": path,
        "uri": f"supabase://{bucket}/{path}",
        "content_sha256": content_hash,
        "metadata": metadata,
    })
    artifact_id = artifact[0]["id"]
```

**Avoid duplicates and race conditions; prefer DB uniqueness constraints where feasible.**

---

## 7. Configuration Hashing and Versioning (Required)

For each run:

* `config_hash` must be `sha256(canonical_json(config))`
* `workflow_version` must be stored (semantic version)
* `engine_version` must be stored (git commit or package version)

**Canonical JSON means:** stable key ordering, stable formatting, no nondeterministic fields.

**Example:**
```python
import json
import hashlib

def hash_config(config: dict) -> str:
    # Canonical JSON: sorted keys, no whitespace variance
    canonical = json.dumps(config, sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(canonical.encode()).hexdigest()

# Usage
config = {"method": "ert", "format": "csv", "parameters": {...}}
config_hash = hash_config(config)

# Store in run
insert("runs", {
    "config": config,
    "config_hash": config_hash,  # ✅ Deterministic
    "workflow_version": "ert_qc@1.0.0",  # ✅ From registry
    "engine_version": get_engine_version(),  # ✅ Git commit
    # ...
})
```

---

## 8. Migration Rules (How to Change Supabase)

### 8.1 Always Use Migration Files

All DB changes must be in `supabase/migrations/*.sql`, **never** "click ops" in the console.

**Rule:** Every schema change = new migration file.

### 8.2 Backward Compatible Upgrades

Prefer:

* ✅ Add nullable columns
* ✅ Backfill data
* ✅ Then enforce constraints (make NOT NULL)

Avoid:

* ❌ Dropping columns (unless truly obsolete)
* ❌ Changing column meaning silently
* ❌ Breaking existing rows

**Example (CORRECT):**
```sql
-- Migration 0010: Add reproducibility columns
-- Step 1: Add nullable columns
ALTER TABLE public.datasets
  ADD COLUMN IF NOT EXISTS raw_dataset_sha256 text,
  ADD COLUMN IF NOT EXISTS normalized_dataset_sha256 text;

-- Step 2: Backfill (if needed)
UPDATE public.datasets
SET raw_dataset_sha256 = compute_hash(raw_uri)
WHERE raw_dataset_sha256 IS NULL;

-- Step 3: Enforce constraint (in next migration)
-- ALTER TABLE public.datasets ALTER COLUMN raw_dataset_sha256 SET NOT NULL;
```

### 8.3 Indexing Discipline

You must index:

* ✅ FK columns used in joins
* ✅ Polling hot paths (`jobs` where `status = 'queued'`)
* ✅ Common filter paths (`runs` by `project_id`, `status`; `artifacts` by `run_id`, `type`)

Consider partial indexes for hot subsets:

```sql
-- Partial index for queued jobs (hot path)
CREATE INDEX idx_jobs_queued ON public.jobs(created_at)
WHERE status = 'queued';
```

---

## 9. Common Pitfalls (Avoid These)

### ❌ Pitfall 1: Treating `''` as "Unset" Instead of NULL

**Wrong:**
```python
if dataset.get("normalized_uri") == "":  # ❌ Empty string check
    # treat as unset
```

**Correct:**
```python
if not dataset.get("normalized_uri"):  # ✅ Handles both None and ""
    # treat as unset
```

### ❌ Pitfall 2: Allowing Artifacts Uniqueness Constraints That Block Multiple Plots

**Wrong:**
```sql
-- ❌ This would block multiple plots of same type
ALTER TABLE artifacts ADD CONSTRAINT unique_run_type UNIQUE (run_id, type);
```

**Correct:**
```sql
-- ✅ Allow multiple plots, but enforce one QC summary
CREATE UNIQUE INDEX idx_artifacts_run_type_unique 
ON artifacts(run_id, type) 
WHERE type IN ('qc_summary', 'normalized_dataset');  -- Only for specific types
```

### ❌ Pitfall 3: Updating Run Status to Succeeded Before Required Artifacts Exist

**Wrong:**
```python
# ❌ Mark succeeded immediately after job completes
patch("runs", {"id": run_id}, {"status": "succeeded"})  # ❌ Too early
```

**Correct:**
```python
# ✅ Check artifacts first
required = ["qc_summary"]
existing = get_artifact_types(run_id)
if all(art in existing for art in required):
    patch("runs", {"id": run_id}, {"status": "succeeded"})  # ✅ Safe
```

### ❌ Pitfall 4: Trusting Job Payload for user_id/workspace_id

**Wrong:**
```python
# ❌ Never trust payload
user_id = payload.get("user_id")  # ❌ Unsafe
```

**Correct:**
```python
# ✅ Always fetch from DB
run_row = select_one("runs", {"id": run_id}, columns="created_by,workspace_id")
user_id = run_row["created_by"]  # ✅ Safe
```

### ❌ Pitfall 5: Generating Signed URLs Without Bucket Allowlist + Path Normalization

**Wrong:**
```python
# ❌ No validation
signed_url = supabase.storage.from(bucket).createSignedUrl(path)  # ❌ Unsafe
```

**Correct:**
```python
# ✅ Validate bucket and path
ALLOWED_BUCKETS = ["datasets-raw", "datasets-norm", "artifacts"]
if bucket not in ALLOWED_BUCKETS:
    raise ValueError(f"Bucket {bucket} not allowed")

normalized_path = normalize_path(path)
if not normalized_path.startswith(user_id + "/"):
    raise ValueError("Invalid path prefix")

signed_url = supabase.storage.from(bucket).createSignedUrl(normalized_path)  # ✅ Safe
```

---

## 10. Definition of "Supabase-Correct" for This Platform

Cursor changes are acceptable only if they preserve:

1. ✅ **Tenant isolation** (`workspace_id`, `created_by`)
2. ✅ **Storage scoping** (path prefix `{user_id}/`)
3. ✅ **Deterministic reproducibility metadata chain**
4. ✅ **Concurrency safety** (RPC job locking)
5. ✅ **Idempotent artifact creation**

**Checklist for Every Change:**

- [ ] All inserts include explicit `workspace_id` and `created_by`
- [ ] Storage paths start with `{user_id}/` and are normalized
- [ ] Bucket allowlist enforced
- [ ] Artifact metadata includes full provenance
- [ ] Config hashing is deterministic
- [ ] Job locking uses RPC, not direct SELECT
- [ ] Run status only set to succeeded when artifacts exist
- [ ] Idempotency checks before artifact creation

---

## 11. Quick Reference: Supabase Operations

### 11.1 Web App (Next.js API Routes)

```typescript
// ✅ Get user from session
const supabase = supabaseServer();
const { data: auth } = await supabase.auth.getUser();
if (!auth?.user) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });

// ✅ Get workspace
const { data: ws } = await supabase.rpc("current_workspace_id");

// ✅ Insert with scoping
await supabase.from("projects").insert({
  workspace_id: ws,
  created_by: auth.user.id,
  name: "My Project",
});

// ✅ Generate signed URL
const { data } = await supabase.storage
  .from("artifacts")
  .createSignedUrl(path, 120);  // 120s expiry
```

### 11.2 Worker (Python)

```python
# ✅ Lock job via RPC
job = rpc_lock_next_job()

# ✅ Fetch run for scoping
run_row = select_one("runs", {"id": run_id}, 
                     columns="id,workspace_id,created_by,workflow_name")

# ✅ Upload to Storage
storage_upload(bucket="artifacts", 
               path=f"{run_row['created_by']}/{run_id}/qc_summary.json",
               content=bytes)

# ✅ Insert artifact with scoping
insert("artifacts", {
    "workspace_id": run_row["workspace_id"],
    "created_by": run_row["created_by"],
    "run_id": run_id,
    "type": "qc_summary",
    "bucket": "artifacts",
    "path": f"{run_row['created_by']}/{run_id}/qc_summary.json",
    "uri": f"supabase://artifacts/{run_row['created_by']}/{run_id}/qc_summary.json",
    "content_sha256": content_hash,
    "metadata": metadata,
})
```

---

## 12. Testing Supabase Operations

### 12.1 Test Checklist

When testing Supabase operations, verify:

- [ ] Tenant isolation works (user A cannot see user B's data)
- [ ] Storage paths are correctly scoped
- [ ] Artifact metadata is complete
- [ ] Idempotency prevents duplicates
- [ ] Job locking prevents race conditions
- [ ] Config hashing is deterministic
- [ ] Run status transitions are correct

### 12.2 Common Test Scenarios

1. **Multi-user isolation:** Create data as user A, verify user B cannot access
2. **Storage path validation:** Try invalid paths, verify rejection
3. **Artifact deduplication:** Run same job twice, verify no duplicate artifacts
4. **Job locking:** Run multiple workers, verify no job conflicts
5. **Reproducibility:** Run same config twice, verify identical hashes

---

*This guide is authoritative. All Supabase operations must follow these rules.*

**Last Updated:** Based on current schema and architecture requirements

