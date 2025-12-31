# Supabase Operating Guide

## Overview

This guide covers Supabase usage in Geophysics OS. See [SUPABASE_OPERATING_GUIDE.md](../../SUPABASE_OPERATING_GUIDE.md) for the authoritative reference.

## Key Principles

### 1. Never Trust Payload

**Rule**: Never use `workspace_id` or `created_by` from payload.

**Correct**:
```python
# Fetch from database
run_row = select_one("runs", {"id": run_id}, 
                     columns="id,workspace_id,created_by")

# Use from database
insert("artifacts", {
    "workspace_id": run_row["workspace_id"],  # ✅ From DB
    "created_by": run_row["created_by"],      # ✅ From DB
})
```

**Wrong**:
```python
# ❌ Never trust payload
insert("artifacts", {
    "workspace_id": payload.get("workspace_id"),  # ❌ Unsafe
    "created_by": payload.get("user_id"),         # ❌ Unsafe
})
```

### 2. Always Include workspace_id and created_by

**Rule**: Every insert must include both `workspace_id` and `created_by`.

**Implementation**:
- Fetch from parent record (run, project, dataset)
- Never use defaults or payload values
- Always validate before insert

### 3. Storage Path Prefix

**Rule**: All storage paths must start with `{user_id}/`.

**Format**:
```
{user_id}/{project_id}/{timestamp}-{filename}
{user_id}/{run_id}/{artifact_type}/{filename}
```

**Validation**:
- Reject paths without user prefix
- Reject paths with `..` or traversal
- Normalize paths before upload

## Buckets

### Allowed Buckets

1. **`datasets-raw`**: Raw uploaded files
2. **`datasets-norm`**: Normalized/canonical datasets
3. **`artifacts`**: Workflow outputs

**Rule**: Only these buckets are allowed. Enforce allowlist in code.

## RPC Functions

### `lock_next_job()`

**Purpose**: Atomically lock and return next queued job.

**Usage**:
```python
job = rpc_lock_next_job()
if job:
    # Process job
    # Job is locked (status = 'running')
```

**Implementation**: Uses `SKIP LOCKED` for concurrency safety.

### `current_workspace_id()`

**Purpose**: Get current workspace ID for user.

**Usage**:
```sql
SELECT current_workspace_id();
```

**Returns**: Single workspace UUID (current implementation).

## Row-Level Security (RLS)

### Policy Pattern

All tables have RLS policies enforcing:
- User can only see their own data
- Workspace isolation (if multi-tenant)

**Example**:
```sql
CREATE POLICY "Users can only see their own runs"
ON runs FOR SELECT
USING (auth.uid() = created_by);
```

### Implications

- **Worker**: Must use service role key (bypasses RLS)
- **Web App**: Uses anon key (enforced by RLS)
- **Storage**: Policies enforce user prefix

## Migrations Discipline

### Naming

Format: `{number}_{description}.sql`

Example: `0010_reproducibility_columns.sql`

### Rules

1. **Never modify existing migrations**: Create new migration
2. **Test migrations**: Apply to test database first
3. **Document changes**: Include comments
4. **Backward compatibility**: Avoid breaking changes

### Required Columns

**All tables**:
- `id`: UUID primary key
- `workspace_id`: UUID, NOT NULL
- `created_by`: UUID, NOT NULL, default auth.uid()
- `created_at`: timestamptz, default now()

## See Also

- [SUPABASE_OPERATING_GUIDE.md](../../SUPABASE_OPERATING_GUIDE.md) - Full authoritative guide
- [Architecture](./architecture.md) - System architecture

