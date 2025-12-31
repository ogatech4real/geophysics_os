# GPR Physics and Methodology

## Overview

Ground Penetrating Radar (GPR) uses high-frequency electromagnetic waves to image the subsurface. Geophysics OS implements a baseline 1D time-to-depth mapping and reflectivity model.

## Governing Equations

### Electromagnetic Wave Propagation

For GPR, the wave equation in a dielectric medium is:

```
∇²E - (1/c²) (ε_r) (∂²E/∂t²) = 0
```

where:
- `E` is the electric field (V/m)
- `c` is the speed of light in vacuum (m/s)
- `ε_r` is the relative permittivity (dielectric constant)

### Velocity-Depth Relationship

The velocity of EM waves in a medium is:

```
v = c / √ε_r
```

For typical soils: `ε_r ≈ 4-30`, so `v ≈ 0.05-0.15 c ≈ 15-45 m/μs`

### Time-to-Depth Conversion

```
z = (v · t) / 2
```

where:
- `z` is depth (m)
- `v` is velocity (m/μs)
- `t` is two-way travel time (μs)
- Factor of 2 accounts for round-trip travel

### Reflection Coefficient

At a boundary between two media:

```
R = (√ε_1 - √ε_2) / (√ε_1 + √ε_2)
```

where `ε_1, ε_2` are the permittivities of the two media.

## Model Assumptions

### Dimensionality

- **Baseline**: 1D layered model (horizontal layers)
- **Geometry**: 2D profile (antenna positions along a line)

### Homogeneity/Linearity

- **Layers**: Homogeneous within each layer
- **Permittivity**: Constant within each layer
- **Linearity**: Reflection is linear in permittivity contrast

### Noise Assumptions

- **Clutter**: Random noise, typically 1-5% of signal
- **DC drift**: Low-frequency drift (removed in processing)
- **Antenna coupling**: Neglected (assumed perfect)

## Forward Modeling Approach

### Discretization Method

**1D Time-to-Depth + Reflectivity**:

- Layers defined by thickness and permittivity
- Time-to-depth conversion using layer velocities
- Reflection coefficients computed at boundaries
- Synthetic radargram generated from reflections

### Boundary Conditions

- **Surface**: Air-ground interface (large reflection)
- **Layer boundaries**: Reflection coefficient applied
- **Bottom**: Absorbing boundary (no reflection)

### Limitations

- **1D only**: No lateral variations
- **No diffraction**: Ray theory only
- **No attenuation**: No loss modeling
- **No dispersion**: Frequency-independent velocity
- **No antenna pattern**: Point source assumption

## Inversion Methodology

### Objective Function (Baseline)

For baseline implementation, simple least-squares on travel times:

```
Φ(m) = (1/2) ||t_obs - t_pred(m)||²
```

where:
- `t_obs` is observed reflection time
- `t_pred(m)` is predicted time for model `m` (layer thicknesses and permittivities)

### Parameterization

- **Layers**: Fixed number of layers
- **Parameters**: Layer thickness and permittivity per layer

### Optimization Algorithm (Baseline)

- **Method**: Deterministic least-squares or gradient descent
- **Status**: Baseline stub (not fully implemented)

## QC Methodology

### Metrics Definitions

1. **Trace Count**: Number of GPR traces
2. **Time Range**: Recording time window (ns)
3. **Sampling Interval**: Time sampling interval (ns)
4. **DC Drift**: Low-frequency drift indicator
5. **Clipping**: Saturation detection
6. **Frequency Content**: FFT band energy

### Flag Interpretation

- **WARNING**: DC drift, clipping, low frequency content
- **ERROR**: Missing traces, invalid time range
- **INFO**: Normal amplitude range, good frequency content

### QC Artifacts

- `qc_summary.json`: Summary statistics, flags
- `qc_plot_radargram.png`: Radargram preview
- `qc_plot_histogram.png`: Amplitude distribution
- `qc_plot_spectrum.png`: Frequency spectrum

## Citations

### Textbooks

1. **Jol, H. M.** (2009). *Ground Penetrating Radar: Theory and Applications*. Elsevier.

2. **Annan, A. P.** (2005). Ground-penetrating radar. In *Near-Surface Geophysics* (pp. 357-438). Society of Exploration Geophysicists.

### Recent Papers

1. **Annan, A. P.** (2003). Ground penetrating radar: Principles, procedures and applications. *Sensors*, 3(8), 384-408.

2. **Giannopoulos, A.** (2005). Modelling ground penetrating radar by GprMax. *Construction and Building Materials*, 19(10), 755-762.

## Model Versioning

- **GPR Forward Model**: `gpr_1d_reflectivity:1.0.0` (1D time-to-depth + reflectivity)
- **Inversion Solver**: `gpr:gauss_newton:1.0.0` (Baseline stub)

## Limitations and Future Work

### Current Limitations

1. **1D only**: No 2D/3D wave propagation
2. **No attenuation**: No loss modeling
3. **No dispersion**: Frequency-independent velocity
4. **No antenna pattern**: Point source assumption

### Planned Enhancements

1. **2D FDTD**: Full 2D finite-difference time-domain modeling
2. **Attenuation**: Loss tangent modeling
3. **Antenna pattern**: Realistic antenna radiation patterns

