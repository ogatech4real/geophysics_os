# Download and Bundles Guide

## Overview

Geophysics OS provides multiple ways to download and share results: individual artifact downloads, ZIP bundles, and signed URLs.

## Individual Artifact Downloads

### Downloading a Single Artifact

1. Navigate to the artifact detail page: `/artifacts/{artifact_id}`
2. Click **Download** button
3. File downloads directly to your browser

### Artifact Types

- **JSON**: QC summaries, inversion models, interpretation
- **PNG**: Plot images
- **PDF**: Publication-quality plots (when available)
- **ZIP**: Bundle archives

## ZIP Bundles

### What is a ZIP Bundle?

A ZIP bundle contains:
- All artifacts for a run
- `README.md` with full provenance
- `run_metadata.json` with run information

### Generating a ZIP Bundle

**Option 1: Automatic (Recommended)**

1. Complete a workflow (QC, inversion, etc.)
2. The system automatically generates a `bundle_zip` artifact
3. Download the bundle from the artifacts list

**Option 2: Manual**

1. Navigate to run detail page: `/runs/{run_id}`
2. Click **Download ZIP** in **Next actions**
3. ZIP is generated on-demand (may take a few seconds)
4. Download starts automatically

### ZIP Contents

```
results.zip
├── README.md                    # Provenance and reproduction instructions
├── run_metadata.json           # Full run metadata
└── artifacts/
    ├── qc_summary/
    │   └── qc_summary.json
    ├── qc_plot/
    │   ├── qc_plot_pseudosection.png
    │   └── qc_plot_coverage.png
    └── inversion/
        ├── inversion_model.json
        └── inversion_history.json
```

### README.md Contents

The bundle README includes:
- Run metadata (ID, workflow, status, created date)
- Provenance (workflow version, engine version, config hash, dataset hashes)
- Artifact list (type, path, SHA256, content type)
- Reproduction instructions

### Reproducibility

ZIP bundles are **deterministic**:
- Same run → same ZIP contents
- Stable file ordering
- Fixed timestamps (based on run creation time)
- Full provenance for reproduction

## Signed URLs

### What are Signed URLs?

Signed URLs provide temporary, secure access to artifacts:
- **Expiry**: 120 seconds (2 minutes)
- **Security**: User-specific, path-validated
- **Use case**: Programmatic access, sharing with collaborators

### Using Signed URLs

**Via API**:
```bash
POST /api/storage/signed-download
{
  "bucket": "artifacts",
  "path": "user_id/run_id/qc_summary/qc_summary.json",
  "expiresIn": 120
}
```

**Response**:
```json
{
  "signedUrl": "https://..."
}
```

## Sharing Results

### For Publication

1. **Generate ZIP bundle**: Download complete bundle
2. **Include README**: README contains all provenance
3. **Document versions**: Note workflow/engine versions in paper
4. **Archive dataset**: Store raw dataset separately

### For Collaboration

1. **Share ZIP bundle**: Email or cloud storage
2. **Include run ID**: Collaborators can view run in system (if they have access)
3. **Use signed URLs**: For temporary sharing (expires in 2 minutes)

## Best Practices

1. **Always download ZIP**: Most complete and reproducible
2. **Check README**: Verify provenance before sharing
3. **Archive datasets**: Store raw datasets separately
4. **Document versions**: Note all versions in publications

## Troubleshooting

### "Zip not available yet"

- **Cause**: Bundle not yet generated
- **Solution**: Wait for workflow to complete, then try again

### "Signed URL expired"

- **Cause**: URL expired (2-minute limit)
- **Solution**: Request new signed URL

### "Invalid path prefix"

- **Cause**: Path doesn't start with your user ID
- **Solution**: Use correct path (system enforces user isolation)

## See Also

- [Reproducibility Guide](../reproducibility.md) - Reproducing from bundles
- [Getting Started](./getting_started.md) - Basic usage

