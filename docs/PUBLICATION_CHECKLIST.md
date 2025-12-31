# Publication Checklist for Geophysics OS

## Overview

This checklist ensures all requirements are met for publishing Geophysics OS results in peer-reviewed journals (e.g., SoftwareX, Computers & Geosciences, Journal of Applied Geophysics).

## Pre-Submission Requirements

### 1. Scientific Methodology Documentation ✅

- [ ] All geophysical methods documented with governing equations
- [ ] Model assumptions explicitly stated
- [ ] Forward modeling approach documented
- [ ] Inversion methodology documented (where applicable)
- [ ] QC methodology documented
- [ ] Citations included (textbooks + recent papers)

**Location**: `docs/physics/`

### 2. Reproducibility Evidence ✅

- [ ] Reproducibility guide complete
- [ ] Step-by-step reproduction procedure documented
- [ ] Determinism guarantees documented
- [ ] Example reproduction provided

**Location**: `docs/reproducibility.md`

### 3. Run Metadata Complete ✅

For each published run, verify:

- [ ] `config_hash` present and documented
- [ ] `workflow_version` present and documented
- [ ] `engine_version` present and documented
- [ ] `raw_sha256` present and matches dataset
- [ ] `normalized_sha256` present and matches normalized dataset
- [ ] All artifact `content_sha256` values present

### 4. Artifact Provenance Complete ✅

For each artifact, verify `metadata` includes:

- [ ] `workflow_name`
- [ ] `workflow_version`
- [ ] `engine_version` (if applicable)
- [ ] `config_hash` (if applicable)
- [ ] `raw_sha256` (if applicable)
- [ ] `normalized_sha256` (if applicable)
- [ ] `worker_id`
- [ ] `generated_at`

### 5. Reproducibility Test ✅

- [ ] Re-run workflow with identical config
- [ ] Verify artifact hashes match exactly
- [ ] Document any differences (if any)
- [ ] Provide reproduction script/instructions

### 6. Version Documentation ✅

Document all versions used:

- [ ] Python version
- [ ] NumPy version
- [ ] SciPy version
- [ ] NumPy version
- [ ] Other key library versions
- [ ] Workflow versions
- [ ] Engine versions

### 7. Dataset Documentation ✅

- [ ] Dataset source documented
- [ ] Dataset format documented
- [ ] Dataset processing documented
- [ ] Dataset hash verified
- [ ] Dataset available (or access instructions)

### 8. Configuration Documentation ✅

- [ ] All configuration parameters documented
- [ ] Default values documented
- [ ] Parameter sensitivity discussed (if applicable)
- [ ] Configuration hash verified

## Paper Requirements

### Abstract

- [ ] Platform purpose clearly stated
- [ ] Key features highlighted
- [ ] Reproducibility emphasized
- [ ] Target audience identified

### Introduction

- [ ] Problem context explained
- [ ] Motivation for platform
- [ ] Related work cited
- [ ] Contribution statement

### Methodology

- [ ] Physics documented (reference to physics docs)
- [ ] Forward modeling approach explained
- [ ] Inversion methodology explained (if applicable)
- [ ] QC methodology explained
- [ ] Reproducibility model explained

### Results

- [ ] Example workflows demonstrated
- [ ] QC results shown
- [ ] Inversion results shown (if applicable)
- [ ] Reproducibility demonstrated
- [ ] Performance metrics (if applicable)

### Discussion

- [ ] Limitations explicitly stated
- [ ] Future work discussed
- [ ] Comparison with existing tools (if applicable)

### Conclusion

- [ ] Summary of contributions
- [ ] Reproducibility emphasized
- [ ] Availability statement

## Supplementary Materials

### Required

- [ ] **ZIP bundle** with all artifacts and README
- [ ] **Reproduction script** (if applicable)
- [ ] **Dataset** (or access instructions)
- [ ] **Configuration files** (JSON)

### Optional

- [ ] **Video tutorial** (if applicable)
- [ ] **Extended examples** (if applicable)
- [ ] **Benchmark results** (if applicable)

## Code Availability

### Repository

- [ ] Code repository publicly available
- [ ] Repository includes all documentation
- [ ] Repository includes example datasets
- [ ] Repository includes reproduction scripts

### Version Tagging

- [ ] Publication version tagged (e.g., `v1.0.0`)
- [ ] Tag includes all required documentation
- [ ] Tag is reproducible (all dependencies specified)

### License

- [ ] License clearly stated
- [ ] License allows academic use
- [ ] License allows redistribution

## Review Readiness

### For Reviewers

- [ ] Documentation allows reviewer to understand methodology without code inspection
- [ ] Reproducibility procedure is clear and complete
- [ ] All claims are backed by evidence
- [ ] Limitations are explicitly stated

### For New Developers

- [ ] Documentation allows new developer to understand architecture
- [ ] Documentation allows new developer to add workflows
- [ ] Code is well-commented
- [ ] Tests are included

### For AI Agents

- [ ] Contracts are clearly documented
- [ ] Non-negotiables are explicitly stated
- [ ] Architecture is clearly explained
- [ ] Examples are provided

## Final Checklist

Before submission:

- [ ] All documentation complete
- [ ] All reproducibility tests passed
- [ ] All versions documented
- [ ] All artifacts include provenance
- [ ] Paper reviewed by co-authors
- [ ] Documentation reviewed
- [ ] Code reviewed
- [ ] Repository prepared
- [ ] License specified
- [ ] Supplementary materials prepared

## Submission

### Target Journals

- **SoftwareX**: Software tools and applications
- **Computers & Geosciences**: Computational geoscience
- **Journal of Applied Geophysics**: Applied geophysics methods

### Required Statements

- [ ] **Reproducibility statement**: "All results are fully reproducible. See reproducibility guide."
- [ ] **Availability statement**: "Code available at [repository URL]"
- [ ] **Version statement**: "Results generated with Geophysics OS v[version]"

## Post-Submission

### If Accepted

- [ ] Update repository with publication citation
- [ ] Create DOI for repository (if applicable)
- [ ] Update documentation with citation
- [ ] Archive publication version

### If Revisions Requested

- [ ] Address reviewer comments
- [ ] Update documentation as needed
- [ ] Re-run reproducibility tests
- [ ] Update version if needed

## See Also

- [Reproducibility Guide](./reproducibility.md)
- [Physics Documentation](./physics/README.md)
- [Documentation Index](./INDEX.md)

