# 2D/3D Output Support Implementation Plan (Integrated & Production-Ready)

## Executive Summary

This document outlines the **production-ready design** for adding 2D and 3D output support to Geophysics OS without breaking existing platform contracts. The plan prioritizes **2D as the primary near-term target** (with ERT as reference implementation) and makes the system **3D-ready** through canonical schema enhancements and incremental method-specific pathways.

**Critical Philosophy:** Think like a computational geophysicist. Build incrementally. Favor correctness over completeness. Design for 3D, deliver 2D first, earn 3D credibility.

**Critical Constraint:** We do NOT claim full 3D capability for any method unless a real 3D forward + inversion path exists and is implemented. "2.5D" aggregations must be explicitly labeled as such.

---

## ⚠️ Program Positioning & Scope

**This is a post-Phase-7 expansion program, not included in the original 26-week delivery roadmap.**

**Timeline Reality:**
- Estimated duration: **29-41 weeks (7-10 months)** for MVP
- **Includes 3D ERT and 3D IP** (with strict computational constraints to avoid HPC scope creep)
- Excludes 3D EM (requires real 3D Maxwell solver - deferred)
- This is a **separate program stream** called "Dimensional Expansion Program"
- Runs **after** Phase 7 (Documentation) completion
- Does not replace or delay existing Phase 0-7 deliverables

**Scope Boundaries:**
- ✅ 2D explicit metadata for all methods
- ✅ 3D gravity & magnetics (MVP - first priority)
- ✅ **3D ERT forward + inversion (MVP - with strict constraints)**
- ✅ **3D IP forward + inversion (MVP - leverages 3D ERT mesh)**
- ✅ 3D artifact generation infrastructure
- ❌ 3D EM (deferred - requires real 3D Maxwell solver)
- ❌ Full waveform inversion (out of scope)
- ❌ Uncontrolled HPC scope (strict compute constraints enforced)

**Resource Implications:**
- Requires dedicated development capacity
- May run in parallel with other post-Phase-7 enhancements
- Should be planned as a distinct sprint/program

---

## Global Non-Negotiables

### 1. Architecture Constraints

1. **Engine remains pure**: No Supabase, no I/O side effects
2. **Workflows orchestrate**: Workers call engine, handle artifacts
3. **Artifacts are immutable**: Hash-tracked, provenance-complete
4. **All outputs reproducible**: Deterministic, versioned, traceable

### 2. Scientific Integrity

1. **No false claims**: Method may claim 3D only if real 3D forward + inversion exists
2. **Explicit labeling**: "2.5D" must be labeled as such (not "3D")
3. **Document approximations**: All assumptions and limitations documented
4. **Dimensional clarity**: UI, workflows, documentation must reflect actual dimensionality

### 3. Implementation Strategy

1. **Always deliver 2D first**: Make 2D explicit, well-documented, production-ready
2. **Enable 3D readiness early**: Schema extensions, canonical foundations
3. **Implement easiest 3D first**: Gravity → Magnetics → (others)
4. **Avoid premature complexity**: No full-wave solvers, no HPC-heavy implementations initially

---

## Phase 0: Canonical Foundation (Critical Prerequisite)

**Goal:** Establish 3D-ready canonical schemas for all methods before implementing 3D solvers.

### 0.1 Shared Canonical Core Schema

**Critical:** All methods must use a **unified shared core** to avoid schema fragmentation.

**New Shared Core:** `canonical/core/survey.py`

```python
@dataclass
class SurveyGeometry:
    """Shared survey geometry core used by all methods."""
    
    # Coordinate Reference System
    crs: Dict[str, Any] = None  # {type, code, units, origin}
    
    # Spatial bounds
    bounds: Dict[str, float] = None  # {x_min, x_max, y_min, y_max, z_min, z_max}
    
    # Sensor/station definitions (unified)
    sensors: List[Dict[str, Any]] = None  # [{x, y, z, id, type}, ...]
    
    # Survey topology
    topology: str = None  # "line" | "grid" | "array" | "profile"
    
    # Coordinate arrays (for efficiency)
    x_coords: List[float] = None
    y_coords: List[float] = None
    z_coords: List[float] = None
    
    # Units
    units: str = "m"  # "m" | "ft" | "km"
    
    # Datum (if applicable)
    datum: str = None  # "WGS84" | "NAD83" | etc.
    
    # Acquisition metadata
    acquisition: Dict[str, Any] = None  # {date, instrument, operator, conditions}
```

**Method-Specific Schemas Reference Core:**

```python
# ERT/IP
@dataclass
class ERTCanonical:
    survey: SurveyGeometry  # Shared core
    measurements: List[ERTMeasurement]
    # ... method-specific fields

# Seismic
@dataclass
class SeismicCanonical:
    survey: SurveyGeometry  # Shared core
    shots: List[ShotDefinition]
    receivers: List[ReceiverDefinition]
    # ... method-specific fields

# Potential Fields (Gravity/Magnetics)
@dataclass
class GravityCanonical:
    survey: SurveyGeometry  # Shared core
    observations: List[GravityObservation]
    # ... method-specific fields
```

**Why This Matters:**
- ✅ Avoids "every method invents its own CRS field"
- ✅ Keeps UI and artifacts consistent
- ✅ Enables cross-method joint workflows later
- ✅ Single source of truth for spatial metadata
- ✅ Easier validation and transformation

### 0.2 Canonical Dataset Requirements

Every method's canonical schema must:

1. **Reference `SurveyGeometry` core** (not duplicate it)
2. **Include method-specific extensions** (electrodes, shots, observations, etc.)
3. **Maintain backward compatibility** (existing schemas work, new ones use core)

**Required Extensions:**
- **Sensor/receiver coordinates**: Via `SurveyGeometry.sensors` with `(x, y, z)`
- **Measurement definitions**: Method-specific (ERT measurements, seismic traces, etc.)
- **Units and scaling**: Via `SurveyGeometry.units` + method-specific units
- **Coordinate Reference System**: Via `SurveyGeometry.crs`
- **Survey topology**: Via `SurveyGeometry.topology`
- **Acquisition metadata**: Via `SurveyGeometry.acquisition`

**Why First:**
- Enables 2D projection from 3D coordinates
- Enables 3D grouping even before 3D solvers exist
- Makes dimensionality explicit from ingestion
- Supports future multi-method integration
- Prevents schema fragmentation

### 0.2 Dimensional Interpretation Rules

**1D:** Station-based or layered summaries
- Examples: 1D seismic velocity models, 1D EM layered models
- Output: Profiles, depth functions

**2D:** Fields defined on `(x, z)` or `(x, y)` planes
- Examples: 2D ERT sections, 2D seismic sections
- Output: Sections, pseudosections, cross-sections

**2.5D:** Aggregated 2D profiles or approximate 3D
- **MUST be explicitly labeled as "2.5D"**
- Examples: Multiple 2D ERT lines aggregated, 2D gravity profiles with lateral extent
- Output: Labeled as "2.5D approximation"

**3D:** Volumetric fields `(x, y, z)`
- Examples: 3D gravity voxel models, 3D magnetics voxel models
- Output: Volumes, slices, isosurfaces

### 0.3 Implementation Tasks

1. **Update all canonical schemas** to include:
   - `spatial` field with `dimensionality`, `crs`, `bounds`
   - Full `(x, y, z)` coordinates (y=0 for 2D, but explicit)
   - Survey topology metadata

2. **Update parsers** to extract and preserve 3D coordinates

3. **Add validation**: Ensure dimensionality consistency

4. **Update UI**: Display dimensionality clearly

**Deliverables:**
- Enhanced canonical schemas (ERT, IP, Seismic, GPR, Gravity, Magnetics, EM)
- Updated parsers
- Validation functions
- Documentation

**Timeline:** 2-3 weeks

---

## Phase 1: Schema Extensions (Foundation)

**Goal:** Make engine and workflow contracts 3D-ready without breaking changes.

### 1.1 Geometry Schema Enhancement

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
        "dimensionality": "1d" | "2d" | "2.5d" | "3d",  # NEW: explicit labeling
        "crs": {  # Coordinate Reference System (NEW)
            "type": "proj" | "epsg" | "local",
            "code": "EPSG:4326" | "EPSG:32633" | None,
            "units": "m" | "ft" | "km",
            "origin": [x0, y0, z0] | None,
        },
        "bounds": {  # Spatial extent (NEW)
            "x_min": float, "x_max": float,
            "y_min": float | None, "y_max": float | None,  # NEW for 3D
            "z_min": float, "z_max": float,
        },
        "survey_topology": "line" | "grid" | "array" | "profile" | None,  # NEW
    },
    
    # Sensor positions (EXTENDED)
    "electrodes" | "stations" | "receivers": [
        (x, z) | (x, y, z),  # 2D or 3D coordinates
        ...
    ],
    # OR explicit format (NEW - recommended for 3D):
    "sensors_explicit": [
        {"x": float, "y": float | None, "z": float, "id": int, "type": str},
        ...
    ],
    
    "measurements": [...]
}
```

**Backward Compatibility:**
- If `spatial` missing: assume `dimensionality="2d"`, `crs=None`, `units="m"`
- If coordinates are `(x, z)`: infer 2D
- If coordinates are `(x, y, z)`: infer 3D (with validation)

### 1.2 Subsurface Model Schema Enhancement

**Extended (2D/3D explicit):**
```python
subsurface = {
    # Model parameter (resistivity, density, susceptibility, velocity, etc.)
    "resistivity" | "density" | "susceptibility" | "velocity": 2D_array | 3D_array | dict,
    
    # Mesh/Grid definition (EXTENDED)
    "mesh": {
        "type": "structured" | "unstructured" | "voxel",
        "dimensionality": "2d" | "2.5d" | "3d",  # NEW: explicit labeling
        
        # Structured grid
        "grid": {
            "x": [x0, x1, ..., xN],
            "y": [y0, y1, ..., yM] | None,  # NEW for 3D
            "z": [z0, z1, ..., zK],
        },
        
        # OR voxel grid (for 3D gravity/magnetics)
        "voxel": {
            "nx": int, "ny": int, "nz": int,
            "x_min": float, "x_max": float,
            "y_min": float, "y_max": float,
            "z_min": float, "z_max": float,
            "values": 3D_array,  # Shape: (nz, ny, nx)
        },
    },
    
    # Domain bounds (EXTENDED)
    "domain": {
        "x_min": float, "x_max": float,
        "y_min": float | None, "y_max": float | None,  # NEW for 3D
        "z_min": float, "z_max": float,
    }
}
```

### 1.3 Output Schema Enhancements

**ForwardOutputs:**
```python
ForwardOutputs = {
    "predicted": {...},
    "diagnostics": {...},
    "units": {...},
    "provenance": {
        ...,
        "dimensionality": "1d" | "2d" | "2.5d" | "3d",  # NEW
        "spatial_bounds": {...},  # NEW
        "approximations": [...],  # NEW: document any approximations
    }
}
```

**InversionOutputs:**
```python
InversionOutputs = {
    "model_estimate": {
        "parameters": 2D_array | 3D_array,
        "dimensionality": "2d" | "2.5d" | "3d",  # NEW
        "mesh": {...},  # NEW
        "spatial_bounds": {...},  # NEW
        "approximations": [...],  # NEW
    },
    ...
}
```

**Timeline:** 1-2 weeks (can overlap with Phase 0)

---

## Phase 2: 2D Implementation (Primary Target)

**Goal:** Make 2D explicit, well-documented, and production-ready for all methods.

### 2.1 ERT 2D (Reference Implementation)

**Current State:**
- `ert_2d_fdm:1.0.0` exists and works
- Uses implicit 2D geometry

**Enhancement Goals:**
1. Explicit `dimensionality="2d"` in all outputs
2. CRS support (optional but recommended)
3. 2D-specific artifacts (pseudosections, sections)
4. 2D mesh serialization

**Implementation:**
- Update `ERT2DForwardModel` to add spatial metadata
- Update `ERTInversion` to include dimensionality
- Generate 2D-specific plots
- Export 2D mesh structure

**Artifacts:**
- `qc_summary.json` (with dimensionality)
- `model_2d.json` (resistivity section)
- `pseudosection_2d.png`
- `resistivity_section_2d.png`
- `residual_plot_2d.png`
- `coverage_plot_2d.png`

**Timeline:** 2-3 weeks

### 2.2 IP 2D

**Pathway:**
- Use same 2D mesh as ERT
- Solve resistivity first
- Invert chargeability second
- Output chargeability sections

**Artifacts:**
- `chargeability_section_2d.png`
- `decay_qc_metrics.json`

**Timeline:** 1-2 weeks (leverages ERT infrastructure)

### 2.3 Seismic 2D (Refraction First)

**Pathway:**
- 2D ray tracing (high-frequency approximation)
- First-arrival travel-time inversion
- Velocity structure recovery

**Artifacts:**
- `velocity_section_2d.png`
- `ray_coverage_2d.png`
- `misfit_plot_2d.png`

**Timeline:** 3-4 weeks

### 2.4 GPR 2D

**Pathway:**
- Radargram processing
- Time-to-depth conversion
- Optional 2D velocity inversion

**Artifacts:**
- `radargram_2d.png`
- `depth_section_2d.png`

**Timeline:** 2-3 weeks

### 2.5 Gravity 2D / 2.5D

**Pathway:**
- Profile-based inversion
- Label as "2D" or "2.5D" explicitly

**Artifacts:**
- `density_section_2d.png` or `density_section_2.5d.png`
- `anomaly_profile_2d.png`

**Timeline:** 1-2 weeks

### 2.6 Magnetics 2D / 2.5D

**Pathway:**
- Profile inversion
- Similar to gravity

**Artifacts:**
- `susceptibility_section_2d.png` or `susceptibility_section_2.5d.png`
- `anomaly_profile_2d.png`

**Timeline:** 1-2 weeks

### 2.7 EM 1D / 2D (MVP)

**Pathway:**
- 1D layered inversion (existing)
- 2D approximations (if feasible)

**Artifacts:**
- `apparent_conductivity_1d.png`
- `layered_model_1d.json`

**Timeline:** 1 week (mostly exists)

---

## Phase 3: 3D Implementation (Gravity & Magnetics First)

### 3.1 3D Gravity (Highest Priority - Fastest 3D Win)

**Why First:**
- Linear physics (no iterative solver)
- Stable, well-understood solvers
- Low computational cost
- High scientific credibility
- Natural voxel representation

**New Model:** `gravity_3d_voxel:1.0.0`

**Forward Model:**
- Voxel/prism forward modeling
- Vectorized computation
- Analytical formulas for rectangular prisms
- **Matrix-free operator** (recommended for large grids)
- **Computational constraints** (see Section 3.1.1)

#### 3.1.1 Computational Feasibility Constraints

**Problem:** Naive prism computation is O(N_stations × N_voxels). This can explode without constraints.

**MVP Constraints:**

1. **Default Max Voxel Grid:**
   - Interactive runs: `nx × ny × nz ≤ 50,000` voxels
   - Example: 50×50×20 = 50,000 ✓
   - Example: 100×100×50 = 500,000 ✗ (too large for MVP)

2. **Downsampling/Coarsening Policy:**
   - If input grid exceeds limit, automatically coarsen
   - Preserve aspect ratios where possible
   - Log coarsening factor in provenance
   - User can override with explicit grid definition

3. **Matrix-Free Operator (Recommended):**
   - Do NOT build full G matrix (N_stations × N_voxels)
   - Implement forward operator as function: `d = forward(m)`
   - Use LSQR/CG with matrix-free operations
   - Reduces memory from O(N²) to O(N)

4. **Cached Green's Function / Kernel Reuse:**
   - Pre-compute geometric factors for repeated station positions
   - Cache voxel-to-station distances where beneficial
   - Reuse kernels across inversion iterations

5. **Performance Acceptance Criteria:**
   - Forward model: 10,000 voxels × 200 stations completes in **<30 seconds** on standard worker
   - Inversion: 10,000 voxels × 200 stations × 10 iterations completes in **<5 minutes** on standard worker
   - Profile and optimize bottlenecks
   - Document performance characteristics

**Implementation Strategy:**
```python
def forward_gravity_3d(stations, voxel_grid, density_model):
    """
    Matrix-free forward operator.
    
    Args:
        stations: List of (x, y, z) station positions
        voxel_grid: Voxel grid definition
        density_model: 3D density array (nz, ny, nx)
    
    Returns:
        gravity_anomalies: 1D array per station
    """
    # Vectorized computation
    # No full matrix construction
    # Use analytical prism formulas
    ...
```

**Validation:**
- Test with analytical solutions (point mass, sphere)
- Benchmark against published codes
- Profile memory and CPU usage
- Document scaling behavior

**Inversion Solver:** `gravity:regularized_lsqr_3d:1.0.0`
- **Linear inverse problem**: `d = G m` (data = forward operator × model)
- **Regularized least squares**: Tikhonov/smoothness regularization
- **Solver**: LSQR or Conjugate Gradient (matrix-free recommended)
- **Parameterization**: Log-space for density (positivity constraint)
- **NOT Gauss-Newton**: Gravity/magnetics are linear; Gauss-Newton implies nonlinear parameterization

**Why This Matters:**
- Scientifically accurate naming
- Journal defensibility (reviewers will notice)
- Clear computational expectations
- Avoids conceptual confusion

**Artifacts:**
- `model_3d.json` (metadata + provenance)
- `volume_density.vtr` (VTK rectilinear)
- `volume_density.h5` (HDF5)
- `volume_density.npz` (NumPy)
- `slice_plot/` directory:
  - `horizontal_z_10m.png`
  - `horizontal_z_20m.png`
  - `vertical_x_50m.png`
  - `vertical_y_50m.png`
- `residual_plot_3d.png`
- `coverage_plot_3d.png`

**Timeline:** 4-5 weeks (forward: 2-3 weeks, inversion: 2-3 weeks)

### 3.2 3D Magnetics (Second Priority)

**Why Second:**
- Similar to gravity (linear, voxel-based)
- Natural extension after gravity
- Same computational characteristics

**New Model:** `magnetics_3d_voxel:1.0.0`

**Forward Model:**
- Voxel susceptibility forward
- Magnetic anomaly computation
- Vectorized operations
- **Matrix-free operator** (same as gravity)
- **Same computational constraints** as gravity (Section 3.1.1)

**Inversion Solver:** `magnetics:regularized_lsqr_3d:1.0.0`
- **Linear inverse problem**: `d = G m` (same as gravity)
- **Regularized least squares**: Tikhonov/smoothness regularization
- **Solver**: LSQR or Conjugate Gradient (matrix-free recommended)
- **Parameterization**: Log-space for susceptibility (positivity constraint)
- **Computational constraints**: Same as gravity (Section 3.1.1)

**Artifacts:**
- Same structure as gravity (susceptibility instead of density)

**Timeline:** 3-4 weeks (leverages gravity infrastructure)

### 3.3 3D ERT (Advanced - Bounded MVP)

**Why Include (with constraints):**
- High user demand for 3D ERT capability
- Scientifically defensible if properly implemented
- Bounded by strict computational constraints to avoid HPC scope creep

**New Model:** `ert_3d_fdm:1.0.0` or `ert_3d_fv:1.0.0`

**Forward Model:**
- **Structured voxel grid** (finite-volume or finite-difference acceptable)
- **3D Poisson solver**: `∇ · (σ ∇φ) = -I δ(r - r_s)`
- **Sparse linear solvers**: Use scipy.sparse or similar
- **Boundary conditions**: Dirichlet at surface, mixed at depth
- **Matrix-free operator** (recommended for large grids)

**Computational Constraints (CRITICAL):**
1. **Max Voxel Count**: `nx × ny × nz ≤ 100,000` voxels
   - Example: 50×50×40 = 100,000 ✓
   - Example: 100×100×100 = 1,000,000 ✗ (exceeds limit)
   - Automatic coarsening if input exceeds limit

2. **Runtime Budget Per Run:**
   - Forward model: **<2 minutes** for 100k voxels × 100 measurements
   - Inversion iteration: **<5 minutes** per iteration
   - Total inversion: **<30 minutes** for 10 iterations (100k voxels)

3. **Worker Concurrency Limits:**
   - Max 2 concurrent 3D ERT jobs per worker
   - Queue 3D ERT jobs separately from 2D jobs
   - Resource monitoring and throttling

4. **Memory Constraints:**
   - Sparse matrix storage (not dense)
   - Matrix-free operations where possible
   - Chunked processing for very large models

**Inversion Solver:** `ert:gauss_newton_3d:1.0.0`
- **Non-linear inverse problem**: ERT is non-linear (unlike gravity/magnetics)
- **Gauss-Newton method**: Appropriate for non-linear problems
- **Regularization**: 3D smoothness (3D Laplacian)
- **Parameterization**: Log-space for resistivity (positivity)
- **Sparse Jacobian**: Use sparse matrix operations
- **Iterative linear solver**: For each GN step, use sparse solver

**Implementation Strategy:**
```python
def forward_ert_3d(electrodes, voxel_grid, resistivity_model):
    """
    3D ERT forward operator.
    
    Args:
        electrodes: List of (x, y, z) electrode positions
        voxel_grid: Voxel grid definition (nx, ny, nz ≤ 100k)
        resistivity_model: 3D resistivity array (nz, ny, nx)
    
    Returns:
        potentials: Predicted potentials at measurement electrodes
    """
    # Build sparse stiffness matrix
    # Solve: K * phi = b (sparse linear system)
    # Return potentials
    ...
```

**Validation Requirements:**
- Synthetic anomaly recovery tests
- Regression determinism tests
- Compare with analytical solutions (where available)
- Benchmark against published codes
- Resolution tests (checkerboard patterns)

**Artifacts:**
- `model_3d.json` (metadata + provenance)
- `volume_resistivity.vtr` (VTK)
- `volume_resistivity.h5` (HDF5)
- `volume_resistivity.npz` (NumPy)
- `slice_plot/` directory (horizontal, vertical slices)
- `residual_plot_3d.png`
- `coverage_plot_3d.png`
- `sensitivity_plot_3d.png`

**Timeline:** 6-8 weeks (forward: 3-4 weeks, inversion: 3-4 weeks)

### 3.4 3D IP (Second-Stage Inversion)

**Why Include:**
- Natural extension of 3D ERT
- Leverages same mesh and forward infrastructure
- Chargeability inversion after resistivity

**New Model:** `ip_3d_td:1.0.0`

**Forward Model:**
- Uses same 3D ERT mesh
- Time-domain Cole-Cole model
- Chargeability computation on 3D grid

**Inversion Solver:** `ip:gauss_newton_3d:1.0.0`
- **Second-stage inversion**: After resistivity is known
- **Gauss-Newton method**: Non-linear (chargeability decay)
- **Same computational constraints** as 3D ERT
- **Mesh reuse**: Uses 3D ERT mesh structure

**Implementation Strategy:**
1. Run 3D ERT inversion first → get resistivity model
2. Use resistivity model as fixed parameter
3. Invert chargeability on same mesh
4. Output: 3D chargeability volume

**Artifacts:**
- Same structure as 3D ERT (chargeability instead of resistivity)
- `volume_chargeability.vtr`, `.h5`, `.npz`
- Slice plots for chargeability

**Timeline:** 3-4 weeks (leverages 3D ERT infrastructure)

---

## Phase 4: 3D Artifact Generation (Cross-Method)

**Goal:** Standardized 3D artifact formats for all methods.

### 4.1 Volume Artifact Formats

**VTK Rectilinear Grid (`.vtr`):**
- Standard format for voxel grids
- ParaView, VisIt compatible
- Contains coordinates + scalar field

**HDF5 (`.h5`):**
- Hierarchical structure
- Compression, chunking
- Metadata as attributes

**NPY/NPZ (`.npz`):**
- Python-native
- Simple, efficient
- Metadata in separate JSON

### 4.2 Slice Plot Generation

**Horizontal Slices:**
- Constant depth (z)
- Color-coded parameter values
- Contour lines (optional)

**Vertical Slices:**
- Constant x or y
- Cross-sections through volume
- Multiple slices per volume

**Isosurfaces (Optional):**
- 3D rendering of constant-value surfaces
- Requires 3D visualization library

### 4.3 Artifact Metadata Requirements

Every artifact must include:
- `dimensionality`: "1d" | "2d" | "2.5d" | "3d"
- `method`: "ert" | "ip" | "seismic" | "gpr" | "gravity" | "magnetics" | "em"
- `solver_version`: Model identity string
- `content_sha256`: Hash for reproducibility
- `provenance`: Complete workflow/engine metadata
- `crs`: Coordinate reference system (if applicable)
- `bounds`: Spatial extent
- `approximations`: List of any approximations used
- **`axis_convention`**: **REQUIRED** for 3D artifacts (see Section 4.3.1)

#### 4.3.1 Axis Convention Metadata (REQUIRED for 3D)

**Critical:** 3D work fails silently when coordinate conventions differ. This must be **explicitly codified**.

**Required Fields:**

```json
{
  "axis_convention": {
    "x": "east-positive",      // or "west-positive"
    "y": "north-positive",     // or "south-positive"
    "z": "down-positive",      // or "up-positive" (geophysics standard: down-positive)
    "array_order": "(z, y, x)", // NumPy array shape convention
    "units": "m",               // "m" | "ft" | "km"
    "origin": [0.0, 0.0, 0.0]   // Origin point (optional)
  }
}
```

**Standard Convention (Geophysics):**
- **x**: East-positive (right-hand rule)
- **y**: North-positive (right-hand rule)
- **z**: **Down-positive** (depth increases downward)
- **Array order**: `(nz, ny, nx)` - z-fastest (NumPy convention)
- **Units**: Meters (default)

**Why This Matters:**
- Prevents silent failures in ParaView/VisIt imports
- Ensures correct visualization orientation
- Enables cross-platform compatibility
- Required for journal defensibility
- Prevents unit mismatches (m vs ft)

**Enforcement:**
- All VTK exports must include axis convention in metadata
- All HDF5 exports must include axis convention as attribute
- All NPY exports must include axis convention in metadata JSON
- All slice plots must respect axis convention
- Validation: Check axis convention consistency across artifacts

**Documentation:**
- Document in `/docs/physics/` pages
- Document in reproducibility guide
- Include in artifact README
- Add to ParaView import instructions

**Timeline:** 2-3 weeks

---

## Phase 5: Advanced 3D Methods (Future Work)

### 5.1 3D EM (Deferred - NOT MVP)

**Why NOT in MVP:**
- Requires **real 3D Maxwell solver** (full electromagnetic wave propagation)
- Complex frequency/time-domain physics
- Much larger computational cost
- Requires specialized mesh generation
- Heavy compute requirements

**When to Implement:**
- After 3D ERT/IP proven
- If user demand justifies complexity
- With proper 3D mesh generation tools
- With sufficient computational resources
- **Only if real 3D Maxwell solver is implemented**

**What to Claim:**
- ❌ "3D EM inversion available" (unless real 3D Maxwell solver implemented)
- ✅ "1D EM inversion available" (current)
- ✅ "2D EM approximations available" (if implemented - must be labeled as "2D" or "2.5D")
- ✅ "3D ERT inversion available" (after Phase 3)
- ✅ "3D IP inversion available" (after Phase 3)

### 5.2 3D Seismic (Advanced - Future)

**Pathway:**
- 3D ray tracing (MVP)
- Full waveform inversion is **explicitly out of scope initially**

### 5.3 3D GPR (Future)

**Pathway:**
- Grid of profiles
- Time-slice volumes
- No full Maxwell solver initially

---

## Method-by-Method Summary

| Method | 2D Status | 2.5D Status | 3D Status | Priority |
|--------|-----------|-------------|-----------|----------|
| **ERT** | ✅ Reference | ❌ Not applicable | 🎯 **MVP (Bounded)** | **Highest** |
| **IP** | ✅ After ERT | ❌ Not applicable | 🎯 **MVP (After ERT 3D)** | **High** |
| **Seismic** | ⏳ Refraction first | ❌ Not applicable | ⏳ Advanced | Medium |
| **GPR** | ⏳ Radargram | ⏳ Grid aggregation | ⏳ Time-slices | Medium |
| **Gravity** | ⏳ Profile | ⏳ Profile aggregation | 🎯 **First 3D** | **Highest** |
| **Magnetics** | ⏳ Profile | ⏳ Profile aggregation | 🎯 **Second 3D** | **High** |
| **EM** | ✅ 1D exists | ⏳ 2D approximations | ❌ **Deferred** | Low |

**Legend:**
- ✅ = Implemented/Ready
- ⏳ = Planned/In Progress
- 🎯 = Priority Target
- ❌ = Not Applicable

---

## Required Artifact Types (All Methods)

### Standard Artifacts

1. **`qc_summary.json`**
   - Dimensionality, method, solver version
   - QC metrics, flags, warnings
   - Provenance metadata

2. **`model_2d.json`** or **`model_3d.json`**
   - Model parameters (resistivity, density, etc.)
   - Mesh definition
   - Spatial bounds
   - Dimensionality explicitly stated

3. **`slice_plot/`** (for 3D)
   - Horizontal and vertical slices
   - PNG format
   - Metadata embedded

4. **`residual_plot.png`**
   - Predicted vs observed
   - 2D or 3D visualization
   - Method-specific

5. **`coverage_plot.png`**
   - Ray paths, sensitivity, data coverage
   - Method-specific

6. **`volume_export/`** (for 3D)
   - `.vtr` (VTK)
   - `.h5` (HDF5)
   - `.npz` (NumPy)
   - Metadata JSON

### Artifact Metadata Schema

```json
{
  "artifact_type": "model_2d" | "model_3d" | "qc_summary" | "slice_plot" | "volume_export",
  "dimensionality": "1d" | "2d" | "2.5d" | "3d",
  "method": "ert" | "ip" | "seismic" | "gpr" | "gravity" | "magnetics" | "em",
  "solver_version": "method:model_name:version",
  "content_sha256": "hex_string",
  "provenance": {
    "workflow_name": "...",
    "workflow_version": "...",
    "engine_version": "...",
    "config_hash": "...",
    "timestamp": "..."
  },
  "spatial": {
    "crs": {...},
    "bounds": {...}
  },
  "approximations": ["list", "of", "approximations"]
}
```

---

## What We Must NOT Do

### Scientific Integrity Violations

1. ❌ **Do NOT label conceptual aggregation as "3D inversion"**
   - Multiple 2D lines ≠ 3D inversion
   - Must be labeled "2.5D" if aggregated

2. ❌ **Do NOT reuse 2D solvers and call them 3D**
   - 2D ERT solver ≠ 3D ERT solver
   - Must implement actual 3D solver

3. ❌ **Do NOT hide approximations**
   - Document all assumptions
   - Label approximations explicitly
   - State limitations clearly

4. ❌ **Do NOT mix engine and workflow logic**
   - Engine remains pure
   - Workflows handle I/O
   - Clear separation of concerns

5. ❌ **Do NOT claim 3D capability without implementation**
   - No "coming soon" claims
   - No placeholder implementations labeled as "3D"
   - Only claim what exists and works

---

## Implementation Timeline (Integrated)

### Phase 0: Canonical Foundation
**Timeline:** 2-3 weeks
- Update all canonical schemas
- Add spatial metadata
- Update parsers
- Add validation

### Phase 1: Schema Extensions
**Timeline:** 1-2 weeks (can overlap Phase 0)
- Extend ForwardInputs/Outputs
- Extend InversionOutputs
- Add dimensionality fields
- Backward compatibility tests

### Phase 2: 2D Implementation
**Timeline:** 8-12 weeks (parallel where possible)
- ERT 2D: 2-3 weeks (reference)
- IP 2D: 1-2 weeks
- Seismic 2D: 3-4 weeks
- GPR 2D: 2-3 weeks
- Gravity 2D: 1-2 weeks
- Magnetics 2D: 1-2 weeks
- EM 1D/2D: 1 week

### Phase 3: 3D Implementation (Gravity, Magnetics, ERT, IP)
**Timeline:** 16-21 weeks
- 3D Gravity forward: 2-3 weeks
- 3D Gravity inversion: 2-3 weeks
- 3D Magnetics forward: 1-2 weeks
- 3D Magnetics inversion: 2-3 weeks
- **3D ERT forward: 3-4 weeks**
- **3D ERT inversion: 3-4 weeks**
- **3D IP forward + inversion: 3-4 weeks**

### Phase 4: 3D Artifact Generation
**Timeline:** 2-3 weeks
- VTK export
- HDF5 export
- NPY export
- Slice plot generation
- Isosurface rendering (optional)

### Phase 5: Advanced 3D (Future)
**Timeline:** TBD (after MVP proven)
- 3D ERT (if justified)
- 3D IP (after ERT 3D)
- 3D Seismic (advanced)
- 3D GPR (time-slices)
- 3D EM (deferred)

**Total MVP Timeline:** ~29-41 weeks (7-10 months)

**Note:** Extended timeline due to inclusion of 3D ERT/IP with strict computational constraints.

---

## Success Criteria

### Phase 0-1 Success
✅ **Shared `SurveyGeometry` core implemented** and used by all methods
✅ All canonical schemas reference shared core (no duplication)
✅ All parsers extract (x, y, z) coordinates
✅ Schema extensions backward compatible
✅ Validation ensures dimensionality consistency
✅ Axis conventions documented and enforced

### Phase 2 Success (2D)
✅ ERT 2D explicitly declares `dimensionality="2d"`
✅ All 2D methods have clear pathways
✅ All 2D artifacts include spatial metadata
✅ Documentation clearly describes 2D assumptions
✅ All existing workflows continue to work

### Phase 3 Success (3D MVP)
✅ 3D gravity forward model works (`gravity_3d_voxel:1.0.0`)
✅ 3D magnetics forward model works (`magnetics_3d_voxel:1.0.0`)
✅ 3D gravity inversion works (`gravity:regularized_lsqr_3d:1.0.0`)
✅ 3D magnetics inversion works (`magnetics:regularized_lsqr_3d:1.0.0`)
✅ **3D ERT forward model works** (`ert_3d_fdm:1.0.0` or `ert_3d_fv:1.0.0`)
✅ **3D ERT inversion works** (`ert:gauss_newton_3d:1.0.0`)
✅ **3D IP forward model works** (`ip_3d_td:1.0.0`)
✅ **3D IP inversion works** (`ip:gauss_newton_3d:1.0.0`)
✅ Volume artifacts generated (VTK, HDF5, NPY)
✅ Slice plots generated
✅ **Performance criteria met**:
   - Gravity/Magnetics: forward <30s, inversion <5min (10k voxels)
   - ERT/IP: forward <2min, inversion <30min (100k voxels, 10 iterations)
✅ **Computational constraints enforced** (voxel limits, runtime budgets, concurrency)
✅ **Axis conventions enforced** in all 3D artifacts
✅ **Validation tests passed** (synthetic recovery, regression determinism)
✅ End-to-end workflows tested
✅ Documentation complete
✅ **No false 3D claims** (3D EM not claimed without real Maxwell solver)

### Overall Success
✅ Every method has clear 2D pathway
✅ **Four methods have real 3D pathways** (gravity, magnetics, ERT, IP)
✅ **3D ERT/IP bounded by strict computational constraints** (no HPC scope creep)
✅ Documentation correctly states dimensional scope
✅ System is scientifically defensible
✅ All outputs are reproducible and provenance-complete
✅ **No false claims** (3D EM deferred, no approximate methods labeled as "3D")

---

## Risk Mitigation

### 1. Breaking Changes
**Risk:** Schema changes break existing code
**Mitigation:**
- All new fields optional
- Default values for missing fields
- Comprehensive backward compatibility tests
- Gradual migration path

### 2. Scientific Integrity
**Risk:** False claims or hidden approximations
**Mitigation:**
- Explicit dimensionality labeling
- Documentation requirements
- Code review for scientific accuracy
- Validation tests

### 3. Performance
**Risk:** 3D models too large/slow
**Mitigation:**
- Start with moderate grid sizes (50×50×30)
- Optimize forward computation (vectorization)
- Use sparse matrices for inversion
- Profile and optimize bottlenecks
- Consider chunked processing for large models

### 4. Validation
**Risk:** 3D results incorrect
**Mitigation:**
- Extensive testing with analytical solutions
- Compare with published benchmarks
- Resolution tests (checkerboard patterns)
- Real data validation (if available)
- Peer review of implementations

---

## Next Steps

1. **Review and approve this integrated plan**
2. **Prioritize phases** based on user needs and resources
3. **Begin Phase 0** (Canonical Foundation) - critical prerequisite
4. **Iterate** based on feedback and learnings

---

## Appendix A: Example 3D Gravity Workflow

```python
# 1. Load 3D gravity canonical dataset
canonical = load_gravity_canonical(dataset_id)
# canonical.stations: [(x, y, z), ...] with CRS metadata
# canonical.gravity_anomalies: [float, ...]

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
            "bounds": {...},
            "survey_topology": "grid"
        },
        "stations": canonical.stations  # (x, y, z)
    },
    "subsurface": {
        "density": {
            "mesh": {
                "type": "voxel",
                "dimensionality": "3d",
                "voxel": voxel_grid
            },
            "values": initial_density_model  # 3D array: (nz, ny, nx)
        }
    }
}

# 4. Run forward model
forward_model = get_model("gravity:gravity_3d_voxel:1.0.0")
outputs = forward_model.simulate(forward_inputs)
# outputs.provenance.dimensionality == "3d"

# 5. Run inversion
inversion_solver = get_solver("gravity:gauss_newton_3d:1.0.0")
inversion_result = inversion_solver.invert(
    observations={"data": canonical.gravity_anomalies},
    forward_model=forward_model.simulate,
    prior={"model": initial_density_model},
    config={
        "regularization_strength": 0.1,
        "use_log_space": True,
        ...
)
# inversion_result.model_estimate.dimensionality == "3d"

# 6. Generate artifacts
# - Volume: VTK, HDF5, NPY
# - Slices: PNG plots
# - Metadata: JSON with full provenance
```

## Appendix D: Example 3D ERT Workflow

```python
# 1. Load 3D ERT canonical dataset
canonical = load_ert_canonical(dataset_id)
# canonical.survey.sensors: [(x, y, z), ...] with CRS metadata
# canonical.measurements: [ERTMeasurement, ...]

# 2. Define 3D voxel grid (WITH CONSTRAINT: nx*ny*nz <= 100,000)
voxel_grid = {
    "nx": 50, "ny": 50, "nz": 40,  # 50*50*40 = 100,000 ✓
    "x_min": 0.0, "x_max": 100.0,
    "y_min": 0.0, "y_max": 100.0,
    "z_min": 0.0, "z_max": 80.0,
}

# 3. Forward model input
forward_inputs = {
    "geometry": {
        "spatial": {
            "dimensionality": "3d",
            "crs": {"type": "epsg", "code": "EPSG:32633", "units": "m"},
            "bounds": {...},
            "survey_topology": "array"
        },
        "electrodes": canonical.survey.sensors  # (x, y, z)
    },
    "subsurface": {
        "resistivity": {
            "mesh": {
                "type": "voxel",
                "dimensionality": "3d",
                "voxel": voxel_grid
            },
            "values": initial_resistivity_model  # 3D array: (nz, ny, nx)
        }
    }
}

# 4. Run forward model (with runtime budget: <2 minutes)
forward_model = get_model("ert:ert_3d_fdm:1.0.0")
outputs = forward_model.simulate(forward_inputs)
# Uses sparse linear solver for 3D Poisson equation
# outputs.provenance.dimensionality == "3d"

# 5. Run inversion (with runtime budget: <30 minutes for 10 iterations)
inversion_solver = get_solver("ert:gauss_newton_3d:1.0.0")
inversion_result = inversion_solver.invert(
    observations={"data": canonical.apparent_resistivities},
    forward_model=forward_model.simulate,
    prior={"model": initial_resistivity_model},
    config={
        "max_iterations": 10,
        "regularization_strength": 0.1,
        "use_log_space": True,
        "voxel_limit": 100000,  # Enforced constraint
        "runtime_budget_seconds": 1800,  # 30 minutes
        ...
    }
)
# inversion_result.model_estimate.dimensionality == "3d"

# 6. Generate artifacts
# - Volume: VTK, HDF5, NPY (with axis_convention)
# - Slices: PNG plots
# - Metadata: JSON with full provenance + computational constraints
```

---

## Appendix B: Artifact Format Specifications

### B.1 VTK Rectilinear Grid (.vtr)

```xml
<VTKFile type="RectilinearGrid" version="1.0">
  <RectilinearGrid>
    <Piece Extent="0 49 0 49 0 29">
      <Coordinates>
        <DataArray Name="X" type="Float64" format="ascii">...</DataArray>
        <DataArray Name="Y" type="Float64" format="ascii">...</DataArray>
        <DataArray Name="Z" type="Float64" format="ascii">...</DataArray>
      </Coordinates>
      <PointData Scalars="density">
        <DataArray Name="density" type="Float32" format="ascii">...</DataArray>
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
    /method (attribute: "gravity")
    /solver_version (attribute: "gravity:gravity_3d_voxel:1.0.0")
    /crs (attribute: JSON string)
    /bounds (attribute: JSON string)
    /provenance (attribute: JSON string)
    /approximations (attribute: JSON array)
    /axis_convention (attribute: JSON string)  # REQUIRED
      # {"x": "east-positive", "y": "north-positive", "z": "down-positive", 
      #  "array_order": "(z, y, x)", "units": "m"}
```

### B.3 NPZ Structure

```python
npz_file = {
    "density": 3D_array,  # shape=(nz, ny, nx), dtype=float32
    "x": 1D_array,        # shape=(nx,), dtype=float64
    "y": 1D_array,        # shape=(ny,), dtype=float64
    "z": 1D_array,        # shape=(nz,), dtype=float64
}
# Metadata in separate JSON file: model_metadata.json
# MUST include axis_convention field:
# {
#   "axis_convention": {
#     "x": "east-positive",
#     "y": "north-positive",
#     "z": "down-positive",
#     "array_order": "(z, y, x)",
#     "units": "m"
#   },
#   ...
# }
```

---

## Appendix C: Method-Specific Implementation Checklists

### ERT 3D Checklist
- [ ] Update canonical schema to use `SurveyGeometry` core
- [ ] Implement `ERT3DForwardModel` (finite-volume or finite-difference)
- [ ] Implement 3D Poisson solver with sparse matrices
- [ ] Add computational constraints (max 100k voxels, runtime budgets)
- [ ] Implement `ERT3DGaussNewtonInversion` (non-linear)
- [ ] Add 3D regularization (3D Laplacian)
- [ ] Add worker concurrency limits (max 2 concurrent 3D ERT jobs)
- [ ] Generate VTK volume artifacts (with axis_convention)
- [ ] Generate HDF5 volume artifacts (with axis_convention)
- [ ] Generate NPY volume artifacts (with axis_convention in metadata)
- [ ] Generate slice plots (horizontal, vertical)
- [ ] Generate sensitivity plots
- [ ] Validation tests: synthetic anomaly recovery
- [ ] Validation tests: regression determinism
- [ ] Performance testing (forward <2min, inversion <30min for 100k voxels)
- [ ] Document 3D implementation
- [ ] Document computational constraints
- [ ] Document axis conventions in physics docs

### IP 3D Checklist
- [ ] Update canonical schema to use `SurveyGeometry` core
- [ ] Implement `IP3DForwardModel` (uses 3D ERT mesh)
- [ ] Implement `IP3DGaussNewtonInversion` (second-stage after resistivity)
- [ ] Add computational constraints (same as 3D ERT)
- [ ] Generate all 3D artifacts with axis_convention (same as ERT)
- [ ] Validation tests: synthetic recovery
- [ ] Performance testing (same thresholds as ERT)
- [ ] Document 3D implementation

### ERT 2D Checklist
- [ ] Update canonical schema with spatial metadata
- [ ] Add `dimensionality="2d"` to forward outputs
- [ ] Add `dimensionality="2d"` to inversion outputs
- [ ] Generate pseudosection plots
- [ ] Generate resistivity section plots
- [ ] Export 2D mesh structure
- [ ] Add CRS support (optional)
- [ ] Document 2D assumptions

### Gravity 3D Checklist
- [ ] Update canonical schema to use `SurveyGeometry` core
- [ ] Implement `Gravity3DVoxelForwardModel` (matrix-free)
- [ ] Implement `Gravity3DRegularizedLSQRInversion` (NOT Gauss-Newton)
- [ ] Add computational constraints (max 50k voxels, performance thresholds)
- [ ] Add 3D regularization (3D Laplacian)
- [ ] Generate VTK volume artifacts (with axis_convention)
- [ ] Generate HDF5 volume artifacts (with axis_convention)
- [ ] Generate NPY volume artifacts (with axis_convention in metadata)
- [ ] Generate slice plots (horizontal, vertical, respecting axis convention)
- [ ] Add isosurface rendering (optional)
- [ ] Validate against analytical solutions
- [ ] Performance testing (forward <30s, inversion <5min for 10k voxels)
- [ ] Document 3D implementation
- [ ] Document axis conventions in physics docs

### Magnetics 3D Checklist
- [ ] Update canonical schema to use `SurveyGeometry` core
- [ ] Implement `Magnetics3DVoxelForwardModel` (matrix-free)
- [ ] Implement `Magnetics3DRegularizedLSQRInversion` (NOT Gauss-Newton)
- [ ] Add computational constraints (same as gravity)
- [ ] Generate all 3D artifacts with axis_convention (same as gravity)
- [ ] Validate against analytical solutions
- [ ] Performance testing (same thresholds as gravity)
- [ ] Document 3D implementation

---

## Critical Fixes Applied (Production Readiness)

This plan addresses **five material gaps** identified during review to ensure scientific defensibility and buildability:

### 1. ✅ Program Positioning & Scope Reality Check

**Fix Applied:**
- Explicitly declared as **post-Phase-7 expansion program**
- Not included in original 26-week roadmap
- Separate program stream: "Dimensional Expansion Program"
- Clear scope boundaries and resource implications

**Location:** Section "⚠️ Program Positioning & Scope"

### 2. ✅ Shared Canonical Core Schema

**Fix Applied:**
- Introduced `canonical/core/survey.py` with `SurveyGeometry` class
- All method-specific schemas reference shared core
- Prevents schema fragmentation
- Enables cross-method workflows

**Location:** Section "0.1 Shared Canonical Core Schema"

### 3. ✅ Correct Solver Naming & Formulation

**Fix Applied:**
- Renamed: `gravity:gauss_newton_3d` → `gravity:regularized_lsqr_3d`
- Renamed: `magnetics:gauss_newton_3d` → `magnetics:regularized_lsqr_3d`
- Correctly identified as **linear inverse problems**
- Uses LSQR/CG solvers (not Gauss-Newton)
- Scientifically accurate for journal defensibility

**Location:** Sections "3.1 3D Gravity" and "3.2 3D Magnetics"

**Note:** ERT/IP correctly use Gauss-Newton (non-linear problems), while gravity/magnetics use regularized LSQR (linear problems).

### 4. ✅ Computational Feasibility Constraints

**Fix Applied:**
- Default max voxel grid: `nx × ny × nz ≤ 50,000` for interactive runs
- Downsampling/coarsening policy
- Matrix-free operator (recommended)
- Cached Green's function / kernel reuse
- Performance acceptance criteria:
  - Forward: <30 seconds (10k voxels × 200 stations)
  - Inversion: <5 minutes (10k voxels × 200 stations × 10 iterations)

**Location:** Section "3.1.1 Computational Feasibility Constraints"

### 5. ✅ Axis Convention Metadata (REQUIRED)

**Fix Applied:**
- Required `axis_convention` field in all 3D artifacts
- Standard convention: x=east, y=north, z=down-positive
- Array order: `(z, y, x)` explicitly documented
- Units enforcement
- Applied to VTK, HDF5, NPY exports
- Documented in physics docs and reproducibility guide

**Location:** Section "4.3.1 Axis Convention Metadata (REQUIRED)"

---

**End of Integrated Implementation Plan**

