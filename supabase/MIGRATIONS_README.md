# Supabase Database Migrations - Master Documentation

## Overview

This document provides comprehensive documentation for all 17 database migrations in the Geophysics OS project. The database uses a **per-user workspace model** with Row Level Security (RLS) for complete data isolation.

**Current Database State:** ✅ Clean and ready for production  
**Total Migrations:** 17  
**Last Migration:** `0017_fix_workspace_mismatches.sql`

---

## Migration Summary Table

| Migration | File | Purpose | Key Changes |
|-----------|------|---------|-------------|
| 0001 | `0001_init.sql` | Initial schema | Creates core tables (projects, runs, artifacts, jobs) with basic RLS |
| 0002 | `0002_single_tenant.sql` | Single workspace model | Adds workspace_id to all tables, creates workspace table |
| 0003 | `0003_created_by_force.sql` | User ownership | Adds created_by columns, enforces user-specific RLS policies |
| 0004 | `0004_job_locking.sql` | Job queue locking | Creates `lock_next_job()` function for atomic job processing |
| 0005 | `0005_datasets.sql` | Datasets table v1 | Creates initial datasets table |
| 0006 | `0006_ingestion_jobs.sql` | Ingestion tracking | Creates ingestions table for dataset processing |
| 0007 | `0007_storage_policies.sql` | Storage buckets | Creates storage buckets and RLS policies |
| 0008 | `0008_storage_refs.sql` | Storage references | Adds bucket/path columns to artifacts |
| 0009 | `0009_datasets_table.sql` | Datasets table v2 | Enhanced datasets table with proper indexes and triggers |
| 0010 | `0010_reproducibility_columns.sql` | Reproducibility | Adds hash and version columns for scientific reproducibility |
| 0011 | `0011_constraints_and_indexes.sql` | Performance | Adds unique constraints and performance indexes |
| 0012 | `0012_idempotency_constraints.sql` | Idempotency | Adds unique constraints for idempotent operations |
| 0013 | `0013_retry_scheduling.sql` | Retry logic | Updates `lock_next_job()` to support retry scheduling |
| 0014 | `0014_per_user_workspace.sql` | Per-user workspaces | **MAJOR:** Migrates from single to per-user workspace model |
| 0015 | `0015_usage_limits.sql` | Usage tracking | Creates usage_limits table for cost containment |
| 0016 | `0016_security_events.sql` | Security audit | Creates security_events table for audit logging |
| 0017 | `0017_fix_workspace_mismatches.sql` | Data fix | Fixes workspace_id mismatches in existing data |

---

## Detailed Migration Documentation

### 0001_init.sql - Initial Schema
**Purpose:** Creates the foundational database schema

**Tables Created:**
- `projects` - User projects/workspaces
- `runs` - Workflow execution runs
- `artifacts` - Output artifacts from runs
- `jobs` - Background job queue

**Features:**
- UUID primary keys
- Foreign key relationships with CASCADE deletes
- Basic RLS enabled (permissive policies for authenticated users)
- `set_updated_at()` trigger function for projects

**RLS Policies:**
- `projects_all` - All authenticated users can read/write
- `runs_all` - All authenticated users can read/write
- `artifacts_all` - All authenticated users can read/write
- `jobs_all` - All authenticated users can read/write

---

### 0002_single_tenant.sql - Single Workspace Model
**Purpose:** Introduces workspace isolation with a single shared workspace

**Changes:**
- Creates `workspace` table with single default workspace
- Adds `workspace_id` column to: projects, runs, artifacts, jobs
- Creates `current_workspace_id()` function (returns first workspace)
- Updates all existing rows to use the default workspace
- Tightens RLS policies to require matching workspace_id

**Function:**
- `current_workspace_id()` - Returns the single workspace ID

**RLS Policy Changes:**
- Replaces permissive policies with `*_single_tenant` policies
- All operations require `workspace_id = current_workspace_id()`

---

### 0003_created_by_force.sql - User Ownership Tracking
**Purpose:** Enforces user-level ownership of all data

**Changes:**
- Adds `created_by uuid NOT NULL` to: projects, runs, artifacts, jobs
- Sets default to `auth.uid()` for all new inserts
- Creates indexes on `created_by` columns
- Updates RLS policies to require both workspace_id AND created_by match

**RLS Policy Pattern:**
```sql
using (workspace_id = current_workspace_id() AND created_by = auth.uid())
with check (workspace_id = current_workspace_id() AND created_by = auth.uid())
```

**Indexes Created:**
- `idx_projects_created_by`
- `idx_runs_created_by`
- `idx_artifacts_created_by`
- `idx_jobs_created_by`

---

### 0004_job_locking.sql - Atomic Job Locking
**Purpose:** Enables safe concurrent job processing

**Function Created:**
- `lock_next_job(worker_id text)` - Atomically locks and returns next queued job
  - Uses `FOR UPDATE SKIP LOCKED` for concurrency safety
  - Updates status to 'running', sets locked_at and locked_by
  - Increments attempts counter

**Returns:**
- `id`, `run_id`, `payload`

---

### 0005_datasets.sql - Initial Datasets Table
**Purpose:** Creates basic datasets table for uploaded geophysical data

**Table Created:**
- `datasets` with columns: id, workspace_id, created_by, project_id, method, format, raw_uri, normalized_uri, metadata, created_at

**RLS:**
- `datasets_rw` policy using workspace_id and created_by

**Note:** This was later enhanced by migration 0009.

---

### 0006_ingestion_jobs.sql - Ingestion Tracking
**Purpose:** Tracks dataset ingestion/processing jobs

**Table Created:**
- `ingestions` with columns:
  - id, workspace_id, created_by, dataset_id (FK)
  - status (queued/running/succeeded/failed)
  - detected (JSONB) - Format detection results
  - mapping (JSONB) - Column mapping information
  - created_at, started_at, finished_at, last_error

**RLS:**
- `ingestions_rw` policy using workspace_id and created_by

---

### 0007_storage_policies.sql - Storage Buckets & RLS
**Purpose:** Sets up Supabase Storage buckets and access policies

**Storage Buckets Created:**
- `datasets-raw` - Raw uploaded dataset files
- `datasets-norm` - Normalized/canonical dataset files
- `artifacts` - Run output artifacts

**Storage RLS Policies:**
- `user_prefix_read` - Users can read objects under `{auth.uid()}/...`
- `user_prefix_write` - Users can write objects under `{auth.uid()}/...`
- `user_prefix_update` - Users can update objects under `{auth.uid()}/...`
- `user_prefix_delete` - Users can delete objects under `{auth.uid()}/...`

**Security:** All buckets are private. Users can only access their own files.

---

### 0008_storage_refs.sql - Storage Reference Columns
**Purpose:** Adds storage bucket/path references to artifacts

**Changes:**
- Adds `bucket text NOT NULL DEFAULT 'artifacts'` to artifacts
- Adds `path text NOT NULL DEFAULT ''` to artifacts
- Adds `content_sha256 text NOT NULL DEFAULT ''` for content hashing
- Creates indexes: `idx_artifacts_run_type`, `idx_artifacts_content_sha`

**Purpose:** Enables direct storage access without URI parsing.

---

### 0009_datasets_table.sql - Enhanced Datasets Table
**Purpose:** Replaces/enhances the datasets table with proper structure

**Changes:**
- Recreates datasets table with proper foreign keys
- Adds `updated_at` column with trigger
- Creates comprehensive indexes:
  - `idx_datasets_project`
  - `idx_datasets_created_by`
  - `idx_datasets_method`
  - `idx_datasets_workspace`
  - `idx_datasets_created_at`
- Updates RLS policies to match other tables (own_select, own_insert, etc.)
- Adds table/column comments for documentation

**Note:** This migration is idempotent and handles the case where datasets table already exists.

---

### 0010_reproducibility_columns.sql - Scientific Reproducibility
**Purpose:** Adds columns required for publication-grade reproducibility

**Changes to `datasets`:**
- `raw_dataset_sha256 text` - SHA-256 hash of raw uploaded file
- `normalized_dataset_sha256 text` - SHA-256 hash of normalized dataset
- `updated_at timestamptz NOT NULL DEFAULT now()` - Track updates

**Changes to `runs`:**
- `workflow_version text` - Workflow version (e.g., "ert_qc@1.0.0")
- `engine_version text` - Physics engine version (git commit or semantic version)
- `dataset_id uuid REFERENCES datasets(id)` - Link to source dataset

**Triggers:**
- `trg_datasets_updated` - Updates `updated_at` on dataset changes

---

### 0011_constraints_and_indexes.sql - Performance Optimization
**Purpose:** Adds unique constraints and performance indexes

**Unique Constraints:**
- `idx_artifacts_run_type_unique` - Partial unique index: only one `qc_summary` and `normalized_dataset` per run

**Performance Indexes:**
- **Artifacts:** `idx_artifacts_run_type`, `idx_artifacts_content_sha`, `idx_artifacts_created_by`
- **Datasets:** `idx_datasets_project_method`, `idx_datasets_created_by`, `idx_datasets_workspace`
- **Jobs:** `idx_jobs_status_created`, `idx_jobs_queued` (partial), `idx_jobs_run_id`
- **Runs:** `idx_runs_project_status`, `idx_runs_workflow_status`, `idx_runs_created_by`, `idx_runs_workspace`, `idx_runs_dataset_id`
- **Ingestions:** `idx_ingestions_dataset_status`, `idx_ingestions_status` (partial), `idx_ingestions_created_by`
- **Projects:** `idx_projects_workspace_created`, `idx_projects_created_at`

---

### 0012_idempotency_constraints.sql - Idempotency & Concurrency
**Purpose:** Prevents duplicate artifacts and enables retry scheduling

**Unique Constraints:**
- `idx_artifacts_run_type_singleton` - Only one `qc_summary` or `inversion_model` per run
- `idx_artifacts_run_type_path` - Unique constraint on (run_id, type, path)

**New Columns on `jobs`:**
- `attempts integer NOT NULL DEFAULT 1` - Tracks retry attempts
- `next_run_at timestamptz` - Scheduled time for next retry

**Indexes:**
- `idx_jobs_retry` - Partial index for retry scheduling (status='queued' AND next_run_at IS NOT NULL)

---

### 0013_retry_scheduling.sql - Retry Logic Enhancement
**Purpose:** Updates job locking function to support retry scheduling

**Function Updated:**
- `lock_next_job(worker_id text)` - Now respects `next_run_at` for delayed retries
  - Prioritizes jobs without delay (next_run_at IS NULL)
  - Only processes jobs where next_run_at <= now()
  - Clears next_run_at when processing
  - Returns `attempts` in result set

**Returns:**
- `id`, `run_id`, `payload`, `attempts`

---

### 0014_per_user_workspace.sql - Per-User Workspace Model ⭐
**Purpose:** **MAJOR MIGRATION** - Migrates from single shared workspace to per-user isolation

**New Table:**
- `user_workspaces` - Maps users to their dedicated workspaces
  - `user_id uuid PRIMARY KEY REFERENCES auth.users`
  - `workspace_id uuid NOT NULL REFERENCES workspace`
  - `unique(workspace_id)` - One workspace per user

**New Function:**
- `get_user_workspace_id()` - Returns the current user's workspace ID
  - SECURITY DEFINER with safe search_path
  - Replaces `current_workspace_id()` for per-user model

**Data Migration:**
- Creates unique workspace for each existing user
- Migrates all user data to their dedicated workspace
- Updates: projects, runs, artifacts, jobs, datasets, ingestions

**Security Triggers:**
- `stamp_tenant_fields()` - SECURITY DEFINER function that stamps `created_by` and `workspace_id` on INSERT
  - Prevents client-side spoofing
  - Applied to: projects, runs, artifacts, jobs, datasets, ingestions

**Update Prevention Triggers:**
- `prevent_tenant_field_updates()` - Prevents modification of `created_by` and `workspace_id`

**RLS Policy Updates:**
- All policies updated to use `get_user_workspace_id()` instead of `current_workspace_id()`
- Pattern: `workspace_id = get_user_workspace_id() AND created_by = auth.uid()`

**Indexes:**
- Composite indexes on (workspace_id, created_by) for all tenant tables

**Note:** This migration is the foundation for public sign-up security.

---

### 0015_usage_limits.sql - Usage Tracking
**Purpose:** Tracks user usage for cost containment

**Table Created:**
- `usage_limits` with composite primary key (user_id, day)
  - `ai_requests int` - AI endpoint requests
  - `ai_tokens_used bigint` - AI tokens consumed
  - `run_creations int` - Number of runs created
  - `storage_uploads_mb bigint` - Storage usage in MB
  - `created_at`, `updated_at` timestamps

**Indexes:**
- `idx_usage_limits_user_day`
- `idx_usage_limits_day`

**RLS Policies:**
- `usage_limits_own_select` - Users can see their own usage
- `usage_limits_own_insert` - Users can initialize their usage
- `usage_limits_own_update` - Users can update their usage

**Trigger:**
- `trg_usage_limits_updated_at` - Updates `updated_at` on changes

---

### 0016_security_events.sql - Security Audit Logging
**Purpose:** Comprehensive security event tracking

**Table Created:**
- `security_events` with columns:
  - `event_type text` - Type of security event
  - `user_id uuid` - User involved (nullable)
  - `workspace_id uuid` - Workspace involved (nullable)
  - `ip_address inet` - Source IP
  - `user_agent text` - User agent string
  - `endpoint text` - API endpoint
  - `action text` - Action taken
  - `rate_limit_bucket text` - Which rate limiter triggered
  - `request_id text` - Correlation ID
  - `details jsonb` - Additional event data
  - `created_at timestamptz`

**Indexes:**
- `idx_security_events_type`
- `idx_security_events_user`
- `idx_security_events_workspace`
- `idx_security_events_created`
- `idx_security_events_action`
- `idx_security_events_request_id`

**RLS Policies:**
- `security_events_own_select` - Users can see their own security events
- Insert is restricted to service role (via API routes)

**Function:**
- `get_daily_security_digest(target_date date)` - Returns daily security event summary
  - Groups by event_type and action
  - Includes counts, unique IPs, unique users

---

### 0017_fix_workspace_mismatches.sql - Data Fix Migration
**Purpose:** Fixes workspace_id mismatches caused by using `current_workspace_id()` instead of `get_user_workspace_id()`

**Changes:**
1. **Ensures all users have workspaces** - Creates workspace for any user missing one
2. **Fixes data mismatches** - Updates all tables to use correct workspace_id:
   - projects
   - runs
   - artifacts
   - jobs
   - datasets (if exists)
   - ingestions (if exists)
3. **Verification** - Logs remaining mismatches after fix

**When to Run:**
- After deploying code that uses `get_user_workspace_id()` instead of `current_workspace_id()`
- If you notice projects not appearing for users after creation

**Note:** This is a data fix migration, not a schema change.

---

## Current Database Schema

### Core Tables

#### `projects`
- **Purpose:** User projects/workspaces for organizing work
- **Columns:** id, name, description, workspace_id, created_by, created_at, updated_at
- **RLS:** Per-user workspace isolation
- **Indexes:** workspace_id+created_by, created_at, created_by

#### `runs`
- **Purpose:** Workflow execution runs
- **Columns:** id, project_id, workspace_id, created_by, status, workflow_name, workflow_version, engine_version, config, config_hash, dataset_id, code_ref, created_at, started_at, finished_at
- **RLS:** Per-user workspace isolation
- **Indexes:** project_id+status, workflow_name+status, created_by, workspace_id, dataset_id

#### `artifacts`
- **Purpose:** Output artifacts from runs
- **Columns:** id, run_id, workspace_id, created_by, type, uri, bucket, path, content_sha256, metadata, created_at
- **RLS:** Per-user workspace isolation
- **Constraints:** Unique (run_id, type, path), Unique singleton types per run
- **Indexes:** run_id+type, content_sha256, created_by

#### `jobs`
- **Purpose:** Background job queue
- **Columns:** id, run_id, workspace_id, created_by, kind, status, payload, attempts, next_run_at, last_error, created_at, locked_at, locked_by
- **RLS:** Per-user workspace isolation
- **Indexes:** status+created_at, queued (partial), run_id, retry (partial)

#### `datasets`
- **Purpose:** Uploaded geophysical dataset metadata
- **Columns:** id, workspace_id, created_by, project_id, method, format, raw_uri, normalized_uri, raw_dataset_sha256, normalized_dataset_sha256, metadata, created_at, updated_at
- **RLS:** Per-user workspace isolation
- **Indexes:** project_id+method, created_by, workspace_id, method, created_at

#### `ingestions`
- **Purpose:** Dataset ingestion/processing jobs
- **Columns:** id, workspace_id, created_by, dataset_id, status, detected, mapping, created_at, started_at, finished_at, last_error
- **RLS:** Per-user workspace isolation
- **Indexes:** dataset_id+status, status (partial), created_by

#### `workspace`
- **Purpose:** Workspace container (one per user)
- **Columns:** id, name, created_at
- **RLS:** Read access for authenticated users

#### `user_workspaces`
- **Purpose:** Maps users to their workspaces
- **Columns:** user_id (PK), workspace_id (unique), created_at
- **RLS:** Users can only see their own mapping

#### `usage_limits`
- **Purpose:** Daily usage tracking per user
- **Columns:** user_id, day (composite PK), ai_requests, ai_tokens_used, run_creations, storage_uploads_mb, created_at, updated_at
- **RLS:** Users can see/update their own usage

#### `security_events`
- **Purpose:** Security audit log
- **Columns:** id, event_type, user_id, workspace_id, ip_address, user_agent, endpoint, action, rate_limit_bucket, request_id, details, created_at
- **RLS:** Users can see their own events

---

## Database Functions

### `get_user_workspace_id()`
- **Returns:** `uuid` - Current user's workspace ID
- **Type:** SECURITY DEFINER, STABLE
- **Purpose:** Get the workspace ID for the authenticated user
- **Security:** Safe search_path set to prevent object shadowing attacks

### `lock_next_job(worker_id text)`
- **Returns:** Table (id, run_id, payload, attempts)
- **Type:** PL/pgSQL
- **Purpose:** Atomically lock and return next queued job
- **Features:**
  - Respects `next_run_at` for retry scheduling
  - Uses `FOR UPDATE SKIP LOCKED` for concurrency
  - Prioritizes jobs without delay
  - Increments attempts counter

### `stamp_tenant_fields()`
- **Returns:** Trigger
- **Type:** SECURITY DEFINER
- **Purpose:** Automatically stamps `created_by` and `workspace_id` on INSERT
- **Security:** Prevents client-side spoofing of tenant fields
- **Applied to:** All tenant tables (projects, runs, artifacts, jobs, datasets, ingestions)

### `prevent_tenant_field_updates()`
- **Returns:** Trigger
- **Type:** PL/pgSQL
- **Purpose:** Prevents modification of `created_by` and `workspace_id`
- **Applied to:** All tenant tables

### `set_updated_at()`
- **Returns:** Trigger
- **Type:** PL/pgSQL
- **Purpose:** Updates `updated_at` timestamp on row updates
- **Applied to:** projects, datasets

### `get_daily_security_digest(target_date date)`
- **Returns:** Table (event_type, action, count, unique_ips, unique_users)
- **Type:** SQL, STABLE
- **Purpose:** Get daily security event summary

---

## Database Triggers

| Trigger | Table | Timing | Function | Purpose |
|---------|-------|--------|----------|---------|
| `trg_projects_updated` | projects | BEFORE UPDATE | `set_updated_at()` | Update timestamp |
| `trg_datasets_updated` | datasets | BEFORE UPDATE | `set_updated_at()` | Update timestamp |
| `stamp_projects_tenant_fields` | projects | BEFORE INSERT | `stamp_tenant_fields()` | Auto-stamp tenant fields |
| `stamp_runs_tenant_fields` | runs | BEFORE INSERT | `stamp_tenant_fields()` | Auto-stamp tenant fields |
| `stamp_artifacts_tenant_fields` | artifacts | BEFORE INSERT | `stamp_tenant_fields()` | Auto-stamp tenant fields |
| `stamp_jobs_tenant_fields` | jobs | BEFORE INSERT | `stamp_tenant_fields()` | Auto-stamp tenant fields |
| `stamp_datasets_tenant_fields` | datasets | BEFORE INSERT | `stamp_tenant_fields()` | Auto-stamp tenant fields |
| `stamp_ingestions_tenant_fields` | ingestions | BEFORE INSERT | `stamp_tenant_fields()` | Auto-stamp tenant fields |
| `prevent_projects_tenant_updates` | projects | BEFORE UPDATE | `prevent_tenant_field_updates()` | Prevent tenant field changes |
| `prevent_runs_tenant_updates` | runs | BEFORE UPDATE | `prevent_tenant_field_updates()` | Prevent tenant field changes |
| `prevent_artifacts_tenant_updates` | artifacts | BEFORE UPDATE | `prevent_tenant_field_updates()` | Prevent tenant field changes |
| `prevent_jobs_tenant_updates` | jobs | BEFORE UPDATE | `prevent_tenant_field_updates()` | Prevent tenant field changes |
| `prevent_datasets_tenant_updates` | datasets | BEFORE UPDATE | `prevent_tenant_field_updates()` | Prevent tenant field changes |
| `prevent_ingestions_tenant_updates` | ingestions | BEFORE UPDATE | `prevent_tenant_field_updates()` | Prevent tenant field changes |
| `trg_usage_limits_updated_at` | usage_limits | BEFORE UPDATE | `update_usage_limits_updated_at()` | Update timestamp |

---

## Storage Configuration

### Buckets
- **datasets-raw** - Private bucket for raw uploaded dataset files
- **datasets-norm** - Private bucket for normalized/canonical datasets
- **artifacts** - Private bucket for run output artifacts

### Storage RLS Policies
All storage policies enforce user prefix isolation:
- Paths must start with `{auth.uid()}/...`
- Users can only access their own files
- Policies: read, write, update, delete

---

## Row Level Security (RLS) Summary

### Policy Pattern (All Tenant Tables)
```sql
-- SELECT
using (workspace_id = get_user_workspace_id() AND created_by = auth.uid())

-- INSERT/UPDATE
with check (workspace_id = get_user_workspace_id() AND created_by = auth.uid())

-- DELETE
using (workspace_id = get_user_workspace_id() AND created_by = auth.uid())
```

### Tables with RLS Enabled
- ✅ projects
- ✅ runs
- ✅ artifacts
- ✅ jobs
- ✅ datasets
- ✅ ingestions
- ✅ workspace
- ✅ user_workspaces
- ✅ usage_limits
- ✅ security_events

---

## Applying Migrations

### Method 1: Supabase SQL Editor
1. Open Supabase Dashboard → SQL Editor
2. Copy and paste migration SQL
3. Execute (requires service role or appropriate permissions)

### Method 2: Supabase CLI
```bash
supabase db push
```

### Method 3: Manual Application
1. Connect to database via psql or Supabase SQL Editor
2. Run migrations in order (0001 through 0017)
3. Verify with diagnostic queries

### Migration Order
**CRITICAL:** Migrations must be applied in numerical order (0001 → 0017)

---

## Verification & Diagnostics

### Check Migration Status
```sql
-- Check if all tables exist
SELECT table_name 
FROM information_schema.tables 
WHERE table_schema = 'public' 
ORDER BY table_name;

-- Check RLS status
SELECT tablename, rowsecurity 
FROM pg_tables 
WHERE schemaname = 'public';
```

### Diagnostic Scripts
- `diagnostic_workspace_check.sql` - Comprehensive workspace assignment diagnostics
- `cleanup_reset_database.sql` - Clean database for fresh start

---

## Important Notes

### ⚠️ Breaking Changes
- **Migration 0014** is a major breaking change that migrates from single workspace to per-user workspaces
- Code must be updated to use `get_user_workspace_id()` instead of `current_workspace_id()`
- Migration 0017 fixes data issues caused by this transition

### 🔒 Security Considerations
- All functions use SECURITY DEFINER with safe search_path
- Tenant fields (created_by, workspace_id) are auto-stamped by triggers
- Tenant fields cannot be updated (prevented by triggers)
- Storage access is isolated per user

### 📊 Performance
- Comprehensive indexes on all foreign keys and common query patterns
- Partial indexes for hot paths (queued jobs, queued ingestions)
- Composite indexes for multi-column filters

### 🔄 Idempotency
- All migrations are idempotent (safe to run multiple times)
- Use `IF NOT EXISTS` and `ON CONFLICT` patterns
- Conditional logic for optional tables (datasets, ingestions)

---

## Current Database State

**Status:** ✅ Production Ready  
**Last Cleaned:** 2026-01-25  
**Data:** Empty (fresh start)  
**Schema:** Complete with all 17 migrations applied  
**RLS:** Fully enabled and configured  
**Storage:** Buckets created and policies configured  

---

## Support & Troubleshooting

### Common Issues

1. **Projects not visible after creation**
   - Ensure migration 0017 has been run
   - Verify code uses `get_user_workspace_id()` not `current_workspace_id()`
   - Check user has workspace in `user_workspaces` table

2. **RLS blocking queries**
   - Verify user is authenticated (`auth.uid()` is not null)
   - Check user has workspace assigned
   - Ensure policies are enabled

3. **Storage access denied**
   - Verify file path starts with `{user_id}/...`
   - Check storage bucket exists
   - Verify storage RLS policies are active

### Diagnostic Queries
See `diagnostic_workspace_check.sql` for comprehensive diagnostics.

---

## Version History

| Date | Migration | Description |
|------|-----------|------------|
| 2025-12-29 | 0001-0003 | Initial schema and user ownership |
| 2025-12-30 | 0004-0006 | Job locking, datasets, ingestions |
| 2026-01-01 | 0007-0009 | Storage setup, enhanced datasets |
| 2026-01-02 | 0010-0013 | Reproducibility, performance, retry logic |
| 2026-01-02 | 0014 | **MAJOR:** Per-user workspace migration |
| 2026-01-25 | 0015-0016 | Usage limits, security events |
| 2026-01-25 | 0017 | Workspace mismatch fix |

---

**Document Version:** 1.0  
**Last Updated:** 2026-01-25  
**Maintained By:** Geophysics OS Team
