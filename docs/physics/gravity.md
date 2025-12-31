# Gravity Physics and Methodology

## Overview

Gravity methods measure variations in the Earth's gravitational field caused by density contrasts in the subsurface. Geophysics OS implements a baseline 2D slab/prism Bouguer anomaly model.

## Governing Equations

### Gravitational Potential

The gravitational potential due to a density body is:

```
V_g = G ∫ (ρ/r) dV
```

where:
- `G` is the gravitational constant (6.67430 × 10⁻¹¹ m³/kg/s²)
- `ρ` is the density (kg/m³)
- `r` is the distance from source to observation point (m)
- The integral is over the volume of the body

### Gravity Anomaly

The vertical component of the gravity anomaly is:

```
Δg = -∂V_g/∂z
```

For a 2D slab (infinite extent in y-direction):

```
Δg = 2G Δρ ∫ (z / (x² + z²)) dx dz
```

where `Δρ` is the density contrast (kg/m³).

### Bouguer Correction

The Bouguer anomaly includes corrections for:

1. **Free-air correction**: `Δg_fa = 0.3086 h` (mGal/m)
2. **Bouguer correction**: `Δg_b = 0.0419 ρ h` (mGal/m)
3. **Terrain correction**: Topographic effects (not included in baseline)

## Model Assumptions

### Dimensionality

- **Baseline**: 2D profile (infinite extent perpendicular to profile)
- **Bodies**: 2D slabs or prisms

### Homogeneity/Linearity

- **Density**: Uniform within each body
- **Linearity**: Gravity is linear in density contrast

### Noise Assumptions

- **Measurement error**: Gaussian, typically 0.01-0.1 mGal
- **Drift**: Temporal drift (removed via loop closure)
- **Topography**: Not explicitly modeled (Bouguer correction assumed)

## Forward Modeling Approach

### Discretization Method

**2D Slab/Prism Bouguer Anomaly**:

- Bodies defined by position, dimensions, and density contrast
- Field computed using analytical formulas for 2D slabs
- Prism approximation for 3D bodies (simplified to 2D)

### Boundary Conditions

- **Infinite extent**: 2D assumption (infinite perpendicular to profile)
- **No boundaries**: Free-space assumption

### Limitations

- **2D only**: No 3D effects
- **No topography**: Flat surface assumed (Bouguer correction applied)
- **No terrain correction**: Topographic effects not included
- **No isostasy**: Regional effects not modeled

## Inversion Methodology

### Objective Function (Baseline)

For baseline implementation, simple least-squares:

```
Φ(m) = (1/2) ||Δg_obs - Δg_pred(m)||²
```

where:
- `Δg_obs` is observed Bouguer anomaly
- `Δg_pred(m)` is predicted anomaly for model `m` (body parameters)

### Parameterization

- **Bodies**: Fixed number of slabs/prisms
- **Parameters**: Position, dimensions, density contrast per body

### Optimization Algorithm (Baseline)

- **Method**: Deterministic least-squares
- **Status**: Baseline stub (not fully implemented)

## QC Methodology

### Metrics Definitions

1. **Range Checks**: Min/max anomaly values
2. **Spikes**: Outlier detection (3σ)
3. **Repeat Station Consistency**: Comparison with repeat measurements
4. **Drift**: Temporal drift indicator (if survey loops exist)
5. **Coverage**: Station spacing and coverage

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

2. **Telford, W. M., Geldart, L. P., & Sheriff, R. E.** (1990). *Applied Geophysics* (2nd ed.). Cambridge University Press. (Chapter 2: Gravity methods)

### Recent Papers

1. **Li, Y., & Oldenburg, D. W.** (1998). 3-D inversion of gravity data. *Geophysics*, 63(1), 109-119.

2. **Portniaguine, O., & Zhdanov, M. S.** (1999). Focusing geophysical inversion images. *Geophysics*, 64(3), 874-887.

## Model Versioning

- **Gravity Forward Model**: `gravity_2d_slab:1.0.0` (2D slab/prism Bouguer anomaly)
- **Inversion Solver**: `gravity:gauss_newton:1.0.0` (Baseline stub)

## Limitations and Future Work

### Current Limitations

1. **2D only**: No 3D forward modeling
2. **No topography**: Flat surface assumed
3. **No terrain correction**: Topographic effects not included

### Planned Enhancements

1. **3D forward modeling**: Full 3D prism models
2. **Topography**: Surface topography modeling
3. **Terrain correction**: Full terrain correction

