# Magnetics Physics and Methodology

## Overview

Magnetic methods measure variations in the Earth's magnetic field caused by magnetic materials in the subsurface. Geophysics OS implements a baseline 2D prism/dipole anomaly model.

## Governing Equations

### Magnetic Potential

The magnetic potential due to a magnetic body is:

```
V_m = (1/4π) ∫ (M · ∇(1/r)) dV
```

where:
- `M` is the magnetization vector (A/m)
- `r` is the distance from source to observation point (m)
- The integral is over the volume of the magnetic body

### Total Field Anomaly

For a total field magnetometer, the anomaly is:

```
ΔT = T_obs - T_ref
```

where:
- `T_obs` is the observed total field (nT)
- `T_ref` is the reference field (IGRF or local base station)

### Dipole Approximation

For a small body, the field is approximated by a dipole:

```
ΔT = (μ_0 / 4π) (3(M · r̂)r̂ - M) / r³
```

where:
- `μ_0` is the permeability of free space (4π × 10⁻⁷ H/m)
- `r̂` is the unit vector from source to observation point

### Prism Model

For a rectangular prism, the field is computed by summing contributions from all edges (Blakely, 1996).

## Model Assumptions

### Dimensionality

- **Baseline**: 2D profile (infinite extent perpendicular to profile)
- **Bodies**: 2D prisms or dipoles

### Homogeneity/Linearity

- **Magnetization**: Uniform within each body
- **Linearity**: Field is linear in magnetization

### Noise Assumptions

- **Diurnal variation**: Removed via base station correction
- **Cultural noise**: Not explicitly modeled
- **Measurement error**: Gaussian, typically 1-5 nT

## Forward Modeling Approach

### Discretization Method

**2D Prism/Dipole Anomaly**:

- Bodies defined by position, dimensions, and magnetization
- Field computed using analytical formulas for prisms
- Dipole approximation for small bodies

### Boundary Conditions

- **Infinite extent**: 2D assumption (infinite perpendicular to profile)
- **No boundaries**: Free-space assumption

### Limitations

- **2D only**: No 3D effects
- **No remanence**: Induced magnetization only (no remanent)
- **No demagnetization**: No self-demagnetization effects
- **No topography**: Flat surface assumed

## Inversion Methodology

### Objective Function (Baseline)

For baseline implementation, simple least-squares:

```
Φ(m) = (1/2) ||ΔT_obs - ΔT_pred(m)||²
```

where:
- `ΔT_obs` is observed total field anomaly
- `ΔT_pred(m)` is predicted anomaly for model `m` (body parameters)

### Parameterization

- **Bodies**: Fixed number of prisms/dipoles
- **Parameters**: Position, dimensions, magnetization per body

### Optimization Algorithm (Baseline)

- **Method**: Deterministic least-squares
- **Status**: Baseline stub (not fully implemented)

## QC Methodology

### Metrics Definitions

1. **Range Checks**: Min/max anomaly values
2. **Spikes**: Outlier detection (3σ)
3. **Drift**: Temporal drift indicator (if time series)
4. **Sampling**: Station spacing and coverage
5. **Diurnal Correction**: Presence indicator (if metadata available)

### Flag Interpretation

- **WARNING**: Spikes, drift, low coverage
- **ERROR**: Non-physical values, missing corrections
- **INFO**: Normal range, good coverage, corrections applied

### QC Artifacts

- `qc_summary.json`: Summary statistics, flags
- `qc_plot_anomaly_profile.png`: Anomaly vs. position
- `qc_plot_histogram.png`: Anomaly distribution

## Citations

### Textbooks

1. **Blakely, R. J.** (1996). *Potential Theory in Gravity and Magnetic Applications*. Cambridge University Press.

2. **Telford, W. M., Geldart, L. P., & Sheriff, R. E.** (1990). *Applied Geophysics* (2nd ed.). Cambridge University Press. (Chapter 2: Magnetic methods)

### Recent Papers

1. **Li, Y., & Oldenburg, D. W.** (1996). 3-D inversion of magnetic data. *Geophysics*, 61(2), 394-408.

2. **Pilkington, M.** (1997). 3-D magnetic imaging using conjugate gradients. *Geophysics*, 62(4), 1132-1142.

## Model Versioning

- **Magnetics Forward Model**: `magnetics_2d_prism:1.0.0` (2D prism/dipole anomaly)
- **Inversion Solver**: `magnetics:gauss_newton:1.0.0` (Baseline stub)

## Limitations and Future Work

### Current Limitations

1. **2D only**: No 3D forward modeling
2. **No remanence**: Induced magnetization only
3. **No demagnetization**: No self-demagnetization

### Planned Enhancements

1. **3D forward modeling**: Full 3D prism models
2. **Remanent magnetization**: Support for remanent components
3. **Vector data**: Full vector magnetic field modeling

