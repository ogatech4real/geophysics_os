# AI Interpretation Guide

## Overview

Geophysics OS includes AI-assisted interpretation to help analyze QC results and provide insights. The interpretation workflow uses structured AI to generate summaries, findings, and recommendations.

## Generating an Interpretation

### Prerequisites

- A completed QC workflow (must have `qc_summary` artifact)
- Run status must be "succeeded"

### Steps

1. Navigate to the run detail page: `/runs/{run_id}`
2. In the **Next actions** section, click **Generate interpretation**
3. Wait for processing (typically 10-30 seconds)
4. View the interpretation artifact

### What Happens

1. **Fetch QC Summary**: System downloads `qc_summary.json` artifact
2. **AI Processing**: Structured AI analyzes QC data
3. **Schema Validation**: Interpretation is validated against schema
4. **Artifact Creation**: Interpretation stored as `interpretation` artifact

## Interpretation Content

### Structure

```json
{
  "type": "interpretation",
  "generated_at": "2024-...",
  "run_id": "...",
  "source_qc_artifact_id": "...",
  "interpretation": {
    "summary": "Brief interpretation summary",
    "key_findings": [
      "Finding 1",
      "Finding 2"
    ],
    "qc_flags": [
      "Flag 1",
      "Flag 2"
    ],
    "recommended_next_steps": [
      "Step 1",
      "Step 2"
    ]
  },
  "prompt_version": "1.0.0",
  "model_id": "gpt-4o-mini",
  "input_artifact_sha256": "...",
  "workflow_name": "...",
  "workflow_version": "...",
  "engine_version": "..."
}
```

### Fields

- **`summary`**: High-level interpretation of the data
- **`key_findings`**: Important observations from QC
- **`qc_flags`**: QC issues identified
- **`recommended_next_steps`**: Actionable recommendations

## Versioning and Reproducibility

### Versioning Metadata

Every interpretation includes:
- **`prompt_version`**: Version of prompt template (e.g., "1.0.0")
- **`model_id`**: Exact AI model used (e.g., "gpt-4o-mini")
- **`input_artifact_sha256`**: Hash of QC summary used as input

### Reproducibility

- Same QC summary + same model + same prompt version → same interpretation structure
- Interpretation artifacts are fully reproducible
- All metadata is stored for traceability

## Error Handling

### Schema Validation Errors

If the AI response doesn't match the expected schema:
- An `interpretation_error.json` artifact is created
- Error details are stored
- Run is not marked as failed (graceful degradation)

### Common Issues

- **"qc_summary artifact not available yet"**: Wait for QC workflow to complete
- **"Interpretation schema validation failed"**: AI response format issue (rare)
- **"OPENAI_API_KEY not set"**: System configuration issue

## Best Practices

1. **Review QC first**: Understand QC results before interpretation
2. **Use as guidance**: AI interpretation is a tool, not a replacement for expert analysis
3. **Check recommendations**: Follow recommended next steps
4. **Validate findings**: Cross-check AI findings with your expertise

## Limitations

- **QC-based only**: Interpretation is based on QC summary, not raw data
- **No physics modeling**: AI doesn't perform forward/inverse modeling
- **Structured output**: Interpretation follows fixed schema
- **Model-dependent**: Results depend on AI model version

## See Also

- [QC Workflows](./qc_workflows.md) - Understanding QC results
- [Reproducibility Guide](../reproducibility.md) - Reproducing interpretations

