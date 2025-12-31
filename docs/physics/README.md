# Physics and Scientific Methodology

This directory contains detailed scientific documentation for all geophysical methods supported by Geophysics OS.

## Overview

Geophysics OS implements forward modeling and inversion for seven geophysical methods:

1. **ERT (Electrical Resistivity Tomography)** - Reference-grade implementation
2. **IP (Induced Polarization)** - Reference-grade implementation
3. **Seismic** - Baseline implementation
4. **GPR (Ground Penetrating Radar)** - Baseline implementation
5. **Magnetics** - Baseline implementation
6. **Gravity** - Baseline implementation
7. **EM (Electromagnetic)** - Baseline implementation

## Documentation Structure

Each method is documented with:

- **Governing Equations**: Physical laws and mathematical formulations
- **Model Assumptions**: Dimensionality, homogeneity, linearity, noise assumptions
- **Forward Modeling**: Discretization methods, boundary conditions, limitations
- **Inversion Methodology**: Objective functions, regularization, convergence criteria
- **QC Methodology**: Metrics definitions, flag interpretation
- **Citations**: Peer-reviewed references

## Quick Links

- [ERT/IP Physics](./ert_ip.md) - Electrical resistivity and induced polarization
- [Seismic Physics](./seismic.md) - Seismic wave propagation
- [GPR Physics](./gpr.md) - Ground penetrating radar
- [Magnetics Physics](./magnetics.md) - Magnetic field methods
- [Gravity Physics](./gravity.md) - Gravity field methods
- [EM Physics](./em.md) - Electromagnetic methods

## Reproducibility

All physics implementations are deterministic and versioned. See the [Reproducibility Guide](../reproducibility.md) for details on reproducing results.

## Model Registry

All forward models and inversion solvers are registered with stable identifiers:

- Format: `{method}:{model_name}:{model_version}`
- Example: `ert:ert_2d_fdm:1.0.0`

See the [Developer Guide](../developer/architecture.md) for details on the model registry.

