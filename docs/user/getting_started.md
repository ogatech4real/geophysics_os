# Getting Started with Geophysics OS

## Overview

Geophysics OS is a cloud-native platform for geophysical data workflows. This guide will help you get started with your first workflow.

## Prerequisites

- A Geophysics OS account (sign up at the login page)
- A geophysical dataset file (CSV, SEG-Y, or other supported formats)
- Basic understanding of your geophysical method (ERT, Seismic, GPR, etc.)

## Quick Start: Run Your First QC Analysis

### Step 1: Create a Project

1. Log in to Geophysics OS
2. Navigate to **Projects** from the main menu
3. Click **Create Project**
4. Enter a project name and optional description
5. Click **Create**

Projects help organize your datasets and runs.

### Step 2: Upload a Dataset

1. Open your project (click on the project name)
2. In the **Project Hub**, select your geophysical method:
   - **ERT** for Electrical Resistivity Tomography
   - **IP** for Induced Polarization
   - **Seismic** for Seismic surveys
   - **GPR** for Ground Penetrating Radar
   - **Magnetics** for Magnetic surveys
   - **Gravity** for Gravity surveys
   - **EM** for Electromagnetic surveys

3. Select the data format (or choose "auto-detect")
4. Click **Choose File** and select your dataset file
5. Click **Run Analysis**

The system will:
- Upload your file to secure storage
- Register the dataset
- Create a QC run automatically
- Redirect you to the run results page

### Step 3: View Results

Once the run completes (status changes to "succeeded"):

1. **View QC Summary**: Click on the `qc_summary` artifact to see:
   - Summary statistics
   - QC flags and warnings
   - Recommendations

2. **View Plots**: Click on plot artifacts (e.g., `qc_plot_pseudosection.png`) to see visualizations

3. **Download Results**: Click **Download ZIP** to get all artifacts in a bundle

## Workflow Types

### QC Workflows

**Purpose**: Quality control and data validation

**Available workflows**:
- `ert_qc`: ERT quality control
- `seismic_qc`: Seismic quality control
- `gpr_qc`: GPR quality control
- `mag_qc`: Magnetics quality control
- `grav_qc`: Gravity quality control
- `em_qc`: EM quality control

**Outputs**:
- `qc_summary.json`: Summary statistics and flags
- Plot artifacts: Visualizations (PNG/PDF)

### Inversion Workflows

**Purpose**: Invert data to recover subsurface models

**Available workflows**:
- `ert_inversion`: ERT inversion (reference-grade)
- `ip_inversion`: IP inversion (baseline)
- `seismic_inversion`: Seismic inversion (baseline)
- `gpr_inversion`: GPR inversion (baseline)
- `mag_inversion`: Magnetics inversion (baseline)
- `grav_inversion`: Gravity inversion (baseline)
- `em_inversion`: EM inversion (baseline)

**Prerequisites**: 
- A normalized dataset (from QC workflow)
- Inversion configuration parameters

**Outputs**:
- `inversion_model.json`: Inverted model parameters
- `inversion_history.json`: Convergence history
- Plot artifacts: Model visualizations

### Other Workflows

- `uq_generic`: Uncertainty quantification
- `joint_inversion`: Multi-physics joint inversion (placeholder)
- `bundle_zip`: Generate ZIP bundle of all artifacts

## Understanding Run Status

- **queued**: Run is waiting to be processed
- **running**: Run is being processed by a worker
- **succeeded**: Run completed successfully
- **failed**: Run encountered an error (check error message)

## Next Steps

- [QC Workflows Guide](./qc_workflows.md) - Detailed QC workflow documentation
- [Inversion Workflows Guide](./inversion_workflows.md) - Inversion workflow documentation
- [Interpretation Guide](./interpretation.md) - AI-assisted interpretation
- [Download and Bundles Guide](./download_and_bundles.md) - Downloading results

