# System Architecture

## Overview

Geophysics OS uses a **four-layer architecture** that separates concerns between user interface, execution, physics computation, and governance.

## Four-Layer Architecture

### 1. Control Plane (User & Orchestration)

**Technology**: Next.js App Router, TypeScript, React

**Location**: `apps/web/nextjs-app/`

**Responsibilities**:
- User authentication and authorization
- Project, dataset, and run management
- Workflow orchestration (creating runs)
- Artifact browsing and download
- API endpoints for CRUD operations

**Key Components**:
- `app/api/`: REST API endpoints
- `app/projects/`, `app/runs/`, `app/datasets/`: UI pages
- `lib/`: Supabase client, contracts, utilities

**Non-Negotiables**:
- Never trust payload for `workspace_id` or `created_by`
- Always derive from database
- Enforce RLS policies via Supabase client

### 2. Data & Compute Plane (Execution)

**Technology**: Python, requests library

**Location**: `workers/python/worker/`

**Responsibilities**:
- Job polling and locking
- Workflow execution
- Data ingestion and parsing
- QC computation
- Artifact generation and upload
- State management (run/job status)

**Key Components**:
- `main.py`: Orchestration loop (job polling, dispatch, artifact persistence)
- `workflows/`: Workflow handlers
- `importer.py`: Data ingestion
- `qc/`: Quality control framework
- `parsers/`: Format-specific parsers
- `canonical/`: Canonical data schemas

**Non-Negotiables**:
- `main.py` is orchestration only (no parsing, physics, QC logic)
- All scientific logic lives in workflow handlers
- Deterministic outputs (no randomness without explicit seed)
- Idempotent artifact creation

### 3. Physics Engine (Scientific Kernel)

**Technology**: Python, NumPy, SciPy

**Location**: `engine/kernel/python/geophos_engine/`

**Responsibilities**:
- Forward modeling (all methods)
- Inversion solvers
- Uncertainty quantification
- Model registry

**Key Components**:
- `forward/`: Forward model implementations
- `inversion/`: Inversion solvers
- `uq/`: Uncertainty quantification
- `registry.py`: Model registry

**Non-Negotiables**:
- **Pure computation only**: No Supabase, storage, network, filesystem writes
- Deterministic outputs (same inputs → identical outputs)
- Versioned models (stable identifiers)
- Strong input/output contracts

### 4. Governance & Contracts Layer

**Technology**: PostgreSQL, Supabase RLS, RPC functions

**Location**: `supabase/migrations/`

**Responsibilities**:
- Data persistence
- Row-level security (user/workspace isolation)
- Concurrency control (job locking)
- Storage policies
- Database constraints

**Key Components**:
- `migrations/`: Schema evolution
- RPC functions: `lock_next_job()`, `current_workspace_id()`
- RLS policies: User/workspace isolation
- Storage policies: Bucket access control

**Non-Negotiables**:
- All tables have `workspace_id` and `created_by`
- RLS policies enforce isolation
- Storage paths must start with `{user_id}/`
- Job locking is atomic (via RPC)

## Data Flow

### Typical Workflow Execution

1. **User creates run** (Control Plane):
   - POST `/api/runs` with workflow name and config
   - Run created with status `queued`
   - Job created with status `queued`

2. **Worker polls for jobs** (Data & Compute Plane):
   - Calls `lock_next_job()` RPC (atomic lock)
   - Updates run status to `running`

3. **Workflow execution** (Data & Compute Plane):
   - Dispatches to workflow handler
   - Handler may call Physics Engine
   - Handler generates artifacts

4. **Artifact persistence** (Data & Compute Plane):
   - Upload artifacts to storage
   - Insert artifact records in database
   - Update run status to `succeeded`

5. **User views results** (Control Plane):
   - GET `/api/runs/details?run_id=...`
   - Download artifacts via signed URLs

## Separation of Concerns

### What Goes Where

**Control Plane**:
- ✅ User interface
- ✅ API endpoints
- ✅ Authentication
- ❌ No physics computation
- ❌ No data parsing

**Data & Compute Plane**:
- ✅ Workflow orchestration
- ✅ Data ingestion
- ✅ QC computation
- ✅ Artifact generation
- ❌ No physics computation (calls engine)
- ❌ No direct database writes (uses Supabase REST)

**Physics Engine**:
- ✅ Forward modeling
- ✅ Inversion
- ✅ Uncertainty quantification
- ❌ No Supabase
- ❌ No storage
- ❌ No network
- ❌ No filesystem writes

**Governance Layer**:
- ✅ Data persistence
- ✅ Security policies
- ✅ Concurrency control
- ❌ No business logic

## See Also

- [Worker Architecture Contract](./worker_contract.md)
- [Supabase Operating Guide](./supabase_guide.md)
- [Adding New Workflows](./add_new_workflow.md)

