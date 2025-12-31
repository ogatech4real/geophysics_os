# Geophysics OS - Implementation Action Plan
## Complete Codebase Audit & Phase-by-Phase Production Roadmap

**Purpose:** This document provides a comprehensive audit of the current codebase state and a detailed, actionable phase-by-phase plan to transform Geophysics OS into a production-ready, world-class platform.

**Status:** Authoritative implementation guide integrating all architectural insights, schema analysis, and operational requirements.

---

## 📊 Current State Audit

### ✅ What's Working (Strong Foundation)

#### Web Application (Control Plane)
- ✅ Next.js 14.2.5 with App Router
- ✅ Supabase Auth integration (magic links)
- ✅ User authentication and session management
- ✅ Project management (CRUD)
- ✅ Run creation and listing
- ✅ Artifact viewing and preview
- ✅ Storage signed URL generation
- ✅ Route protection via middleware
- ✅ Modern UI components

#### Database Schema
- ✅ Complete table structure (projects, runs, jobs, artifacts, datasets, ingestions, workspace)
- ✅ Foreign key relationships
- ✅ Workspace and user isolation columns
- ✅ Storage bucket/path fields in datasets
- ✅ RLS policies enabled
- ✅ Job locking RPC function

#### Worker Infrastructure
- ✅ Job polling loop
- ✅ Atomic job locking via RPC
- ✅ Basic error handling
- ✅ Artifact creation and upload
- ✅ Content hashing (SHA-256)

#### Storage Infrastructure
- ✅ Three buckets defined (datasets-raw, datasets-norm, artifacts)
- ✅ Path prefix validation in API routes
- ✅ Signed URL generation

---

### ❌ Critical Issues (Must Fix)

#### 1. Worker Code Bugs (Runtime Failures)

**Issue 1.1: `workspace_id` KeyError**
- **Location:** `workers/python/worker/main.py:142`
- **Problem:** `workspace_id` not selected in line 113 but used in line 142
- **Impact:** Will crash when creating artifacts
- **Fix:** Add `workspace_id` to SELECT columns

**Issue 1.2: Time Semantics**
- **Location:** `workers/python/worker/main.py:110, 163, 172`
- **Problem:** Using `"now()"` as string in REST API
- **Impact:** May store literal string or fail silently
- **Fix:** Use `now_iso()` function (already exists)

**Issue 1.3: Missing Artifact Validation**
- **Location:** `workers/python/worker/main.py:161-163`
- **Problem:** Marking run succeeded without checking required artifacts
- **Impact:** Runs marked succeeded without outputs
- **Fix:** Check artifacts before marking succeeded

#### 2. Structural Gaps (Architecture Issues)

**Issue 2.1: No Workflow Dispatch**
- **Location:** `workers/python/worker/main.py`
- **Problem:** `workflow_name` read but never used for routing
- **Impact:** All workflows collapse into placeholder path
- **Fix:** Create workflow handler registry and dispatch mechanism

**Issue 2.2: Importer Not Integrated**
- **Location:** `workers/python/worker/importer.py`
- **Problem:** `importer.run_ingestion()` never called
- **Impact:** Ingestion logic won't execute even if implemented
- **Fix:** Integrate importer into workflow handlers

**Issue 2.3: No Importer Contract**
- **Location:** `workers/python/worker/importer.py`
- **Problem:** No input/output schema defined
- **Impact:** Cursor will have to guess contract
- **Fix:** Define TypedDict schemas

#### 3. Missing Functionality (Feature Gaps)

**Issue 3.1: Config Hashing Placeholder**
- **Location:** `apps/web/nextjs-app/src/app/api/runs/route.ts:31`
- **Problem:** `config_hash = "placeholder-hash"`
- **Impact:** No reproducibility
- **Fix:** Implement deterministic config hashing

**Issue 3.2: No Workflow Versioning**
- **Location:** Multiple files
- **Problem:** No `workflow_version` or `engine_version` tracking
- **Impact:** Cannot reproduce runs
- **Fix:** Add version columns and populate from registry

**Issue 3.3: Empty Implementation Files**
- **Location:** `parsers/ert_csv.py`, `canonical/ert_ip.py` (empty)
- **Problem:** No parsing or canonicalization logic
- **Impact:** Cannot process real data
- **Fix:** Implement parsers and canonical schemas

**Issue 3.4: Placeholder QC**
- **Location:** `workers/python/worker/main.py:79-87`
- **Problem:** Only placeholder JSON, no real metrics
- **Impact:** No quality control
- **Fix:** Implement real QC metrics

**Issue 3.5: No Retry Logic**
- **Location:** `workers/python/worker/main.py`
- **Problem:** `attempts` counter exists but no retry budget or backoff
- **Impact:** Failed jobs retry indefinitely or fail immediately
- **Fix:** Implement retry budget and exponential backoff

#### 4. Database Schema Gaps

**Issue 4.1: Missing Reproducibility Columns**
- **Tables:** `datasets`, `runs`
- **Missing:** `raw_dataset_sha256`, `normalized_dataset_sha256`, `workflow_version`, `engine_version`
- **Impact:** Cannot achieve publication-grade reproducibility
- **Fix:** Create migration 0010

**Issue 4.2: Missing Constraints**
- **Table:** `artifacts`
- **Missing:** Unique constraint on `(run_id, type)` for specific types
- **Impact:** Multiple artifacts of same type possible
- **Fix:** Create migration 0011

**Issue 4.3: Missing Indexes**
- **Tables:** All
- **Missing:** Performance indexes on FK columns, filter columns, hot paths
- **Impact:** Slow queries, poor scalability
- **Fix:** Create migration 0011

#### 5. Security Gaps

**Issue 5.1: Storage Path Validation Incomplete**
- **Location:** `apps/web/nextjs-app/src/app/api/storage/*`
- **Problem:** No path normalization, no bucket allowlist
- **Impact:** Potential traversal attacks
- **Fix:** Add normalization and allowlist

**Issue 5.2: No URL Decoding Validation**
- **Location:** Storage API routes
- **Problem:** Paths not validated after URL decoding
- **Impact:** Potential bypass of prefix checks
- **Fix:** Validate after decoding

#### 6. Physics Engine Gaps

**Issue 6.1: No Forward Model Implementations**
- **Location:** `engine/kernel/python/geophos_engine/`
- **Problem:** Only Protocol definitions, no actual implementations
- **Impact:** Cannot perform forward modeling
- **Fix:** Implement ERT forward models

**Issue 6.2: No Inversion Solvers**
- **Location:** `engine/kernel/python/geophos_engine/inversion/`
- **Problem:** Only Objective class, no solvers
- **Impact:** Cannot perform inversions
- **Fix:** Implement inversion solvers

---

## 🎯 Production Readiness Gaps Summary

| Category | Issues | Severity | Phase |
|----------|--------|----------|-------|
| **Runtime Bugs** | 3 | 🔴 Critical | Phase 0 |
| **Structural Gaps** | 3 | 🔴 Critical | Phase 0 |
| **Missing Functionality** | 5 | 🟡 High | Phase 1-2 |
| **Schema Gaps** | 3 | 🟡 High | Phase 0 |
| **Security Gaps** | 2 | 🟡 High | Phase 0 |
| **Physics Gaps** | 2 | 🟢 Medium | Phase 3-4 |

**Total Issues:** 18
**Critical (Phase 0):** 9
**High Priority (Phase 1-2):** 8
**Medium Priority (Phase 3-4):** 2

---

## 📋 Phase-by-Phase Action Plan

### **PHASE 0: Critical Fixes & Foundation** (Week 1-2)
**Goal:** Fix all runtime bugs, establish core contracts, prepare for feature development

#### 0.1 Fix Runtime Bugs (Day 1-2)

**Task 0.1.1: Fix workspace_id KeyError**
- **File:** `workers/python/worker/main.py`
- **Change:** Line 113, add `workspace_id` to SELECT columns
- **Code:**
  ```python
  # BEFORE:
  run_row = select_one("runs", {"id": run_id}, columns="id,created_by,workflow_name,config_hash")
  
  # AFTER:
  run_row = select_one("runs", {"id": run_id}, columns="id,workspace_id,created_by,workflow_name,config_hash")
  ```
- **Test:** Verify artifact creation doesn't crash

**Task 0.1.2: Fix Time Semantics**
- **File:** `workers/python/worker/main.py`
- **Change:** Replace `"now()"` strings with `now_iso()` calls
- **Code:**
  ```python
  # BEFORE:
  patch("runs", {"id": run_id}, {"status": "running", "started_at": "now()"})
  
  # AFTER:
  patch("runs", {"id": run_id}, {"status": "running", "started_at": now_iso()})
  ```
- **Locations:** Lines 110, 163, 172
- **Test:** Verify timestamps are stored correctly

**Task 0.1.3: Fix Artifact Validation**
- **File:** `workers/python/worker/main.py`
- **Change:** Check required artifacts before marking succeeded
- **Code:**
  ```python
  # BEFORE:
  patch("runs", {"id": run_id}, {"status": "succeeded", "finished_at": "now()"})
  
  # AFTER:
  # Check required artifacts
  required_artifacts = ["qc_summary"]  # From workflow contract
  existing_artifacts = select("artifacts", {"run_id": run_id}, columns="type")
  existing_types = [a["type"] for a in existing_artifacts]
  
  if all(art_type in existing_types for art_type in required_artifacts):
      patch("runs", {"id": run_id}, {"status": "succeeded", "finished_at": now_iso()})
  else:
      patch("runs", {"id": run_id}, {"status": "failed", "finished_at": now_iso(), 
            "last_error": "Required artifacts missing"})
  ```
- **Test:** Verify runs only marked succeeded when artifacts exist

#### 0.2 Database Migrations (Day 3-4)

**Task 0.2.1: Create Migration 0010 - Reproducibility Columns**
- **File:** `supabase/migrations/0010_reproducibility_columns.sql`
- **Content:**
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
- **Test:** Apply migration, verify columns exist

**Task 0.2.2: Create Migration 0011 - Constraints & Indexes**
- **File:** `supabase/migrations/0011_constraints_indexes.sql`
- **Content:**
  ```sql
  -- Artifact constraints (one artifact type per run for specific types)
  CREATE UNIQUE INDEX IF NOT EXISTS idx_artifacts_run_type_unique 
  ON public.artifacts(run_id, type) 
  WHERE type IN ('qc_summary', 'normalized_dataset');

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
- **Test:** Apply migration, verify indexes created

#### 0.3 Establish Core Contracts (Day 5-7)

**Task 0.3.1: Define Workflow Registry (Python)**
- **File:** `workers/python/worker/workflows/__init__.py`
- **Content:** Create workflow registry structure
- **Code:**
  ```python
  from typing import TypedDict, Literal, Callable
  from dataclasses import dataclass

  @dataclass
  class WorkflowManifest:
      name: str
      version: str
      description: str
      required_artifacts: list[str]
      optional_artifacts: list[str]
      handler: Callable

  WORKFLOW_REGISTRY: dict[str, WorkflowManifest] = {}

  def register_workflow(manifest: WorkflowManifest):
      WORKFLOW_REGISTRY[manifest.name] = manifest

  def get_workflow(name: str) -> WorkflowManifest:
      if name not in WORKFLOW_REGISTRY:
          raise ValueError(f"Unknown workflow: {name}")
      return WORKFLOW_REGISTRY[name]
  ```

**Task 0.3.2: Define Importer Contract**
- **File:** `workers/python/worker/importer.py`
- **Change:** Add TypedDict schemas
- **Code:**
  ```python
  from typing import TypedDict, Literal

  class IngestionInput(TypedDict):
      dataset_id: str
      raw_uri: str
      raw_bucket: str
      raw_path: str
      method: str
      format: str
      config: dict

  class IngestionOutput(TypedDict):
      raw_sha256: str
      normalized_bytes: bytes
      normalized_sha256: str
      canonical: dict
      detected: dict
      status: Literal["succeeded", "failed"]
      errors: list[str]

  def run_ingestion(input: IngestionInput) -> IngestionOutput:
      """Pure, deterministic ingestion pipeline.
      
      Side effects: Downloads from Storage, uploads normalized data.
      Does NOT create database records (orchestrator does that).
      """
      # Implementation...
  ```

**Task 0.3.3: Implement Config Hashing**
- **File:** `apps/web/nextjs-app/src/lib/utils/hashing.ts`
- **Content:** Create config hashing utility
- **Code:**
  ```typescript
  import crypto from "crypto";

  export function hashConfig(config: object): string {
    const canonical = JSON.stringify(config, Object.keys(config).sort());
    return crypto.createHash("sha256").update(canonical).digest("hex");
  }
  ```
- **Update:** `apps/web/nextjs-app/src/app/api/runs/route.ts` to use real hashing

#### 0.4 Create Workflow Dispatch (Day 8-10)

**Task 0.4.1: Create Workflow Handler Structure**
- **Files:**
  - `workers/python/worker/workflows/__init__.py` (registry)
  - `workers/python/worker/workflows/base.py` (base handler)
  - `workers/python/worker/workflows/placeholder.py` (placeholder handler)

**Task 0.4.2: Implement Dispatch in main.py**
- **File:** `workers/python/worker/main.py`
- **Change:** Add workflow dispatch after fetching run
- **Code:**
  ```python
  from workflows import get_workflow
  
  # After line 117 (user_id = run_row["created_by"])
  workflow_name = run_row["workflow_name"]
  try:
      workflow = get_workflow(workflow_name)
  except ValueError as e:
      raise RuntimeError(f"Unknown workflow: {workflow_name}")
  
  # Dispatch to workflow handler
  result = workflow.handler(payload, run_row, context)
  
  # Process result (create artifacts, update status)
  ```

**Task 0.4.3: Create Placeholder Workflow Handler**
- **File:** `workers/python/worker/workflows/placeholder.py`
- **Content:** Move current placeholder logic to handler
- **Test:** Verify workflow dispatch works

#### 0.5 Security Hardening (Day 11-12)

**Task 0.5.1: Add Path Normalization**
- **File:** `apps/web/nextjs-app/src/lib/utils/storage.ts`
- **Content:** Create path normalization utility
- **Code:**
  ```typescript
  export function normalizePath(path: string): string {
    return path
      .replace(/\.\./g, "")
      .replace(/\/+/g, "/")
      .replace(/^\/|\/$/g, "");
  }
  ```

**Task 0.5.2: Add Bucket Allowlist**
- **File:** `apps/web/nextjs-app/src/lib/utils/storage.ts`
- **Content:** Add bucket validation
- **Code:**
  ```typescript
  const ALLOWED_BUCKETS = ["datasets-raw", "datasets-norm", "artifacts"];

  export function validateBucket(bucket: string): void {
    if (!ALLOWED_BUCKETS.includes(bucket)) {
      throw new Error(`Bucket ${bucket} not allowed`);
    }
  }
  ```

**Task 0.5.3: Update Storage API Routes**
- **Files:** 
  - `apps/web/nextjs-app/src/app/api/storage/signed-upload/route.ts`
  - `apps/web/nextjs-app/src/app/api/storage/signed-download/route.ts`
- **Change:** Add normalization and allowlist checks
- **Test:** Verify invalid paths/buckets are rejected

#### 0.6 Testing & Validation (Day 13-14)

**Task 0.6.1: Test Bug Fixes**
- Verify workspace_id KeyError fixed
- Verify time semantics fixed
- Verify artifact validation works

**Task 0.6.2: Test Migrations**
- Apply migrations to test database
- Verify columns and indexes created
- Test constraints work

**Task 0.6.3: Test Workflow Dispatch**
- Create test run
- Verify workflow handler called
- Verify artifacts created

**Deliverables:**
- ✅ All runtime bugs fixed
- ✅ Database migrations applied
- ✅ Core contracts defined
- ✅ Workflow dispatch functional
- ✅ Security hardened

---

### **PHASE 1: Data Ingestion Pipeline** (Week 3-5)
**Goal:** Complete end-to-end data ingestion with canonicalization

#### 1.1 Format Detection & Parsing (Week 3)

**Task 1.1.1: Implement ERT CSV Parser**
- **File:** `workers/python/worker/parsers/ert_csv.py`
- **Features:**
  - Parse Syscal format
  - Parse AGI format
  - Parse custom CSV formats
  - Extract electrode positions
  - Extract measurements (apparent resistivity, IP)
  - Validate data integrity
- **Dependencies:** `pandas`, `numpy`

**Task 1.1.2: Implement Format Detection**
- **File:** `workers/python/worker/parsers/detector.py`
- **Features:**
  - Header analysis
  - Schema inference
  - Confidence scoring
  - Method detection (ERT, IP, etc.)

**Task 1.1.3: Implement IP Decay Parser**
- **File:** `workers/python/worker/parsers/ip_decay.py`
- **Features:**
  - Parse time-domain IP data
  - Extract decay curves
  - Validate time windows

#### 1.2 Canonical Schema (Week 3-4)

**Task 1.2.1: Define ERT/IP Canonical Schema**
- **File:** `workers/python/worker/canonical/ert_ip.py`
- **Features:**
  - Standardized data structure
  - Deterministic serialization (sorted keys)
  - Validation rules
  - Type definitions (TypedDict)

**Task 1.2.2: Implement Schema Conversion**
- **File:** `workers/python/worker/canonical/converter.py`
- **Features:**
  - Raw parser output → canonical
  - Handle missing fields, defaults
  - Type coercion and validation

#### 1.3 Importer Implementation (Week 4)

**Task 1.3.1: Implement Storage Download**
- **File:** `workers/python/worker/importer.py`
- **Features:**
  - Download raw dataset from Storage
  - Compute raw dataset SHA-256
  - Handle errors gracefully

**Task 1.3.2: Implement Full Ingestion Pipeline**
- **File:** `workers/python/worker/importer.py`
- **Features:**
  - Format detection
  - Parsing
  - Canonicalization
  - Hash computation (raw + normalized)
  - Return structured output

**Task 1.3.3: Integrate with Workflow Handlers**
- **File:** `workers/python/worker/workflows/ert_qc.py`
- **Change:** Call `importer.run_ingestion()` from workflow
- **Test:** Verify end-to-end ingestion

#### 1.4 Dataset Normalization (Week 5)

**Task 1.4.1: Upload Normalized Dataset**
- **File:** `workers/python/worker/workflows/ert_qc.py`
- **Features:**
  - Upload normalized dataset to `datasets-norm` bucket
  - Compute normalized SHA-256
  - Store in correct path structure

**Task 1.4.2: Update Dataset Record**
- **File:** `workers/python/worker/workflows/ert_qc.py`
- **Features:**
  - Update `datasets.normalized_uri`
  - Update `datasets.norm_bucket` and `datasets.norm_path`
  - Store `normalized_dataset_sha256`
  - Store `raw_dataset_sha256`

**Task 1.4.3: Create Normalized Dataset Artifact**
- **File:** `workers/python/worker/workflows/ert_qc.py`
- **Features:**
  - Register normalized dataset as artifact
  - Include full provenance metadata

**Deliverables:**
- ✅ ERT CSV files can be uploaded and parsed
- ✅ Canonical schema enforced
- ✅ Normalized datasets stored and tracked
- ✅ Complete hash chain (raw → normalized)

---

### **PHASE 2: Quality Control & Visualization** (Week 6-8)
**Goal:** Real QC metrics and publication-quality plots

#### 2.1 QC Metrics Computation (Week 6)

**Task 2.1.1: Implement ERT QC Metrics**
- **File:** `workers/python/worker/qc/ert_metrics.py`
- **Features:**
  - Outlier detection (statistical, geometric)
  - Reciprocity checks
  - Apparent resistivity range validation
  - Geometry validation (electrode positions, array type)
  - Data coverage analysis

**Task 2.1.2: Implement IP QC Metrics**
- **File:** `workers/python/worker/qc/ip_metrics.py`
- **Features:**
  - Decay curve validation
  - Chargeability range checks
  - Time constant analysis

**Task 2.1.3: Create QC Summary Structure**
- **File:** `workers/python/worker/qc/summary.py`
- **Features:**
  - Pass/fail flags
  - Metric values
  - Recommendations
  - Deterministic JSON serialization

#### 2.2 Plotting Infrastructure (Week 7)

**Task 2.2.1: Implement ERT Plotting**
- **File:** `workers/python/worker/qc/plotter.py`
- **Features:**
  - Pseudosection plots (apparent resistivity)
  - IP pseudosections
  - Data coverage maps
  - QC diagnostic plots
- **Dependencies:** `matplotlib`, `seaborn`

**Task 2.2.2: Plot Configuration**
- **File:** `workers/python/worker/qc/plot_config.py`
- **Features:**
  - Configurable plot styles (academic vs. industrial)
  - Export as PNG, PDF, SVG
  - Publication-quality figures

#### 2.3 QC Workflow Integration (Week 8)

**Task 2.3.1: Create ERT QC Workflow Handler**
- **File:** `workers/python/worker/workflows/ert_qc.py`
- **Features:**
  - Call importer to get canonical data
  - Compute QC metrics
  - Generate plots
  - Return artifact specifications

**Task 2.3.2: Register ERT QC Workflow**
- **File:** `workers/python/worker/workflows/__init__.py`
- **Change:** Register `ert_qc` workflow
- **Test:** Verify workflow executes end-to-end

**Task 2.3.3: Artifact Registration**
- **File:** `workers/python/worker/workflows/ert_qc.py`
- **Features:**
  - Register QC summary artifact
  - Register QC plot artifacts
  - Include full provenance metadata
  - Enforce artifact output contract

**Deliverables:**
- ✅ Real QC metrics computed
- ✅ Publication-quality plots generated
- ✅ QC workflow end-to-end functional
- ✅ Artifacts properly registered with metadata

---

### **PHASE 3: Physics Engine - Forward Models** (Week 9-12)
**Goal:** Implement core forward modeling capabilities

#### 3.1 ERT Forward Model (Week 9-11)

**Task 3.1.1: Implement 2D ERT Forward Solver**
- **File:** `engine/kernel/python/geophos_engine/geophos_engine/forward/ert_2d.py`
- **Features:**
  - Finite element or finite difference discretization
  - Poisson's equation solver
  - Apparent resistivity computation
  - Jacobian computation (for inversion)
- **Dependencies:** `numpy`, `scipy`, `pymatsolver` (optional)

**Task 3.1.2: Implement Forward Model Interface**
- **File:** `engine/kernel/python/geophos_engine/geophos_engine/forward/base.py`
- **Features:**
  - Implement `ForwardModel` protocol
  - Standardized input/output contracts
  - Versioning and registration

**Task 3.1.3: Unit Tests**
- **File:** `engine/kernel/python/geophos_engine/tests/test_forward.py`
- **Features:**
  - Synthetic data generation
  - Comparison with analytical solutions
  - Benchmarking against established codes (ResIPy, BERT)

#### 3.2 IP Forward Model (Week 11-12)

**Task 3.2.1: Implement IP Forward Model**
- **File:** `engine/kernel/python/geophos_engine/geophos_engine/forward/ip.py`
- **Features:**
  - Chargeability → IP response
  - Time-domain decay modeling
  - Integration with ERT solver

**Task 3.2.2: Documentation**
- **File:** `engine/kernel/python/geophos_engine/README.md`
- **Features:**
  - Document assumptions and limitations
  - Equations and methodology
  - Performance characteristics

**Deliverables:**
- ✅ ERT forward model functional
- ✅ IP forward model functional
- ✅ Standardized interface
- ✅ Validated against known solutions

---

### **PHASE 4: Physics Engine - Inversion** (Week 13-16)
**Goal:** Implement deterministic inversion capabilities

#### 4.1 Objective Function (Week 13)

**Task 4.1.1: Implement Data Misfit**
- **File:** `engine/kernel/python/geophos_engine/geophos_engine/inversion/misfit.py`
- **Features:**
  - L2 norm
  - Weighted misfit
  - Robust norms (optional)

**Task 4.1.2: Implement Regularization**
- **File:** `engine/kernel/python/geophos_engine/geophos_engine/inversion/regularization.py`
- **Features:**
  - Smoothness (Tikhonov)
  - Minimum structure
  - Reference model

**Task 4.1.3: Combine into Objective Class**
- **File:** `engine/kernel/python/geophos_engine/geophos_engine/inversion/objective.py`
- **Change:** Enhance existing Objective class

#### 4.2 Inversion Solver (Week 14-15)

**Task 4.2.1: Implement Gauss-Newton Solver**
- **File:** `engine/kernel/python/geophos_engine/geophos_engine/inversion/gauss_newton.py`
- **Features:**
  - Linearization
  - Jacobian computation
  - Iterative optimization
  - Convergence criteria

**Task 4.2.2: Constraint Handling**
- **File:** `engine/kernel/python/geophos_engine/geophos_engine/inversion/constraints.py`
- **Features:**
  - Bounds (min/max resistivity)
  - Physical limits
  - Model constraints

#### 4.3 Inversion Workflow (Week 16)

**Task 4.3.1: Create ERT Inversion Workflow Handler**
- **File:** `workers/python/worker/workflows/ert_inversion.py`
- **Features:**
  - Load canonical dataset
  - Set up forward model
  - Configure inversion parameters
  - Run inversion
  - Generate results artifacts

**Task 4.3.2: Model Resolution Analysis**
- **File:** `engine/kernel/python/geophos_engine/geophos_engine/inversion/resolution.py`
- **Features:**
  - Model resolution matrix
  - Sensitivity analysis

**Task 4.3.3: Inversion Artifacts**
- **File:** `workers/python/worker/workflows/ert_inversion.py`
- **Features:**
  - Inverted model (resistivity distribution)
  - Model resolution matrix
  - Data fit plots
  - Convergence history
  - Uncertainty estimates (if available)

**Deliverables:**
- ✅ ERT inversion functional
- ✅ Inversion workflow end-to-end
- ✅ Results artifacts generated
- ✅ Documentation of methodology

---

### **PHASE 5: Robustness & Production Hardening** (Week 17-20)
**Goal:** Make the system production-ready and scalable

#### 5.1 Retry & Backoff Logic (Week 17)

**Task 5.1.1: Implement Retry Budget**
- **File:** `workers/python/worker/main.py`
- **Features:**
  - Max attempts (3)
  - Check before retry
  - Dead letter queue for permanent failures

**Task 5.1.2: Implement Exponential Backoff**
- **File:** `workers/python/worker/main.py`
- **Features:**
  - Base delay (5s)
  - Exponential multiplier
  - Jitter (optional)

**Task 5.1.3: Dead Letter Queue**
- **File:** `workers/python/worker/main.py`
- **Features:**
  - Mark jobs as "dead" after max attempts
  - Store error details
  - Optional: Create dead_letter_jobs table

#### 5.2 Idempotency Hardening (Week 18)

**Task 5.2.1: Enforce Artifact Invariants**
- **File:** `workers/python/worker/main.py`
- **Features:**
  - Check for existing artifact type before creating
  - Use unique constraint for specific types
  - Handle race conditions

**Task 5.2.2: Strengthen Deduplication**
- **File:** `workers/python/worker/main.py`
- **Features:**
  - Content-based deduplication
  - Transaction safety
  - Concurrent worker safety

#### 5.3 Error Handling & Logging (Week 19)

**Task 5.3.1: Structured Logging**
- **File:** `workers/python/worker/utils/logging.py`
- **Features:**
  - JSON format
  - Log levels
  - Context (worker_id, run_id, job_id)

**Task 5.3.2: Error Classification**
- **File:** `workers/python/worker/utils/errors.py`
- **Features:**
  - Transient vs. permanent errors
  - Error categories
  - Retry decision logic

**Task 5.3.3: Worker Health Checks**
- **File:** `workers/python/worker/health.py`
- **Features:**
  - Health check endpoint
  - Metrics collection
  - Status reporting

#### 5.4 Performance Optimization (Week 20)

**Task 5.4.1: Database Query Optimization**
- **Files:** All worker files
- **Features:**
  - Optimize SELECT queries
  - Use indexes effectively
  - Batch operations where possible

**Task 5.4.2: Storage Optimization**
- **File:** `workers/python/worker/utils/storage.py`
- **Features:**
  - Efficient upload/download
  - Streaming for large files
  - Compression where appropriate

**Task 5.4.3: Worker Concurrency Tuning**
- **File:** `workers/python/worker/main.py`
- **Features:**
  - Optimal polling intervals
  - Concurrent job processing (if needed)
  - Resource management

**Deliverables:**
- ✅ Robust retry/backoff system
- ✅ Complete idempotency guarantees
- ✅ Comprehensive error handling
- ✅ Performance optimized
- ✅ Monitoring hooks in place

---

### **PHASE 6: Advanced Features** (Week 21-24)
**Goal:** Add advanced capabilities for world-class platform

#### 6.1 Uncertainty Quantification (Week 21)

**Task 6.1.1: Basic Uncertainty Framework**
- **File:** `engine/kernel/python/geophos_engine/geophos_engine/uncertainty/base.py`
- **Features:**
  - Uncertainty data structures
  - Confidence intervals
  - Uncertainty propagation

**Task 6.1.2: Bayesian Inversion (Optional)**
- **File:** `engine/kernel/python/geophos_engine/geophos_engine/inversion/bayesian.py`
- **Features:**
  - MCMC sampling
  - Posterior distributions
  - Uncertainty quantification

#### 6.2 Multi-Physics Support (Week 22)

**Task 6.2.1: Seismic Forward Models**
- **File:** `engine/kernel/python/geophos_engine/geophos_engine/forward/seismic.py`
- **Features:**
  - Wave equation solver
  - Travel time computation
  - Ray tracing

**Task 6.2.2: Magnetics/Gravity Forward Models**
- **File:** `engine/kernel/python/geophos_engine/geophos_engine/forward/potential.py`
- **Features:**
  - Potential field equations
  - Forward modeling

#### 6.3 Advanced Visualization (Week 23)

**Task 6.3.1: 3D Model Visualization**
- **File:** `workers/python/worker/qc/visualization_3d.py`
- **Features:**
  - 3D model rendering
  - Interactive plots (Plotly)
  - Cross-sections and slices

**Task 6.3.2: Export Formats**
- **File:** `workers/python/worker/qc/export.py`
- **Features:**
  - Export to VTK
  - Export to HDF5
  - Export to standard formats

#### 6.4 ZIP Bundle Generation (Week 24)

**Task 6.4.1: Implement Bundle Generation**
- **File:** `workers/python/worker/zipper.py`
- **Features:**
  - Create ZIP with all artifacts
  - Include run metadata
  - Include config JSON
  - Include reproducibility README

**Task 6.4.2: Register Bundle Artifact**
- **File:** `workers/python/worker/workflows/base.py`
- **Features:**
  - Generate bundle after all artifacts
  - Register as artifact type `bundle_zip`
  - Update download endpoint

**Deliverables:**
- ✅ Uncertainty quantification (basic)
- ✅ Additional geophysical methods
- ✅ Advanced visualization
- ✅ Complete bundle generation

---

### **PHASE 7: Documentation & Publication Readiness** (Week 25-26)
**Goal:** Make platform publication-ready and well-documented

#### 7.1 Physics Documentation (Week 25)

**Task 7.1.1: Expand Physics Page**
- **File:** `apps/web/nextjs-app/src/app/physics/page.tsx`
- **Features:**
  - ERT/IP forward modeling equations
  - Inversion objective functions
  - Regularization methods
  - QC metrics definitions
  - LaTeX equation rendering

**Task 7.1.2: Method Assumptions**
- **File:** `docs/physics/methodology.md`
- **Features:**
  - Assumptions and limitations
  - References to literature
  - Validation results

#### 7.2 API Documentation (Week 25)

**Task 7.2.1: OpenAPI Specification**
- **File:** `docs/api/openapi.yaml`
- **Features:**
  - Complete API specification
  - Request/response examples
  - Authentication guide

**Task 7.2.2: API Usage Guide**
- **File:** `docs/api/usage.md`
- **Features:**
  - Endpoint documentation
  - Code examples
  - Best practices

#### 7.3 User Documentation (Week 26)

**Task 7.3.1: Getting Started Guide**
- **File:** `docs/user/getting-started.md`
- **Features:**
  - Installation
  - First workflow
  - Common tasks

**Task 7.3.2: Workflow Tutorials**
- **File:** `docs/user/tutorials.md`
- **Features:**
  - ERT QC workflow
  - ERT inversion workflow
  - Best practices

#### 7.4 Developer Documentation (Week 26)

**Task 7.4.1: Architecture Overview**
- **File:** `docs/developer/architecture.md`
- **Features:**
  - System architecture
  - Component interactions
  - Data flow

**Task 7.4.2: Contributing Guide**
- **File:** `docs/developer/contributing.md`
- **Features:**
  - Development setup
  - Code style
  - Testing guidelines
  - Plugin development

#### 7.5 Reproducibility Documentation (Week 26)

**Task 7.5.1: Reproducibility Guide**
- **File:** `docs/reproducibility/guide.md`
- **Features:**
  - Reproducibility chain explanation
  - How to reproduce a run
  - Publication checklist

**Task 7.5.2: Data Stewardship Guide**
- **File:** `docs/reproducibility/stewardship.md`
- **Features:**
  - Data management
  - Long-term storage
  - Version control

**Deliverables:**
- ✅ Complete physics documentation
- ✅ API documentation
- ✅ User guides
- ✅ Developer documentation
- ✅ Reproducibility guide

---

## 📊 Implementation Summary

### Timeline Overview

| Phase | Duration | Focus | Critical Path |
|-------|----------|-------|---------------|
| **Phase 0** | 2 weeks | Bug fixes, contracts | ✅ Foundation |
| **Phase 1** | 3 weeks | Data ingestion | ✅ Core functionality |
| **Phase 2** | 3 weeks | QC & visualization | ✅ User value |
| **Phase 3** | 4 weeks | Forward models | ✅ Physics engine |
| **Phase 4** | 4 weeks | Inversion | ✅ Complete workflow |
| **Phase 5** | 4 weeks | Production hardening | ✅ Reliability |
| **Phase 6** | 4 weeks | Advanced features | ⚪ Enhancements |
| **Phase 7** | 2 weeks | Documentation | ✅ Publication-ready |

**Total Timeline: 26 weeks (~6 months) to world-class platform**

### MVP Path (12 weeks)

For faster time-to-value:

1. **Phase 0** (2 weeks) - Fix bugs, establish contracts
2. **Phase 1** (3 weeks) - Data ingestion
3. **Phase 2** (3 weeks) - QC & visualization
4. **Phase 5** (2 weeks) - Critical hardening only
5. **Phase 7** (2 weeks) - Essential documentation

**MVP delivers:** Working ERT QC workflow with real metrics and plots.

---

## ✅ Success Criteria

### Phase 0 Success
- [ ] All runtime bugs fixed
- [ ] Database migrations applied
- [ ] Core contracts defined
- [ ] Workflow dispatch functional
- [ ] Security hardened

### Phase 1 Success
- [ ] ERT CSV files can be uploaded and parsed
- [ ] Canonical schema enforced
- [ ] Normalized datasets stored
- [ ] Complete hash chain

### Phase 2 Success
- [ ] Real QC metrics computed
- [ ] Publication-quality plots generated
- [ ] QC workflow end-to-end functional

### Phase 3-4 Success
- [ ] ERT forward model functional
- [ ] ERT inversion functional
- [ ] Validated against known solutions

### Phase 5 Success
- [ ] Robust retry/backoff system
- [ ] Complete idempotency guarantees
- [ ] Performance optimized
- [ ] Monitoring in place

### Phase 6-7 Success
- [ ] Advanced features implemented
- [ ] Complete documentation
- [ ] Publication-ready

---

## 🚨 Critical Dependencies

### Must Complete Before Phase 1
- ✅ Phase 0 (all tasks) - Foundation required

### Must Complete Before Phase 2
- ✅ Phase 1 (ingestion) - Need canonical data for QC

### Must Complete Before Phase 4
- ✅ Phase 3 (forward models) - Need forward solver for inversion

### Must Complete Before Phase 5
- ✅ Phase 2 (QC) - Need working workflows to harden

---

## 📝 Next Steps

1. **Review and approve this plan**
2. **Set up development environment**
3. **Begin Phase 0, Task 0.1.1** (Fix workspace_id KeyError)
4. **Track progress** using this document
5. **Iterate** based on learnings

---

*This action plan is comprehensive and actionable. Each task is specific, testable, and builds toward production readiness.*

**Status:** Ready for implementation

