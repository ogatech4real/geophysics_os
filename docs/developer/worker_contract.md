# Worker Architecture Contract

## Overview

This document defines the **non-negotiable contracts** for the worker system. All workflow implementations must follow these rules.

## Job Lifecycle

### States

1. **queued**: Job is waiting to be processed
2. **running**: Job is being processed
3. **succeeded**: Job completed successfully
4. **failed**: Job failed permanently

### Transitions

```
queued → running → succeeded
queued → running → failed
```

**Rules**:
- Only `lock_next_job()` RPC can transition `queued → running`
- Worker must update status atomically
- Failed jobs are not retried automatically (see retry logic)

## Idempotency Rules

### Artifact Creation

**Rule**: Artifact creation must be idempotent.

**Implementation**:
- Compute `content_sha256` before upload
- Check for existing artifact with same `(run_id, type, path)` or `content_sha256`
- If exists, skip upload (idempotent)

**Database Constraint**:
```sql
UNIQUE(run_id, type, path)
```

### Retry Safety

**Rule**: Retrying a failed job must not create duplicate artifacts.

**Implementation**:
- Use `content_sha256` for deduplication
- Use deterministic paths
- Check existence before insert

## Artifact Invariants

### Required Fields

Every artifact insert must include:
- `workspace_id`: From run row (never from payload)
- `created_by`: From run row (never from payload)
- `run_id`: From run row
- `type`: Artifact type (e.g., "qc_summary")
- `bucket`: Storage bucket (e.g., "artifacts")
- `path`: Storage path (must start with `{user_id}/`)
- `uri`: Full URI (`supabase://{bucket}/{path}`)
- `content_sha256`: SHA-256 hash of content
- `metadata`: JSONB with provenance

### Provenance Metadata

Every artifact `metadata` should include:
- `workflow_name`: Workflow identifier
- `workflow_version`: Workflow version
- `engine_version`: Engine version (if applicable)
- `config_hash`: Configuration hash (if applicable)
- `raw_sha256`: Raw dataset hash (if applicable)
- `normalized_sha256`: Normalized dataset hash (if applicable)
- `worker_id`: Worker identifier
- `generated_at`: ISO timestamp

## Workflow Dispatch

### Registry

Workflows are registered in `workers/python/worker/workflows/__init__.py`:

```python
_registry.register("ert_qc", ert_qc.handle_ert_qc, ["qc_summary"])
```

**Format**: `(workflow_name, handler_function, required_artifacts)`

### Handler Signature

All workflow handlers must follow this signature:

```python
def handle_workflow_name(
    payload: Dict[str, Any],
    run_row: Dict[str, Any],
    context: WorkflowContext,
) -> WorkflowResult:
    """Workflow handler.
    
    Args:
        payload: Job payload (from jobs.payload)
        run_row: Run row from database (includes workspace_id, created_by, etc.)
        context: Workflow context (engine_version, etc.)
        
    Returns:
        WorkflowResult with artifacts and status
    """
    pass
```

### WorkflowResult

```python
WorkflowResult = {
    "status": "succeeded" | "failed",
    "artifacts": List[ArtifactSpec],
    "updates": Dict[str, Any],  # Optional updates to run/dataset
    "errors": List[str],  # Non-fatal errors
}
```

### Required Artifacts

**Rule**: A run is not "succeeded" unless all required artifacts exist.

**Implementation**:
- Workflow registry stores `required_artifacts` per workflow
- `main.py` checks required artifacts before marking run succeeded
- Missing required artifacts → run status remains "running" or "failed"

## Error Handling

### Error Classification

**Transient Errors** (should retry):
- Network timeouts
- 429 (rate limit)
- 503 (service unavailable)
- Storage rate limits

**Permanent Errors** (fail immediately):
- Schema validation errors
- Unsupported format
- Missing dataset
- Contract violations

### Retry Logic

**Default**: `max_attempts = 3`

**Backoff**:
- Attempt 1: No delay
- Attempt 2: 10s delay
- Attempt 3: 60s delay

**Implementation**:
- `jobs.next_run_at` timestamp for scheduling
- Exponential backoff
- Permanent errors fail immediately

## Determinism

### What Must Be Deterministic

- ✅ Forward modeling outputs
- ✅ Inversion results
- ✅ QC metrics
- ✅ Artifact content (same inputs → identical bytes)
- ✅ Hash computations

### What May Vary

- ⚠️ Timestamps (`created_at`, `started_at`, `finished_at`)
- ⚠️ Worker ID (different workers)
- ⚠️ Run ID (new runs)

### Seeding

**Rule**: Any stochastic operation must use explicit seed.

**Examples**:
- Bootstrap UQ: Requires `uq_seed` in config
- Noise generation: Requires `noise_seed` in config
- Random sampling: Requires explicit seed

## See Also

- [Supabase Operating Guide](./supabase_guide.md)
- [Adding New Workflows](./add_new_workflow.md)

