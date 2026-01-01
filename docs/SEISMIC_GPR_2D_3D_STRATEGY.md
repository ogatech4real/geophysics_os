# Seismic & GPR 2D/3D Implementation Strategy

**Date:** 2026-01-01  
**Status:** 📋 STRATEGY DOCUMENT (Not Yet Implemented)  
**Purpose:** Comprehensive plan for implementing 2D/3D support for Seismic and GPR methods

---

## Executive Summary

This document outlines the strategy and implementation approach for adding 2D and 3D support to Seismic and GPR methods in Geophysics OS. The strategy follows the same scientific integrity principles established in Phases 0-6: **only claim 2D/3D capability if real forward solvers and inversions are implemented**.

**Current State:**
- **Seismic**: 1D travel-time forward model only (`seismic_1d_traveltime:1.0.0`)
- **GPR**: 1D reflectivity forward model only (`gpr_1d_reflectivity:1.0.0`)
- Both have baseline inversion stubs (not production-ready)

**Target State:**
- **Seismic**: 2D ray tracing + travel-time inversion (MVP), 3D ray tracing (advanced)
- **GPR**: 2D radargram processing + time-to-depth inversion (MVP), 3D time-slice volumes (advanced)

---

## Part 1: Seismic 2D/3D Strategy

### 1.1 Current State Analysis

**Existing Implementation:**
- `Seismic1DForwardModel`: 1D layered travel-time computation
- Vertical ray paths only (no refraction/reflection)
- No lateral velocity variations
- Baseline inversion stub exists

**Gaps:**
- No 2D ray tracing
- No refraction/reflection path computation
- No 2D velocity model inversion
- No 3D capability

### 1.2 2D Seismic Implementation Strategy

#### 1.2.1 Forward Model: 2D Ray Tracing

**Goal:** Implement true 2D ray tracing for travel-time computation

**Technical Approach:**

1. **2D Velocity Grid:**
   - 2D array: `velocity[x, z]` (m/s)
   - Grid coordinates: `x_coords`, `z_coords`
   - Domain: `{x_min, x_max, z_min, z_max}`

2. **Ray Tracing Algorithm:**
   - **Method**: Eikonal equation solver or shooting method
   - **Eikonal equation**: `|∇T| = 1/v(x,z)` where `T` is travel time
   - **Fast Marching Method (FMM)**: Efficient for first-arrival times
   - **Shooting Method**: For specific ray paths (refraction/reflection)

3. **Ray Path Types:**
   - **Direct wave**: Source → Receiver (straight line if homogeneous)
   - **Refracted wave**: Source → Layer boundary → Receiver (Snell's law)
   - **Reflected wave**: Source → Layer boundary → Receiver (reflection)
   - **Head wave**: Critical refraction along layer boundary

4. **Implementation Steps:**
   ```
   Step 1: Create Seismic2DForwardModel class
   Step 2: Implement 2D velocity grid input handling
   Step 3: Implement Fast Marching Method (FMM) for travel times
   Step 4: Implement ray path computation (optional, for visualization)
   Step 5: Add spatial metadata (dimensionality="2d")
   Step 6: Register model: seismic:seismic_2d_raytracing:1.0.0
   ```

5. **Dependencies:**
   - Fast Marching Method: Use `scipy.ndimage` or custom FMM implementation
   - Ray path computation: Optional, for visualization/QC
   - Spatial utilities: Use existing `geophos_engine.spatial` module

6. **Computational Considerations:**
   - FMM complexity: O(N log N) where N = number of grid points
   - Typical grid: 100×50 = 5,000 points → ~0.1s per source
   - For 100 sources: ~10s total
   - Memory: O(N) for travel time field

#### 1.2.2 Inversion: 2D Travel-Time Tomography

**Goal:** Invert observed travel times for 2D velocity model

**Technical Approach:**

1. **Forward Operator:**
   - Use 2D ray tracing forward model
   - Compute travel times for all source-receiver pairs
   - Build sensitivity matrix (Jacobian): `J[i,j] = ∂t_i/∂v_j`

2. **Inversion Method:**
   - **Gauss-Newton** (non-linear problem: travel time is non-linear in velocity)
   - **NOT regularized LSQR** (seismic is non-linear, unlike gravity/magnetics)
   - Regularization: 2D smoothness (2D Laplacian)
   - Parameterization: Log-space for velocity (positivity constraint)

3. **Implementation Steps:**
   ```
   Step 1: Extend GaussNewtonSolver for seismic 2D
   Step 2: Implement Jacobian computation (finite differences or adjoint-state)
   Step 3: Implement 2D smoothness regularization
   Step 4: Add ray coverage visualization
   Step 5: Register solver: seismic:gauss_newton_2d:1.0.0
   ```

4. **Jacobian Computation:**
   - **Option A**: Finite differences (simple, but slow)
   - **Option B**: Adjoint-state method (efficient, but complex)
   - **MVP**: Start with finite differences, optimize later

5. **Computational Considerations:**
   - Jacobian size: `n_observations × n_velocity_parameters`
   - Example: 1000 observations × 5000 parameters = 5M elements
   - Use sparse storage for efficiency
   - Inversion iterations: 10-20 typical

#### 1.2.3 Artifacts & Visualization

**Required Artifacts:**
- `velocity_section_2d.png`: 2D velocity model section
- `ray_coverage_2d.png`: Ray path coverage map
- `travel_time_residuals_2d.png`: Predicted vs observed travel times
- `inversion_model_2d.json`: Velocity model + metadata

**Visualization Functions:**
- Use existing `plot_seismic_section()` (already implemented in Phase 2)
- Use existing `plot_ray_coverage()` (already implemented in Phase 2)
- Add `plot_travel_time_residuals()` if needed

### 1.3 3D Seismic Implementation Strategy

#### 1.3.1 Forward Model: 3D Ray Tracing

**Goal:** Implement 3D ray tracing for travel-time computation

**Technical Approach:**

1. **3D Velocity Grid:**
   - 3D array: `velocity[x, y, z]` (m/s)
   - Voxel grid: `{nx, ny, nz, x_min, x_max, y_min, y_max, z_min, z_max}`
   - Computational constraint: Max voxels ≤ 100,000 (same as 3D ERT)

2. **3D Fast Marching Method:**
   - Extend 2D FMM to 3D
   - Complexity: O(N log N) where N = nx × ny × nz
   - Memory: O(N) for travel time field

3. **Implementation Steps:**
   ```
   Step 1: Create Seismic3DForwardModel class
   Step 2: Implement 3D velocity voxel grid input handling
   Step 3: Implement 3D Fast Marching Method
   Step 4: Add computational constraints (max_voxels, runtime budget)
   Step 5: Register model: seismic:seismic_3d_raytracing:1.0.0
   ```

4. **Computational Constraints:**
   - Max voxels: 100,000 (default, configurable)
   - Runtime budget: <2 minutes for 100k voxels × 100 sources
   - Sparse operations where possible

#### 1.3.2 Inversion: 3D Travel-Time Tomography

**Goal:** Invert observed travel times for 3D velocity model

**Technical Approach:**

1. **Use Existing 3D Gauss-Newton Solver:**
   - Leverage `GaussNewton3DSolver` (already implemented for ERT/IP)
   - Configure for seismic: `GaussNewton3DSolver(method="seismic")`
   - Same computational constraints as 3D ERT

2. **Implementation Steps:**
   ```
   Step 1: Register GaussNewton3DSolver(method="seismic")
   Step 2: Implement 3D velocity model parameterization
   Step 3: Implement 3D smoothness regularization
   Step 4: Generate 3D volume artifacts (use unified interface from Phase 4)
   Step 5: Register solver: seismic:gauss_newton_3d:1.0.0
   ```

3. **Artifacts:**
   - Use unified 3D artifact generation (Phase 4)
   - Generate: VTK, HDF5, NPZ volumes
   - Generate: Slice plots (z, x, y slices)

### 1.4 Seismic Implementation Phases

**Phase 1: 2D Forward Model (2-3 weeks)**
- Implement 2D ray tracing (FMM)
- Test with synthetic velocity models
- Validate against analytical solutions

**Phase 2: 2D Inversion (2-3 weeks)**
- Implement 2D travel-time tomography
- Test with synthetic data
- Validate convergence and accuracy

**Phase 3: 3D Forward Model (3-4 weeks)**
- Implement 3D ray tracing (FMM)
- Add computational constraints
- Test with synthetic 3D velocity models

**Phase 4: 3D Inversion (2-3 weeks)**
- Use existing 3D Gauss-Newton solver
- Generate 3D volume artifacts
- Test with synthetic 3D data

**Total Timeline: 9-13 weeks**

---

## Part 2: GPR 2D/3D Strategy

### 2.1 Current State Analysis

**Existing Implementation:**
- `GPR1DForwardModel`: 1D layered reflectivity model
- Normal incidence reflections only
- No lateral variations
- Baseline inversion stub exists

**Gaps:**
- No 2D radargram processing
- No time-to-depth conversion for 2D
- No 2D permittivity/velocity inversion
- No 3D capability

### 2.2 2D GPR Implementation Strategy

#### 2.2.1 Forward Model: 2D Radargram Generation

**Goal:** Generate 2D radargram from 2D permittivity/velocity model

**Technical Approach:**

1. **2D Permittivity/Velocity Grid:**
   - 2D array: `permittivity[x, z]` or `velocity[x, z]`
   - Grid coordinates: `x_coords`, `z_coords`
   - Domain: `{x_min, x_max, z_min, z_max}`

2. **Radargram Generation:**
   - **Method**: 1D convolution per trace (simplified) or 2D wave equation
   - **Simplified (MVP)**: For each trace position, use 1D reflectivity model
   - **Full (Advanced)**: Solve 2D wave equation (more complex)

3. **Time-to-Depth Conversion:**
   - For each trace: `z = (v · t) / 2`
   - Velocity varies with position: `v(x, z) = c / √ε_r(x, z)`
   - Generate depth section from time-domain radargram

4. **Implementation Steps:**
   ```
   Step 1: Create GPR2DForwardModel class
   Step 2: Implement 2D permittivity/velocity grid input handling
   Step 3: Implement 2D radargram generation (trace-by-trace)
   Step 4: Implement time-to-depth conversion
   Step 5: Add spatial metadata (dimensionality="2d")
   Step 6: Register model: gpr:gpr_2d_radargram:1.0.0
   ```

5. **Simplified Approach (MVP):**
   - For each trace position `x_i`:
     - Extract 1D permittivity profile: `ε(z) = permittivity[x_i, :]`
     - Compute 1D reflectivity: Use existing 1D model
     - Generate trace: Convolve with source wavelet
   - Stack traces: Form 2D radargram

6. **Full Approach (Advanced):**
   - Solve 2D wave equation: `∇²E - (1/c²) ε_r (∂²E/∂t²) = 0`
   - Finite-difference time-domain (FDTD) method
   - More accurate but computationally expensive

#### 2.2.2 Inversion: 2D Permittivity/Velocity Inversion

**Goal:** Invert observed radargram for 2D permittivity/velocity model

**Technical Approach:**

1. **Forward Operator:**
   - Use 2D radargram forward model
   - Compute synthetic radargram for permittivity model
   - Build sensitivity matrix: `J[i,j] = ∂amplitude_i/∂ε_j`

2. **Inversion Method:**
   - **Gauss-Newton** (non-linear problem)
   - Regularization: 2D smoothness
   - Parameterization: Log-space for permittivity (positivity)

3. **Implementation Steps:**
   ```
   Step 1: Extend GaussNewtonSolver for GPR 2D
   Step 2: Implement Jacobian computation (finite differences)
   Step 3: Implement 2D smoothness regularization
   Step 4: Add depth section visualization
   Step 5: Register solver: gpr:gauss_newton_2d:1.0.0
   ```

4. **Data Misfit:**
   - Compare observed vs predicted radargram traces
   - Use L2 norm: `||d_obs - d_pred||²`
   - Optionally: Cross-correlation for time shifts

#### 2.2.3 Artifacts & Visualization

**Required Artifacts:**
- `radargram_2d.png`: Time-domain radargram
- `depth_section_2d.png`: Depth-converted permittivity/velocity section
- `inversion_model_2d.json`: Permittivity model + metadata

**Visualization Functions:**
- Use existing `plot_radargram()` (already implemented in Phase 2)
- Use existing `plot_depth_section()` (already implemented in Phase 2)

### 2.3 3D GPR Implementation Strategy

#### 2.3.1 Forward Model: 3D Time-Slice Volumes

**Goal:** Generate 3D time-slice volumes from 3D permittivity model

**Technical Approach:**

1. **3D Permittivity Grid:**
   - 3D array: `permittivity[x, y, z]` (dimensionless)
   - Voxel grid: `{nx, ny, nz, x_min, x_max, y_min, y_max, z_min, z_max}`
   - Computational constraint: Max voxels ≤ 100,000

2. **Time-Slice Generation:**
   - **Method**: Grid of 2D profiles (2.5D approach)
   - For each `y` position: Generate 2D radargram (x, z)
   - Stack time-slices: Form 3D volume
   - **Label**: "2.5D" (NOT "3D") unless full 3D wave equation solved

3. **Full 3D (Advanced):**
   - Solve 3D wave equation: `∇²E - (1/c²) ε_r (∂²E/∂t²) = 0`
   - 3D FDTD method
   - **Requires**: Real 3D Maxwell solver (similar to EM)
   - **Label**: "3D" only if full 3D solver implemented

4. **Implementation Steps:**
   ```
   Step 1: Create GPR3DForwardModel class
   Step 2: Implement 3D permittivity voxel grid input handling
   Step 3: Implement time-slice generation (grid of 2D profiles)
   Step 4: Add computational constraints
   Step 5: Register model: gpr:gpr_3d_timeslice:1.0.0 (or gpr_2_5d_timeslice)
   ```

5. **Scientific Integrity:**
   - **2.5D approach**: Label as "2.5d" (aggregated 2D profiles)
   - **Full 3D approach**: Label as "3d" (only if 3D FDTD implemented)
   - Do NOT claim "3D" for 2.5D approach

#### 2.3.2 Inversion: 3D Permittivity Inversion

**Goal:** Invert observed 3D radargram data for 3D permittivity model

**Technical Approach:**

1. **Use Existing 3D Gauss-Newton Solver:**
   - Leverage `GaussNewton3DSolver` (already implemented)
   - Configure for GPR: `GaussNewton3DSolver(method="gpr")`
   - Same computational constraints as 3D ERT

2. **Implementation Steps:**
   ```
   Step 1: Register GaussNewton3DSolver(method="gpr")
   Step 2: Implement 3D permittivity model parameterization
   Step 3: Implement 3D smoothness regularization
   Step 4: Generate 3D volume artifacts (use unified interface)
   Step 5: Register solver: gpr:gauss_newton_3d:1.0.0 (or gauss_newton_2_5d)
   ```

3. **Artifacts:**
   - Use unified 3D artifact generation (Phase 4)
   - Generate: VTK, HDF5, NPZ volumes
   - Generate: Time-slice plots

### 2.4 GPR Implementation Phases

**Phase 1: 2D Forward Model (2-3 weeks)**
- Implement 2D radargram generation (trace-by-trace)
- Test with synthetic permittivity models
- Validate time-to-depth conversion

**Phase 2: 2D Inversion (2-3 weeks)**
- Implement 2D permittivity inversion
- Test with synthetic radargram data
- Validate convergence and accuracy

**Phase 3: 3D Time-Slices (2-3 weeks)**
- Implement 3D time-slice generation (2.5D approach)
- Label correctly as "2.5d" (NOT "3d")
- Generate volume artifacts

**Phase 4: 3D Inversion (2-3 weeks)**
- Use existing 3D Gauss-Newton solver
- Generate 3D volume artifacts
- Test with synthetic 3D data

**Total Timeline: 8-12 weeks**

---

## Part 3: Common Implementation Patterns

### 3.1 Leverage Existing Infrastructure

**Reuse from Phases 0-6:**
- ✅ Spatial metadata utilities (`geophos_engine.spatial`)
- ✅ Unified 3D artifact generation (Phase 4)
- ✅ 3D Gauss-Newton solver (Phase 5)
- ✅ Plotting utilities (Phase 2)
- ✅ Workflow patterns (ERT/IP as reference)

**New Components Needed:**
- 2D ray tracing (FMM) for seismic
- 2D radargram generation for GPR
- 2D inversion solvers (extend Gauss-Newton)

### 3.2 Scientific Integrity Requirements

**Labeling Rules:**
- ✅ **2D**: Real 2D forward solver + inversion
- ✅ **2.5D**: Aggregated 2D profiles (GPR time-slices)
- ✅ **3D**: Real 3D forward solver + inversion
- ❌ **Do NOT** claim "3D" for 2.5D approaches

**Validation Requirements:**
- Synthetic anomaly recovery tests
- Regression determinism tests
- Benchmark against published codes (if available)
- Compare with analytical solutions (where applicable)

### 3.3 Computational Constraints

**2D Constraints:**
- Typical grid: 100×50 = 5,000 parameters
- Forward model: <1s per source/trace
- Inversion: <5 minutes for 10 iterations

**3D Constraints:**
- Max voxels: 100,000 (same as 3D ERT/IP)
- Runtime budget: <2 minutes for forward, <5 minutes per inversion iteration
- Sparse operations where possible

### 3.4 File Structure

**New Files to Create:**
```
engine/kernel/python/geophos_engine/forward/
  ├── seismic_2d.py          # 2D ray tracing forward model
  ├── seismic_3d.py          # 3D ray tracing forward model
  ├── gpr_2d.py             # 2D radargram forward model
  └── gpr_3d.py             # 3D time-slice forward model (or 2.5D)

engine/kernel/python/geophos_engine/inversion/
  └── (extend existing GaussNewtonSolver for 2D/3D seismic/GPR)

workers/python/worker/workflows/
  ├── seismic_inversion.py   # (update for 2D/3D)
  └── gpr_inversion.py      # (update for 2D/3D)
```

### 3.5 Registration

**Forward Models:**
- `seismic:seismic_2d_raytracing:1.0.0`
- `seismic:seismic_3d_raytracing:1.0.0`
- `gpr:gpr_2d_radargram:1.0.0`
- `gpr:gpr_3d_timeslice:1.0.0` (or `gpr_2_5d_timeslice`)

**Inversion Solvers:**
- `seismic:gauss_newton_2d:1.0.0`
- `seismic:gauss_newton_3d:1.0.0`
- `gpr:gauss_newton_2d:1.0.0`
- `gpr:gauss_newton_3d:1.0.0` (or `gauss_newton_2_5d`)

---

## Part 4: Implementation Priority & Dependencies

### 4.1 Recommended Order

**Priority 1: Seismic 2D (Most Useful)**
- 2D travel-time tomography is standard in industry
- Well-established methodology
- High user demand

**Priority 2: GPR 2D (High Value)**
- 2D radargram processing is standard
- Time-to-depth conversion is essential
- Good user demand

**Priority 3: Seismic 3D (Advanced)**
- More complex, but valuable for 3D surveys
- Leverages existing 3D infrastructure

**Priority 4: GPR 3D (Advanced)**
- Time-slice volumes (2.5D approach)
- Full 3D requires Maxwell solver (deferred)

### 4.2 Dependencies

**Prerequisites:**
- ✅ Phase 0-6 infrastructure (spatial metadata, 3D artifacts, etc.)
- ✅ 3D Gauss-Newton solver (Phase 5)
- ✅ Unified artifact generation (Phase 4)

**External Dependencies:**
- Fast Marching Method: Use `scipy.ndimage` or custom implementation
- Ray tracing: Custom implementation (no external library needed)
- FDTD (for full 3D GPR): Custom implementation or specialized library

### 4.3 Risk Mitigation

**Technical Risks:**
- **FMM implementation complexity**: Start with simple FMM, optimize later
- **Ray path computation**: Optional, can defer to Phase 2
- **3D computational cost**: Enforce strict constraints (max voxels)

**Scientific Risks:**
- **Incorrect labeling**: Ensure "2.5D" vs "3D" distinction
- **Validation**: Add comprehensive tests before production

---

## Part 5: Success Criteria

### 5.1 2D Seismic Success

✅ **Forward Model:**
- [ ] 2D ray tracing computes accurate travel times
- [ ] Handles refraction and reflection paths
- [ ] Validates against analytical solutions
- [ ] Generates ray coverage plots

✅ **Inversion:**
- [ ] 2D travel-time tomography converges
- [ ] Recovers synthetic velocity anomalies
- [ ] Generates velocity section plots
- [ ] Includes spatial metadata

### 5.2 2D GPR Success

✅ **Forward Model:**
- [ ] 2D radargram generation works
- [ ] Time-to-depth conversion accurate
- [ ] Handles lateral velocity variations
- [ ] Generates depth section plots

✅ **Inversion:**
- [ ] 2D permittivity inversion converges
- [ ] Recovers synthetic permittivity anomalies
- [ ] Generates depth section plots
- [ ] Includes spatial metadata

### 5.3 3D Success

✅ **Seismic 3D:**
- [ ] 3D ray tracing works within constraints
- [ ] 3D inversion converges
- [ ] Generates 3D volume artifacts
- [ ] Includes axis conventions

✅ **GPR 3D:**
- [ ] 3D time-slice generation works
- [ ] Correctly labeled as "2.5d" or "3d"
- [ ] Generates 3D volume artifacts
- [ ] Includes axis conventions

---

## Part 6: Timeline Estimate

### 6.1 Seismic 2D/3D

- **2D Forward**: 2-3 weeks
- **2D Inversion**: 2-3 weeks
- **3D Forward**: 3-4 weeks
- **3D Inversion**: 2-3 weeks
- **Total**: 9-13 weeks

### 6.2 GPR 2D/3D

- **2D Forward**: 2-3 weeks
- **2D Inversion**: 2-3 weeks
- **3D Time-Slices**: 2-3 weeks
- **3D Inversion**: 2-3 weeks
- **Total**: 8-12 weeks

### 6.3 Combined Timeline

If implemented in parallel:
- **Seismic 2D**: 4-6 weeks
- **GPR 2D**: 4-6 weeks
- **Seismic 3D**: 5-7 weeks
- **GPR 3D**: 4-6 weeks

**Total (sequential)**: 17-25 weeks  
**Total (parallel)**: 9-13 weeks (2D) + 5-7 weeks (3D) = 14-20 weeks

---

## Part 7: Key Decisions & Recommendations

### 7.1 Seismic: Fast Marching Method (FMM)

**Recommendation:** Implement FMM for first-arrival travel times

**Rationale:**
- Efficient: O(N log N) complexity
- Accurate for first arrivals
- Well-established in geophysics
- Can be extended to 3D

**Alternative:** Shooting method (more complex, but can compute specific ray paths)

### 7.2 GPR: Simplified 2D Approach

**Recommendation:** Start with trace-by-trace 1D approach (simplified 2D)

**Rationale:**
- Faster to implement
- Good enough for MVP
- Can be upgraded to full 2D wave equation later

**Alternative:** Full 2D FDTD (more accurate, but computationally expensive)

### 7.3 3D GPR: 2.5D vs Full 3D

**Recommendation:** Implement 2.5D time-slices first, label correctly

**Rationale:**
- Much simpler than full 3D FDTD
- Useful for many applications
- Can be upgraded to full 3D later
- **Must label as "2.5d"** (NOT "3d")

**Full 3D:** Requires 3D FDTD (similar complexity to EM Maxwell solver)

### 7.4 Inversion: Reuse Existing Solvers

**Recommendation:** Extend existing Gauss-Newton solvers

**Rationale:**
- Seismic and GPR are non-linear (like ERT/IP)
- Gauss-Newton is appropriate
- Reuse 3D solver from Phase 5
- Extend 2D solver for 2D cases

---

## Part 8: Next Steps (When Ready to Implement)

1. **Review & Approve Strategy**: Ensure alignment with scientific integrity principles
2. **Create Implementation Plan**: Break down into detailed tasks
3. **Set Up Development Environment**: Ensure dependencies available
4. **Start with Seismic 2D**: Highest priority, most straightforward
5. **Iterate & Validate**: Test each component before moving to next
6. **Document Progress**: Update completion documents as phases complete

---

**Status:** 📋 Strategy Document Complete  
**Ready for Implementation:** ⏳ Awaiting Approval  
**Estimated Total Timeline:** 14-25 weeks (depending on parallelization)

