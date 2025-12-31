# Inversion Workflows Guide

## Overview

Inversion workflows recover subsurface models from geophysical observations. Geophysics OS provides reference-grade ERT inversion and baseline inversion for other methods.

## ERT Inversion Workflow

### Purpose

The `ert_inversion` workflow:
- Loads canonical ERT dataset
- Runs Gauss-Newton inversion with Tikhonov regularization
- Produces resistivity model and convergence history
- Generates model visualizations

### Prerequisites

- **Normalized dataset**: Must have completed `ert_qc` workflow
- **Dataset ID**: Reference to normalized dataset

### Configuration

```json
{
  "dataset_id": "uuid-of-normalized-dataset",
  "max_iterations": 20,
  "misfit_tolerance": 1e-6,
  "regularization_strength": 0.1,
  "use_log_space": true,
  "damping": 0.1,
  "use_levenberg_marquardt": true
}
```

**Parameters**:
- `max_iterations`: Maximum inversion iterations (default: 20)
- `misfit_tolerance`: Misfit convergence threshold (default: 1e-6)
- `regularization_strength`: Tikhonov regularization strength (default: 0.1)
- `use_log_space`: Parameterize in log-space for positivity (default: true)
- `damping`: Levenberg-Marquardt damping (default: 0.1)
- `use_levenberg_marquardt`: Enable LM damping (default: true)

### Process

1. **Load Data**:
   - Download normalized dataset
   - Extract electrode geometry and measurements

2. **Build Forward Model**:
   - Create 2D mesh
   - Set boundary conditions
   - Initialize resistivity model (prior)

3. **Inversion**:
   - Iterative Gauss-Newton optimization
   - Weighted L2 misfit
   - Tikhonov smoothness regularization
   - Levenberg-Marquardt damping

4. **Convergence**:
   - Check misfit decrease
   - Check gradient norm
   - Stop if converged or max iterations

### Output Artifacts

- **`inversion_model.json`**:
  - `model_estimate`: Inverted resistivity distribution
  - `convergence`: Convergence reason and iterations
  - `provenance`: Full provenance metadata

- **`inversion_history.json`**:
  - `misfit_history`: Misfit per iteration
  - `regularization_history`: Regularization penalty per iteration
  - `convergence`: Convergence details
  - `diagnostics`: Jacobian stats, conditioning

- **Plot artifacts** (if generated):
  - `inversion_model_section.png`: 2D resistivity model
  - `data_fit.png`: Observed vs. predicted

### Interpreting Results

**Good Convergence**:
- ✅ Misfit decreases monotonically
- ✅ Converged before max iterations
- ✅ Final misfit < tolerance
- ✅ Model is smooth and geologically reasonable

**Poor Convergence**:
- ❌ Misfit not decreasing
- ❌ Hit max iterations
- ❌ Model has artifacts (stripes, checkerboard)
- ❌ Non-physical values

**Troubleshooting**:
- Increase `regularization_strength` if model is too rough
- Decrease `regularization_strength` if model is too smooth
- Increase `max_iterations` if not converged
- Check data quality (run QC first)

## Uncertainty Quantification

After inversion, run `uq_generic` workflow to compute uncertainties:

```json
{
  "uq_method": "linearized:1.0.0",
  "uq_confidence_level": 0.95
}
```

**Output**: `uq_summary.json` with parameter uncertainties and sensitivity.

## Other Method Inversions

### IP Inversion (`ip_inversion`)

**Status**: Baseline stub

**Output**: Structured placeholder indicating not fully implemented.

### Seismic Inversion (`seismic_inversion`)

**Status**: Baseline stub

**Output**: Structured placeholder indicating not fully implemented.

### GPR/Magnetics/Gravity/EM Inversions

**Status**: Baseline stubs

**Output**: Structured placeholders indicating not fully implemented.

## Best Practices

1. **Always run QC first**: Validate data before inversion
2. **Start with defaults**: Use default config, then tune
3. **Check convergence**: Review `inversion_history.json`
4. **Validate model**: Check for geologically reasonable results
5. **Compute UQ**: Run uncertainty quantification for confidence

## See Also

- [QC Workflows](./qc_workflows.md)
- [Physics Documentation](../physics/ert_ip.md) - ERT/IP physics
- [Reproducibility Guide](../reproducibility.md) - Reproducing results

