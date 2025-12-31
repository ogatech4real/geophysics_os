# ERT/IP Physics and Methodology

## Overview

Electrical Resistivity Tomography (ERT) and Induced Polarization (IP) are electrical geophysical methods that measure the electrical properties of the subsurface. ERT measures resistivity, while IP measures chargeability (the ability of materials to store electrical charge).

## Governing Equations

### ERT: Poisson Equation

The forward problem for DC resistivity is governed by the Poisson equation:

```
∇ · (σ(x) ∇φ(x)) = -I δ(x - x_s)
```

where:
- `σ(x)` is the electrical conductivity (S/m), related to resistivity by `σ = 1/ρ`
- `φ(x)` is the electrical potential (V)
- `I` is the injected current (A)
- `x_s` is the source location
- `δ` is the Dirac delta function

For 2D problems, this simplifies to:

```
∂/∂x (σ ∂φ/∂x) + ∂/∂z (σ ∂φ/∂z) = -I δ(x - x_s, z - z_s)
```

### Boundary Conditions

- **Top boundary (surface)**: Neumann condition `∂φ/∂z = 0` (no current flow into air)
- **Lateral boundaries**: Dirichlet condition `φ = 0` (far-field)
- **Bottom boundary**: Dirichlet condition `φ = 0` (deep earth)

### Apparent Resistivity

For a four-electrode measurement (A, B, M, N), the apparent resistivity is:

```
ρ_a = K · (V_M - V_N) / I
```

where:
- `K` is the geometric factor (m), depending on electrode positions
- `V_M, V_N` are measured potentials (V)
- `I` is the injected current (A)

The geometric factor for a 2D array is:

```
K = 2π / (1/AM - 1/AN - 1/BM + 1/BN)
```

where `AM` is the distance between electrodes A and M, etc.

### IP: Cole-Cole Model

The IP response is modeled using a simplified Cole-Cole model for time-domain chargeability:

```
V_IP(t) = V_DC · m · exp(-t/τ)
```

where:
- `V_DC` is the DC voltage
- `m` is the chargeability (dimensionless, 0-1)
- `τ` is the time constant (s)
- `t` is time after current shut-off

For frequency-domain IP, the complex resistivity is:

```
ρ*(ω) = ρ_0 [1 - m(1 - 1/(1 + (iωτ)^c))]
```

where:
- `ω` is angular frequency (rad/s)
- `c` is the frequency factor (typically 0.1-0.6)
- `i` is the imaginary unit

## Model Assumptions

### Dimensionality

- **ERT**: 2D forward model (assumes infinite extent perpendicular to profile)
- **IP**: 2D forward model (coupled with ERT geometry)

### Homogeneity/Linearity

- **Resistivity**: Can be heterogeneous (2D grid or layered)
- **Chargeability**: Can vary spatially but assumed independent of resistivity for baseline implementation
- **Linearity**: Forward problem is linear in potential (non-linear in resistivity)

### Noise Assumptions

- **Measurement noise**: Gaussian, typically 1-5% of measured value
- **Electrode positioning**: Neglected in baseline (assumed exact)
- **Contact resistance**: Not explicitly modeled (assumed constant per electrode)

## Forward Modeling Approach

### Discretization Method

**ERT**: Finite Difference Method (FDM) on a regular 2D grid

- Grid spacing: Configurable (default: 100×50 nodes)
- Stencil: 5-point (central difference)
- Solver: Iterative (Gauss-Seidel or conjugate gradient)

**IP**: Analytical decay model

- Uses ERT geometry for electrode positions
- Applies Cole-Cole decay to DC response
- Time windows: Configurable (default: 0.01-1.0 s)

### Boundary Conditions Implementation

1. **Surface**: `∂φ/∂z = 0` at `z = 0` (Neumann)
2. **Lateral**: `φ = 0` at `x = x_min, x_max` (Dirichlet, far-field)
3. **Bottom**: `φ = 0` at `z = z_max` (Dirichlet, deep earth)

### Limitations

- **2D assumption**: Infinite extent perpendicular to profile (no 3D effects)
- **Static approximation**: DC resistivity (no frequency-dependent effects except IP)
- **Point sources**: Electrodes modeled as point sources/sinks
- **Homogeneous air**: Air resistivity assumed infinite (perfect insulator)
- **No topography**: Flat surface assumed

## Inversion Methodology

### Objective Function

The inversion minimizes a weighted L2 misfit with Tikhonov regularization:

```
Φ(m) = Φ_d(m) + α Φ_r(m)
```

where:
- `Φ_d(m)` is the data misfit
- `Φ_r(m)` is the regularization term
- `α` is the regularization strength

**Data Misfit**:

```
Φ_d(m) = (1/2) ||W(d_obs - d_pred(m))||²
```

where:
- `W` is the data weight matrix (diagonal, `W_ii = 1/σ_i`)
- `d_obs` is observed apparent resistivity
- `d_pred(m)` is predicted apparent resistivity for model `m`

**Regularization** (Tikhonov smoothness):

```
Φ_r(m) = ||L m||²
```

where `L` is the smoothness operator (second-order spatial derivative).

### Parameterization

- **Log-space**: Resistivity parameterized as `log(ρ)` to enforce positivity
- **Grid**: Model parameters on same grid as forward model (or coarser)

### Optimization Algorithm

**Gauss-Newton with Levenberg-Marquardt damping**:

```
(J^T W J + α L^T L + λ I) Δm = J^T W (d_obs - d_pred(m))
```

where:
- `J` is the Jacobian matrix (sensitivity)
- `λ` is the damping parameter (Levenberg-Marquardt)
- `I` is the identity matrix

**Jacobian Computation**: Finite-difference approximation:

```
J_ij = ∂d_i/∂m_j ≈ (d_pred(m + ε e_j) - d_pred(m)) / ε
```

where `ε` is a small perturbation (default: 1e-6).

### Convergence Criteria

1. **Misfit decrease**: `|Φ_d(k) - Φ_d(k-1)| < tolerance` (default: 1e-6)
2. **Gradient norm**: `||∇Φ|| < tolerance` (default: 1e-6)
3. **Maximum iterations**: `k >= max_iterations` (default: 20)

### Regularization Strength

- **Default**: `α = 0.1`
- **Selection**: Balance between data fit and model smoothness
- **L-curve**: Recommended for optimal `α` selection (not yet automated)

## QC Methodology

### Metrics Definitions

1. **Resistivity Range**: Min/max/mean/std of apparent resistivity
2. **Outliers**: Data points beyond 3 standard deviations (MAD or z-score)
3. **Geometry Checks**: Electrode spacing, array type validation
4. **Coverage**: Number of measurements per electrode
5. **Reciprocity**: Forward/reverse measurement consistency (if available)

### Flag Interpretation

- **WARNING**: Outliers detected, geometry issues, low coverage
- **ERROR**: Non-physical values (negative resistivity), missing required data
- **INFO**: High coverage, good reciprocity, normal range

### QC Artifacts

- `qc_summary.json`: Summary statistics, flags, recommendations
- `qc_plot_pseudosection.png`: Apparent resistivity pseudosection
- `qc_plot_coverage.png`: Electrode usage histogram
- `qc_plot_histogram.png`: Resistivity distribution

## Citations

### Textbooks

1. **Telford, W. M., Geldart, L. P., & Sheriff, R. E.** (1990). *Applied Geophysics* (2nd ed.). Cambridge University Press. (Chapters 4-5: Electrical methods)

2. **Reynolds, J. M.** (2011). *An Introduction to Applied and Environmental Geophysics* (2nd ed.). Wiley-Blackwell. (Chapter 6: Electrical resistivity)

3. **Loke, M. H.** (2004). *Tutorial: 2-D and 3-D Electrical Imaging Surveys*. Geotomo Software.

### Recent Papers

1. **Binley, A., & Kemna, A.** (2005). DC resistivity and induced polarization methods. In *Hydrogeophysics* (pp. 129-156). Springer.

2. **Loke, M. H., Dahlin, T., & Rucker, D. F.** (2013). Smoothness-constrained time-lapse inversion of data from electrical resistivity tomography. *Near Surface Geophysics*, 11(5), 475-490.

3. **Kemna, A., Binley, A., Cassiani, G., Niederleithinger, E., Revil, A., Slater, L., ... & Zimmermann, E.** (2012). An overview of the spectral induced polarization method for near-surface applications. *Near Surface Geophysics*, 10(6), 453-468.

4. **Oldenburg, D. W., & Li, Y.** (1994). Inversion of induced polarization data. *Geophysics*, 59(9), 1327-1341.

### Implementation References

- **Geophos Engine ERT Model**: `ert:ert_2d_fdm:1.0.0`
- **Geophos Engine IP Model**: `ip:ip_td_colecole:1.0.0`
- **Inversion Solver**: `ert:gauss_newton:1.0.0`

## Model Versioning

- **ERT Forward Model**: `ert_2d_fdm:1.0.0` (FDM, 2D, homogeneous half-space analytical for validation)
- **IP Forward Model**: `ip_td_colecole:1.0.0` (Time-domain Cole-Cole simplified)
- **Inversion Solver**: `gauss_newton:1.0.0` (Gauss-Newton with Tikhonov regularization)

## Limitations and Future Work

### Current Limitations

1. **2D only**: No 3D forward modeling
2. **Static DC**: No frequency-dependent resistivity (except IP)
3. **No topography**: Flat surface assumed
4. **Point electrodes**: No finite electrode size
5. **No anisotropy**: Isotropic resistivity only

### Planned Enhancements

1. **3D forward modeling**: Full 3D FDM/FEM
2. **Anisotropy**: Support for anisotropic resistivity
3. **Topography**: Surface topography modeling
4. **Frequency-domain IP**: Full spectral IP support
5. **Bayesian inversion**: Uncertainty quantification via MCMC

