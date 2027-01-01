# Geophysics OS

> **Current recovery/release scope (R10C2 functionally accepted; R10C3 candidate):** ERT quality control, observation-package admission and verified QC-only export in disposable CI. Other listed methods, modelling and inversion are research capabilities, not enabled hosted workflows. No public field inversion or AI interpretation is available. External staging and public deployment remain blocked pending security and operational clearance. See [R10C3 security and staging](docs/recovery/R10C3_security_and_staging.md), [R10C2 operational readiness](docs/recovery/R10C2_operational_readiness.md), [R10C1 release preflight](docs/recovery/R10C1_release_preflight.md), [release roadmap](docs/recovery/RELEASE_ROADMAP.md) and [validation matrix](docs/recovery/VALIDATION_MATRIX.md). Historical Fly.io and production deployment commands are superseded by the release runbooks.


## A Unified, Cloud‑Native Operating System for Geophysical Data, Workflows, and Physics‑Driven Inference

---

## 1. Executive Summary

**Geophysics OS** is a cloud‑native, physics‑aware digital platform designed to standardize, execute, and scale geophysical data workflows end‑to‑end. It is not a single application or inversion tool; it is an **operating system layer** for geophysics.

The platform integrates:

* Data ingestion and canonicalization
* Physics‑based forward and inverse modeling
* Quality control and uncertainty‑aware analysis
* Reproducible, auditable computational workflows
* A modern web‑based control plane

The system is designed for researchers, consultants, and institutions who require **reproducibility, traceability, and computational rigor** across diverse geophysical modalities (ERT, IP, EM, seismic, gravity, magnetics).

This document serves as:

* A technical and conceptual background for academic publication
* A system‑level design explanation for collaborators
* A persistent onboarding artifact for AI coding agents and future contributors

---

## 2. Problem Context and Motivation

Modern geophysical practice suffers from fragmentation:

* File‑based workflows with poor provenance
* Vendor‑locked processing tools
* Limited reproducibility of inversion results
* Weak coupling between physics theory and digital infrastructure

Geophysics OS addresses this by introducing a **platform abstraction** where geophysical workflows are treated as **versioned, auditable computational runs**, governed by explicit physics models and standardized data contracts.

---

## 3. Conceptual Architecture Overview

Geophysics OS is structured around three core layers:

### 3.1 Control Plane (User & Orchestration Layer)

* Manages users, projects, datasets, and runs
* Defines *what* should be executed and *with what configuration*
* Implemented as a web application and API

### 3.2 Data & Compute Plane (Execution Layer)

* Executes ingestion, processing, QC, and modeling jobs
* Converts raw geophysical data into canonical representations
* Produces artifacts (plots, reports, normalized datasets)

### 3.3 Physics Engine (Scientific Kernel)

* Encodes forward models, objective functions, and uncertainty frameworks
* Provides a formal interface between physics theory and computation

---

## 4. Physics and Theoretical Framework

### 4.1 Governing Philosophy

Geophysics OS treats geophysical interpretation as a **model‑based inference problem**:

> Observations = Physics Model + Noise + Uncertainty

Rather than embedding ad‑hoc processing scripts, the platform enforces explicit modeling assumptions at every stage.

### 4.2 Forward Modeling

Forward models map subsurface parameters to observables:

* Electrical resistivity → apparent resistivity
* Chargeability → IP decay curves
* Conductivity → EM responses

In the system, forward models are abstracted as callable, versioned entities with defined inputs and outputs.

### 4.3 Inverse Problems

Inversion is treated as an optimization problem:

Minimize:

* Data misfit (objective function)
* Subject to physical constraints and regularization

The engine is designed to support:

* Deterministic inversion
* Stochastic and Bayesian formulations
* Multi‑physics joint inversion (future extension)

### 4.4 Uncertainty and Quality Control

Uncertainty is not optional. The platform assumes:

* Measurement noise
* Model non‑uniqueness
* Numerical approximation error

QC artifacts and uncertainty metrics are first‑class outputs of every run.

---

## 5. Folder Structure and Codebase Anatomy

The repository is organized as a **monorepo**, separating concerns clearly.

---

## 5.1 Root Level

```
geophysics-os/
├── apps/
├── workers/
├── engine/
├── plugins/
├── supabase/
├── .github/
├── package.json
├── README.md
```

---

## 5.2 apps/ — Control Plane Applications

### apps/web/nextjs-app

This is the primary **control plane UI and API**.

Key responsibilities:

* User authentication
* Project and dataset management
* Run orchestration
* Artifact browsing and download

#### Structure:

```
apps/web/nextjs-app/src/
├── app/
│   ├── projects/
│   ├── runs/
│   ├── datasets/
│   ├── artifacts/
│   ├── api/
│   └── login/
├── components/
├── lib/
└── styles/
```

* `app/` uses the Next.js App Router
* `api/` exposes server‑side endpoints for job creation and storage signing
* `components/` contains reusable UI primitives
* `lib/` encapsulates Supabase and utility logic

---

## 5.3 supabase/ — Data Layer and Governance

This folder defines the **persistent state model**.

```
supabase/
├── migrations/
└── seed.sql
```

### Migrations define:

* Projects
* Runs (execution units)
* Jobs (worker‑level tasks)
* Artifacts (immutable outputs)
* Row‑level security policies

The database enforces:

* User isolation
* Provenance tracking
* Concurrency control via job locking

---

## 5.4 workers/ — Data and Compute Plane

This is where **execution happens**.

```
workers/python/worker/
├── importer.py
├── parsers/
├── canonical/
├── qc/
└── utils/
```

### importer.py

* Entry point for dataset ingestion and run execution
* Responsible for orchestrating parsing, canonicalization, QC, and artifact upload

### parsers/

* Format‑specific parsers (e.g., ERT CSV, IP decay files)
* Converts raw vendor data into intermediate representations

### canonical/

* Defines canonical geophysical data schemas
* Ensures all downstream physics operates on standardized structures

### qc/

* Quality control logic
* Plot generation, summary statistics, sanity checks

---

## 5.5 engine/ — Physics Engine (Scientific Kernel)

This is the **core intellectual layer** of Geophysics OS.

```
engine/kernel/python/geophos_engine/
├── forward.py
├── objective.py
├── uncertainty.py
├── registry.py
└── types.py
```

### Purpose

* Encapsulate physics models independent of UI or infrastructure
* Provide stable contracts for inversion and modeling

### forward.py

* Abstract definitions of forward models

### objective.py

* Objective functions for inversion and fitting

### uncertainty.py

* Structures for uncertainty quantification

### registry.py

* Model and solver registration mechanism

This engine is intentionally modular to support future expansion into advanced inversion methods.

---

## 5.6 plugins/ — Extensibility Layer

```
plugins/
└── _template/
```

Plugins enable:

* New geophysical methods
* Custom workflows
* Domain‑specific processing logic

Each plugin is expected to declare:

* Supported data types
* Required inputs
* Produced artifacts
* Physics dependencies

---

## 6. Reproducibility and Provenance Model

Every computational action in Geophysics OS produces:

* A run record
* Immutable artifacts
* Configuration snapshots

This enables:

* Exact reruns
* Auditable scientific workflows
* Long‑term data stewardship

---

## 7. Intended Use Cases

* Academic research and publication
* Environmental and hydrogeophysical studies
* Engineering site investigations
* Teaching and training in applied geophysics
* Collaborative, multi‑institution projects

---

## 8. Roadmap Orientation (Non‑Exhaustive)

* Full ERT/IP inversion workflows
* Bayesian uncertainty propagation
* Joint inversion across modalities
* HPC and cloud auto‑scaling
* AI‑assisted interpretation layers

---

## 9. Positioning Statement

Geophysics OS is not a replacement for geophysicists. It is a **computational substrate** that allows geophysicists to work with the same rigor, scalability, and reproducibility expected in modern computational science.

It bridges physics theory, data engineering, and cloud infrastructure into a single, coherent system.

---

## 10. Documentation

### For Scientists & Researchers

- **[Physics Documentation](docs/physics/README.md)** - Scientific methodology for all geophysical methods
- **[Reproducibility Guide](docs/reproducibility.md)** - Step-by-step reproduction procedure

### For Users

- **[Getting Started](docs/user/getting_started.md)** - First steps with Geophysics OS
- **[QC Workflows](docs/user/qc_workflows.md)** - Quality control workflows
- **[Inversion Workflows](docs/user/inversion_workflows.md)** - Inversion workflows
- **[AI Interpretation](docs/user/interpretation.md)** - AI-assisted interpretation
- **[Download and Bundles](docs/user/download_and_bundles.md)** - Downloading results

### For Developers

- **[System Architecture](docs/developer/architecture.md)** - Four-layer architecture
- **[Worker Architecture Contract](docs/developer/worker_contract.md)** - Worker contracts
- **[Supabase Operating Guide](docs/developer/supabase_guide.md)** - Database and storage
- **[Adding New Workflows](docs/developer/add_new_workflow.md)** - Workflow development guide
- **[API Documentation](docs/api/README.md)** - REST API reference

### Documentation Index

- **[Complete Documentation Index](docs/INDEX.md)** - All documentation organized by topic
- **[Publication Checklist](docs/PUBLICATION_CHECKLIST.md)** - Checklist for journal submission

---

*End of documentation.*

**Current deployment direction:** [R10C3.1 credential containment and cloud transition](docs/recovery/R10C31_cloud_transition.md) supersedes historical Fly.io deployment recipes for new staging. No live deployment is authorized by repository CI.
