# QC Workflows Guide

## Overview

Quality Control (QC) workflows validate and analyze geophysical datasets. Every dataset should go through QC before inversion or interpretation.

## ERT QC Workflow

### Purpose

The `ert_qc` workflow:
- Detects and parses ERT CSV formats (Syscal, AGI, generic)
- Validates electrode geometry
- Computes QC metrics (resistivity range, outliers, coverage)
- Generates publication-quality plots

### Input

- **Dataset**: ERT CSV file (raw)
- **Format**: Auto-detected or manually specified (Syscal, AGI, generic)

### Process

1. **Ingestion**: 
   - Download raw dataset
   - Detect format
   - Parse electrodes and measurements
   - Canonicalize to standard format

2. **QC Analysis**:
   - Compute resistivity statistics
   - Detect outliers (MAD/z-score)
   - Validate geometry (electrode ordering, spacing)
   - Compute coverage (measurements per electrode)
   - Check reciprocity (if available)

3. **Normalization**:
   - Upload normalized dataset to `datasets-norm`
   - Update dataset record with normalized URI and hashes

### Output Artifacts

- **`qc_summary.json`**: 
  - Method and format detected
  - Summary statistics
  - Metrics (resistivity range, outliers, coverage)
  - Flags (warnings, errors)
  - Recommendations

- **`qc_plot_pseudosection.png`**: Apparent resistivity pseudosection
- **`qc_plot_coverage.png`**: Electrode usage histogram
- **`qc_plot_histogram.png`**: Resistivity distribution
- **`qc_plot_outliers.png`**: Outlier diagnostic plot

### QC Flags

- **WARNING**: 
  - Outliers detected (>3σ)
  - Low coverage (<5 measurements per electrode)
  - Geometry issues (non-monotonic spacing)

- **ERROR**:
  - Non-physical values (negative resistivity)
  - Missing required columns
  - Invalid electrode indices

- **INFO**:
  - High coverage (>10 measurements per electrode)
  - Good reciprocity (<5% difference)
  - Normal resistivity range

## Other Method QC Workflows

### Seismic QC (`seismic_qc`)

**Metrics**:
- Trace count
- Sample interval
- Record length
- Amplitude statistics (min/max/RMS)
- Dead traces detection
- Frequency content

**Plots**:
- Trace preview (wiggle/variable density)
- Amplitude histogram
- Frequency spectrum

### GPR QC (`gpr_qc`)

**Metrics**:
- Trace count
- Time range
- Sampling interval
- DC drift indicator
- Clipping detection
- Frequency content

**Plots**:
- Radargram preview
- Amplitude histogram
- Frequency spectrum

### Magnetics QC (`mag_qc`)

**Metrics**:
- Range checks (min/max anomaly)
- Spikes/outliers
- Drift indicator
- Sampling spacing
- Diurnal correction indicator

**Plots**:
- Anomaly profile
- Histogram

### Gravity QC (`grav_qc`)

**Metrics**:
- Range checks
- Spikes
- Repeat station consistency
- Drift/loop closure
- Coverage

**Plots**:
- Anomaly profile
- Histogram

### EM QC (`em_qc`)

**Metrics**:
- Range checks (apparent conductivity)
- Non-physical values
- Channel completeness
- Outliers
- Noise floor

**Plots**:
- Response curves
- Histogram

## Interpreting QC Results

### Good QC Results

- ✅ No ERROR flags
- ✅ WARNING flags are minor (e.g., low coverage in edge electrodes)
- ✅ Metrics within expected ranges
- ✅ Plots show expected patterns

### Poor QC Results

- ❌ ERROR flags present (fix data before proceeding)
- ❌ Many WARNING flags (review data quality)
- ❌ Metrics outside expected ranges
- ❌ Plots show anomalies (spikes, gaps, etc.)

### Recommendations

QC summaries include actionable recommendations:
- "Remove outliers before inversion"
- "Check electrode connections for low coverage"
- "Verify geometry for non-monotonic spacing"

## Next Steps After QC

1. **Review QC Summary**: Check flags and recommendations
2. **Fix Data Issues**: If ERROR flags, fix data and re-run QC
3. **Proceed to Inversion**: If QC is good, run inversion workflow
4. **Generate Interpretation**: Use AI interpretation for insights

## See Also

- [Getting Started](./getting_started.md)
- [Inversion Workflows](./inversion_workflows.md)
- [Physics Documentation](../physics/README.md)

