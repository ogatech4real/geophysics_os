# Reproducibility and Scientific Integrity Guide

## Overview

Geophysics OS is designed for **complete reproducibility** of all computational workflows. This guide explains how to reproduce any run, verify results, and ensure scientific integrity.

## Reproducibility Model

Every computational run in Geophysics OS is uniquely identified by five key components:

1. **Dataset Hash** (raw + normalized)
2. **Config Hash** (workflow configuration)
3. **Workflow Version** (workflow implementation version)
4. **Engine Version** (physics engine version)
5. **Artifact Hashes** (output artifact content hashes)

### Database Fields

All reproducibility information is stored in the database:

**`runs` table**:
- `config_hash`: SHA-256 hash of deterministic config JSON
- `workflow_version`: Version of workflow handler
- `engine_version`: Version of physics engine
- `raw_sha256`: SHA-256 hash of raw dataset
- `normalized_sha256`: SHA-256 hash of normalized dataset

**`artifacts` table**:
- `content_sha256`: SHA-256 hash of artifact content
- `metadata`: JSONB containing workflow/engine versions, config hash, etc.

**`datasets` table**:
- `raw_sha256`: SHA-256 hash of raw dataset file
- `normalized_dataset_sha256`: SHA-256 hash of normalized dataset

## Step-by-Step Reproduction Procedure

### Step 1: Identify the Run

1. Navigate to the run detail page: `/runs/{run_id}`
2. Note the following from the run metadata:
   - `run_id`: Unique identifier
   - `workflow_name`: Workflow type (e.g., `ert_qc`, `ert_inversion`)
   - `config_hash`: Configuration hash
   - `workflow_version`: Workflow version
   - `engine_version`: Engine version
   - `raw_sha256`: Raw dataset hash
   - `normalized_sha256`: Normalized dataset hash

### Step 2: Retrieve Configuration and Versions

1. **Download the config**: The config is stored in the run record. You can retrieve it via:
   ```sql
   SELECT config, config_hash FROM runs WHERE id = '{run_id}';
   ```

2. **Verify workflow version**: Check that the workflow version matches:
   ```python
   # In worker code
   from worker.workflows import get_workflow_handler
   handler = get_workflow_handler(workflow_name)
   # Check version in workflow registry
   ```

3. **Verify engine version**: Check engine version:
   ```python
   # In engine code
   from geophos_engine import get_forward_model
   model = get_forward_model("ert:ert_2d_fdm:1.0.0")
   # Check model.version
   ```

### Step 3: Retrieve the Dataset

1. **Download raw dataset**: Use the `raw_uri` from the `datasets` table
2. **Verify raw hash**: Compute SHA-256 of downloaded file:
   ```bash
   sha256sum raw_dataset.csv
   ```
   Compare with `raw_sha256` from database.

3. **Download normalized dataset** (if available): Use `normalized_uri`
4. **Verify normalized hash**: Compute SHA-256:
   ```bash
   sha256sum normalized_dataset.json
   ```
   Compare with `normalized_sha256` from database.

### Step 4: Re-run the Workflow

1. **Create a new run** with identical configuration:
   ```json
   {
     "workflow_name": "ert_qc",
     "config": { /* exact same config as original run */ }
   }
   ```

2. **Ensure same versions**:
   - Same workflow version (check `workflow_version` in payload)
   - Same engine version (check `ENGINE_VERSION` environment variable)

3. **Submit the run** and wait for completion.

### Step 5: Verify Artifact Hashes

1. **Compare artifact hashes**:
   ```sql
   SELECT type, path, content_sha256 
   FROM artifacts 
   WHERE run_id = '{original_run_id}'
   ORDER BY type, path;
   ```

2. **Compare with new run**:
   ```sql
   SELECT type, path, content_sha256 
   FROM artifacts 
   WHERE run_id = '{new_run_id}'
   ORDER BY type, path;
   ```

3. **Verify match**: All `content_sha256` values should match exactly.

## Determinism Guarantees

### What is Deterministic

✅ **Fully deterministic** (same inputs → identical outputs):

- **Forward modeling**: All forward models are deterministic
- **Inversion**: Gauss-Newton inversion is deterministic (no randomness)
- **QC metrics**: All QC computations are deterministic
- **Artifact generation**: All artifact generation is deterministic
- **Hashing**: All hash computations are deterministic

### What is Seeded

🔒 **Deterministic with explicit seed** (same inputs + seed → identical outputs):

- **Bootstrap UQ**: Requires explicit `uq_seed` in config
- **Noise generation**: If noise is added, requires explicit seed
- **Random sampling**: Any random operations require explicit seed

### What May Differ

⚠️ **Floating-point tolerance** (numerical precision):

- **Floating-point operations**: May differ by ~1e-15 due to numerical precision
- **Comparison tolerance**: Artifact hashes should match exactly, but floating-point comparisons use tolerance (default: 1e-6)

### Explicit Non-Determinism

❌ **Not deterministic** (may differ between runs):

- **Timestamps**: `created_at`, `started_at`, `finished_at` (intentionally different)
- **Worker ID**: May differ if run on different worker
- **Run ID**: New run will have different `run_id`

## Checklist for Publication

### Required Artifacts

Every published run must include:

- ✅ `qc_summary.json`: QC summary with metrics and flags
- ✅ `inversion_model.json` (if inversion): Inversion results
- ✅ `inversion_history.json` (if inversion): Convergence history
- ✅ `uq_summary.json` (if UQ): Uncertainty quantification
- ✅ Plot artifacts: PNG/PDF plots as appropriate

### Required Metadata

Every artifact must include in `metadata`:

- ✅ `workflow_name`: Workflow identifier
- ✅ `workflow_version`: Workflow version
- ✅ `engine_version`: Engine version
- ✅ `config_hash`: Configuration hash
- ✅ `raw_sha256`: Raw dataset hash
- ✅ `normalized_sha256`: Normalized dataset hash
- ✅ `worker_id`: Worker identifier (for traceability)
- ✅ `generated_at`: ISO timestamp

### Validation Evidence

For publication, provide:

1. **Reproducibility test**: Re-run the workflow and verify artifact hashes match
2. **Version documentation**: Document all versions used:
   - Workflow version
   - Engine version
   - Python version
   - Key library versions (numpy, scipy, etc.)
3. **Config documentation**: Document all configuration parameters
4. **Dataset documentation**: Document dataset source, format, and processing

## Example: Reproducing an ERT QC Run

### Original Run

- **Run ID**: `abc123...`
- **Workflow**: `ert_qc`
- **Config Hash**: `def456...`
- **Workflow Version**: `0.1.0`
- **Engine Version**: `dev`
- **Raw SHA256**: `789abc...`
- **Normalized SHA256**: `012def...`

### Reproduction Steps

1. **Retrieve config**:
   ```sql
   SELECT config FROM runs WHERE id = 'abc123...';
   ```

2. **Download dataset**:
   ```bash
   # Download from raw_uri
   wget <raw_uri>
   sha256sum raw_dataset.csv  # Verify: 789abc...
   ```

3. **Create new run** with identical config:
   ```json
   POST /api/runs
   {
     "workflow_name": "ert_qc",
     "config": { /* exact config from step 1 */ }
   }
   ```

4. **Verify artifact hashes match**:
   ```sql
   -- Original run
   SELECT type, content_sha256 FROM artifacts WHERE run_id = 'abc123...';
   
   -- New run
   SELECT type, content_sha256 FROM artifacts WHERE run_id = 'xyz789...';
   
   -- Compare: all hashes should match
   ```

## Troubleshooting

### Artifact Hashes Don't Match

**Possible causes**:

1. **Config mismatch**: Config JSON may have different key ordering
   - **Solution**: Use deterministic JSON serialization (sorted keys)

2. **Version mismatch**: Different workflow or engine version
   - **Solution**: Verify `workflow_version` and `engine_version` match

3. **Dataset mismatch**: Different raw or normalized dataset
   - **Solution**: Verify `raw_sha256` and `normalized_sha256` match

4. **Floating-point differences**: Numerical precision
   - **Solution**: Use tolerance for floating-point comparisons (1e-6)

### Cannot Reproduce Run

**Check**:

1. ✅ All required fields present in run record?
2. ✅ Config hash matches?
3. ✅ Dataset hashes match?
4. ✅ Workflow and engine versions match?
5. ✅ Same Python/library versions?

## Database Schema Reference

### Reproducibility Columns

**`runs` table**:
```sql
config_hash TEXT,
workflow_version TEXT,
engine_version TEXT,
raw_sha256 TEXT,
normalized_sha256 TEXT
```

**`artifacts` table**:
```sql
content_sha256 TEXT NOT NULL,
metadata JSONB DEFAULT '{}'  -- Contains workflow/engine versions, config_hash, etc.
```

**`datasets` table**:
```sql
raw_sha256 TEXT,
normalized_dataset_sha256 TEXT
```

## Links

- [Physics Documentation](./physics/README.md) - Scientific methodology
- [Developer Guide](./developer/architecture.md) - System architecture
- [API Documentation](./api/README.md) - API reference

