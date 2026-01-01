# 2D/3D Output Support Implementation Plan

## Executive Summary

This document outlines the design for adding 2D and 3D output support to Geophysics OS without breaking existing platform contracts. The plan prioritizes **2D as the primary near-term target** (with ERT as reference implementation) and makes the system **3D-ready** through schema extensions. For 3D, we focus on **MVP workflows with gravity/magnetics voxel forward + inversion** as the most tractable path, producing 3D volume artifacts (VTK/HDF5/NPY) and slice plots.

**Critical Constraint:** We do NOT claim full 3D ERT capability unless a 3D Poisson solver and inversion are implemented.

---

## 1. Current State Analysis

### 1.1 Existing Architecture

**Forward Models:**
- ERT: 2D FDM (`ert_2d_fdm:1.0.0`) - reference-grade
- IP: Time-domain Cole-Cole (`ip_td_colecole:1.0.0`) - reference-grade
- Magnetics: 2D prism/dipole (`magnetics_2d_prism:1.0.0`) - baseline
- Gravity: 2D slab/prism (`gravity_2d_slab:1.0.0`) - baseline
- Seismic: 1D travel-time (`seismic_1d_traveltime:1.0.0`) - baseline
- GPR: 1D reflectivity (`gpr_1d_reflectivity:1.0.0`) - baseline
- EM: 1D layered (`em_1d_layered:1.0.0`) - baseline

**Inversion:**
- ERT: Reference-grade Gauss-Newton (`ert:gauss_newton:1.0.0`)
- Others: Baseline stubs

**Data Structures:**
- `ForwardInputs`: `{method, geometry, subsurface, metadata}`
- `ForwardOutputs`: `{predicted, diagnostics, units, provenance}`
- `InversionOutputs`: `{model_estimate, predicted, misfit_history, ...}`
- Canonical schemas: `ERTCanonical` with electrode positions `[(x, z), ...]`

**Artifacts:**
- Current: JSON-based inversion models
- Plots: PNG/PDF (2D sections)
- No explicit dimensionality metadata

### 1.2 Key Observations

1. **Geometry is implicit**: Electrode positions are `(x, z)` tuples, but no explicit CRS or dimensionality declaration
2. **Subsurface models**: Currently 2D arrays or homogeneous values
3. **No 3D mesh representation**: Mesh is built on-the-fly in forward models
4. **Artifacts are method-agnostic**: JSON structure doesn't encode spatial dimensionality
5. **Contracts are flexible**: `Dict[str, Any]` allows extension without breaking changes

---

## 2. Design Principles

### 2.1 Non-Negotiable Constraints

1. **No Breaking Changes**: All existing workflows must continue to work
2. **Backward Compatibility**: 2D-only workflows remain valid
3. **Contract Preservation**: `ForwardInputs`, `ForwardOutputs`, `InversionOutputs` remain `Dict[str, Any]`
4. **Schema Evolution**: Add optional fields, never remove required ones
5. **Provenance Integrity**: All outputs must include dimensionality metadata

### 2.2 Extension Strategy

**Additive Only:**
- New optional fields in schemas
- New model versions (e.g., `ert_3d_fdm:1.0.0`)
- New artifact types (e.g., `inversion_model_3d`, `volume_vtk`)
- New workflow variants (e.g., `gravity_3d_inversion`)

**Backward Compatible:**
- 2D models work without 3D fields
- Existing artifacts remain valid
- Default behavior unchanged

---

## 3. Schema Extensions for 3D Geometry

### 3.1 Geometry Schema Enhancement

**Current (implicit 2D):**
```python
geometry = {
    "electrodes": [(x, z), ...],  # 2D implicit
    "measurements": [...]
}
```

**Extended (explicit 2D/3D with CRS):**
```python
geometry = {
    # Spatial metadata (NEW - optional for backward compat)
    "spatial": {
        "dimensionality": "2d" | "3d",  # Required for 3D, optional for 2D (defaults to "2d")
        "crs": {  # Coordinate Reference System (NEW)
            "type": "proj" | "epsg" | "local",
            "code": "EPSG:4326" | "EPSG:32633" | None,  # WGS84, UTM, etc.
            "units": "m" | "ft" | "km",
            "origin": [x0, y0, z0] | None,  # Local origin if local CRS
        },
        "bounds": {  # Spatial extent (NEW)
            "x_min": float, "x_max": float,
            "y_min": float, "y_max": float,  # NEW for 3D
            "z_min": float, "z_max": float,
        }
    },
    
    # Electrode positions (EXTENDED)
    "electrodes": [
        (x, z) | (x, y, z),  # 2D or 3D coordinates
        ...
    ],
    # OR explicit format (NEW - recommended for 3D):
    "electrodes_explicit": [
        {"x": float, "y": float | None, "z": float, "id": int},
        ...
    ],
    
    "measurements": [...]
}
```

**Backward Compatibility:**
- If `spatial` is missing, assume `dimensionality="2d"`, `crs=None`, `units="m"`
- If `electrodes` are `(x, z)` tuples, infer 2D
- If `electrodes` are `(x, y, z)` tuples, infer 3D (with validation)

### 3.2 Subsurface Model Schema Enhancement

**Current (2D implicit):**
```python
subsurface = {
    "resistivity": 2D_array | dict,
    "domain": {"x_min": float, "x_max": float, "z_min": float, "z_max": float}
}
```

**Extended (2D/3D explicit):**
```python
subsurface = {
    # Model parameter (resistivity, density, susceptibility, etc.)
    "resistivity": 2D_array | 3D_array | dict,
    
    # Mesh/Grid definition (EXTENDED)
    "mesh": {
        "type": "structured" | "unstructured" | "voxel",
        "dimensionality": "2d" | "3d",
        
        # Structured grid (NEW for 3D)
        "grid": {
            "x": [x0, x1, ..., xN],  # Grid nodes
            "y": [y0, y1, ..., yM] | None,  # NEW for 3D
            "z": [z0, z1, ..., zK],
        },
        
        # OR voxel grid (NEW - for 3D gravity/magnetics)
        "voxel": {
            "nx": int, "ny": int, "nz": int,
            "x_min": float, "x_max": float,
            "y_min": float, "y_max": float,
            "z_min": float, "z_max": float,
            "values": 3D_array,  # Shape: (nz, ny, nx) or (nx, ny, nz)
        },
        
        # OR unstructured (future)
        "unstructured": {
            "nodes": [[x, y, z], ...],
            "cells": [[node_idx, ...], ...],
        }
    },
    
    # Domain bounds (EXTENDED - now includes y)
    "domain": {
        "x_min": float, "x_max": float,
        "y_min": float | None, "y_max": float | None,  # NEW for 3D
        "z_min": float, "z_max": float,
    }
}
```

**Backward Compatibility:**
- If `mesh` is missing, infer from `domain` and array shape
- If `y_min`/`y_max` missing, assume 2D (y=0 plane)
- 2D arrays work as-is (extended to 3D when needed)

### 3.3 ForwardOutputs Schema Enhancement

**Add dimensionality metadata:**
```python
ForwardOutputs = {
    "predicted": {...},
    "diagnostics": {...},
    "units": {...},
    "provenance": {
        ...,
        "dimensionality": "2d" | "3d",  # NEW
        "spatial_bounds": {...},  # NEW
    }
}
```

### 3.4 InversionOutputs Schema Enhancement

**Add model dimensionality:**
```python
InversionOutputs = {
    "model_estimate": {
        "parameters": 2D_array | 3D_array,
        "dimensionality": "2d" | "3d",  # NEW
        "mesh": {...},  # NEW - mesh definition
        "spatial_bounds": {...},  # NEW
    },
    ...
}
```

---

## 4. 2D Implementation Path (Primary Target)

### 4.1 ERT 2D Reference Implementation

**Current State:**
- `ert_2d_fdm:1.0.0` exists and works
- Uses implicit 2D geometry `[(x, z), ...]`
- Produces 2D resistivity models

**Enhancement Goals:**
1. **Explicit 2D metadata**: Add `spatial.dimensionality="2d"` to all outputs
2. **CRS support**: Add optional CRS metadata (even for 2D)
3. **2D artifact formats**: Ensure plots and models explicitly declare 2D
4. **2D mesh serialization**: Export 2D mesh structure for visualization

**Implementation Steps:**

**Step 1: Schema Migration (Non-Breaking)**
- Update `ERT2DForwardModel` to add `spatial` metadata to outputs
- Update `ERTInversion` to include dimensionality in model estimates
- Add validation: ensure 2D inputs produce 2D outputs

**Step 2: Canonical Schema Update**
- Extend `ERTCanonical` with optional `spatial` field
- Add `electrode_positions_3d` field (optional, for future 3D)
- Maintain backward compatibility: existing datasets work

**Step 3: Artifact Enhancement**
- Add `dimensionality: "2d"` to inversion model JSON
- Generate 2D-specific plots (pseudosections, resistivity sections)
- Export 2D mesh as JSON/GeoJSON for visualization

**Step 4: Documentation**
- Document 2D assumptions explicitly
- Add examples of 2D ERT workflows
- Clarify when 3D ERT would be needed

### 4.2 2D Artifact Formats

**Inversion Model (JSON):**
```json
{
  "model_estimate": {
    "resistivity": [[...], ...],  // 2D array
    "dimensionality": "2d",
    "mesh": {
      "type": "structured",
      "grid": {
        "x": [...],
        "z": [...]
      }
    },
    "spatial_bounds": {
      "x_min": 0.0, "x_max": 100.0,
      "z_min": 0.0, "z_max": 50.0
    }
  },
  ...
}
```

**Plots:**
- Pseudosection (2D): `apparent_resistivity_pseudosection.png`
- Resistivity section (2D): `resistivity_section_2d.png`
- Mesh visualization (2D): `mesh_2d.png`

---

## 5. 3D Implementation Path (MVP: Gravity/Magnetics)

### 5.1 Why Gravity/Magnetics First?

**Tractability:**
1. **Linear forward problem**: Gravity/magnetics are linear (no iterative solver needed)
2. **Voxel-based**: Natural 3D representation (rectangular prisms)
3. **Simpler inversion**: Can use existing Gauss-Newton framework
4. **No complex PDEs**: Unlike ERT (Poisson equation) or Seismic (wave equation)

**Current Baseline:**
- `magnetics_2d_prism:1.0.0` - already uses 3D body definitions
- `gravity_2d_slab:1.0.0` - already uses 3D body definitions
- Easy to extend to full 3D voxel forward

### 5.2 3D Gravity Forward Model

**New Model:** `gravity_3d_voxel:1.0.0`

**Input Schema:**
```python
inputs = {
    "geometry": {
        "spatial": {
            "dimensionality": "3d",
            "crs": {...},
            "bounds": {"x_min": ..., "x_max": ..., "y_min": ..., "y_max": ..., "z_min": ..., "z_max": ...}
        },
        "stations": [
            {"x": float, "y": float, "z": float},
            ...
        ]
    },
    "subsurface": {
        "density": {
            "mesh": {
                "type": "voxel",
                "voxel": {
                    "nx": 50, "ny": 50, "nz": 30,
                    "x_min": 0.0, "x_max": 100.0,
                    "y_min": 0.0, "y_max": 100.0,
                    "z_min": 0.0, "z_max": 50.0,
                    "values": 3D_array  # Shape: (nz, ny, nx) - density contrast
                }
            }
        }
    }
}
```

**Forward Computation:**
- For each station: sum gravity anomaly from all voxels
- Use analytical formula for rectangular prism (Bouguer slab approximation)
- Output: `predicted["gravity_anomaly"]` - 1D array per station

**Implementation:**
- Extend existing `Gravity2DForwardModel` → `Gravity3DVoxelForwardModel`
- Use vectorized NumPy operations for efficiency
- Validate: 3D input → 3D output

### 5.3 3D Magnetics Forward Model

**New Model:** `magnetics_3d_voxel:1.0.0`

**Similar structure to gravity:**
- Voxel-based susceptibility model
- Magnetic anomaly computation per station
- Vectorized forward computation

### 5.4 3D Gravity/Magnetics Inversion

**New Solver:** `gravity:gauss_newton_3d:1.0.0` / `magnetics:gauss_newton_3d:1.0.0`

**Inversion Strategy:**
1. **Parameterization**: Log-space for density/susceptibility (positivity)
2. **Regularization**: 3D smoothness (Tikhonov with 3D Laplacian)
3. **Jacobian**: Finite-difference approximation (or analytical if tractable)
4. **Mesh**: Use same voxel grid as forward model

**Output:**
- 3D density/susceptibility model (voxel array)
- Convergence history
- Predicted vs observed anomalies

### 5.5 3D Artifact Formats

**Volume Artifacts (NEW):**

1. **VTK (Visualization Toolkit)**
   - Format: `.vtk` (legacy) or `.vtu` (unstructured) or `.vtr` (rectilinear)
   - Use `.vtr` for voxel grids (rectilinear)
   - Contains: coordinates, scalar field (density/susceptibility)
   - Tools: ParaView, VisIt, VTK readers

2. **HDF5 (Hierarchical Data Format)**
   - Format: `.h5` or `.hdf5`
   - Structure:
     ```
     /model
       /density (or /susceptibility)
       /mesh
         /x, /y, /z
       /metadata
     ```
   - Advantages: Compression, chunking, metadata
   - Tools: h5py, HDFView

3. **NPY (NumPy)**
   - Format: `.npy` (single array) or `.npz` (multiple arrays)
   - Simple, Python-native
   - Include metadata JSON alongside

**Slice Plots (2D projections of 3D):**
- Horizontal slices: `density_slice_z=10m.png`
- Vertical slices: `density_slice_x=50m.png`, `density_slice_y=50m.png`
- Isosurfaces: `density_isosurface_0.1gcc.png` (3D rendering)

**Artifact Structure:**
```
inversion_model_3d.json  # Metadata + provenance
volume_density.vtr       # VTK rectilinear grid
volume_density.h5        # HDF5 format
volume_density.npz       # NumPy compressed
slices/
  horizontal_z_10m.png
  horizontal_z_20m.png
  vertical_x_50m.png
  vertical_y_50m.png
isosurface_0.1gcc.png    # 3D isosurface plot
```

### 5.6 3D ERT: Future Work (NOT MVP)

**Why NOT in MVP:**
- Requires 3D Poisson solver (finite element/volume)
- Complex boundary conditions
- Much larger computational cost
- Requires specialized mesh generation

**When to Implement:**
- After 3D gravity/magnetics proven
- If user demand justifies complexity
- With proper 3D mesh generation tools

**What to Claim:**
- ✅ "3D gravity inversion available"
- ✅ "3D magnetics inversion available"
- ❌ "3D ERT inversion available" (unless actually implemented)
- ✅ "2D ERT inversion available" (current)

---

## 6. Implementation Phases

### Phase 1: Schema Extensions (Foundation)
**Goal:** Make system 3D-ready without breaking changes

**Tasks:**
1. Extend `ForwardInputs` geometry schema (add optional `spatial` field)
2. Extend `ForwardOutputs` (add `dimensionality` to provenance)
3. Extend `InversionOutputs` (add `dimensionality` and `mesh` to model_estimate)
4. Update canonical schemas (ERT, Gravity, Magnetics) with optional 3D fields
5. Add validation: ensure dimensionality consistency

**Deliverables:**
- Updated type definitions (backward compatible)
- Validation functions
- Migration guide for existing data

**Timeline:** 1-2 weeks

### Phase 2: 2D Explicit Metadata (ERT Reference)
**Goal:** Make 2D explicit and well-documented

**Tasks:**
1. Update `ERT2DForwardModel` to add `spatial.dimensionality="2d"` to outputs
2. Update `ERTInversion` to include dimensionality in model estimates
3. Generate 2D-specific artifacts (pseudosections, sections)
4. Export 2D mesh structure
5. Documentation: 2D ERT workflow guide

**Deliverables:**
- Enhanced ERT 2D forward model
- Enhanced ERT 2D inversion
- 2D artifact examples
- Documentation

**Timeline:** 2-3 weeks

### Phase 3: 3D Gravity Forward (MVP Start)
**Goal:** Working 3D gravity forward model

**Tasks:**
1. Implement `Gravity3DVoxelForwardModel`
2. Voxel grid input/output
3. Vectorized forward computation
4. Tests: compare with analytical solutions
5. Register: `gravity:gravity_3d_voxel:1.0.0`

**Deliverables:**
- 3D gravity forward model
- Tests and validation
- Example workflows

**Timeline:** 2-3 weeks

### Phase 4: 3D Magnetics Forward
**Goal:** Working 3D magnetics forward model

**Tasks:**
1. Implement `Magnetics3DVoxelForwardModel`
2. Similar structure to gravity
3. Tests and validation
4. Register: `magnetics:magnetics_3d_voxel:1.0.0`

**Deliverables:**
- 3D magnetics forward model
- Tests

**Timeline:** 1-2 weeks

### Phase 5: 3D Gravity Inversion
**Goal:** Working 3D gravity inversion

**Tasks:**
1. Extend Gauss-Newton solver for 3D
2. 3D regularization (3D Laplacian)
3. Voxel parameterization
4. Tests: synthetic and real data
5. Register: `gravity:gauss_newton_3d:1.0.0`

**Deliverables:**
- 3D gravity inversion solver
- Inversion workflow
- Tests

**Timeline:** 3-4 weeks

### Phase 6: 3D Magnetics Inversion
**Goal:** Working 3D magnetics inversion

**Tasks:**
1. Similar to gravity inversion
2. Susceptibility parameterization
3. Tests
4. Register: `magnetics:gauss_newton_3d:1.0.0`

**Deliverables:**
- 3D magnetics inversion solver
- Tests

**Timeline:** 2-3 weeks

### Phase 7: 3D Artifact Generation
**Goal:** Volume artifacts and slice plots

**Tasks:**
1. VTK export (`.vtr` format)
2. HDF5 export (`.h5` format)
3. NPY export (`.npz` format)
4. Slice plot generation (horizontal, vertical)
5. Isosurface rendering (optional)
6. Artifact metadata (provenance, CRS, bounds)

**Deliverables:**
- Volume artifact exporters
- Slice plot generators
- Documentation

**Timeline:** 2-3 weeks

### Phase 8: Integration & Testing
**Goal:** End-to-end 3D workflows

**Tasks:**
1. Workflow integration (QC → Inversion → UQ → Interpretation)
2. End-to-end tests
3. Performance optimization
4. Documentation: 3D workflow guide
5. Examples: synthetic and real data

**Deliverables:**
- Complete 3D workflows
- Tests
- Documentation
- Examples

**Timeline:** 2-3 weeks

---

## 7. Technical Considerations

### 7.1 Memory Management

**3D Models:**
- Voxel grid: `nx × ny × nz` parameters
- Example: 100×100×50 = 500,000 parameters
- Memory: ~4 MB (float32) per model
- Inversion: Jacobian matrix = `n_obs × n_params` = potentially large

**Strategies:**
- Use sparse matrices for regularization
- Chunked HDF5 for large models
- Streaming for very large datasets

### 7.2 Computational Cost

**3D Forward:**
- Gravity/Magnetics: O(n_stations × n_voxels) - linear
- Can be vectorized efficiently

**3D Inversion:**
- Jacobian computation: O(n_stations × n_voxels) per iteration
- Matrix solve: O(n_params³) worst case
- Use iterative solvers for large problems

### 7.3 Validation & Testing

**Forward Models:**
- Compare with analytical solutions (point mass, sphere)
- Compare with published benchmarks
- Convergence tests (mesh refinement)

**Inversion:**
- Synthetic tests: known model → data → inversion → recovered model
- Resolution tests: checkerboard patterns
- Real data validation (if available)

### 7.4 Visualization

**2D:**
- Existing: matplotlib, plotly
- Pseudosections, sections

**3D:**
- Slices: matplotlib (2D projections)
- Volume: ParaView, VisIt (VTK)
- Web: Three.js, Plotly 3D (for interactive)

---

## 8. Migration Strategy

### 8.1 Existing Data

**No Migration Required:**
- Existing 2D datasets work as-is
- Existing artifacts remain valid
- Old workflows continue to function

**Optional Enhancement:**
- Add `spatial.dimensionality="2d"` to existing canonical datasets (backfill)
- Add CRS metadata if known
- Re-export artifacts with new metadata (optional)

### 8.2 Workflow Evolution

**2D Workflows:**
- Continue to work unchanged
- Can optionally add CRS metadata
- Outputs explicitly marked as 2D

**3D Workflows:**
- New workflow variants: `gravity_3d_inversion`, `magnetics_3d_inversion`
- Require 3D geometry input
- Produce 3D artifacts

### 8.3 API Evolution

**Backward Compatible:**
- All existing API endpoints work
- New optional parameters for 3D
- New artifact types for 3D volumes

**New Endpoints (Optional):**
- `/api/runs/{id}/artifacts/volume` - get volume artifacts
- `/api/runs/{id}/artifacts/slices` - get slice plots

---

## 9. Success Criteria

### 9.1 2D Implementation

✅ **Complete when:**
- ERT 2D outputs explicitly declare `dimensionality="2d"`
- 2D artifacts include spatial metadata
- Documentation clearly describes 2D assumptions
- All existing workflows continue to work

### 9.2 3D Implementation (MVP)

✅ **Complete when:**
- 3D gravity forward model works (`gravity_3d_voxel:1.0.0`)
- 3D magnetics forward model works (`magnetics_3d_voxel:1.0.0`)
- 3D gravity inversion works (`gravity:gauss_newton_3d:1.0.0`)
- 3D magnetics inversion works (`magnetics:gauss_newton_3d:1.0.0`)
- Volume artifacts generated (VTK, HDF5, NPY)
- Slice plots generated
- End-to-end workflows tested
- Documentation complete

❌ **NOT Complete:**
- 3D ERT forward or inversion (unless explicitly implemented)

---

## 10. Risk Mitigation

### 10.1 Breaking Changes

**Risk:** Schema changes break existing code
**Mitigation:**
- All new fields optional
- Default values for missing fields
- Comprehensive backward compatibility tests

### 10.2 Performance

**Risk:** 3D models too large/slow
**Mitigation:**
- Start with moderate grid sizes (50×50×30)
- Optimize forward computation (vectorization)
- Use sparse matrices for inversion
- Profile and optimize bottlenecks

### 10.3 Validation

**Risk:** 3D results incorrect
**Mitigation:**
- Extensive testing with analytical solutions
- Compare with published benchmarks
- Resolution tests
- Real data validation (if available)

---

## 11. Next Steps

1. **Review this plan** with stakeholders
2. **Prioritize phases** based on user needs
3. **Begin Phase 1** (Schema Extensions)
4. **Iterate** based on feedback

---

## Appendix A: Example 3D Gravity Workflow

```python
# 1. Load 3D gravity data
canonical = load_gravity_canonical(dataset_id)
# canonical has stations with (x, y, z) coordinates

# 2. Define 3D voxel grid
voxel_grid = {
    "nx": 50, "ny": 50, "nz": 30,
    "x_min": 0.0, "x_max": 1000.0,
    "y_min": 0.0, "y_max": 1000.0,
    "z_min": 0.0, "z_max": 500.0,
}

# 3. Forward model input
forward_inputs = {
    "geometry": {
        "spatial": {
            "dimensionality": "3d",
            "crs": {"type": "epsg", "code": "EPSG:32633", "units": "m"},
            "bounds": {...}
        },
        "stations": canonical.stations  # (x, y, z)
    },
    "subsurface": {
        "density": {
            "mesh": {"type": "voxel", "voxel": voxel_grid},
            "values": initial_density_model  # 3D array
        }
    }
}

# 4. Run forward model
forward_model = get_model("gravity:gravity_3d_voxel:1.0.0")
outputs = forward_model.simulate(forward_inputs)

# 5. Run inversion
inversion_solver = get_solver("gravity:gauss_newton_3d:1.0.0")
inversion_result = inversion_solver.invert(
    observations={"data": canonical.gravity_anomalies},
    forward_model=forward_model.simulate,
    prior={"model": initial_density_model},
    config={...}
)

# 6. Generate artifacts
# - Volume: VTK, HDF5, NPY
# - Slices: PNG plots
# - Metadata: JSON
```

---

## Appendix B: Artifact Format Specifications

### B.1 VTK Rectilinear Grid (.vtr)

```xml
<VTKFile type="RectilinearGrid" version="1.0">
  <RectilinearGrid>
    <Piece Extent="0 49 0 49 0 29">
      <Coordinates>
        <DataArray Name="X" ...>...</DataArray>
        <DataArray Name="Y" ...>...</DataArray>
        <DataArray Name="Z" ...>...</DataArray>
      </Coordinates>
      <PointData Scalars="density">
        <DataArray Name="density" ...>...</DataArray>
      </PointData>
    </Piece>
  </RectilinearGrid>
</VTKFile>
```

### B.2 HDF5 Structure

```
/model.h5
  /density (dataset: shape=(nz, ny, nx), dtype=float32)
  /mesh
    /x (dataset: shape=(nx,), dtype=float64)
    /y (dataset: shape=(ny,), dtype=float64)
    /z (dataset: shape=(nz,), dtype=float64)
  /metadata (group)
    /dimensionality (attribute: "3d")
    /crs (attribute: JSON string)
    /bounds (attribute: JSON string)
    /provenance (attribute: JSON string)
```

### B.3 NPZ Structure

```python
npz_file = {
    "density": 3D_array,  # shape=(nz, ny, nx)
    "x": 1D_array,        # shape=(nx,)
    "y": 1D_array,        # shape=(ny,)
    "z": 1D_array,        # shape=(nz,)
}
# Metadata in separate JSON file: model_metadata.json
```

---

**End of Implementation Plan**

