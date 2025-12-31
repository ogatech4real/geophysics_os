# Adding a New Workflow

## Overview

This guide explains how to add a new workflow to Geophysics OS while maintaining architectural contracts.

## Step-by-Step Process

### Step 1: Define Workflow Contract

**Location**: `apps/web/nextjs-app/src/lib/workflows/registry.ts`

**Add workflow definition**:
```typescript
{
  name: "my_workflow",
  version: "0.1.0",
  description: "My workflow description",
  configSchema: z.object({
    // Define expected config schema
  }),
  expectedArtifacts: ["artifact_type_1", "artifact_type_2"],
}
```

### Step 2: Create Workflow Handler

**Location**: `workers/python/worker/workflows/my_workflow.py`

**Template**:
```python
"""My workflow handler."""

import os
import json
import hashlib
from datetime import datetime, timezone
from typing import Dict, Any
from ..contracts import WorkflowResult, WorkflowContext
from .base import create_workflow_result, create_artifact_spec

WORKER_ID = os.environ.get("WORKER_ID", "worker-unknown")

def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()

def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()

def handle_my_workflow(
    payload: Dict[str, Any],
    run_row: Dict[str, Any],
    context: WorkflowContext,
) -> WorkflowResult:
    """My workflow handler.
    
    Args:
        payload: Job payload
        run_row: Run row from database
        context: Workflow context
        
    Returns:
        WorkflowResult with artifacts
    """
    user_id = run_row["created_by"]
    run_id = run_row["id"]
    workspace_id = run_row["workspace_id"]
    
    errors = []
    artifacts = []
    
    try:
        # Your workflow logic here
        # 1. Load data
        # 2. Process
        # 3. Generate artifacts
        
        # Create artifact
        artifact_bytes = json.dumps({...}, indent=2, sort_keys=True).encode("utf-8")
        artifact_hash = sha256_bytes(artifact_bytes)
        
        artifacts.append(create_artifact_spec(
            artifact_type="my_artifact",
            bucket="artifacts",
            path=f"{user_id}/{run_id}/my_workflow/my_artifact.json",
            content=artifact_bytes,
            content_type="application/json",
            metadata={
                "content_type": "application/json",
                "bytes": len(artifact_bytes),
                "workflow_name": run_row.get("workflow_name", "my_workflow"),
                "worker_id": WORKER_ID,
                "generated_at": now_iso(),
            },
        ))
        
    except Exception as e:
        errors.append(f"Workflow failed: {e}")
        return create_workflow_result(status="failed", artifacts=artifacts, errors=errors)
    
    return create_workflow_result(
        status="succeeded" if not errors else "failed",
        artifacts=artifacts,
        errors=errors,
    )
```

### Step 3: Register Workflow

**Location**: `workers/python/worker/workflows/__init__.py`

**Add import**:
```python
from . import my_workflow
```

**Register**:
```python
_registry.register("my_workflow", my_workflow.handle_my_workflow, ["my_artifact"])
```

### Step 4: Add Tests

**Location**: `workers/python/tests/test_my_workflow.py`

**Test requirements**:
- Handler executes without errors
- Artifacts are created correctly
- Provenance metadata is complete
- Deterministic outputs (same inputs → same outputs)

### Step 5: Update Documentation

- Add workflow to user documentation
- Add to API documentation
- Update workflow registry documentation

## Rules and Constraints

### Non-Negotiables

1. **Never trust payload**: Always derive `workspace_id` and `created_by` from `run_row`
2. **Deterministic outputs**: Same inputs → identical artifact content
3. **Provenance metadata**: Include workflow/engine versions, config hash, hashes
4. **Idempotent artifacts**: Check for existing artifacts before creating
5. **Error handling**: Return structured errors, don't crash

### Artifact Requirements

- **Path prefix**: Must start with `{user_id}/`
- **Bucket**: Must be "artifacts" (or allowed bucket)
- **Content hash**: Compute `content_sha256` before upload
- **Metadata**: Include full provenance

### Engine Usage

If your workflow uses the physics engine:

```python
# Import engine
import sys
from pathlib import Path
engine_path = Path(__file__).parent.parent.parent.parent.parent / "engine" / "kernel" / "python"
sys.path.insert(0, str(engine_path))

from geophos_engine import get_forward_model
from geophos_engine.inversion import get_inversion_solver

# Use engine
model = get_forward_model("ert:ert_2d_fdm:1.0.0")
result = model.simulate(inputs, config)
```

**Rules**:
- Engine is pure (no Supabase/storage/network)
- Use versioned model identifiers
- Include engine version in provenance

## Example: Adding a New QC Workflow

### 1. Define Contract

```typescript
// apps/web/nextjs-app/src/lib/workflows/registry.ts
{
  name: "my_method_qc",
  version: "0.1.0",
  configSchema: z.object({
    dataset_id: z.string().uuid(),
    method: z.string(),
  }),
  expectedArtifacts: ["qc_summary"],
}
```

### 2. Create Handler

```python
# workers/python/worker/workflows/my_method_qc.py
def handle_my_method_qc(payload, run_row, context):
    # Use QC framework
    from ..qc import get_qc_adapter
    
    adapter = get_qc_adapter("my_method")
    qc_result = adapter.compute_metrics(canonical_data)
    
    # Create artifacts
    artifacts = [...]
    return create_workflow_result(status="succeeded", artifacts=artifacts)
```

### 3. Register

```python
# workers/python/worker/workflows/__init__.py
_registry.register("my_method_qc", my_method_qc.handle_my_method_qc, ["qc_summary"])
```

## See Also

- [Worker Architecture Contract](./worker_contract.md)
- [Supabase Operating Guide](./supabase_guide.md)
- [Architecture](./architecture.md)

