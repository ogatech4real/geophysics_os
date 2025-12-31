# Geophysics OS - Architecture Alignment & Production Readiness

## Purpose

This document captures the **complete architectural understanding** of Geophysics OS, including critical design decisions, contracts, and production-readiness requirements that must be understood before implementing upgrades.

**Status:** Logical alignment document - no code changes yet.

---

## 🏗️ Four-Layer Architecture (Corrected)

### Previous Understanding: Three-Tier System
- Control Plane (Web App)
- Data & Compute Plane (Workers)
- Physics Engine

### **Corrected Understanding: Four-Layer System**

#### 1. **Control Plane** (User & Orchestration Layer)
- Next.js web application
- API routes for CRUD operations
- User interface and workflow orchestration

#### 2. **Data & Compute Plane** (Execution Layer)
- Python workers
- Job processing and workflow execution
- Artifact generation

#### 3. **Physics Engine** (Scientific Kernel)
- Forward models
- Inversion solvers
- Uncertainty quantification

#### 4. **Governance & Contracts Layer** ⚠️ **CRITICAL - Previously Underemphasized**
- **Supabase RPC functions** (e.g., `lock_next_job()`) - concurrency contracts
- **Row-Level Security (RLS) policies** - access control boundaries
- **Storage policies** - data access governance
- **Database constraints** - data integrity contracts
- **Workflow contracts** - execution semantics

**Key Insight:** The governance layer is not "just persistence" - it's **core platform mechanics** that ensure correctness, security, and concurrency control. All implementations must respect these contracts.

---

## 🏢 Workspace/Tenant Model - Design Decision

### Current State
- **Single-workspace abstraction** (pseudo-multi-tenant pattern)
- `current_workspace_id()` RPC function returns single workspace
- All tables have `workspace_id` column
- RLS policies enforce workspace isolation

### Critical Implications

**For Implementation:**
1. **Every database operation** must include `workspace_id` constraint
2. **Every storage path** should be workspace-aware (currently user-scoped, but workspace could be added)
3. **Every API filter** must respect workspace boundaries
4. **Worker operations** must scope to workspace

**Future Multi-Tenant Considerations:**
- If real multi-tenant support is planned, workspace_id must become a **hard constraint everywhere**
- Storage paths may need: `{workspace_id}/{user_id}/...` instead of just `{user_id}/...`
- API routes must filter by workspace
- Workers must be workspace-aware

**Action Required:**
- Document workspace model explicitly in all new code
- Avoid single-tenant assumptions
- Make workspace_id explicit in all queries and operations

---

## 📋 Workflow Registry - Contract Definition

### Current State (Informal)
- Workflow names are **conventions**, not contracts
- Examples: `ert_qc`, `ert_ip_placeholder`, `seismic_qc`
- No canonical registry
- No payload schema validation
- No artifact output contracts

### Required: Formal Workflow Contract

**Workflow Manifest Structure:**
```typescript
interface WorkflowManifest {
  name: string;                    // Canonical workflow name
  version: string;                 // Semantic version
  description: string;
  inputSchema: z.ZodTypeAny;       // Expected payload schema
  outputArtifacts: string[];        // Required artifact types
  optionalArtifacts?: string[];     // Optional artifact types
  engineVersion?: string;           // Required engine version
  dependencies?: string[];          // Other workflows/plugins required
}
```

**Canonical Workflow Names (To Be Defined):**
- `ert_qc` - ERT/IP Quality Control
- `ert_inversion` - ERT/IP Inversion
- `seismic_qc` - Seismic Quality Control
- `seismic_inversion` - Seismic Inversion
- etc.

**Payload Schema Per Workflow:**
- Each workflow must define its expected `config` JSON schema
- Validation must occur before job creation
- Invalid configs should be rejected with clear errors

**Artifact Output Contract:**
- Each workflow must declare what artifacts it produces
- Artifact types must be standardized
- Missing required artifacts = workflow failure

**Action Required:**
1. Create `workflows/manifest.ts` with canonical registry
2. Define payload schemas for each workflow
3. Validate configs at run creation time
4. Enforce artifact output contracts in workers

---

## 🔐 Reproducibility & Provenance - Publication Grade

### Current State (Insufficient)
- `config_hash`: `"placeholder-hash"` ⚠️
- No dataset hashing
- No engine version tracking
- No artifact content hashing (partial - SHA-256 exists but not in provenance chain)

### Required: Complete Reproducibility Chain

**Reproducibility Tuple (Minimal for Publication):**

1. **Raw Dataset Hash**
   - `raw_dataset_sha256` - Hash of uploaded file
   - Stored in `datasets` table
   - Computed on upload

2. **Normalized Dataset Hash**
   - `normalized_dataset_sha256` - Hash of canonical/normalized dataset
   - Stored in `datasets` table
   - Computed by worker after normalization

3. **Workflow Version**
   - `workflow_name@version` - e.g., `ert_qc@1.2.0`
   - Stored in `runs` table
   - From workflow manifest

4. **Engine Version**
   - `engine_version` - Git commit hash or semantic version
   - Stored in `runs` table
   - From physics engine package

5. **Config Hash**
   - `config_hash` - Deterministic hash of canonical JSON config
   - **Must be deterministic** (sorted keys, no whitespace variance)
   - Algorithm: SHA-256 of canonical JSON string
   - Stored in `runs` table

6. **Artifact Hashes**
   - `content_sha256` - Already exists in artifacts table ✅
   - Must be computed for all artifacts
   - Links artifacts to exact content

**Implementation Requirements:**

```typescript
// Config hashing function
function hashConfig(config: object): string {
  const canonical = JSON.stringify(config, Object.keys(config).sort());
  return sha256(canonical);
}

// Run creation must include:
{
  config_hash: hashConfig(config),
  workflow_name: "ert_qc@1.0.0",  // Versioned
  engine_version: getEngineVersion(),  // From package
  // ... other fields
}
```

**Database Schema Updates Needed:**
- `runs.config_hash` - Already exists, needs real implementation
- `runs.engine_version` - Add column
- `runs.workflow_version` - Extract from workflow_name or add separate column
- `datasets.raw_dataset_sha256` - Add column
- `datasets.normalized_dataset_sha256` - Add column

**Action Required:**
1. Implement deterministic config hashing
2. Add dataset hash columns
3. Track engine version in runs
4. Ensure all artifacts have content_sha256
5. Document reproducibility chain in README

---

## 🔄 Worker Idempotency & Retry Semantics

### Current State (Incomplete)
- Content hashing exists (SHA-256) ✅
- Idempotency check exists (checks for existing artifact with same hash) ✅
- But: No strict dedupe policy
- But: No retry budget or exponential backoff

### Required: Robust Retry & Idempotency

**Idempotency Requirements:**

1. **Artifact Deduplication**
   - Check `content_sha256` before creating artifact
   - If exists, reuse existing artifact ID
   - Don't re-upload to Storage if content matches

2. **Run State Deduplication**
   - If run with same `config_hash` + `workflow_name` + `dataset_id` exists and succeeded, consider reusing
   - Or: Always create new run but link to existing artifacts

3. **Job Retry Logic**
   - Current: `attempts` counter exists
   - Need: **Retry budget** (max attempts)
   - Need: **Exponential backoff** between retries
   - Need: **Dead letter queue** for permanently failed jobs

**Retry Semantics:**

```python
MAX_ATTEMPTS = 3
BASE_DELAY_SECONDS = 5

def should_retry(job):
    if job.attempts >= MAX_ATTEMPTS:
        return False  # Move to dead letter queue
    return True

def retry_delay(attempts):
    return BASE_DELAY_SECONDS * (2 ** (attempts - 1))  # Exponential backoff
```

**Action Required:**
1. Implement retry budget in worker
2. Add exponential backoff
3. Create dead letter queue table or status
4. Strengthen artifact deduplication logic
5. Document idempotency guarantees

---

## 📦 ZIP Bundle Contract

### Current State (Incomplete)
- Endpoint exists: `/api/runs/download-zip`
- Expects ZIP at: `{user_id}/{run_id}/bundle/results.zip`
- **But:** Worker doesn't generate ZIP
- **But:** No artifact naming contract
- **Result:** Dead feature or broken endpoint

### Required: Clear Contract

**Option 1: Worker Generates ZIP (Recommended)**
- Worker creates ZIP bundle after all artifacts are generated
- ZIP includes all artifacts for the run
- Worker uploads ZIP to Storage: `artifacts/{user_id}/{run_id}/bundle/results.zip`
- Worker creates artifact record:
  - `type`: `"bundle"`
  - `uri`: `supabase://artifacts/{user_id}/{run_id}/bundle/results.zip`
- API endpoint signs URL for this artifact

**Option 2: Remove/Feature-Flag Endpoint**
- Remove endpoint until ZIP generation is implemented
- Or: Add feature flag to disable endpoint

**ZIP Contents Contract:**
- All artifacts for the run
- Run metadata JSON
- Config JSON
- README with reproducibility info

**Action Required:**
1. **Choose approach:** Implement ZIP generation OR remove endpoint
2. If implementing: Add ZIP generation to worker
3. Register ZIP as artifact type `"bundle"`
4. Update endpoint to use artifact-based signing
5. Document ZIP contents contract

---

## 🔒 Storage Security Hardening

### Current State (Basic)
- Path prefix validation (must start with user ID) ✅
- RLS policies enforce user prefix ✅

### Required: Additional Hardening

**Security Edge Cases to Address:**

1. **Path Traversal Protection**
   ```typescript
   // Normalize paths to prevent traversal
   function normalizePath(path: string): string {
     // Remove .., ., double slashes
     return path
       .replace(/\.\./g, '')
       .replace(/\/+/g, '/')
       .replace(/^\/|\/$/g, '');
   }
   ```

2. **URL Decoding Bypass Prevention**
   ```typescript
   // Validate after URL decoding
   const decoded = decodeURIComponent(path);
   if (!decoded.startsWith(userId + '/')) {
     throw new Error('Invalid path prefix');
   }
   ```

3. **Bucket Allowlist Enforcement**
   ```typescript
   const ALLOWED_BUCKETS = ['datasets-raw', 'datasets-norm', 'artifacts'];
   
   function validateBucket(bucket: string): void {
     if (!ALLOWED_BUCKETS.includes(bucket)) {
       throw new Error('Bucket not allowed');
     }
   }
   ```

**Action Required:**
1. Add path normalization to all storage operations
2. Validate paths after URL decoding
3. Enforce bucket allowlist in signing endpoints
4. Add security tests for edge cases

---

## 🤖 AI Interpretation Versioning

### Current State (Incomplete)
- Model: `gpt-4o-mini` (hardcoded)
- Output schema: Informal JSON structure
- No prompt versioning
- No model version tracking
- No schema validation

### Required: Versioned & Validated

**Versioning Requirements:**

1. **Prompt Version**
   - Store prompt template version in interpretation artifact
   - Allows prompt evolution without breaking existing interpretations

2. **Model Version**
   - Store model name + version in artifact metadata
   - Example: `"model": "gpt-4o-mini", "model_version": "2024-01-01"`

3. **Output Schema Validation**
   ```typescript
   const InterpretationSchema = z.object({
     summary: z.string(),
     key_findings: z.array(z.string()),
     qc_flags: z.array(z.string()),
     recommended_next_steps: z.array(z.string()),
   });
   
   // Validate before storing
   const validated = InterpretationSchema.parse(llmResponse);
   ```

4. **Metadata Persistence**
   ```typescript
   {
     type: "interpretation",
     metadata: {
       prompt_version: "1.0.0",
       model: "gpt-4o-mini",
       model_version: "2024-01-01",
       source_qc_artifact_id: qc.id,
       generated_at: new Date().toISOString(),
     }
   }
   ```

**Action Required:**
1. Add prompt versioning
2. Track model version in metadata
3. Implement schema validation for interpretation output
4. Document interpretation schema contract

---

## 📚 Physics Page - Documentation Strategy

### Current State (Placeholder)
- Static page with bullet points
- No equations
- No detailed methodology

### Required: Documentation-as-Product

**Content Requirements:**

1. **Forward Modeling**
   - ERT/IP: Governing equations (Poisson's equation, apparent resistivity)
   - Seismic: Wave equations, travel time calculations
   - Magnetics/Gravity: Potential field equations
   - Boundary conditions and discretization methods
   - Numerical stability considerations

2. **Inverse Problems**
   - Objective function definitions
   - Regularization methods (Tikhonov, smoothness, etc.)
   - Linearization and Jacobian computation
   - Iterative solver algorithms
   - Model resolution and sensitivity analysis

3. **Quality Control**
   - Outlier detection methods
   - Instrument drift checks
   - Geometry validation
   - Reciprocity tests (for ERT)
   - Misfit diagnostics
   - Acceptance criteria

4. **Uncertainty & Provenance**
   - Uncertainty propagation methods
   - Confidence interval calculations
   - Reproducibility chain documentation
   - Run configuration hashing explanation

**Implementation Approach:**
- Markdown-based content with LaTeX equations
- Or: React components with math rendering (KaTeX/MathJax)
- Version-controlled documentation
- Link to implementation code

**Action Required:**
1. Define documentation structure
2. Add equations for each method
3. Link to implementation
4. Make it publication-ready

---

## 🎯 Production Readiness Checklist

### 🔴 CRITICAL BUGS (Must Fix Immediately)

- [ ] **Fix workspace_id KeyError** - Add to SELECT in main.py line 113
- [ ] **Fix time semantics** - Replace `"now()"` strings with ISO timestamps
- [ ] **Integrate importer.py** - Add workflow dispatch to call `run_ingestion()`
- [ ] **Create workflow dispatch** - Route workflows to appropriate handlers
- [ ] **Define importer contract** - Input/output schemas and side-effect ownership
- [ ] **Enforce artifact invariants** - One artifact type per run, prevent duplicates

### Critical Path Items (Must Have)

- [ ] **Workflow Registry** - Formal manifest with schemas
- [ ] **Config Hashing** - Deterministic SHA-256 implementation
- [ ] **Dataset Hashing** - Raw + normalized SHA-256
- [ ] **Engine Versioning** - Track in runs
- [ ] **Worker Retry Logic** - Budget + exponential backoff
- [ ] **Storage Security** - Path normalization + bucket allowlist
- [ ] **ZIP Bundle** - Implement OR remove endpoint
- [ ] **AI Versioning** - Prompt + model version tracking
- [ ] **Schema Validation** - Interpretation output validation

### High Priority (Should Have)

- [ ] **Artifact Deduplication** - Strict idempotency
- [ ] **Dead Letter Queue** - Failed job handling
- [ ] **Physics Documentation** - Equations and methods
- [ ] **Workspace Model** - Explicit documentation
- [ ] **Reproducibility Chain** - Complete documentation

### Medium Priority (Nice to Have)

- [ ] **Multi-tenant Support** - If planned
- [ ] **Monitoring/Observability** - Metrics and logging
- [ ] **Error Recovery** - Advanced retry strategies
- [ ] **Performance Optimization** - Query optimization, caching

---

## 📝 Implementation Priorities

### Phase 0: Critical Bug Fixes (Immediate)
1. **Fix workspace_id KeyError** - Add to SELECT columns in main.py
2. **Fix time semantics** - Use ISO timestamps instead of `"now()"` strings
3. **Create workflow dispatch** - Route workflows to handlers
4. **Integrate importer.py** - Call `run_ingestion()` from workflow handlers
5. **Define importer contract** - Input/output schemas
6. **Enforce artifact invariants** - Prevent duplicate artifact types

### Phase 1: Contracts & Governance (Foundation)
1. Define workflow manifest contract
2. Implement config hashing
3. Add dataset hashing
4. Harden storage security
5. Document workspace model

### Phase 2: Worker Robustness
1. Implement retry budget + backoff
2. Strengthen idempotency
3. Add dead letter queue
4. Implement ZIP bundle generation

### Phase 3: Versioning & Validation
1. Add AI interpretation versioning
2. Implement schema validation
3. Track engine versions
4. Document reproducibility chain

### Phase 4: Documentation
1. Expand physics page with equations
2. Document all contracts
3. Create reproducibility guide
4. Publish methodology documentation

---

## 🔗 Key Contracts Summary

### Workflow Contract
- **Name**: Canonical workflow identifier
- **Version**: Semantic version
- **Input Schema**: Zod schema for config validation
- **Output Artifacts**: Required artifact types

### Reproducibility Contract
- **Raw Dataset Hash**: SHA-256 of uploaded file
- **Normalized Dataset Hash**: SHA-256 of canonical data
- **Config Hash**: SHA-256 of canonical JSON config
- **Workflow Version**: `workflow_name@version`
- **Engine Version**: Git commit or semantic version
- **Artifact Hashes**: SHA-256 of all artifacts

### Storage Security Contract
- **Path Prefix**: Must start with `{user_id}/`
- **Path Normalization**: No traversal, no double slashes
- **Bucket Allowlist**: Only known buckets
- **URL Decoding**: Validate after decoding

### Worker Contract
- **Idempotency**: Content-based deduplication
- **Retry Budget**: Max 3 attempts
- **Backoff**: Exponential (5s, 10s, 20s)
- **Dead Letter**: Permanent failures after budget

### AI Interpretation Contract
- **Prompt Version**: Tracked in metadata
- **Model Version**: Tracked in metadata
- **Output Schema**: Validated before storage
- **Metadata**: Complete provenance chain

---

## ⚠️ CRITICAL STRUCTURAL GAPS (Code-Level Issues)

### Gap 1: `importer.py` is Not Integrated ⚠️ **CRITICAL**

**Problem:**
- `importer.run_ingestion()` is **never called** in `main.py`
- Worker creates placeholder QC artifact directly
- No execution boundary between orchestration and ingestion logic

**Current State:**
```python
# main.py line 119-120
# ---- DO WORK (placeholder QC artifact) ----
qc = create_qc_summary(payload)  # Direct call, no importer
```

**Expected State:**
```python
# Should be:
workflow_name = run_row["workflow_name"]
if workflow_name.startswith("ert"):
    result = importer.run_ingestion(payload)
    # Process result...
```

**Impact:**
- If Cursor implements ingestion in `importer.py`, it will never execute
- No separation of concerns
- Workflow-specific logic mixed with orchestration

**Action Required:**
1. Create workflow dispatch mechanism
2. Route to `importer.run_ingestion()` based on workflow
3. Define clear execution boundaries

---

### Gap 2: No Workflow Dispatch Mechanism ⚠️ **CRITICAL**

**Problem:**
- `workflow_name` is read from payload but never validated
- No dispatch table exists
- No versioning exists
- All workflows collapse into same placeholder path

**Current State:**
```python
# main.py line 106
payload = job.get("payload") or {}
# workflow_name is never used for routing
```

**Expected State:**
```python
# Should have:
WORKFLOW_HANDLERS = {
    "ert_qc": handle_ert_qc,
    "ert_inversion": handle_ert_inversion,
    # ...
}

workflow_name = run_row["workflow_name"]
handler = WORKFLOW_HANDLERS.get(workflow_name)
if not handler:
    raise ValueError(f"Unknown workflow: {workflow_name}")
result = handler(payload, run_row)
```

**Impact:**
- Cursor may add workflows assuming router exists
- Logic may be placed in wrong location
- No contract enforcement

**Action Required:**
1. Create workflow dispatch table
2. Validate workflow_name exists
3. Route to appropriate handler
4. Enforce workflow contracts

---

### Gap 3: Provenance Inconsistency (Runtime Bug) ⚠️ **CRITICAL**

**Problem:**
- `workspace_id` is not selected in query but used in insert
- Will throw `KeyError` at runtime when artifact is created

**Current State:**
```python
# main.py line 113
run_row = select_one("runs", {"id": run_id}, 
                     columns="id,created_by,workflow_name,config_hash")
# workspace_id NOT selected

# main.py line 142
artifact = insert("artifacts", {
    "workspace_id": run_row["workspace_id"],  # ❌ KeyError!
    # ...
})
```

**Expected State:**
```python
# Should be:
run_row = select_one("runs", {"id": run_id}, 
                     columns="id,created_by,workflow_name,config_hash,workspace_id")
```

**Impact:**
- **Will crash** when artifact creation happens
- Silent failure if Python dict access doesn't raise (but will fail on insert)

**Action Required:**
1. Add `workspace_id` to SELECT columns
2. Verify all required fields are selected before use
3. Add runtime validation

---

### Gap 4: Time Semantics Fragility ⚠️ **HIGH RISK**

**Problem:**
- Using `"now()"` as string in REST API
- Supabase REST does not interpret SQL functions
- Only works if column has trigger/default

**Current State:**
```python
# main.py line 110
patch("runs", {"id": run_id}, {"status": "running", "started_at": "now()"})
# main.py line 163
patch("runs", {"id": run_id}, {"status": "succeeded", "finished_at": "now()"})
```

**Expected State:**
```python
# Should be:
from datetime import datetime, timezone
now = datetime.now(timezone.utc).isoformat()
patch("runs", {"id": run_id}, {"status": "running", "started_at": now})
```

**Impact:**
- May silently fail or store literal string `"now()"`
- Breaks timestamp tracking
- Non-deterministic behavior

**Action Required:**
1. Use ISO timestamp strings from Python
2. Or use RPC function that accepts SQL
3. Never pass `"now()"` as string to REST API

---

### Gap 5: Idempotency is Partial and Unsafe ⚠️ **HIGH RISK**

**Problem:**
- Content hashing exists ✅
- Lookup by `(run_id, type, content_sha256)` exists ✅
- But: No protection against race conditions
- But: No enforcement of "one QC summary per run" invariant
- But: Multiple artifacts of same type with different hashes allowed

**Current State:**
```python
# main.py line 130-134
existing = select_one(
    "artifacts",
    {"run_id": run_id, "type": artifact_type, "content_sha256": content_hash},
    columns="id,bucket,path",
)
# Only checks if exact same content exists
# Does not prevent multiple QC summaries with different content
```

**Expected State:**
```python
# Should enforce:
# 1. One QC summary per run (unique constraint or explicit check)
# 2. Race condition protection (transaction or unique constraint)
# 3. Artifact type invariants

# Check for existing artifact of this type
existing_type = select_one(
    "artifacts",
    {"run_id": run_id, "type": artifact_type},
    columns="id,content_sha256",
)
if existing_type:
    if existing_type["content_sha256"] == content_hash:
        return existing_type["id"]  # Reuse
    else:
        raise ValueError(f"Artifact type {artifact_type} already exists with different content")
```

**Impact:**
- Cursor could introduce multiple QC summaries
- Conflicting artifacts possible
- Non-deterministic run outputs
- Race conditions in concurrent workers

**Action Required:**
1. Enforce "one artifact type per run" invariant
2. Add unique constraint or explicit checks
3. Handle race conditions (transactions or upsert)
4. Document artifact type contracts

---

### Gap 6: `importer.py` Lacks Defined Contract ⚠️ **HIGH RISK**

**Problem:**
- No input payload schema defined
- No expected return shape defined
- No error signaling model
- No side-effect ownership (DB vs Storage)

**Current State:**
```python
# importer.py
def run_ingestion(job_payload: dict) -> dict:
    return {"status": "not_implemented"}
```

**Expected State:**
```python
# Should define:
from typing import TypedDict

class IngestionInput(TypedDict):
    dataset_id: str
    raw_uri: str
    method: str
    format: str
    config: dict

class IngestionOutput(TypedDict):
    normalized_uri: str
    raw_dataset_sha256: str
    normalized_dataset_sha256: str
    qc_artifacts: list[dict]  # List of artifact definitions
    errors: list[str]  # Non-fatal errors

def run_ingestion(input: IngestionInput) -> IngestionOutput:
    """
    Pure, deterministic ingestion pipeline.
    
    Side effects:
    - Downloads from Storage (read-only)
    - Uploads normalized data to Storage
    - Does NOT create database records (orchestrator does that)
    """
    # Implementation...
```

**Impact:**
- Cursor will have to guess contract
- May create DB records in wrong place
- May mix orchestration with ingestion
- No clear error handling

**Action Required:**
1. Define `IngestionInput` schema
2. Define `IngestionOutput` schema
3. Document side-effect ownership
4. Define error signaling model
5. Make function pure (no DB writes)

---

## 🚨 Critical Warnings for Implementation

1. **Never bypass workspace_id** - Always include in queries
2. **Never skip config hashing** - Required for reproducibility
3. **Never trust user-provided paths** - Always normalize and validate
4. **Never create artifacts without content_sha256** - Required for deduplication
5. **Never skip schema validation** - Prevents data corruption
6. **Never hardcode workflow names** - Use registry
7. **Never skip retry logic** - Required for robustness
8. **Never call importer directly from main.py** - Use workflow dispatch
9. **Never use "now()" as string** - Use ISO timestamp from Python
10. **Never select fields without using them** - Check all required fields selected
11. **Never allow multiple artifacts of same type** - Enforce invariants
12. **Never mix orchestration with business logic** - Clear separation of concerns

---

## 🎓 Explicit Rules for AI Agents (Cursor)

When implementing features, **strictly follow these rules**:

### Rule 1: `main.py` is Orchestration Only
- **DO NOT** put parsing, physics, or QC logic in `main.py`
- **DO** keep `main.py` focused on: job locking, status updates, workflow dispatch
- **DO** route to workflow handlers, which then call business logic

### Rule 2: All Scientific Logic Lives Behind Workflow Handlers
- **DO** create `workflows/ert_qc.py`, `workflows/ert_inversion.py`, etc.
- **DO** call `importer.run_ingestion()` from workflow handlers, NOT from `main.py`
- **DO** keep workflow handlers as thin routing layers

### Rule 3: `importer.run_ingestion()` Must Be Pure & Deterministic
- **Inputs**: `(dataset_uri, method, format, config)` - well-defined schema
- **Outputs**: `{normalized_uri, qc_artifacts, hashes}` - well-defined schema
- **Side Effects**: Storage read/write ONLY, NO database writes
- **DO** make it deterministic (same inputs → same outputs)
- **DO** return errors in output structure, don't raise exceptions

### Rule 4: Every Artifact Must Be Reproducible
- **DO** include artifact hash + config hash + engine version in metadata
- **DO** compute `content_sha256` for all artifacts
- **DO** enforce "one artifact type per run" invariant
- **DO NOT** create artifacts without provenance metadata

### Rule 5: A Run is Not "Succeeded" Unless Complete
- **DO** only mark run as "succeeded" when:
  - Ingestion completed
  - QC completed
  - All required artifacts created
  - All metadata persisted
- **DO NOT** mark succeeded if any step fails
- **DO** mark failed with clear error message

### Rule 6: Always Select Required Fields
- **DO** include all fields you will use in SELECT queries
- **DO** verify `workspace_id` is selected if you use it
- **DO** verify `created_by` is selected if you use it
- **DO NOT** assume fields exist without selecting them

### Rule 7: Never Use SQL Functions as Strings
- **DO** use ISO timestamp strings from Python: `datetime.now(timezone.utc).isoformat()`
- **DO NOT** pass `"now()"` as string to REST API
- **DO** use RPC functions if you need SQL functions

### Rule 8: Enforce Workflow Contracts
- **DO** validate workflow_name exists in registry
- **DO** validate config against workflow schema
- **DO** enforce artifact output contracts
- **DO NOT** allow unknown workflows to execute

### Rule 9: Handle Race Conditions
- **DO** use unique constraints or explicit checks for artifact deduplication
- **DO** handle concurrent worker scenarios
- **DO** use transactions or upsert patterns where needed
- **DO NOT** assume single-worker execution

### Rule 10: Document All Contracts
- **DO** define TypedDict or dataclass for all function inputs/outputs
- **DO** document side-effect ownership
- **DO** document error signaling models
- **DO NOT** leave contracts implicit

---

## 📚 References

- **Workflow Registry**: `apps/web/nextjs-app/src/lib/workflows/registry.ts`
- **Worker Main Loop**: `workers/python/worker/main.py`
- **Importer**: `workers/python/worker/importer.py`
- **Storage Policies**: `supabase/migrations/0007_storage_policies.sql`
- **Job Locking**: `supabase/migrations/0004_job_locking.sql`
- **RLS Policies**: `supabase/migrations/0003_created_by_force.sql`

---

*This document serves as the architectural alignment reference for all future implementation work. All code changes must respect these contracts and design decisions. **Critical structural gaps must be fixed before adding new features.***

