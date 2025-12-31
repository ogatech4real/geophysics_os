# EM Physics and Methodology

## Overview

Electromagnetic (EM) methods measure the response of the subsurface to time-varying or frequency-varying electromagnetic fields. Geophysics OS implements a baseline 1D layered apparent conductivity/resistivity model.

## Governing Equations

### Maxwell's Equations (Quasi-Static)

For low-frequency EM (quasi-static approximation, displacement current neglected):

```
∇ × E = -∂B/∂t
∇ × H = J
∇ · B = 0
∇ · D = 0
```

where:
- `E` is the electric field (V/m)
- `H` is the magnetic field (A/m)
- `B` is the magnetic flux density (T)
- `D` is the electric displacement (C/m²)
- `J` is the current density (A/m²)

### Constitutive Relations

```
J = σ E  (Ohm's law)
B = μ H  (Magnetic permeability)
D = ε E  (Dielectric permittivity)
```

where:
- `σ` is electrical conductivity (S/m)
- `μ` is magnetic permeability (H/m), typically `μ_0` for non-magnetic materials
- `ε` is dielectric permittivity (F/m)

### Diffusion Equation

For time-domain EM, the electric field satisfies:

```
∇²E - μσ (∂E/∂t) = 0
```

For frequency-domain EM, the Helmholtz equation:

```
∇²E + k²E = 0
```

where `k² = iωμσ` is the wavenumber (complex).

## Model Assumptions

### Dimensionality

- **Baseline**: 1D layered model (horizontal layers)
- **Geometry**: 1D sounding (vertical profile)

### Homogeneity/Linearity

- **Layers**: Homogeneous within each layer
- **Conductivity**: Constant within each layer
- **Linearity**: Response is linear in conductivity (for small variations)

### Noise Assumptions

- **Measurement error**: Gaussian, typically 1-5% of signal
- **Cultural noise**: Not explicitly modeled
- **Source coupling**: Neglected (assumed perfect)

## Forward Modeling Approach

### Discretization Method

**1D Layered Apparent Conductivity/Resistivity**:

- Layers defined by thickness and conductivity
- Frequency-domain or time-domain response computed
- Apparent conductivity/resistivity derived from response

### Boundary Conditions

- **Surface**: Air-earth interface (large conductivity contrast)
- **Layer boundaries**: Continuity of E and H fields
- **Bottom**: Absorbing boundary (deep earth)

### Limitations

- **1D only**: No lateral variations
- **Quasi-static**: Low-frequency approximation (no displacement current)
- **No anisotropy**: Isotropic conductivity only
- **No topography**: Flat surface assumed

## Inversion Methodology

### Objective Function (Baseline)

For baseline implementation, simple least-squares:

```
Φ(m) = (1/2) ||σ_a_obs - σ_a_pred(m)||²
```

where:
- `σ_a_obs` is observed apparent conductivity
- `σ_a_pred(m)` is predicted apparent conductivity for model `m` (layer conductivities)

### Parameterization

- **Layers**: Fixed number of layers
- **Parameters**: Layer thickness and conductivity per layer

### Optimization Algorithm (Baseline)

- **Method**: Deterministic least-squares or gradient descent
- **Status**: Baseline stub (not fully implemented)

## QC Methodology

### Metrics Definitions

1. **Range Checks**: Min/max apparent conductivity/resistivity
2. **Non-Physical Values**: Negative or infinite values
3. **Channel Completeness**: Frequency/time gate completeness
4. **Outliers**: Outlier detection (3σ)
5. **Noise Floor**: Noise level indicator

### Flag Interpretation

- **WARNING**: Outliers, incomplete channels, high noise
- **ERROR**: Non-physical values, missing data
- **INFO**: Normal range, complete channels, low noise

### QC Artifacts

- `qc_summary.json`: Summary statistics, flags
- `qc_plot_em_response.png`: Apparent conductivity vs. frequency/time
- `qc_plot_histogram.png`: Conductivity distribution

## Citations

### Textbooks

1. **Nabighian, M. N.** (1991). *Electromagnetic Methods in Applied Geophysics* (Vol. 1-2). Society of Exploration Geophysicists.

2. **McNeill, J. D.** (1980). *Electromagnetic Terrain Conductivity Measurement at Low Induction Numbers*. Geonics Limited.

### Recent Papers

1. **Auken, E., & Christiansen, A. V.** (2004). Layered and laterally constrained 2D inversion of resistivity data. *Geophysics*, 69(3), 752-761.

2. **Farquharson, C. G., & Oldenburg, D. W.** (1996). Approximate sensitivities for the electromagnetic inverse problem. *Geophysical Journal International*, 126(1), 235-252.

## Model Versioning

- **EM Forward Model**: `em_1d_layered:1.0.0` (1D layered apparent conductivity/resistivity)
- **Inversion Solver**: `em:gauss_newton:1.0.0` (Baseline stub)

## Limitations and Future Work

### Current Limitations

1. **1D only**: No 2D/3D forward modeling
2. **Quasi-static**: Low-frequency approximation
3. **No anisotropy**: Isotropic conductivity only

### Planned Enhancements

1. **2D forward modeling**: Full 2D EM modeling
2. **Full Maxwell**: Include displacement current
3. **Anisotropy**: Support for anisotropic conductivity

