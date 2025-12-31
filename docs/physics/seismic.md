# Seismic Physics and Methodology

## Overview

Seismic methods measure the propagation of elastic waves through the subsurface. Geophysics OS implements a baseline 1D travel-time forward model for seismic refraction and reflection surveys.

## Governing Equations

### Wave Equation (Simplified)

For 1D layered media, the travel time for a ray path is:

```
t = Σ (h_i / v_i)
```

where:
- `t` is the travel time (s)
- `h_i` is the thickness of layer `i` (m)
- `v_i` is the P-wave velocity in layer `i` (m/s)

For refraction surveys, the first-arrival time is:

```
t = x / v_1  (direct wave, x < x_crit)
t = 2h_1 / (v_1 cos(i_crit)) + (x - 2h_1 tan(i_crit)) / v_2  (refracted wave, x >= x_crit)
```

where:
- `x` is the source-receiver offset (m)
- `v_1, v_2` are velocities in layers 1 and 2 (m/s)
- `i_crit = arcsin(v_1 / v_2)` is the critical angle
- `x_crit = 2h_1 tan(i_crit)` is the critical distance

### Snell's Law

At layer boundaries:

```
sin(i_1) / v_1 = sin(i_2) / v_2
```

where `i_1, i_2` are the angles of incidence and refraction.

## Model Assumptions

### Dimensionality

- **Baseline**: 1D layered model (horizontal layers, infinite extent)
- **Geometry**: 2D profile (source-receiver pairs along a line)

### Homogeneity/Linearity

- **Layers**: Homogeneous within each layer
- **Velocity**: Constant within each layer (no gradients)
- **Linearity**: Travel time is linear in layer thickness, non-linear in velocity

### Noise Assumptions

- **Picking error**: Gaussian, typically 1-5 ms
- **Source timing**: Neglected (assumed exact)
- **Receiver positioning**: Neglected (assumed exact)

## Forward Modeling Approach

### Discretization Method

**1D Layered Travel-Time Model**:

- Layers defined by thickness and velocity
- Ray tracing for first-arrival times
- Direct, refracted, and reflected paths considered

### Boundary Conditions

- **Surface**: Free surface (reflection coefficient = -1)
- **Layer boundaries**: Snell's law applied
- **Lateral extent**: Infinite (1D assumption)

### Limitations

- **1D only**: No lateral velocity variations
- **Ray theory**: High-frequency approximation (no diffraction)
- **No attenuation**: No amplitude modeling
- **No dispersion**: Frequency-independent velocity
- **No converted waves**: P-waves only (no S-waves)

## Inversion Methodology

### Objective Function (Baseline)

For baseline implementation, simple least-squares:

```
Φ(m) = (1/2) ||t_obs - t_pred(m)||²
```

where:
- `t_obs` is observed travel time
- `t_pred(m)` is predicted travel time for model `m` (layer thicknesses and velocities)

### Parameterization

- **Layers**: Fixed number of layers
- **Parameters**: Layer thickness and velocity per layer

### Optimization Algorithm (Baseline)

- **Method**: Deterministic least-squares (if linearized) or simple gradient descent
- **Status**: Baseline stub (not fully implemented)

### Convergence Criteria

- **Misfit tolerance**: Default 1e-6
- **Maximum iterations**: Default 20

## QC Methodology

### Metrics Definitions

1. **Trace Count**: Number of seismic traces
2. **Sample Interval**: Time sampling interval (ms)
3. **Record Length**: Total recording time (s)
4. **Amplitude Stats**: Min/max/RMS amplitude
5. **Dead Traces**: Traces with near-zero energy
6. **Frequency Content**: FFT band energy

### Flag Interpretation

- **WARNING**: Dead traces, clipping, low frequency content
- **ERROR**: Missing headers, invalid sample interval
- **INFO**: Normal amplitude range, good frequency content

### QC Artifacts

- `qc_summary.json`: Summary statistics, flags
- `qc_plot_trace_preview.png`: Wiggle/variable density preview
- `qc_plot_histogram.png`: Amplitude distribution
- `qc_plot_spectrum.png`: Frequency spectrum

## Citations

### Textbooks

1. **Telford, W. M., Geldart, L. P., & Sheriff, R. E.** (1990). *Applied Geophysics* (2nd ed.). Cambridge University Press. (Chapter 3: Seismic methods)

2. **Yilmaz, Ö.** (2001). *Seismic Data Analysis: Processing, Inversion, and Interpretation of Seismic Data* (2nd ed.). Society of Exploration Geophysicists.

3. **Kearey, P., Brooks, M., & Hill, I.** (2002). *An Introduction to Geophysical Exploration* (3rd ed.). Blackwell Science. (Chapter 4: Seismic refraction)

### Recent Papers

1. **Palmer, D.** (1986). Refraction seismics: The lateral resolution of structure and seismic velocity. In *Geophysical Press*.

2. **Sheehan, J. R., Doll, W. E., & Mandell, W. A.** (2005). An evaluation of methods and available software for seismic refraction tomography analysis. *Journal of Environmental and Engineering Geophysics*, 10(1), 21-34.

## Model Versioning

- **Seismic Forward Model**: `seismic_1d_traveltime:1.0.0` (1D layered travel-time)
- **Inversion Solver**: `seismic:gauss_newton:1.0.0` (Baseline stub)

## Limitations and Future Work

### Current Limitations

1. **1D only**: No 2D/3D ray tracing
2. **No amplitude**: Travel time only
3. **No attenuation**: No Q-factor modeling
4. **No converted waves**: P-waves only

### Planned Enhancements

1. **2D ray tracing**: Full 2D travel-time tomography
2. **Amplitude modeling**: Amplitude vs. offset (AVO)
3. **Full-waveform inversion**: FWI for high-resolution imaging

