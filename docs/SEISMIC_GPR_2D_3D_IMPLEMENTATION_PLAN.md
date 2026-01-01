# Seismic & GPR 2D/3D Implementation Plan (Production-Ready)

**Date:** 2026-01-01  
**Status:** 📋 IMPLEMENTATION PLAN  
**Purpose:** Integrated, production-ready plan for implementing 2D/3D Seismic and GPR with scientific integrity

---

## Executive Summary

This plan integrates two complementary strategies to deliver **real 2D Seismic and GPR capabilities now** while establishing **3D-ready foundations** (multi-line/time-slice aggregation) without requiring full waveform inversion or Maxwell 3D solvers. The approach maintains scientific integrity by explicitly labeling approximations (2.5D vs true 3D).

**Key Principles:**
- ✅ Engine remains pure: no Supabase imports, no storage I/O, no worker imports
- ✅ Workflows orchestrate: storage download/upload, artifact registration, provenance
- ✅ Determinism: stable ordering, fixed seeds, canonical JSON
- ✅ Scientific integrity: label approximations explicitly (2.5D vs 3D)

**Scope Boundaries:**
- ✅ Seismic: 2D refraction travel-time inversion (ray-based) now; 3D ray-based later
- ✅ GPR: 2D radargram processing + time→depth conversion now; 3D time-slice volumes from gridded profiles as 2.5D/3D-ready
- ❌ Full waveform inversion (FWI) - explicitly out of scope
- ❌ Maxwell 3D solvers - explicitly out of scope

---

## Phase A: Canonical Schemas (Seismic + GPR)

### Objective

Create/extend canonical schemas so both methods carry explicit `spatial` metadata and 3D coordinates (y may be 0 for line data, but explicit). This establishes the foundation for 2D/3D support.

### Deliverables

1. **Seismic Canonical Schema** (`workers/python/worker/canonical/seismic.py`)
2. **GPR Canonical Schema** (`workers/python/worker/canonical/gpr.py`)
3. **Shared Survey Geometry** (already exists in `canonical/core/survey.py`)
4. **Validation Functions** (ensure data consistency)

### Implementation Details

#### A.1 Seismic Canonical Schema

**File:** `workers/python/worker/canonical/seismic.py`

**Structure:**
```python
@dataclass
class SeismicCanonical:
    """Canonical representation of seismic data."""
    
    # Spatial metadata (required)
    survey: SurveyGeometry  # From canonical.core.survey
    
    # Shot/receiver geometry
    shots: List[Dict[str, Any]]  # [{id, x, y, z, time0?}, ...]
    receivers: List[Dict[str, Any]]  # [{id, x, y, z}, ...]
    
    # Travel-time picks
    picks: List[Dict[str, Any]]  # [{shot_id, receiver_id, t_first_arrival, uncertainty?}, ...]
    
    # Survey organization
    line_id: Optional[str] = None  # For multi-line surveys
    survey_id: Optional[str] = None  # For grouping multiple lines
    
    # Metadata
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: Optional[str] = None
    
    # Units
    time_units: str = "s"  # "s" | "ms"
    distance_units: str = "m"  # "m" | "ft"
```

**Key Fields:**
- `shots`: Source positions with optional time-zero correction
- `receivers`: Receiver positions (can be same as shots for refraction)
- `picks`: First-arrival travel times with uncertainty
- `line_id`: For multi-line surveys (3D-ready)
- `survey_id`: For grouping multiple lines

**CRITICAL: Units Normalization**
- **Internal canonical always uses SI units:**
  - Time: **seconds** (convert from ms/ns at ingestion)
  - Distance: **meters** (convert from ft/km at ingestion)
- **Store original units in metadata only:**
  - `metadata["original_time_units"]`: "ms" | "ns" | "s"
  - `metadata["original_distance_units"]`: "ft" | "km" | "m"
- **Enforce at ingestion:** Convert all times to seconds, all distances to meters

**Validation:**
- All coordinates must be present (x, y, z)
- Time units must be valid
- Pick times must be positive
- Shot/receiver IDs must match picks
- **Units must be normalized to SI** (seconds, meters)

#### A.2 GPR Canonical Schema

**File:** `workers/python/worker/canonical/gpr.py`

**Structure:**
```python
@dataclass
class GPRCanonical:
    """Canonical representation of GPR data."""
    
    # Spatial metadata (required)
    survey: SurveyGeometry  # From canonical.core.survey
    
    # Trace data
    traces: np.ndarray  # Shape: (n_traces, n_samples) or list of traces
    dt: float  # Sample interval (seconds or nanoseconds)
    
    # Trace positions
    trace_positions: List[Dict[str, Any]]  # [{x, y, z, trace_id}, ...]
    
    # Time-zero correction
    time_zero_correction: Optional[float] = None  # Manual shift parameter
    
    # Velocity model (optional)
    velocity_model: Optional[Dict[str, Any]] = None  # Constant v or layered v
    
    # Survey organization
    line_id: Optional[str] = None  # For multi-line surveys
    survey_id: Optional[str] = None  # For grouping multiple lines
    
    # Metadata
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: Optional[str] = None
    
    # Units
    time_units: str = "ns"  # "ns" | "s" | "ms"
    distance_units: str = "m"  # "m" | "ft"
```

**Key Fields:**
- `traces`: 2D array of radargram data
- `dt`: Sample interval (critical for time-to-depth conversion)
- `trace_positions`: Position of each trace (x, y, z)
- `time_zero_correction`: Optional manual shift
- `velocity_model`: For time-to-depth conversion

**CRITICAL: Units Normalization**
- **Internal canonical always uses SI units:**
  - Time: **seconds** (convert from ns/ms at ingestion)
  - Distance: **meters** (convert from ft/km at ingestion)
- **Store original units in metadata only:**
  - `metadata["original_time_units"]`: "ns" | "ms" | "s"
  - `metadata["original_distance_units"]`: "ft" | "km" | "m"
- **Enforce at ingestion:** Convert all times to seconds, all distances to meters

**Validation:**
- `dt > 0` (must be positive)
- Trace count must match trace_positions
- Time units must be valid
- Coordinate completeness
- **Units must be normalized to SI** (seconds, meters)

#### A.3 Integration with SurveyGeometry

**Leverage Existing:**
- `canonical/core/survey.py` already provides `SurveyGeometry`
- Both schemas reference `SurveyGeometry` for spatial metadata
- Ensures consistency across methods

**Spatial Metadata Fields:**
- `dimensionality`: "1d" | "2d" | "2.5d" | "3d"
- `crs`: Coordinate reference system
- `bounds`: Spatial extent
- `topology`: "line" | "grid" | "array" | "profile"
- `axis_convention`: For 3D-ready outputs

### A.5 Data Ingestion Pathway

**CRITICAL:** Document which raw formats are ingested.

**Seismic Raw Formats:**
- **Current (MVP):** CSV with picks (shot_id, receiver_id, travel_time)
- **Future:** SEG-Y (deferred, complex format)
- **Parser:** `workers/python/worker/importer/seismic_parser.py` (to be created)
- **Format Detection:** Auto-detect CSV vs future SEG-Y

**GPR Raw Formats:**
- **Current (MVP):** CSV with traces (trace_id, time, amplitude)
- **Future:** GSSI DZT, SEG-Y (deferred, complex formats)
- **Parser:** `workers/python/worker/importer/gpr_parser.py` (to be created)
- **Format Detection:** Auto-detect CSV vs future DZT

**Ingestion Flow:**
```
Raw File → Parser → Canonical Schema → Normalized Dataset → Workflow
```

**Implementation Note:**
- Start with CSV parsers (simple, deterministic)
- Document format specifications
- Add format detection
- Defer complex formats (SEG-Y, DZT) to future phase

### A.6 Canonical Serialization Rules (Hash Stability)

**CRITICAL:** Define deterministic serialization for reproducibility.

**Float Rounding Policy:**
- Round floats to 6 decimal places (or use fixed precision)
- Use `round(value, 6)` or `f"{value:.6f}"`
- Ensures hash stability across platforms

**Stable Ordering:**
- **Shots/Receivers:** Sort by `id` (ascending) before serialization
- **Picks:** Sort by `(shot_id, receiver_id)` tuple
- **Traces:** Maintain array order (already stable)
- **Lists:** Always sort before JSON serialization

**Numpy Serialization:**
- Use `np.savez_compressed()` for arrays (deterministic)
- For JSON: Convert to list with fixed precision: `array.round(6).tolist()`
- **Decision:** Use JSON for canonical (human-readable), NPZ for large arrays

**Hash Computation:**
- Compute SHA-256 of canonical JSON (after sorting, rounding)
- Include in metadata: `canonical_sha256`
- Use for determinism regression tests

**Implementation:**
```python
def serialize_canonical(canonical: SeismicCanonical) -> bytes:
    """Serialize with deterministic ordering and rounding.
    
    CRITICAL: Use compact JSON (no indent) for hash stability and smaller payloads.
    """
    # Sort shots/receivers by id
    sorted_shots = sorted(canonical.shots, key=lambda s: s["id"])
    sorted_receivers = sorted(canonical.receivers, key=lambda r: r["id"])
    sorted_picks = sorted(canonical.picks, key=lambda p: (p["shot_id"], p["receiver_id"]))
    
    # Round floats to 6 decimal places
    def round_floats(obj):
        if isinstance(obj, float):
            return round(obj, 6)
        elif isinstance(obj, dict):
            return {k: round_floats(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [round_floats(item) for item in obj]
        return obj
    
    data = {
        "shots": round_floats(sorted_shots),
        "receivers": round_floats(sorted_receivers),
        "picks": round_floats(sorted_picks),
        # ... other fields
    }
    
    # CRITICAL: Compact JSON for hash stability (no indent)
    json_str = json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),  # No spaces
        ensure_ascii=False,  # Preserve Unicode
        indent=None  # No indent
    )
    return json_str.encode("utf-8")
```

### Implementation Steps

1. **Create Seismic Canonical Schema:**
   ```
   Step 1: Create workers/python/worker/canonical/seismic.py
   Step 2: Define SeismicCanonical dataclass
   Step 3: Add validation functions (validate_seismic_canonical)
   Step 4: Add serialization/deserialization
   Step 5: Add to canonical/__init__.py exports
   ```

2. **Create GPR Canonical Schema:**
   ```
   Step 1: Create workers/python/worker/canonical/gpr.py
   Step 2: Define GPRCanonical dataclass
   Step 3: Add validation functions (validate_gpr_canonical)
   Step 4: Add serialization/deserialization
   Step 5: Add to canonical/__init__.py exports
   ```

3. **Add Validation:**
   ```
   Step 1: Validate time units (seismic: "s" | "ms", GPR: "ns" | "s" | "ms")
   Step 2: Validate dt > 0 (GPR)
   Step 3: Validate coordinate completeness
   Step 4: Validate dimensionality consistency
   Step 5: Validate pick times positive (seismic)
   ```

4. **Tests:**
   ```
   Step 1: Unit tests for SeismicCanonical
   Step 2: Unit tests for GPRCanonical
   Step 3: Validation tests
   Step 4: Serialization/deserialization tests
   ```

### Success Gate

✅ **Phase A Complete When:**
- [ ] Seismic canonical schema created and tested
- [ ] GPR canonical schema created and tested
- [ ] Both integrate with SurveyGeometry
- [ ] Validation functions work correctly
- [ ] Tests pass
- [ ] No breaking changes to existing workflows

**Timeline:** 1-2 weeks

---

## Phase B: Seismic 2D Refraction (Ray-based) — Implement Now

### Objective

Implement **real 2D first-arrival travel-time tomography** using ray-based forward modeling. This delivers production-ready 2D seismic inversion capability.

### Technical Approach

#### B.1 Forward Model: 2D Ray Tracing

**Two Options (MVP vs Better):**

**Option 1: Straight Rays (MVP, Fast)**
- Assumes homogeneous medium initially
- Iterative updates as velocity model improves
- Fast but crude baseline
- Good for MVP to establish pipeline

**Option 2: Eikonal Solver (Better, Still HPC-lite)**
- Fast Marching Method (FMM) for travel-time field
- Solves: `|∇T| = 1/v(x,z)` where T is travel time
- More accurate, handles velocity variations
- Recommended for production

**Recommendation:** Start with **Option 2 (Eikonal/FMM)** - it's still HPC-lite and provides credible results.

**Implementation:**
```python
# engine/kernel/python/geophos_engine/forward/seismic_refraction_2d.py

class SeismicRefraction2DForwardModel(ForwardModel):
    """2D seismic refraction forward model using Eikonal solver."""
    
    def simulate(self, inputs, config):
        # Extract 2D velocity grid
        velocity_2d = inputs["subsurface"]["velocity"]  # (nz, nx)
        x_coords = inputs["subsurface"]["x_coords"]
        z_coords = inputs["subsurface"]["z_coords"]
        
        # Extract shot/receiver positions
        shots = inputs["geometry"]["shots"]
        receivers = inputs["geometry"]["receivers"]
        
        # Compute travel times using FMM
        travel_times = []
        for shot in shots:
            # Solve Eikonal equation from shot position
            T = self._solve_eikonal_2d(velocity_2d, shot, x_coords, z_coords)
            
            # Extract travel time at receiver positions
            for receiver in receivers:
                t = self._interpolate_travel_time(T, receiver, x_coords, z_coords)
                travel_times.append(t)
        
        return {
            "predicted": {"travel_times": travel_times},
            "provenance": {...},
        }
    
    def _solve_eikonal_2d(self, velocity, source, x_coords, z_coords):
        """Solve 2D Eikonal equation using Fast Marching Method."""
        # Implementation: Use scipy.ndimage or custom FMM
        # Returns: Travel time field T(x, z)
        ...
```

**Eikonal Solver Implementation:**

**CRITICAL:** `scipy.ndimage` does NOT provide a correct Fast Marching Method for Eikonal.

**Options:**

**Option 1: Custom FMM Implementation (Recommended)**
- Implement basic heap-based narrow band FMM
- Complexity: O(N log N) where N = nx × nz
- Typical grid: 100×50 = 5,000 points → ~0.1s per source
- For 100 sources: ~10s total
- **Pros:** No external dependencies, full control
- **Cons:** Requires implementation effort

**Option 2: External Library (If Dependencies Acceptable)**
- `scikit-fmm`: Vetted FMM library
- **Pros:** Well-tested, correct implementation
- **Cons:** Adds dependency (must control deployment)
- **Decision:** Only if deployment environment allows

**Option 3: Straight-Ray Approximation (Fallback)**
- Assume rays are straight (no path bending)
- Much simpler: `t = distance / velocity`
- **Pros:** Fast, simple, truly linear
- **Cons:** Less accurate for complex velocity models
- **Label:** "straight-ray approximation" in limitations

**Recommendation:** Implement **Option 1 (Custom FMM)** for MVP. Use **Option 3 (Straight-Ray)** as fallback if FMM proves too complex initially.

#### B.2 Inversion: 2D Travel-Time Tomography

**CRITICAL CORRECTION:** The inversion formulation must be consistent with the forward model.

**Problem with Initial Plan:**
- Forward: FMM Eikonal (nonlinear path bending, rays depend on model)
- Original inversion: Linear LSQR with fixed ray paths
- **Inconsistency:** If rays bend with model, path length matrix `G` changes with `m` → NOT globally linear

**Correct Approach: Iterative Sensitivity-Based Inversion**

**Forward Operator:**
- Use FMM to compute travel-time field for each shot
- Travel time: `t = ∫ (1/v) ds` along curved ray path
- Ray paths depend on velocity model (nonlinear)

**Inversion Method:**
- **Iterative Gauss-Newton style** (but lightweight, not full GN)
- Each iteration:
  1. Compute travel times using FMM (current model)
  2. Compute Frechét sensitivity / approximate Jacobian: `J[i,j] = ∂t_i/∂s_j`
     - Sensitivity: How travel time changes with slowness perturbation
     - Can use adjoint-state method or finite differences
  3. Solve for slowness update: `(J^T J + λ L) δs = -J^T (t_obs - t_pred)`
  4. Update model: `s_new = s_old + δs`
  5. Repeat until convergence

**Why This Approach:**
- ✅ Physically consistent: Accounts for ray path bending
- ✅ Iterative: Handles nonlinearity correctly
- ✅ Lightweight: Not full waveform inversion (still HPC-lite)
- ⚠️ More complex than linear LSQR, but necessary for validity

**Alternative (Simpler, Less Accurate):**
- **Straight-ray approximation**: Assume rays are straight
- Then `G` is fixed → truly linear → can use LSQR/CG
- **Label explicitly**: "straight-ray approximation" in limitations
- **Use case**: Fast baseline, less accurate for complex models

**Implementation:**
```python
# engine/kernel/python/geophos_engine/inversion/seismic_ttomo_2d.py

class SeismicTravelTimeTomography2D(InversionSolver):
    """2D travel-time tomography using iterative sensitivity-based inversion."""
    
    def invert(self, inputs):
        # Extract observations
        observed_times = inputs.observations["travel_times"]
        shots = inputs.observations["geometry"]["shots"]
        receivers = inputs.observations["geometry"]["receivers"]
        
        # Initial model (from prior)
        slowness_model = inputs.prior.get("initial_slowness", ...)
        
        # Iterative inversion (OUTER NONLINEAR LOOP)
        for iteration in range(max_iterations):
            # Step 1: Compute travel-time field T using FMM per shot
            T_fields = {}
            predicted_times = []
            for shot in shots:
                T = self._solve_eikonal_fmm(slowness_model, shot)
                T_fields[shot["id"]] = T
                
                # Extract travel time at receiver positions
                for receiver in receivers:
                    t = self._interpolate_travel_time(T, receiver)
                    predicted_times.append(t)
            
            # Step 2: Compute sensitivity matrix G via backtrace
            # CRITICAL: Use backtrace-based sensitivities (NOT finite differences)
            G = self._compute_backtrace_sensitivity(T_fields, shots, receivers, slowness_model)
            
            # Step 3: Solve for slowness update (INNER LINEAR SOLVE)
            residuals = observed_times - predicted_times
            # Solve: (G^T W G + λ L^T L + μ I) Δs = G^T W r
            delta_s = self._solve_linear_update(G, residuals, regularization)
            
            # Step 4: Update model with damping
            alpha = self._compute_step_size(delta_s, residuals)
            slowness_model = self._clamp_slowness(slowness_model + alpha * delta_s)
            
            # Check convergence
            misfit = np.linalg.norm(residuals)
            if self._check_convergence(misfit, iteration):
                break
        
        # Convert slowness to velocity
        velocity_model = 1.0 / slowness_model
        
        return InversionOutputs(
            model_estimate={"velocity": velocity_model, ...},
            ...
        )
    
    def _compute_backtrace_sensitivity(self, T_fields, shots, receivers, slowness_model):
        """Compute sensitivity matrix G via backtrace from receivers to shots.
        
        CRITICAL: This is the ONLY allowed method for computing sensitivities.
        Finite-difference Jacobian over all cells is DISALLOWED (O(Ncells) forward solves).
        
        Algorithm:
        1. For each shot-receiver pair:
           a. Backtrace from receiver to shot along -∇T
           b. Accumulate path length in each cell
           c. Store in sparse matrix G[i, j] where i = observation, j = cell
        2. Return sparse matrix G (n_observations × n_cells)
        """
        # Build sparse matrix G
        n_obs = len(shots) * len(receivers)
        n_cells = slowness_model.size
        G = sparse.lil_matrix((n_obs, n_cells))
        
        obs_idx = 0
        for shot in shots:
            T = T_fields[shot["id"]]
            
            for receiver in receivers:
                # Backtrace from receiver to shot along -∇T
                path_cells, path_lengths = self._backtrace_path(T, shot, receiver)
                
                # Accumulate path length per cell
                for cell_idx, length in zip(path_cells, path_lengths):
                    G[obs_idx, cell_idx] = length
                
                obs_idx += 1
        
        return G.tocsr()  # Convert to CSR for efficient operations
    
    def _backtrace_path(self, T, shot, receiver):
        """Backtrace ray path from receiver to shot along -∇T.
        
        Returns:
            path_cells: List of cell indices along path
            path_lengths: Path length in each cell
        """
        # Compute gradient -∇T
        grad_T = np.gradient(T)
        
        # Backtrace from receiver position to shot position
        # Use gradient descent along -∇T
        current_pos = receiver["position"]
        target_pos = shot["position"]
        path_cells = []
        path_lengths = []
        
        while not self._reached_target(current_pos, target_pos):
            # Get gradient direction
            grad_dir = -grad_T[current_pos]
            
            # Step along gradient
            next_pos = current_pos + step_size * grad_dir
            
            # Find cell indices and path length
            cell_idx = self._position_to_cell(next_pos)
            path_length = np.linalg.norm(next_pos - current_pos)
            
            path_cells.append(cell_idx)
            path_lengths.append(path_length)
            
            current_pos = next_pos
        
        return path_cells, path_lengths
```

**CRITICAL: Sensitivity Computation Method**

**DISALLOWED:** Finite-difference Jacobian over all cells
- Would require O(Ncells) forward solves per iteration
- Example: 10,000 cells → 10,000 FMM solves → computationally infeasible

**REQUIRED:** Backtrace-based sensitivities
- Compute travel-time field T with FMM per shot
- Backtrace from each receiver to shot along `-∇T`
- Accumulate path length per cell → sparse row in G
- One FMM solve per shot, then backtrace (computationally sane)

**Structure:**
- **Outer loop (nonlinear):** Recompute T, recompute G, solve for Δs, update s
- **Inner solve (linear per iteration):** `(G^T W G + λ L^T L + μ I) Δs = G^T W r` with LSQR/CG
- Full problem is nonlinear; inner solve is linear per iteration

**Regularization:**
- 2D smoothness: `||L m||²` where L is 2D Laplacian
- Tikhonov parameter: λ (configurable)
- Damping: Levenberg-Marquardt style damping for stability

#### B.3 Workflow Integration

**File:** `workers/python/worker/workflows/seismic_refraction_2d.py`

**Steps:**
1. Load canonical seismic data
2. Extract shots, receivers, picks
3. **Validate compute caps** (fail-fast if exceeded)
4. Build forward model inputs
5. Run forward model (compute predicted travel times)
6. Run inversion (solve for velocity model)
7. Generate artifacts (plots, model JSON, results_index.json)
8. Upload artifacts to storage

**Workflow Naming/Versioning:**
```python
WORKFLOW_NAME = "seismic_refraction_2d"
WORKFLOW_VERSION = "1.0.0"
ENGINE_VERSION = os.environ.get("ENGINE_VERSION", "1.0.0")  # From env or package

# Include in all artifacts
artifact_metadata = {
    "workflow_name": WORKFLOW_NAME,
    "workflow_version": WORKFLOW_VERSION,
    "engine_version": ENGINE_VERSION,
    # ... other metadata
}
```

**Artifacts Generated:**
- `qc_summary.json`: Pick coverage, pick stats, outliers
- `model_2d.json`: Velocity grid + mesh metadata
- `velocity_section_2d.png`: 2D velocity section plot
- `ray_coverage_2d.png`: Ray path coverage map
- `fit_plot_2d.png`: Observed vs predicted travel times
- `residual_map_2d.png`: Travel time residuals (optional)
- `results_index.json`: **NEW** - Results index with artifact listing

**Results Index Artifact:**
```json
{
  "method": "seismic",
  "dimensionality": "2d",
  "workflow_name": "seismic_refraction_2d",
  "workflow_version": "1.0.0",
  "engine_version": "1.0.0",
  "artifacts": [
    {
      "name": "model_2d.json",
      "type": "inversion_model",
      "path": "user_id/run_id/inversion/model_2d.json"
    },
    {
      "name": "velocity_section_2d.png",
      "type": "inversion_plot",
      "path": "user_id/run_id/inversion/velocity_section_2d.png"
    }
  ],
  "generated_at": "2026-01-01T00:00:00Z"
}
```

**CRITICAL: Do NOT embed thumbnails in JSON**
- Base64 thumbnails inside JSON can balloon storage and DB payloads
- **Better approach:** Store thumbnail as separate artifact (or reuse PNG itself in UI)
- **If keeping thumbnails:** Cap thumbnail size (e.g., 64×64 pixels) and document it
- **Recommendation:** Omit thumbnails from results_index.json; generate on-demand in UI

#### B.4 Visualization

**CRITICAL:** Verify plotting functions exist before referencing.

**Verification:**
- Check if `plot_seismic_section()` exists in `workers/python/worker/qc/plotter.py`
- Check if `plot_ray_coverage()` exists in `workers/python/worker/qc/plotter.py`

**If Functions Don't Exist:**
- Create `workers/python/worker/qc/plotting/seismic.py`
- Implement:
  - `plot_seismic_section()`: 2D velocity section
  - `plot_ray_coverage()`: Ray path coverage map
  - `plot_travel_time_fit()`: Observed vs predicted travel times
  - `plot_residual_map()`: Travel time residuals (optional)

**Implementation Pattern:**
```python
# workers/python/worker/qc/plotting/seismic.py

def plot_seismic_section(
    velocity_2d: np.ndarray,
    x_coords: np.ndarray,
    z_coords: np.ndarray,
    title: str = "Seismic Velocity Section (2D)",
    cbar_label: str = "Velocity (m/s)",
    cmap: str = "jet",
) -> Tuple[plt.Figure, bytes]:
    """Plot 2D seismic velocity section."""
    # Implementation using matplotlib
    ...
```

**Add to Existing Plotter:**
- If `plotter.py` exists, add functions there
- If not, create new `plotting/seismic.py` module

### Implementation Steps

1. **Forward Model:**
   ```
   Step 1: Create engine/kernel/python/geophos_engine/forward/seismic_refraction_2d.py
   Step 2: Implement Eikonal solver (FMM)
   Step 3: Implement travel time computation
   Step 4: Add spatial metadata to outputs
   Step 5: Register model: seismic:seismic_refraction_2d:1.0.0
   ```

2. **Inversion Solver:**
   ```
   Step 1: Create engine/kernel/python/geophos_engine/inversion/seismic_ttomo_2d.py
   Step 2: Implement FMM travel-time computation per shot
   Step 3: Implement backtrace-based sensitivity computation (CRITICAL: NOT finite differences)
   Step 4: Implement outer nonlinear loop (recompute T, recompute G, solve for Δs)
   Step 5: Implement inner linear solve (LSQR/CG) with regularization
   Step 6: Add 2D smoothness regularization (Tikhonov)
   Step 7: Add damping and step-size control
   Step 8: Register solver: seismic:travel_time_tomo_2d:1.0.0
   ```

3. **Workflow:**
   ```
   Step 1: Create workers/python/worker/workflows/seismic_refraction_2d.py
   Step 2: Load canonical seismic data
   Step 3: Run forward + inversion
   Step 4: Generate artifacts
   Step 5: Upload to storage
   ```

4. **Tests:**
   ```
   Step 1: Synthetic two-layer velocity model
   Step 2: Generate picks, recover layer boundary
   Step 3: Determinism regression (same inputs => same outputs)
   Step 4: Misfit decreases over iterations
   ```

### Success Gate

✅ **Phase B Complete When:**
- [ ] Forward model computes accurate travel times
- [ ] Inversion recovers synthetic velocity anomalies
- [ ] Produces valid velocity section plot and model JSON
- [ ] Misfit decreases over iterations
- [ ] Tests pass
- [ ] Artifacts include spatial metadata

**Timeline:** 3-4 weeks

---

## Phase C: GPR 2D Radargram + Depth Conversion — Implement Now

### Objective

Implement a **robust 2D GPR processing chain** with time-to-depth conversion. This delivers production-ready 2D GPR processing capability.

### Technical Approach

#### C.1 GPR Processing Chain

**Industry-Standard Processing Steps:**

1. **DC Removal / Dewow:**
   - Remove DC bias (mean subtraction)
   - Remove low-frequency "wow" (high-pass filter)

2. **Time-Zero Correction:**
   - Manual shift parameter (from canonical)
   - Automatic detection (optional, advanced)

3. **Bandpass Filter:**
   - **Implementation:** FFT-based bandpass in frequency domain
   - **Method:** Deterministic FFT magnitude masking (NOT "forward+backward pass")
   - **Algorithm:**
     1. Apply rFFT (real FFT) along time axis per trace
     2. Apply deterministic Tukey-tapered bandpass magnitude mask
     3. iFFT (inverse FFT) back to time domain
   - **Window:** Tapered cosine (Tukey) window for edge handling
   - **Padding:** Fixed padding policy (documented: mirror or zero-pad)
   - **Frequency Range:** Configurable (low_cut, high_cut in Hz)
   - **Units:** Explicit frequency units (Hz, kHz) in config
   - **Determinism:** Fixed FFT parameters (n_fft, window type, padding policy)

4. **Gain:**
   - **SEC (Spherical and Exponential Compensation)**: Compensate for geometric spreading and attenuation
   - **AGC (Automatic Gain Control)**: Normalize amplitudes
   - Configurable gain type

5. **Background Removal:**
   - Remove horizontal banding (average trace subtraction)
   - Optional, configurable

6. **Migration (Optional, Defer):**
   - Full migration is complex
   - Defer to advanced phase

**Implementation:**
```python
# engine/kernel/python/geophos_engine/gpr/processing.py

class GPRProcessingPipeline:
    """2D GPR processing pipeline."""
    
    def process(self, traces, dt, config):
        """Apply processing steps to radargram."""
        processed = traces.copy()
        
        # Step 1: DC removal
        if config.get("dc_removal", True):
            processed = self._remove_dc(processed)
        
        # Step 2: Dewow
        if config.get("dewow", True):
            processed = self._dewow(processed, dt)
        
        # Step 3: Time-zero correction
        if config.get("time_zero_correction"):
            processed = self._apply_time_zero_correction(processed, config["time_zero_correction"])
        
        # Step 4: Bandpass filter
        if config.get("bandpass"):
            processed = self._bandpass_filter(processed, dt, config["bandpass"])
        
        # Step 5: Gain
        if config.get("gain_type"):
            processed = self._apply_gain(processed, dt, config["gain_type"], config.get("gain_params"))
        
        # Step 6: Background removal
        if config.get("background_removal", False):
            processed = self._remove_background(processed)
        
        return processed
```

#### C.2 Time-to-Depth Conversion

**Implementation:**
```python
# engine/kernel/python/geophos_engine/gpr/depth_conversion.py

class GPRDepthConversion:
    """Time-to-depth conversion for GPR data."""
    
    def convert(self, traces, time_axis, velocity_model, config):
        """Convert time-domain radargram to depth section."""
        # Extract velocity model
        if isinstance(velocity_model, dict):
            if velocity_model.get("type") == "constant":
                v = velocity_model["value"]
            elif velocity_model.get("type") == "layered":
                # Layered velocity profile
                v_profile = velocity_model["layers"]
        else:
            # Assume constant velocity
            v = float(velocity_model)
        
        # Compute depth axis
        # For constant velocity: z = (v * t) / 2
        # For layered: integrate velocity profile
        depth_axis = self._compute_depth_axis(time_axis, velocity_model)
        
        # Interpolate traces to depth axis
        depth_section = self._interpolate_to_depth(traces, time_axis, depth_axis)
        
        return depth_section, depth_axis
```

**Velocity Models:**
- **Constant velocity**: `v = c / √ε_r` (default)
- **Layered velocity**: Profile with depth-dependent velocity
- **2D velocity grid**: Advanced (for lateral variations)

#### C.3 Workflow Integration

**File:** `workers/python/worker/workflows/gpr_2d_processing.py`

**Steps:**
1. Load canonical GPR data
2. Extract traces, dt, trace positions
3. **Validate compute caps** (fail-fast if exceeded)
4. Apply processing chain
5. Convert time-to-depth (if velocity available)
6. Generate artifacts (plots, processing report, results_index.json)
7. Upload artifacts to storage

**Workflow Naming/Versioning:**
```python
WORKFLOW_NAME = "gpr_2d_processing"
WORKFLOW_VERSION = "1.0.0"
ENGINE_VERSION = os.environ.get("ENGINE_VERSION", "1.0.0")  # From env or package

# Include in all artifacts
artifact_metadata = {
    "workflow_name": WORKFLOW_NAME,
    "workflow_version": WORKFLOW_VERSION,
    "engine_version": ENGINE_VERSION,
    # ... other metadata
}
```

**Artifacts Generated:**
- `qc_summary.json`: SNR proxies, clipping, dead traces
- `radargram_raw_2d.png`: Raw radargram
- `radargram_processed_2d.png`: Processed radargram
- `depth_section_2d.png`: Depth-converted section (if velocity available)
- `processing_report.json`: Steps applied + parameters + provenance
- `results_index.json`: **NEW** - Results index with artifact listing

#### C.4 Visualization

**CRITICAL:** Verify plotting functions exist before referencing.

**Verification:**
- Check if `plot_radargram()` exists in `workers/python/worker/qc/plotter.py`
- Check if `plot_depth_section()` exists in `workers/python/worker/qc/plotter.py`

**If Functions Don't Exist:**
- Create `workers/python/worker/qc/plotting/gpr.py`
- Implement:
  - `plot_radargram()`: Time-domain radargram
  - `plot_depth_section()`: Depth-converted section
  - `plot_processing_comparison()`: Raw vs processed (optional)

**Implementation Pattern:**
```python
# workers/python/worker/qc/plotting/gpr.py

def plot_radargram(
    traces: np.ndarray,
    time_axis: np.ndarray,
    distance_axis: np.ndarray,
    title: str = "GPR Radargram (2D)",
    cbar_label: str = "Amplitude",
    cmap: str = "seismic",
) -> Tuple[plt.Figure, bytes]:
    """Plot 2D GPR radargram."""
    # Implementation using matplotlib
    ...
```

### Implementation Steps

1. **Processing Pipeline:**
   ```
   Step 1: Create engine/kernel/python/geophos_engine/gpr/processing.py
   Step 2: Implement DC removal / dewow
   Step 3: Implement time-zero correction
   Step 4: Implement bandpass filter
   Step 5: Implement gain (SEC/AGC)
   Step 6: Implement background removal
   Step 7: Register processing pipeline version
   ```

2. **Depth Conversion:**
   ```
   Step 1: Create engine/kernel/python/geophos_engine/gpr/depth_conversion.py
   Step 2: Implement constant velocity conversion
   Step 3: Implement layered velocity conversion
   Step 4: Add spatial metadata
   ```

3. **Workflow:**
   ```
   Step 1: Create workers/python/worker/workflows/gpr_2d_processing.py
   Step 2: Load canonical GPR data
   Step 3: Apply processing chain
   Step 4: Convert time-to-depth
   Step 5: Generate artifacts
   Step 6: Upload to storage
   ```

4. **Tests:**
   ```
   Step 1: Fixture-based tests for processing steps
   Step 2: Ensure filtering outputs are stable and non-empty
   Step 3: Determinism regression on synthetic radargram
   Step 4: Time-to-depth conversion accuracy
   ```

### Success Gate

✅ **Phase C Complete When:**
- [ ] Processing chain produces stable outputs
- [ ] Produces processed radargram + optional depth section
- [ ] QC flags reflect real metrics (not placeholder)
- [ ] Time-to-depth conversion accurate
- [ ] Tests pass
- [ ] Artifacts include spatial metadata

**Timeline:** 3-4 weeks

---

## Phase D: 3D-Ready Outputs Without Full 3D Solvers

### Objective

Establish credible "3D-ready" outputs while maintaining scientific integrity. This phase enables multi-line surveys and time-slice volumes **without** requiring full 3D forward solvers.

### Technical Approach

#### D.1 Seismic 3D-Ready (Multi-Line Compilation)

**Approach: Multi-Line 2.5D Compilation**

1. **Multi-Line Support:**
   - Group multiple 2D lines under `survey_id`
   - Each line processed independently (2D inversion)
   - Compile results into coarse 3D voxel grid

2. **2.5D Compilation:**
   - Interpolate multiple 2D velocity sections
   - Create coarse 3D voxel grid
   - **Label as "2.5d"** (NOT "3d")

3. **Implementation:**
   ```python
   # workers/python/worker/workflows/seismic_multi_line.py
   
   def compile_2_5d_volume(lines, survey_id):
       """Compile multiple 2D lines into 2.5D volume."""
       # Process each line independently (2D inversion)
       velocity_sections = []
       for line in lines:
           result = run_2d_inversion(line)
           velocity_sections.append(result["velocity_model"])
       
       # Interpolate to 3D voxel grid
       voxel_grid = interpolate_to_3d(velocity_sections, lines)
       
       # Generate artifacts
       artifacts = generate_2_5d_artifacts(voxel_grid, survey_id)
       
       return artifacts
   ```

**Artifacts:**
- `model_2.5d.json`: Interpolated volume (labeled as "2.5d")
- `slice_xy_*.png`: Horizontal slices at depth
- `slice_xz_*.png`: Vertical slices (X-Z)
- `slice_yz_*.png`: Vertical slices (Y-Z)
- `volume_export.npz` / `.vtr`: Optional (labeled as 2.5D)

**Labeling:**
- ✅ "2.5D compilation" (multi-line interpolation)
- ❌ NOT "3D inversion" (no true 3D forward solver)

#### D.2 GPR 3D-Ready (Time-Slice Volumes)

**Approach: Grid of Profiles → Time-Slice Volumes**

1. **Gridded Profiles:**
   - If GPR profiles collected on a grid (x, y positions)
   - Build 3D cube: `(x, y, time)` or `(x, y, depth)`
   - Generate time slices (amplitude maps)

2. **Time-Slice Generation:**
   - Extract amplitude at constant time/depth
   - Create 2D maps (x, y) for each time/depth slice
   - Stack slices: Form 3D volume

3. **Implementation:**
   ```python
   # workers/python/worker/workflows/gpr_time_slices.py
   
   def generate_time_slices(profiles, survey_id):
       """Generate 3D time-slice volume from gridded profiles."""
       # Stack profiles into 3D cube
       cube = stack_profiles_to_cube(profiles)  # Shape: (n_time, n_y, n_x)
       
       # Generate time slices
       time_slices = []
       for t_idx in range(cube.shape[0]):
           slice_2d = cube[t_idx, :, :]  # Extract (y, x) slice
           time_slices.append(slice_2d)
       
       # Generate artifacts
       artifacts = generate_time_slice_artifacts(time_slices, survey_id)
       
       return artifacts
   ```

**Artifacts:**
- `timeslice_t_*.png`: Time slices (amplitude maps)
- `timeslice_z_*.png`: Depth slices (if converted)
- `gpr_cube.npz`: Optional 3D cube
- `volume_export.npz` / `.vtr`: Optional (labeled as "3D time-slice volume")

**Labeling Rules (CRITICAL):**

**If cube created from gridded positions:**
- ✅ "3D time-slice volume (processing)"
- ✅ `dimensionality: "3d"`
- ✅ `approximation: "time_slice_processing"`

**If cube created from interpolated non-grid lines:**
- ✅ "2.5D/Interpolated volume"
- ✅ `dimensionality: "2.5d"`
- ✅ `approximation: "interpolated_profiles"`
- ❌ NOT "3D" (must be explicit about interpolation)

**General Rules:**
- ❌ NOT "3D inversion" (no 3D forward solver)
- ✅ Always include `approximation` field in metadata
- ✅ Always include `note` field explaining limitations

#### D.3 Unified 3D Artifact Generation

**Leverage Existing:**
- Use unified 3D artifact generation from Phase 4
- `generate_3d_artifacts()` function
- `VolumeArtifactConfig` for configuration
- VTK, HDF5, NPZ exports
- Slice plot generation

**Labeling in Artifacts:**
- `dimensionality`: "2.5d" or "3d" (explicit)
- `approximation`: "multi_line_interpolation" or "time_slice_volume"
- `note`: "Not true 3D forward solver" (if applicable)

### Implementation Steps

1. **Seismic Multi-Line:**
   ```
   Step 1: Create workers/python/worker/workflows/seismic_multi_line.py
   Step 2: Implement line grouping (survey_id)
   Step 3: Implement 2.5D compilation (interpolation)
   Step 4: Generate 3D-ready artifacts (use unified interface)
   Step 5: Ensure correct labeling ("2.5d")
   ```

2. **GPR Time-Slices:**
   ```
   Step 1: Create workers/python/worker/workflows/gpr_time_slices.py
   Step 2: Implement profile stacking to cube
   Step 3: Implement time-slice generation
   Step 4: Generate 3D-ready artifacts (use unified interface)
   Step 5: Ensure correct labeling ("3d time-slice" or "2.5d")
   ```

3. **Tests:**
   ```
   Step 1: Multi-line grouping works
   Step 2: 2.5D compilation produces valid volume
   Step 3: Time-slice generation works
   Step 4: Output labeling is honest
   Step 5: Slice plots generated correctly
   ```

### Success Gate

✅ **Phase D Complete When:**
- [ ] Multi-line grouping works (seismic)
- [ ] 2.5D compilation produces valid volume (seismic)
- [ ] Time-slice generation works (GPR)
- [ ] Output labeling is honest (2.5d vs 3d)
- [ ] Slice plots generated
- [ ] Artifacts use unified 3D interface

**Timeline:** 2-3 weeks

---

## Part 2: Integration Points & Dependencies

### 2.1 Leverage Existing Infrastructure

**From Phases 0-6:**
- ✅ `SurveyGeometry` (Phase 0) - spatial metadata core
- ✅ Spatial metadata utilities (Phase 1)
- ✅ Unified 3D artifact generation (Phase 4)
- ✅ Plotting utilities (Phase 2)
- ✅ Workflow patterns (ERT/IP as reference)

**New Components:**
- Eikonal solver (FMM) for seismic
- GPR processing pipeline
- Multi-line compilation utilities
- Time-slice generation utilities

### 2.2 Engine Purity Requirements

**Engine Layer (Pure):**
- ✅ No Supabase imports
- ✅ No storage I/O
- ✅ No worker imports
- ✅ Deterministic outputs
- ✅ Versioned models

**Workflow Layer (Orchestration):**
- ✅ Storage download/upload
- ✅ Artifact registration
- ✅ Provenance tracking
- ✅ Error handling

### 2.3 Scientific Integrity

**Labeling Rules:**
- ✅ **2D**: Real 2D forward solver + inversion
- ✅ **2.5D**: Multi-line interpolation or aggregated 2D profiles
- ✅ **3D**: Real 3D forward solver + inversion
- ❌ **Do NOT** claim "3D" for 2.5D approaches

**Validation:**
- Synthetic anomaly recovery tests
- Regression determinism tests
- Labeling correctness checks

### 2.4 Computational Constraints & Fail-Fast Behavior

**CRITICAL:** Define explicit caps to prevent worker crashes.

**Seismic 2D Constraints:**
- **Max grid size:** `nx × nz ≤ 10,000` (default, configurable)
  - Example: 100×100 = 10,000 ✓
  - Example: 200×200 = 40,000 ✗ (exceeds limit)
- **Max shots:** 500 per run (default, configurable)
  - Decimation policy: If more shots, use every Nth shot
- **Max receivers:** 1,000 per run (default, configurable)
- **Max picks:** 50,000 per run (default, configurable)
  - **CRITICAL:** Picks are usually the bottleneck, not receivers
  - Decimation policy: Stratified by shot (preserve shot distribution)
  - Example: If 100 shots × 200 receivers = 20,000 picks, decimate to 10,000
- **Forward model timeout:** 60 seconds per shot
- **Inversion timeout:** 10 minutes total
- **Fail-fast:** Raise error immediately if limits exceeded

**GPR 2D Constraints:**
- **Max traces:** 10,000 per run (default, configurable)
- **Max samples per trace:** 4,096 (default, configurable)
- **Processing timeout:** 5 minutes per stage
- **Plot generation timeout:** 30 seconds per plot
- **Fail-fast:** Raise error immediately if limits exceeded

**3D-Ready Constraints:**
- **Max voxels:** 100,000 (for 2.5D compilation)
- **Max lines:** 50 per survey (for multi-line compilation)
- **Interpolation timeout:** 2 minutes for 100k voxels
- **Time-slice generation timeout:** 1 minute per slice

**Implementation:**
```python
# In workflow config
COMPUTE_CAPS = {
    "seismic_2d": {
        "max_grid_size": 10000,  # nx * nz
        "max_shots": 500,
        "max_receivers": 1000,
        "max_picks": 50000,  # CRITICAL: Picks are usually the bottleneck
        "forward_timeout": 60,  # seconds
        "inversion_timeout": 600,  # seconds
    },
    "gpr_2d": {
        "max_traces": 10000,
        "max_samples_per_trace": 4096,
        "processing_timeout": 300,  # seconds
        "plot_timeout": 30,  # seconds
    },
}

# Fail-fast validation
def validate_compute_caps(inputs, method):
    """Validate inputs against compute caps, raise error if exceeded."""
    caps = COMPUTE_CAPS[method]
    # Check grid size, shot count, etc.
    # Raise ValueError immediately if exceeded
```

---

## Part 3: File Structure

### 3.1 New Files to Create

```
engine/kernel/python/geophos_engine/
  ├── forward/
  │   └── seismic_refraction_2d.py          # 2D Eikonal forward model
  ├── inversion/
  │   └── seismic_ttomo_2d.py                # 2D travel-time tomography
  └── gpr/
      ├── processing.py                      # GPR processing pipeline
      └── depth_conversion.py                # Time-to-depth conversion

workers/python/worker/
  ├── canonical/
  │   ├── seismic.py                         # Seismic canonical schema
  │   └── gpr.py                             # GPR canonical schema
  └── workflows/
      ├── seismic_refraction_2d.py           # Seismic 2D workflow
      ├── seismic_multi_line.py              # Multi-line compilation
      ├── gpr_2d_processing.py              # GPR 2D processing workflow
      └── gpr_time_slices.py                # Time-slice generation
```

### 3.2 Registration

**Forward Models:**
- `seismic:seismic_refraction_2d:1.0.0`
- (GPR processing is pipeline, not forward model)

**Inversion Solvers:**
- `seismic:travel_time_tomo_2d:1.0.0`
- (GPR processing is not inversion, it's processing)

**Processing Pipelines:**
- `gpr:processing_pipeline:1.0.0` (versioned)

---

## Part 4: Implementation Phases & Timeline

### 4.1 Recommended Order

**Phase A: Canonical Schemas (1-2 weeks)**
- Foundation for all subsequent work
- Must complete before Phase B/C

**Phase B: Seismic 2D (3-4 weeks)**
- Highest priority (most useful)
- Establishes pattern for GPR

**Phase C: GPR 2D (3-4 weeks)**
- High value (industry standard)
- Can run in parallel with Phase B testing

**Phase D: 3D-Ready Outputs (2-3 weeks)**
- Builds on Phase B/C
- Enables multi-line surveys

**Total Timeline: 9-13 weeks**

### 4.2 Parallelization Opportunities

- Phase B and Phase C can be developed in parallel (after Phase A)
- Phase D depends on both Phase B and Phase C
- Testing can be parallelized

### 4.3 Risk Mitigation

**Technical Risks:**
- **FMM implementation**: Start with scipy-based, optimize later
- **Ray path computation**: Optional, can defer
- **Processing stability**: Test with real data early

**Scientific Risks:**
- **Incorrect labeling**: Enforce strict labeling rules
- **Validation**: Add comprehensive tests before production

---

## Part 5: Success Criteria

### 5.1 Phase A Success

✅ **Canonical Schemas:**
- [ ] Seismic canonical schema created and tested
- [ ] GPR canonical schema created and tested
- [ ] Both integrate with SurveyGeometry
- [ ] Validation functions work correctly
- [ ] Tests pass

### 5.2 Phase B Success

✅ **Seismic 2D:**
- [ ] Forward model computes accurate travel times
- [ ] Inversion recovers synthetic velocity anomalies
- [ ] Produces valid velocity section plot and model JSON
- [ ] Misfit decreases over iterations
- [ ] Tests pass
- [ ] Artifacts include spatial metadata

### 5.3 Phase C Success

✅ **GPR 2D:**
- [ ] Processing chain produces stable outputs
- [ ] Produces processed radargram + optional depth section
- [ ] QC flags reflect real metrics
- [ ] Time-to-depth conversion accurate
- [ ] Tests pass
- [ ] Artifacts include spatial metadata

### 5.4 Phase D Success

✅ **3D-Ready Outputs:**
- [ ] Multi-line grouping works (seismic)
- [ ] 2.5D compilation produces valid volume (seismic)
- [ ] Time-slice generation works (GPR)
- [ ] Output labeling is honest (2.5d vs 3d)
- [ ] Slice plots generated
- [ ] Artifacts use unified 3D interface

---

## Part 6: Key Decisions & Rationale

### 6.1 Seismic Inversion: Iterative Sensitivity-Based (CORRECTED)

**Decision:** Use **Iterative Sensitivity-Based Inversion** (Gauss-Newton style, but lightweight)

**Rationale:**
- **CRITICAL CORRECTION:** Travel time is linear in slowness **only if ray paths are fixed**
- With FMM, ray paths **bend with velocity model** → nonlinear
- Must use iterative approach with sensitivity computation
- **NOT** simple linear LSQR (that would be incorrect with FMM)

**Implementation Structure:**
- **Outer loop (nonlinear):** For iter=1..K:
  1. Run FMM per shot → predicted picks
  2. Compute G via backtrace sensitivities (sparse)
  3. Solve `(G^T W G + λ L^T L + μ I) Δs = G^T W r` with LSQR/CG
  4. Update slowness `s ← clamp(s + α Δs)`
  5. Record misfit + stop criteria
- **Inner solve (linear per iteration):** LSQR/CG with regularization
- **Sensitivity computation:** **CRITICAL - Use backtrace-based sensitivities**
  - **DISALLOWED:** Finite-difference Jacobian over all cells (O(Ncells) forward solves)
  - **REQUIRED:** Backtrace from receivers to shots along `-∇T`
  - Accumulate path length per cell → sparse row in G
- Regularization: 2D smoothness (Tikhonov)
- Damping: Levenberg-Marquardt for stability

**Alternative (Simpler, Less Accurate):**
- **Straight-ray approximation**: Assume rays are straight
- Then truly linear → can use LSQR/CG
- **Label explicitly**: "straight-ray approximation" in limitations
- **Use case**: Fast baseline, less accurate for complex models

**Implementation:**
- Reuse `RegularizedLSQRSolver` from Phase 3
- Configure for seismic: `RegularizedLSQRSolver(method="seismic")`
- Parameterize in slowness, convert to velocity for output

### 6.2 Seismic Forward: FMM Implementation

**Decision:** Implement **Custom FMM** (heap-based narrow band)

**Rationale:**
- `scipy.ndimage` does NOT provide correct FMM for Eikonal
- Need real FMM implementation for accurate travel times
- Custom implementation: No external dependencies
- Can be optimized later if needed

**Implementation:**
- Heap-based narrow band algorithm
- Complexity: O(N log N) where N = nx × nz
- Typical performance: ~0.1s per source for 100×50 grid

**Alternative:** Straight-ray approximation (faster but less accurate)
- Use if FMM proves too complex initially
- **Label explicitly**: "straight-ray approximation"
- Can upgrade to FMM later

### 6.3 GPR Processing: Full Pipeline with Explicit Implementation

**Decision:** Implement **full industry-standard processing pipeline** with explicit specifications

**Rationale:**
- Essential for real GPR data
- DC removal, filtering, gain are standard
- Time-to-depth conversion is critical
- Migration can be deferred (complex)

**Explicit Specifications:**
- **Bandpass Filter:** FFT-based, zero-phase, tapered cosine window
- **Gain:** SEC (Spherical and Exponential Compensation) or AGC (Automatic Gain Control)
- **DC Removal:** Mean subtraction per trace
- **Dewow:** High-pass filter (configurable cutoff)
- **Time-Zero Correction:** Manual shift parameter (from canonical)
- **Determinism:** Fixed FFT parameters, fixed window types

### 6.4 3D Labeling: 2.5D vs 3D (Stricter Rules)

**Decision:** **Explicitly label based on data source**

**Rationale:**
- Maintains scientific integrity
- Users understand limitations
- Can upgrade to true 3D later

**Labeling Rules:**

**Seismic Multi-Line:**
- **Gridded lines (regular spacing):** "2.5d" (interpolated)
- **Non-gridded lines (irregular):** "2.5d" (interpolated)
- **Always include:** `approximation: "multi_line_interpolation"`

**GPR Time-Slices:**
- **Gridded positions (regular x,y grid):** "3d" (time-slice processing)
- **Interpolated non-grid lines:** "2.5d" (interpolated)
- **Always include:** `approximation: "time_slice_processing"` or `"interpolated_profiles"`
- **Never claim:** "3D inversion" (no 3D forward solver)

**Enforcement:**
- Check data source in workflow
- Set `dimensionality` and `approximation` fields
- Include `note` field explaining limitations

---

## Part 7: Testing Strategy

### 7.1 Unit Tests

**Canonical Schemas:**
- Validation functions
- Serialization/deserialization
- Integration with SurveyGeometry

**Forward Models:**
- Eikonal solver accuracy
- Travel time computation
- Synthetic velocity models

**Processing:**
- Each processing step independently
- Processing chain end-to-end
- Time-to-depth conversion

### 7.2 Integration Tests

**Seismic 2D:**
- Synthetic two-layer model
- Generate picks, recover layer boundary
- Determinism regression

**GPR 2D:**
- Synthetic radargram
- Processing chain stability
- Time-to-depth accuracy

### 7.3 Regression Tests

**Determinism:**
- Same inputs → same outputs
- Stable hashing
- Reproducible artifacts

---

## Part 8: Documentation Requirements

### 8.1 Scientific Documentation

**Update:**
- `docs/physics/seismic.md`: Add 2D ray tracing, travel-time tomography
- `docs/physics/gpr.md`: Add processing chain, time-to-depth conversion

### 8.2 API Documentation

**Document:**
- Canonical schema fields
- Forward model inputs/outputs
- Inversion solver configuration
- Processing pipeline parameters

### 8.3 User Documentation

**Create:**
- Seismic 2D workflow guide
- GPR 2D processing guide
- Multi-line survey guide
- Time-slice volume guide

---

## Part 9: Next Steps (When Ready to Implement)

1. **Review & Approve Plan**: Ensure alignment with scientific integrity principles
2. **Set Up Development Environment**: Ensure dependencies available
3. **Start with Phase A**: Canonical schemas (foundation)
4. **Proceed to Phase B**: Seismic 2D (highest priority)
5. **Then Phase C**: GPR 2D (high value)
6. **Finally Phase D**: 3D-ready outputs
7. **Iterate & Validate**: Test each component before moving to next
8. **Document Progress**: Update completion documents as phases complete

---

## Part 10: Summary

### Integrated Strategy Highlights

**Phase A (Foundation):**
- Canonical schemas with spatial metadata
- Integration with SurveyGeometry
- Validation functions

**Phase B (Seismic 2D):**
- Eikonal solver (FMM) for forward modeling
- Iterative sensitivity-based inversion (consistent with FMM)
- Real 2D travel-time tomography

**Phase C (GPR 2D):**
- Full processing pipeline (DC removal, filtering, gain)
- Time-to-depth conversion
- Industry-standard workflow

**Phase D (3D-Ready):**
- Multi-line compilation (2.5D)
- Time-slice volumes (3D-ready)
- Honest labeling (2.5d vs 3d)

### Key Integrations

✅ **Your Strategy:**
- Canonical schemas first (Phase A)
- Iterative inversion approach (consistent with FMM)
- GPR processing chain
- 2.5D compilation approach
- Phased gates

✅ **My Strategy:**
- Eikonal solver (FMM) details
- Unified 3D artifact generation
- Computational constraints
- Scientific integrity requirements

### Timeline

- **Phase A**: 1-2 weeks
- **Phase B**: 3-4 weeks
- **Phase C**: 3-4 weeks
- **Phase D**: 2-3 weeks
- **Total**: 9-13 weeks

---

---

## Part 11: Critical Fixes Applied (Revision Summary)

### 11.1 Seismic Inversion Logic (FIXED - REVISED)

**Original Issue:** Mixed FMM (nonlinear) with linear LSQR (inconsistent)

**First Fix:** Iterative sensitivity-based inversion (consistent with FMM)

**Second Fix (CRITICAL):** Backtrace-based sensitivities (NOT finite differences)
- **DISALLOWED:** Finite-difference Jacobian over all cells (O(Ncells) forward solves)
- **REQUIRED:** Backtrace from receivers to shots along `-∇T`
- Accumulate path length per cell → sparse row in G
- **Structure:** Outer nonlinear loop + inner linear solve (LSQR/CG)

**Location:** Section B.2 (Inversion: 2D Travel-Time Tomography)

### 11.2 FMM Implementation (FIXED)

**Original Issue:** Suggested `scipy.ndimage` (doesn't have FMM)

**Fix Applied:**
- ✅ Custom FMM implementation (heap-based narrow band)
- ✅ No external dependencies
- ✅ Alternative: Straight-ray approximation (fallback)

**Location:** Section B.1 (Forward Model: 2D Ray Tracing)

### 11.3 GPR Bandpass (FIXED - REVISED)

**Original Issue:** Unspecified implementation

**First Fix:** FFT-based bandpass in frequency domain

**Second Fix (CRITICAL):** Deterministic FFT magnitude masking
- **Remove:** "forward+backward pass" wording (ambiguous in FFT domain)
- **Specify:** rFFT → tapered bandpass magnitude mask → iFFT
- Tapered cosine window
- Fixed padding policy (documented)

**Location:** Section C.1 (GPR Processing Chain)

### 11.4 3D Labeling (FIXED)

**Original Issue:** Ambiguous labeling rules

**Fix Applied:**
- ✅ Stricter rules: Check data source (gridded vs interpolated)
- ✅ Always include `approximation` field
- ✅ Always include `note` field explaining limitations
- ✅ Never claim "3D inversion" without true 3D solver

**Location:** Section D.2 (GPR 3D-Ready) and Section 6.4 (Key Decisions)

### 11.5 Canonical Serialization (ADDED - REVISED)

**Fix Applied:**
- ✅ Float rounding policy (6 decimal places)
- ✅ Stable ordering (sort by id)
- ✅ **Compact JSON (no indent)** for hash stability
- ✅ `separators=(",", ":")` for canonical byte stream
- ✅ Numpy serialization rules (JSON vs NPZ)
- ✅ Hash computation for determinism

**Location:** Section A.6 (Canonical Serialization Rules)

### 11.6 Compute Caps (ADDED - REVISED)

**Fix Applied:**
- ✅ Explicit caps: max grid size, max shots, max traces
- ✅ **Max picks explicitly added** (usually the bottleneck)
- ✅ Decimation policy: Stratified by shot (preserve distribution)
- ✅ Timeout per stage
- ✅ Fail-fast validation

**Location:** Section 2.4 (Computational Constraints & Fail-Fast Behavior)

### 11.7 Data Ingestion (ADDED)

**Fix Applied:**
- ✅ Document raw formats (CSV for MVP, SEG-Y/DZT deferred)
- ✅ Parser specifications
- ✅ Format detection

**Location:** Section A.5 (Data Ingestion Pathway)

### 11.8 Results Index (ADDED - REVISED)

**Fix Applied:**
- ✅ `results_index.json` artifact per run
- ✅ Lists all artifacts with metadata
- ✅ **Do NOT embed thumbnails in JSON** (bloats storage/DB)
- ✅ Store thumbnails as separate artifacts or generate on-demand in UI

**Location:** Section B.3 (Workflow Integration) and Section C.3 (Workflow Integration)

### 11.9 Plotting Functions (ADDED)

**Fix Applied:**
- ✅ Verification step: Check if functions exist
- ✅ Create if missing: `plotting/seismic.py`, `plotting/gpr.py`
- ✅ Implementation patterns provided

**Location:** Section B.4 (Visualization) and Section C.4 (Visualization)

### 11.10 Workflow Versioning (ADDED)

**Fix Applied:**
- ✅ Explicit workflow naming: `seismic_refraction_2d`, `gpr_2d_processing`
- ✅ Version pinning: `workflow_version: "1.0.0"`
- ✅ Engine version from env or package
- ✅ Include in all artifact metadata

**Location:** Section B.3 (Workflow Integration) and Section C.3 (Workflow Integration)

---

**Status:** 📋 Production-Ready Implementation Plan (REVISED v2)  
**Critical Red Flags:** ✅ All Fixed  
**Tactical Improvements:** ✅ All Applied  
**Ready for Implementation:** ⏳ Awaiting Final Approval  
**Scientific Integrity:** ✅ Maintained  
**Engine Purity:** ✅ Preserved  
**Validity:** ✅ Scientifically Correct & Computationally Viable

