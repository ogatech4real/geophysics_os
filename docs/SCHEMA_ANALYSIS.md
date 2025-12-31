# Database Schema Analysis
## Current Supabase Schema State

This document captures the **actual database schema** as it exists in Supabase, identifying what's implemented, what's missing, and what needs to be added for production readiness.

---

## ✅ Implemented Tables & Columns

### 1. `artifacts` Table

**Status:** ✅ Complete for current needs

**Columns:**
- `id` (uuid, PK)
- `run_id` (uuid, FK → runs)
- `type` (text, NOT NULL)
- `uri` (text, NOT NULL)
- `metadata` (jsonb, default '{}')
- `created_at` (timestamptz, default now())
- `workspace_id` (uuid, NOT NULL) ✅
- `created_by` (uuid, NOT NULL, default auth.uid()) ✅
- `bucket` (text, NOT NULL, default 'artifacts') ✅
- `path` (text, NOT NULL, default '') ✅
- `content_sha256` (text, NOT NULL, default '') ✅

**Analysis:**
- ✅ All required fields present
- ✅ Storage references (bucket, path) implemented
- ✅ Content hashing field exists
- ✅ Workspace and user isolation enforced
- ⚠️ `content_sha256` has default '' - should be enforced to have value

**Foreign Keys:**
- ✅ `run_id` → `runs(id)`

**Missing for Production:**
- ❌ Unique constraint on `(run_id, type)` to enforce "one artifact type per run"
- ❌ Index on `(run_id, type)` for faster lookups
- ❌ Index on `content_sha256` for deduplication

---

### 2. `datasets` Table

**Status:** ✅ Mostly complete, missing hash columns

**Columns:**
- `id` (uuid, PK)
- `workspace_id` (uuid, NOT NULL) ✅
- `created_by` (uuid, NOT NULL) ✅
- `project_id` (uuid, FK → projects)
- `method` (text, NOT NULL, default 'unknown')
- `format` (text, NOT NULL, default 'unknown')
- `raw_uri` (text, NOT NULL, default '')
- `normalized_uri` (text, NOT NULL, default '')
- `metadata` (jsonb, default '{}')
- `created_at` (timestamptz, default now())
- `raw_bucket` (text, NOT NULL, default 'datasets-raw') ✅ **NEW**
- `raw_path` (text, NOT NULL, default '') ✅ **NEW**
- `norm_bucket` (text, NOT NULL, default 'datasets-norm') ✅ **NEW**
- `norm_path` (text, NOT NULL, default '') ✅ **NEW**

**Analysis:**
- ✅ Storage bucket/path fields implemented (better than just URI)
- ✅ Workspace and user isolation
- ✅ Normalized dataset tracking
- ❌ **Missing:** `raw_dataset_sha256` - Required for reproducibility
- ❌ **Missing:** `normalized_dataset_sha256` - Required for reproducibility
- ❌ **Missing:** `updated_at` - For tracking dataset updates
- ⚠️ `normalized_uri` has default '' - should be nullable until normalized

**Foreign Keys:**
- ✅ `project_id` → `projects(id)`

**Missing for Production:**
- ❌ `raw_dataset_sha256` column
- ❌ `normalized_dataset_sha256` column
- ❌ `updated_at` column
- ❌ Index on `(project_id, method)` for filtering
- ❌ Index on `created_by` for user queries

---

### 3. `ingestions` Table

**Status:** ✅ Complete structure

**Columns:**
- `id` (uuid, PK)
- `workspace_id` (uuid, NOT NULL) ✅
- `created_by` (uuid, NOT NULL) ✅
- `dataset_id` (uuid, NOT NULL, FK → datasets)
- `status` (text, NOT NULL, default 'queued')
- `detected` (jsonb, default '{}')
- `mapping` (jsonb, default '{}')
- `created_at` (timestamptz, default now())
- `started_at` (timestamptz, nullable)
- `finished_at` (timestamptz, nullable)
- `last_error` (text, nullable)

**Analysis:**
- ✅ Complete ingestion tracking structure
- ✅ Status tracking (queued → running → succeeded/failed)
- ✅ Error tracking
- ✅ Format detection results (`detected` JSON)
- ✅ Mapping information (`mapping` JSON)

**Foreign Keys:**
- ✅ `dataset_id` → `datasets(id)` with CASCADE

**Missing for Production:**
- ❌ Index on `(dataset_id, status)` for lookup
- ❌ Index on `status` for queue polling
- ❌ `attempts` column (if retries needed)

---

### 4. `jobs` Table

**Status:** ✅ Complete

**Columns:**
- `id` (uuid, PK)
- `run_id` (uuid, FK → runs)
- `kind` (text, NOT NULL, default 'workflow')
- `status` (text, NOT NULL, default 'queued')
- `payload` (jsonb, default '{}')
- `attempts` (integer, NOT NULL, default 0) ✅
- `last_error` (text, nullable)
- `created_at` (timestamptz, default now())
- `locked_at` (timestamptz, nullable)
- `locked_by` (text, nullable)
- `workspace_id` (uuid, NOT NULL) ✅
- `created_by` (uuid, NOT NULL, default auth.uid()) ✅

**Analysis:**
- ✅ Complete job tracking
- ✅ Locking mechanism fields
- ✅ Retry tracking (`attempts`)
- ✅ Workspace and user isolation

**Foreign Keys:**
- ✅ `run_id` → `runs(id)` with CASCADE

**Missing for Production:**
- ❌ Index on `(status, created_at)` for queue polling (optimize `lock_next_job()`)
- ❌ Index on `run_id` for run queries (may already exist)

---

### 5. `projects` Table

**Status:** ✅ Complete

**Columns:**
- `id` (uuid, PK)
- `name` (text, NOT NULL)
- `description` (text, nullable)
- `created_at` (timestamptz, default now())
- `updated_at` (timestamptz, default now())
- `workspace_id` (uuid, NOT NULL) ✅
- `created_by` (uuid, NOT NULL, default auth.uid()) ✅

**Analysis:**
- ✅ Basic project structure
- ✅ Workspace and user isolation
- ✅ Auto-updating `updated_at` (via trigger)

**Missing for Production:**
- ❌ Index on `(workspace_id, created_by)` for user queries
- ❌ Index on `created_at` for sorting

---

### 6. `runs` Table

**Status:** ⚠️ Missing version columns for reproducibility

**Columns:**
- `id` (uuid, PK)
- `project_id` (uuid, FK → projects)
- `status` (text, NOT NULL, default 'queued')
- `workflow_name` (text, NOT NULL)
- `config` (jsonb, default '{}')
- `config_hash` (text, NOT NULL, default '') ⚠️ **Placeholder**
- `code_ref` (text, NOT NULL, default '')
- `created_at` (timestamptz, default now())
- `started_at` (timestamptz, nullable)
- `finished_at` (timestamptz, nullable)
- `workspace_id` (uuid, NOT NULL) ✅
- `created_by` (uuid, NOT NULL, default auth.uid()) ✅

**Analysis:**
- ✅ Basic run tracking
- ✅ Status transitions
- ✅ Config storage
- ⚠️ `config_hash` exists but is placeholder
- ❌ **Missing:** `workflow_version` - Required for reproducibility
- ❌ **Missing:** `engine_version` - Required for reproducibility
- ❌ **Missing:** `dataset_id` - Link to source dataset (if applicable)

**Foreign Keys:**
- ✅ `project_id` → `projects(id)` with CASCADE

**Missing for Production:**
- ❌ `workflow_version` column
- ❌ `engine_version` column
- ❌ `dataset_id` column (optional, for dataset-linked runs)
- ❌ Index on `(project_id, status)` for filtering
- ❌ Index on `(workflow_name, status)` for workflow queries

---

### 7. `workspace` Table

**Status:** ✅ Complete

**Columns:**
- `id` (uuid, PK)
- `name` (text, NOT NULL, default 'default-workspace')
- `created_at` (timestamptz, default now())

**Analysis:**
- ✅ Single-workspace pattern implemented
- ✅ Simple structure

---

## 🔍 Schema Gaps for Production Readiness

### Critical Missing Columns

1. **`datasets` table:**
   - ❌ `raw_dataset_sha256` (text) - Hash of raw uploaded file
   - ❌ `normalized_dataset_sha256` (text) - Hash of normalized dataset
   - ❌ `updated_at` (timestamptz) - Track dataset updates

2. **`runs` table:**
   - ❌ `workflow_version` (text) - e.g., "ert_qc@1.0.0"
   - ❌ `engine_version` (text) - Git commit or semantic version
   - ❌ `dataset_id` (uuid, FK) - Link to source dataset (optional)

### Missing Constraints

1. **`artifacts` table:**
   - ❌ Unique constraint: `(run_id, type)` - Enforce "one artifact type per run"
   - ❌ Check constraint: `content_sha256 != ''` - Ensure hashes are set

2. **`datasets` table:**
   - ❌ Check constraint: `raw_uri != '' OR raw_path != ''` - Ensure storage reference exists

### Missing Indexes

1. **Performance indexes:**
   - `artifacts(run_id, type)` - Fast artifact lookup
   - `artifacts(content_sha256)` - Deduplication lookups
   - `datasets(project_id, method)` - Filtering
   - `datasets(created_by)` - User queries
   - `jobs(status, created_at)` - Queue polling optimization
   - `runs(project_id, status)` - Project filtering
   - `runs(workflow_name, status)` - Workflow queries
   - `ingestions(dataset_id, status)` - Ingestion tracking

2. **Foreign key indexes:**
   - Most FK columns should have indexes for join performance

---

## 📋 Required Migrations

### Migration 0010: Reproducibility Columns

```sql
-- Add hash columns to datasets
ALTER TABLE public.datasets
  ADD COLUMN IF NOT EXISTS raw_dataset_sha256 text NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS normalized_dataset_sha256 text NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS updated_at timestamptz NOT NULL DEFAULT now();

-- Add version columns to runs
ALTER TABLE public.runs
  ADD COLUMN IF NOT EXISTS workflow_version text NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS engine_version text NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS dataset_id uuid REFERENCES public.datasets(id) ON DELETE SET NULL;

-- Add updated_at trigger for datasets
DROP TRIGGER IF EXISTS trg_datasets_updated ON public.datasets;
CREATE TRIGGER trg_datasets_updated
BEFORE UPDATE ON public.datasets
FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();
```

### Migration 0011: Constraints & Indexes

```sql
-- Artifact constraints
ALTER TABLE public.artifacts
  ADD CONSTRAINT artifacts_run_type_unique UNIQUE (run_id, type),
  ADD CONSTRAINT artifacts_content_hash_check CHECK (content_sha256 != '');

-- Dataset constraints
ALTER TABLE public.datasets
  ADD CONSTRAINT datasets_storage_check CHECK (raw_uri != '' OR raw_path != '');

-- Performance indexes
CREATE INDEX IF NOT EXISTS idx_artifacts_run_type ON public.artifacts(run_id, type);
CREATE INDEX IF NOT EXISTS idx_artifacts_content_sha ON public.artifacts(content_sha256);
CREATE INDEX IF NOT EXISTS idx_datasets_project_method ON public.datasets(project_id, method);
CREATE INDEX IF NOT EXISTS idx_datasets_created_by ON public.datasets(created_by);
CREATE INDEX IF NOT EXISTS idx_jobs_status_created ON public.jobs(status, created_at);
CREATE INDEX IF NOT EXISTS idx_runs_project_status ON public.runs(project_id, status);
CREATE INDEX IF NOT EXISTS idx_runs_workflow_status ON public.runs(workflow_name, status);
CREATE INDEX IF NOT EXISTS idx_ingestions_dataset_status ON public.ingestions(dataset_id, status);
```

---

## ✅ Schema Strengths

1. **Storage Management:**
   - Separate bucket/path fields (better than just URI)
   - Clear separation: `datasets-raw`, `datasets-norm`, `artifacts`

2. **Workspace Isolation:**
   - All tables have `workspace_id`
   - RLS policies enforce isolation

3. **User Isolation:**
   - All tables have `created_by`
   - Storage paths scoped to user

4. **Provenance Tracking:**
   - Timestamps on all tables
   - Status tracking on runs, jobs, ingestions
   - Metadata JSONB for extensibility

5. **Foreign Key Integrity:**
   - Proper relationships defined
   - CASCADE deletes where appropriate

---

## 🎯 Schema Completeness Score

| Table | Completeness | Missing Items |
|-------|-------------|---------------|
| `artifacts` | 90% | Unique constraint, indexes |
| `datasets` | 75% | Hash columns, updated_at, indexes |
| `ingestions` | 95% | Indexes only |
| `jobs` | 95% | Indexes only |
| `projects` | 95% | Indexes only |
| `runs` | 80% | Version columns, dataset_id, indexes |
| `workspace` | 100% | Complete |

**Overall Schema Completeness: ~88%**

**Production Readiness:**
- ✅ Structure: Excellent
- ⚠️ Reproducibility: Missing hash/version columns
- ⚠️ Performance: Missing indexes
- ⚠️ Data Integrity: Missing constraints

---

## 📝 Action Items

### Immediate (Phase 0)
1. Create migration 0010 (reproducibility columns)
2. Create migration 0011 (constraints & indexes)
3. Verify all foreign keys have indexes
4. Test migrations on development database

### Short-term (Phase 1-2)
1. Populate hash columns as data flows through system
2. Populate version columns from workflow registry
3. Enforce constraints in application code
4. Monitor index performance

### Long-term (Phase 5)
1. Add database-level constraints (if not already done)
2. Optimize indexes based on query patterns
3. Consider partitioning for large tables
4. Add database-level validation functions

---

*This schema analysis ensures the database structure supports all production requirements, including reproducibility, performance, and data integrity.*

