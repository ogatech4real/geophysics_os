# Geophysics OS - Application Functionality Analysis

## Overview

This document provides a detailed breakdown of what the Geophysics OS application does based on the current codebase implementation. This is a **functional analysis** of the application layer, not the database schema.

---

## 🏗️ Application Architecture

The application is structured as a **three-tier system**:

1. **Control Plane (Web App)** - Next.js frontend + API routes
2. **Data & Compute Plane (Workers)** - Python workers that process jobs
3. **Physics Engine** - Scientific computation layer (minimal implementation)

---

## 🌐 Web Application (Control Plane)

### Technology Stack
- **Framework**: Next.js 14.2.5 (App Router)
- **UI**: React 18.3.1, Tailwind CSS, Framer Motion
- **Backend**: Next.js API Routes
- **Database**: Supabase (PostgreSQL + Auth + Storage)
- **Language**: TypeScript

### Authentication System

**Implementation:**
- Uses Supabase Auth with **magic link/OTP** authentication
- Email-based sign-in (no password required)
- Session management via cookies
- Route protection via middleware

**Flow:**
1. User visits `/login`
2. Enters email address
3. Receives magic link via email
4. Clicks link → redirected to `/auth/callback`
5. Session established → redirected to `/projects`

**Protected Routes:**
- `/projects/*` - Requires authentication
- `/runs/*` - Requires authentication
- `/datasets/*` - Requires authentication

**Middleware:** `src/middleware.ts` enforces authentication on protected routes.

---

## 📄 Pages & User Interface

### 1. Landing Page (`/`)

**Purpose:** Marketing/onboarding page

**Features:**
- Project description and value proposition
- Navigation links to key sections
- "Get started" button (signup flow)
- "Open projects" button (login flow)

**Components:**
- `TopNav` - Navigation bar
- `ValueTabs` - Feature highlights
- `NeonCard` - Styled information cards
- `TwinkleField` - Visual effect

---

### 2. Login Page (`/login`)

**Purpose:** User authentication

**Features:**
- Email input form
- Magic link generation
- Signup/login toggle (via `?intent=signup` or `?intent=login`)
- Cooldown timer (12 seconds) to prevent spam
- Error/success messaging

**Flow:**
- User enters email → Supabase sends magic link
- User clicks link → redirected to `/auth/callback`
- Callback exchanges code for session → redirects to `/projects`

---

### 3. Projects Page (`/projects`)

**Purpose:** Project management hub

**Features:**
- **List existing projects** (fetched from `/api/projects`)
- **Create new project** form
  - Project name (required, min 2 chars)
  - Description (optional)
  - Creates project via `/api/projects` POST
  - Redirects to project detail page on success

**Components:**
- `ProjectsClient` - Client-side logic
- `CreateProjectForm` - Project creation form

**Data Flow:**
```
User fills form → POST /api/projects → Database insert → Redirect to /projects/[id]
```

---

### 4. Project Detail Page (`/projects/[id]`)

**Purpose:** Project workspace for dataset uploads and analysis

**Features:**
- **Project information display**
  - Project name and description
  - Project ID

- **Dataset Upload Interface**
  - Method selector (ERT/IP, Seismic, Magnetics, GPR, Gravity)
  - Format input (auto-detect, syscal, segy, etc.)
  - File picker for dataset file

- **Run Analysis Button**
  - Triggers complete workflow:
    1. Uploads file to Supabase Storage (`datasets-raw` bucket)
    2. Registers dataset in database (`/api/datasets` POST)
    3. Creates run record (`/api/runs` POST)
    4. Creates job in queue
    5. Redirects to run detail page

**Components:**
- `ProjectHubClient` - Main client component
- Handles file upload, dataset registration, run creation

**Workflow:**
```
1. User selects file + method + format
2. Click "Run Analysis"
3. File uploaded to: {user_id}/{project_id}/{timestamp}-{filename}
4. Dataset record created in DB
5. Run record created with config: {dataset_id, method, format, raw_uri}
6. Job created in queue (status: 'queued')
7. Redirect to /runs/{run_id}
```

---

### 5. Runs Page (`/runs`)

**Purpose:** View all runs and their status

**Features:**
- **List all runs** (fetched from `/api/runs`)
- **Auto-refresh** every 8 seconds
- **Manual refresh** button
- **Project filter** (via `?project={id}` query param)
- **Create new run** form (alternative to project hub)
  - Project selector
  - Workflow selector (ERT/IP, Seismic, Mag/Grav placeholders)
  - Config JSON editor
  - Creates run via `/api/runs` POST

**Status Display:**
- Color-coded status pills:
  - 🟢 `succeeded` - Green
  - 🔴 `failed` - Red
  - 🔵 `running` - Blue
  - ⚪ `queued` - Gray

**Components:**
- `RunsClient` - Client-side logic with polling
- `CreateRunForm` - Manual run creation form
- `StatusPill` - Status indicator component

**Data Flow:**
```
Page load → GET /api/runs → Display runs → Auto-refresh every 8s
```

---

### 6. Run Detail Page (`/runs/[id]`)

**Purpose:** Detailed view of a single run execution

**Features:**
- **Run Information**
  - Run ID, workflow name, status
  - Created timestamp
  - Config hash (placeholder)
  - Full config JSON display

- **Jobs List**
  - All jobs associated with this run
  - Job status, attempts, errors
  - Ordered by creation time

- **Artifacts List**
  - All artifacts produced by this run
  - Artifact type, URI, metadata
  - Links to artifact detail pages

- **Action Buttons** (`RunActionsClient`)
  - **Generate Interpretation** - AI-powered analysis
  - **Download ZIP** - Bundle all artifacts

**Components:**
- `RunActionsClient` - Action buttons and handlers
- Fetches data from `/api/runs/details?run_id={id}`

**Data Flow:**
```
Page load → GET /api/runs/details?run_id={id} → Display run + jobs + artifacts
```

---

### 7. Artifact Detail Page (`/artifacts/[id]`)

**Purpose:** View individual artifact details and preview

**Features:**
- **Metadata Display**
  - Artifact ID, type, URI
  - Storage bucket and path
  - JSON metadata

- **Preview Component**
  - **Images**: Direct image display
  - **PDFs**: Embedded iframe
  - **JSON**: Formatted JSON viewer
  - **Other**: "Preview not supported" message

- **Download Links**
  - Signed URL generation (120s expiry)
  - Direct download link
  - Open in new tab

**Components:**
- `ArtifactPreview` - Smart preview based on content type
- Fetches signed URLs from `/api/storage/signed-download`

**Supported Types:**
- Images: `.png`, `.jpg`, `.jpeg`, `.webp`
- PDFs: `.pdf`
- JSON: `.json`
- Others: Generic download only

---

### 8. Datasets Page (`/datasets`)

**Purpose:** View all uploaded datasets

**Features:**
- **List all datasets** (fetched from `/api/datasets`)
- **Dataset Information**
  - Method and format
  - Dataset ID
  - Raw URI

**Status:** Currently minimal - shows dataset registry
**Future:** Will show normalized datasets and ingestion status

---

### 9. Physics Page (`/physics`)

**Purpose:** Documentation page for physics methods

**Features:**
- **Theoretical Framework Overview**
  - Forward modeling
  - Inverse problems
  - Quality control
  - Uncertainty & provenance

**Status:** Placeholder/documentation page
**Content:** Lists planned sections but no detailed equations yet

---

## 🔌 API Endpoints

### Authentication
- **N/A** - Handled by Supabase Auth directly

### Projects
- `GET /api/projects` - List all user's projects
- `POST /api/projects` - Create new project
- `GET /api/projects/[id]/datasets` - Get datasets for a project

### Datasets
- `GET /api/datasets` - List all user's datasets
- `POST /api/datasets` - Register new dataset

### Runs
- `GET /api/runs` - List all user's runs
- `POST /api/runs` - Create new run
- `GET /api/runs/details?run_id={id}` - Get run details with jobs and artifacts
- `POST /api/runs/download-zip` - Generate signed URL for run ZIP bundle

### Jobs
- `GET /api/jobs?run_id={id}` - List jobs (optionally filtered by run)

### Artifacts
- `GET /api/artifacts?id={id}` - Get single artifact
- `GET /api/artifacts?run_id={id}` - List artifacts for a run

### Storage
- `POST /api/storage/signed-upload` - Generate signed upload URL
- `POST /api/storage/signed-download` - Generate signed download URL

### AI
- `POST /api/ai/interpret-run` - Generate AI interpretation of run results

### Health
- `GET /api/health` - Health check endpoint

---

## 🔄 Core Workflows

### Workflow 1: Dataset Upload & Analysis

**Trigger:** User uploads file in Project Hub

**Steps:**
1. **File Upload**
   - User selects file, method, format
   - File uploaded to Supabase Storage: `datasets-raw/{user_id}/{project_id}/{timestamp}-{filename}`
   - Storage path validated (must start with user ID)

2. **Dataset Registration**
   - POST `/api/datasets`
   - Creates dataset record with:
     - `project_id`, `method`, `format`
     - `raw_uri`: `supabase://datasets-raw/{path}`
     - `metadata`: filename, size, content_type

3. **Run Creation**
   - POST `/api/runs`
   - Creates run with:
     - `workflow_name`: e.g., `ert_qc` (based on method)
     - `config`: `{dataset_id, method, format, raw_uri}`
     - `status`: `queued`
     - `config_hash`: `"placeholder-hash"` ⚠️

4. **Job Creation**
   - Creates job record:
     - `run_id`: Links to run
     - `kind`: `workflow`
     - `status`: `queued`
     - `payload`: `{workflow_name, config}`

5. **Worker Processing** (Background)
   - Worker polls for queued jobs
   - Locks job via `lock_next_job()` RPC
   - Updates run status to `running`
   - Executes workflow (currently placeholder)
   - Creates artifacts
   - Updates run status to `succeeded` or `failed`

6. **User View Results**
   - Redirected to `/runs/{run_id}`
   - Sees run status, jobs, artifacts
   - Can download artifacts or generate interpretation

---

### Workflow 2: Manual Run Creation

**Trigger:** User creates run from `/runs` page

**Steps:**
1. User selects project, workflow, config JSON
2. POST `/api/runs` with manual config
3. Run and job created
4. Worker processes (same as Workflow 1, step 5)

---

### Workflow 3: AI Interpretation

**Trigger:** User clicks "Generate interpretation" on run detail page

**Steps:**
1. POST `/api/ai/interpret-run` with `run_id`
2. API fetches run and artifacts
3. Finds `qc_summary` artifact
4. Downloads QC JSON from Storage
5. Calls OpenAI API (GPT-4o-mini) with prompt:
   - Workflow name, run status
   - QC summary JSON
   - Instructions to return structured JSON
6. OpenAI returns interpretation:
   - `summary`: string
   - `key_findings`: string[]
   - `qc_flags`: string[]
   - `recommended_next_steps`: string[]
7. Saves interpretation as artifact:
   - Type: `interpretation`
   - Path: `{user_id}/{run_id}/interpretation/interpretation.json`
   - Bucket: `artifacts`
8. Creates artifact record in database
9. Redirects user to artifact page

**Requirements:**
- `OPENAI_API_KEY` environment variable must be set
- QC summary artifact must exist

---

### Workflow 4: Artifact Download

**Trigger:** User clicks download link on artifact page

**Steps:**
1. POST `/api/storage/signed-download`
   - Validates path starts with user ID
   - Creates signed URL (120s expiry)
2. Returns signed URL
3. User downloads file directly from Storage

---

### Workflow 5: ZIP Bundle Download

**Trigger:** User clicks "Download all results (ZIP)" on run detail page

**Steps:**
1. POST `/api/runs/download-zip` with `run_id`
2. API generates path: `{user_id}/{run_id}/bundle/results.zip`
3. Creates signed URL for ZIP file
4. **Note:** ZIP must be generated by worker (not yet implemented)

---

## 🐍 Python Worker System

### Worker Architecture

**Location:** `workers/python/worker/`

**Entry Point:** `main.py`

**Dependencies:**
- `supabase==2.6.0`
- `requests==2.32.3`

### Worker Loop

**Process:**
1. **Poll for Jobs**
   - Calls `lock_next_job()` RPC function
   - Atomically locks one queued job (SKIP LOCKED)
   - Returns job with `run_id` and `payload`

2. **Update Run Status**
   - Sets run status to `running`
   - Sets `started_at` timestamp

3. **Execute Workflow** (Currently Placeholder)
   - Reads `workflow_name` from payload
   - Should call appropriate workflow handler
   - **Current:** Only creates placeholder QC summary

4. **Create Artifacts**
   - Generates QC summary JSON
   - Computes SHA-256 hash for idempotency
   - Uploads to Storage: `artifacts/{user_id}/{run_id}/qc_summary/qc_summary.json`
   - Creates artifact record in database

5. **Update Status**
   - Sets job status to `succeeded`
   - Sets run status to `succeeded`
   - Sets `finished_at` timestamp

6. **Error Handling**
   - On exception: sets job and run status to `failed`
   - Stores error message in `last_error`

### Current Implementation Status

**✅ Implemented:**
- Job polling and locking
- Run status updates
- Artifact creation and upload
- Content hashing for idempotency
- Error handling

**❌ Not Implemented:**
- Actual data ingestion (`importer.py` is skeleton)
- Format detection
- Parsing logic
- Canonicalization
- Real QC metrics
- Physics computations

---

## 🔬 Physics Engine

### Location
`engine/kernel/python/geophos_engine/`

### Current Implementation

**Structure:**
- `forward/base.py` - Protocol definition for forward models
- `inversion/objective.py` - Objective function dataclass
- `uncertainty/base.py` - Uncertainty dataclass
- `registry/methods.py` - Method registry structure

**Status:** **Skeleton Only**
- No actual forward model implementations
- No inversion solvers
- No physics-specific code
- Registry exists but empty

**Intended Purpose:**
- Encapsulate physics models independent of UI/infrastructure
- Provide stable contracts for inversion and modeling
- Support multiple geophysical methods (ERT, IP, EM, seismic, etc.)

---

## 📦 Storage System

### Buckets

1. **`datasets-raw`**
   - Raw uploaded dataset files
   - Path structure: `{user_id}/{project_id}/{timestamp}-{filename}`
   - Private (RLS enforced)

2. **`datasets-norm`**
   - Normalized/canonical datasets (populated by workers)
   - Not yet used

3. **`artifacts`**
   - Workflow outputs (QC summaries, plots, interpretations, etc.)
   - Path structure: `{user_id}/{run_id}/{type}/{filename}`
   - Private (RLS enforced)

### Security

**RLS Policies:**
- Users can only access files under their own `{user_id}/` prefix
- Enforced at Storage level
- API routes validate path prefixes before signing URLs

---

## 🔐 Security Features

### Authentication
- Supabase Auth with magic links
- Session-based authentication
- Cookie-based session management

### Authorization
- Row-Level Security (RLS) on all database tables
- Users can only access their own data
- Workspace isolation enforced

### Storage Security
- Path prefix validation (must start with user ID)
- Signed URLs with expiration (120s default)
- Private buckets (not publicly accessible)

### API Security
- All API routes require authentication
- User ID validation on all operations
- Path prefix checks on storage operations

---

## 📊 Data Flow Summary

```
User Uploads File
    ↓
Storage (datasets-raw bucket)
    ↓
Dataset Record Created
    ↓
Run Record Created
    ↓
Job Created (queued)
    ↓
Worker Polls & Locks Job
    ↓
Worker Processes (placeholder)
    ↓
Artifacts Created & Uploaded
    ↓
Run Status: succeeded
    ↓
User Views Results
    ↓
Optional: AI Interpretation
    ↓
Optional: Download ZIP
```

---

## ⚠️ Current Limitations & Placeholders

### Critical Missing Features

1. **Data Ingestion**
   - `importer.py` is skeleton only
   - No format detection
   - No parsing logic
   - No canonicalization

2. **Physics Engine**
   - No forward model implementations
   - No inversion solvers
   - No actual geophysical computations

3. **QC Metrics**
   - Only placeholder JSON generated
   - No real quality control logic

4. **Config Hashing**
   - Hardcoded as `"placeholder-hash"`
   - Cannot verify reproducibility

5. **ZIP Generation**
   - Download endpoint exists but ZIP not generated by worker

### Partial Implementations

1. **Workflow Registry**
   - Structure exists but only placeholder workflows
   - No plugin loading mechanism

2. **AI Interpretation**
   - Fully implemented but requires QC artifact
   - Requires OpenAI API key

3. **Artifact Preview**
   - Supports images, PDFs, JSON
   - Other types show "not supported"

---

## 🎯 What the App Actually Does (Current State)

### ✅ Fully Functional

1. **User Management**
   - Sign up / sign in with email
   - Session management
   - Route protection

2. **Project Management**
   - Create projects
   - View projects
   - Project-based organization

3. **File Upload**
   - Upload dataset files
   - Store in Supabase Storage
   - Register in database

4. **Run Orchestration**
   - Create runs
   - Queue jobs
   - Track run status
   - View run details

5. **Artifact Management**
   - View artifacts
   - Preview images/PDFs/JSON
   - Download artifacts
   - Generate signed URLs

6. **AI Interpretation**
   - Generate interpretations from QC data
   - Save as artifacts
   - View interpretations

### ⚠️ Partially Functional

1. **Worker Processing**
   - Job queue works
   - Status updates work
   - But actual processing is placeholder

2. **Workflow Execution**
   - Workflow structure exists
   - But no real physics computations

### ❌ Not Functional

1. **Data Parsing**
   - No format detection
   - No parsing implementations

2. **Physics Computations**
   - No forward models
   - No inversions

3. **Real QC**
   - Only placeholder metrics

---

## 📝 Summary

**Geophysics OS** is a **well-architected platform** with:
- ✅ Complete UI/UX for project and run management
- ✅ Robust authentication and security
- ✅ Working job queue and worker infrastructure
- ✅ Artifact storage and retrieval
- ✅ AI interpretation capabilities

**However**, the **core scientific functionality** is not yet implemented:
- ❌ No actual data ingestion
- ❌ No physics computations
- ❌ No real QC metrics

The application is essentially a **sophisticated workflow orchestration system** waiting for the **scientific computing layer** to be built out.

---

*Last Updated: Based on codebase analysis as of current state*

