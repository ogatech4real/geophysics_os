# Phase 6: New Workflows and Artifact Types

## New Workflows

### 1. `bundle_zip`
**Purpose**: Generate deterministic ZIP bundles containing all artifacts for a run.

**Input Payload**:
```json
{
  "workflow_name": "bundle_zip",
  "workflow_version": "0.1.0",
  "config": {}
}
```

**Required Artifacts**: `bundle_zip`

**Output Artifacts**:
- `bundle_zip`: ZIP archive at `artifacts/{user_id}/{run_id}/bundle/results.zip`

**ZIP Contents**:
- All artifacts for the run (organized by type)
- `README.md`: Comprehensive provenance and reproduction instructions
- `run_metadata.json`: Full run metadata

**Determinism**: ZIP entries have fixed timestamps, stable file ordering, and reproducible structure.

---

### 2. `uq_generic`
**Purpose**: Compute uncertainty quantification for inversion results.

**Input Payload**:
```json
{
  "workflow_name": "uq_generic",
  "workflow_version": "0.1.0",
  "config": {
    "uq_method": "linearized:1.0.0",
    "uq_seed": 42,
    "uq_n_samples": 100,
    "uq_confidence_level": 0.95
  }
}
```

**Required Artifacts**: `uq_summary`

**Prerequisites**: `inversion_model` artifact must exist for the run.

**Output Artifacts**:
- `uq_summary`: Uncertainty quantification summary JSON

**UQ Methods**:
- `linearized:1.0.0`: Jacobian-based covariance approximation (deterministic)
- `bootstrap:1.0.0`: Bootstrap resampling (requires explicit seed)

---

### 3. `joint_inversion`
**Purpose**: Create joint inversion plans for multi-physics workflows (placeholder).

**Input Payload**:
```json
{
  "workflow_name": "joint_inversion",
  "workflow_version": "0.1.0",
  "dataset_ids": ["uuid1", "uuid2"],
  "config": {
    "shared_geometry": {},
    "coupling_parameters": {},
    "method_configs": {}
  }
}
```

**Required Artifacts**: `joint_plan`

**Output Artifacts**:
- `joint_plan`: Joint inversion plan JSON describing coupling strategy and execution steps

**Coupling Strategies**:
- `single_method`: Only one method
- `sequential_ert_ip`: ERT then IP using ERT model
- `sequential`: Generic sequential coupling

**Limitations**: Full petrophysical coupling and simultaneous inversion not yet implemented.

---

## New Artifact Types

### 1. `bundle_zip`
**Location**: `artifacts/{user_id}/{run_id}/bundle/results.zip`

**Content**: ZIP archive containing:
- All artifacts organized by type
- `README.md` with provenance
- `run_metadata.json`

**Metadata**:
```json
{
  "content_type": "application/zip",
  "bytes": 12345,
  "artifact_count": 5,
  "workflow_name": "bundle_zip",
  "workflow_version": "0.1.0",
  "engine_version": "dev",
  "config_hash": "...",
  "worker_id": "...",
  "generated_at": "2024-..."
}
```

---

### 2. `uq_summary`
**Location**: `artifacts/{user_id}/{run_id}/uq/uq_summary.json`

**Content**: Uncertainty quantification results:
```json
{
  "parameter_uncertainties": {
    "mean": [...],
    "std": [...],
    "covariance": [...]
  },
  "prediction_uncertainties": {
    "std": [...],
    "covariance": [...]
  },
  "sensitivities": {...},
  "method": "linearized",
  "method_version": "1.0.0",
  "seed": null,
  "diagnostics": {...},
  "provenance": {...}
}
```

**Metadata**:
```json
{
  "content_type": "application/json",
  "uq_method": "linearized",
  "uq_method_version": "1.0.0",
  "workflow_name": "uq_generic",
  "worker_id": "...",
  "generated_at": "2024-..."
}
```

---

### 3. `joint_plan`
**Location**: `artifacts/{user_id}/{run_id}/joint/joint_plan.json`

**Content**: Joint inversion plan:
```json
{
  "methods": ["ert", "ip"],
  "coupling_strategy": "sequential_ert_ip",
  "shared_geometry": {},
  "coupling_parameters": {},
  "execution_plan": {
    "steps": [...],
    "order": "sequential"
  },
  "assumptions": [...],
  "limitations": [...],
  "provenance": {...}
}
```

**Metadata**:
```json
{
  "content_type": "application/json",
  "methods": ["ert", "ip"],
  "coupling_strategy": "sequential_ert_ip",
  "workflow_name": "joint_inversion",
  "worker_id": "...",
  "generated_at": "2024-..."
}
```

---

### 4. `interpretation_error`
**Location**: `artifacts/{user_id}/{run_id}/interpretation/interpretation_error.json`

**Content**: Error details for failed interpretation:
```json
{
  "type": "interpretation_error",
  "generated_at": "2024-...",
  "run_id": "...",
  "source_qc_artifact_id": "...",
  "error": {
    "type": "schema_validation_error",
    "message": "Interpretation output did not match expected schema",
    "details": [...]
  },
  "prompt_version": "1.0.0",
  "model_id": "gpt-4o-mini",
  "input_artifact_sha256": "..."
}
```

---

### 5. `interactive_plot.html` (Optional)
**Location**: `artifacts/{user_id}/{run_id}/viz/interactive_plot.html`

**Content**: Plotly HTML with embedded plot data

**Usage**: Generated optionally by workflows that want interactive visualization

---

## Updated Artifact Types

### `interpretation` (Enhanced)
**New Fields in Metadata**:
- `prompt_version`: Version of prompt template (e.g., "1.0.0")
- `model_id`: Exact model identifier (e.g., "gpt-4o-mini")
- `input_artifact_sha256`: SHA-256 hash of QC summary artifact used as input

**Enhanced Content**:
```json
{
  "type": "interpretation",
  "generated_at": "2024-...",
  "run_id": "...",
  "source_qc_artifact_id": "...",
  "interpretation": {
    "summary": "...",
    "key_findings": [...],
    "qc_flags": [...],
    "recommended_next_steps": [...]
  },
  "prompt_version": "1.0.0",
  "model_id": "gpt-4o-mini",
  "input_artifact_sha256": "...",
  "workflow_name": "...",
  "workflow_version": "...",
  "engine_version": "..."
}
```

---

## Workflow Registration

All new workflows are registered in `workers/python/worker/workflows/__init__.py`:

```python
_registry.register("bundle_zip", bundle_zip.handle_bundle_zip, ["bundle_zip"])
_registry.register("uq_generic", uq_generic.handle_uq_generic, ["uq_summary"])
_registry.register("joint_inversion", joint_inversion.handle_joint_inversion, ["joint_plan"])
```

---

## Usage Examples

### Generate ZIP Bundle
```python
# Create a run with bundle_zip workflow
payload = {
    "workflow_name": "bundle_zip",
    "workflow_version": "0.1.0",
    "config": {}
}
```

### Compute UQ for ERT Inversion
```python
# After ERT inversion completes, run UQ
payload = {
    "workflow_name": "uq_generic",
    "workflow_version": "0.1.0",
    "config": {
        "uq_method": "linearized:1.0.0",
        "uq_confidence_level": 0.95
    }
}
```

### Create Joint Inversion Plan
```python
# Plan joint ERT+IP inversion
payload = {
    "workflow_name": "joint_inversion",
    "workflow_version": "0.1.0",
    "dataset_ids": ["ert_dataset_id", "ip_dataset_id"],
    "config": {
        "shared_geometry": {
            "coordinate_system": "local",
            "grid": {...}
        },
        "coupling_parameters": {}
    }
}
```

