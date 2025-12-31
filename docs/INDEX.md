# Geophysics OS Documentation Index

## Overview

This index provides quick access to all Geophysics OS documentation, organized by audience and topic.

## For Scientists & Researchers

### Physics & Methodology
- [Physics Documentation Overview](./physics/README.md) - All geophysical methods
- [ERT/IP Physics](./physics/ert_ip.md) - Electrical resistivity and induced polarization
- [Seismic Physics](./physics/seismic.md) - Seismic wave propagation
- [GPR Physics](./physics/gpr.md) - Ground penetrating radar
- [Magnetics Physics](./physics/magnetics.md) - Magnetic field methods
- [Gravity Physics](./physics/gravity.md) - Gravity field methods
- [EM Physics](./physics/em.md) - Electromagnetic methods

### Reproducibility
- [Reproducibility Guide](./reproducibility.md) - Step-by-step reproduction procedure

## For Users

### Getting Started
- [Getting Started Guide](./user/getting_started.md) - First steps with Geophysics OS

### Workflows
- [QC Workflows](./user/qc_workflows.md) - Quality control workflows
- [Inversion Workflows](./user/inversion_workflows.md) - Inversion workflows
- [AI Interpretation](./user/interpretation.md) - AI-assisted interpretation
- [Download and Bundles](./user/download_and_bundles.md) - Downloading results

## For Developers

### Architecture
- [System Architecture](./developer/architecture.md) - Four-layer architecture
- [Worker Architecture Contract](./developer/worker_contract.md) - Worker contracts
- [Supabase Operating Guide](./developer/supabase_guide.md) - Database and storage
- [Adding New Workflows](./developer/add_new_workflow.md) - Workflow development guide

### API
- [API Documentation](./api/README.md) - REST API reference

## For AI Agents

### Critical Contracts
- [Worker Architecture Contract](./developer/worker_contract.md) - **MUST READ** before modifying workers
- [Supabase Operating Guide](./developer/supabase_guide.md) - **MUST READ** before database changes
- [System Architecture](./developer/architecture.md) - Understand separation of concerns

### Development Rules
- **Never trust payload** for `workspace_id` or `created_by`
- **Engine is pure**: No Supabase, storage, network, filesystem writes
- **Deterministic outputs**: Same inputs → identical outputs
- **Idempotent artifacts**: Check existence before creating

## Reference Documentation

### Existing Guides
- [Supabase Operating Guide](../SUPABASE_OPERATING_GUIDE.md) - Authoritative Supabase reference
- [Architecture Alignment](../ARCHITECTURE_ALIGNMENT.md) - Architectural decisions
- [Application Functionality](../APPLICATION_FUNCTIONALITY.md) - Application features

### Phase Documentation
- [Phase 6 Changelog](../PHASE6_CHANGELOG.md) - Advanced platform capabilities
- [Phase 6 New Workflows](../PHASE6_NEW_WORKFLOWS.md) - New workflows and artifacts

## Quick Links by Task

### I want to...
- **Understand the physics**: [Physics Documentation](./physics/README.md)
- **Reproduce a run**: [Reproducibility Guide](./reproducibility.md)
- **Use the platform**: [Getting Started](./user/getting_started.md)
- **Add a workflow**: [Adding New Workflows](./developer/add_new_workflow.md)
- **Understand the architecture**: [System Architecture](./developer/architecture.md)
- **Use the API**: [API Documentation](./api/README.md)

## Publication Resources

- [Publication Checklist](./PUBLICATION_CHECKLIST.md) - Checklist for journal submission

