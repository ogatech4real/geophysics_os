# API Documentation

## Overview

Geophysics OS provides a RESTful API for programmatic access. All endpoints require authentication via Supabase Auth.

## Base URL

```
https://your-instance.supabase.co
```

## Authentication

All API requests require authentication:

1. **Get access token**: Via Supabase Auth (client-side or server-side)
2. **Include in headers**:
   ```
   Authorization: Bearer {access_token}
   apikey: {anon_key}
   ```

## Endpoints

### Projects

#### `GET /api/projects`

List all projects for the authenticated user.

**Response**:
```json
[
  {
    "id": "uuid",
    "name": "Project Name",
    "description": "Description",
    "created_at": "2024-..."
  }
]
```

#### `POST /api/projects`

Create a new project.

**Request**:
```json
{
  "name": "Project Name",
  "description": "Optional description"
}
```

**Response**:
```json
{
  "id": "uuid",
  "name": "Project Name",
  "description": "Description",
  "created_at": "2024-..."
}
```

### Datasets

#### `GET /api/datasets`

List all datasets for the authenticated user.

**Response**:
```json
[
  {
    "id": "uuid",
    "method": "ert",
    "format": "csv",
    "raw_uri": "supabase://datasets-raw/...",
    "normalized_uri": "supabase://datasets-norm/...",
    "created_at": "2024-..."
  }
]
```

#### `POST /api/datasets`

Register a new dataset.

**Request**:
```json
{
  "project_id": "uuid",
  "method": "ert",
  "format": "csv",
  "raw_uri": "supabase://datasets-raw/user_id/project_id/file.csv",
  "metadata": {
    "filename": "data.csv",
    "size_bytes": 12345
  }
}
```

**Response**:
```json
{
  "id": "uuid",
  "method": "ert",
  "format": "csv",
  "raw_uri": "supabase://...",
  "created_at": "2024-..."
}
```

### Runs

#### `GET /api/runs`

List all runs for the authenticated user.

**Response**:
```json
[
  {
    "id": "uuid",
    "workflow_name": "ert_qc",
    "status": "succeeded",
    "config_hash": "sha256...",
    "created_at": "2024-..."
  }
]
```

#### `POST /api/runs`

Create a new run.

**Request**:
```json
{
  "project_id": "uuid",
  "workflow_name": "ert_qc",
  "config": {
    "dataset_id": "uuid",
    "method": "ert",
    "format": "csv"
  }
}
```

**Response**:
```json
{
  "run": {
    "id": "uuid",
    "workflow_name": "ert_qc",
    "status": "queued",
    "config_hash": "sha256...",
    "created_at": "2024-..."
  }
}
```

#### `GET /api/runs/details?run_id={run_id}`

Get detailed run information.

**Response**:
```json
{
  "run": { /* run details */ },
  "jobs": [ /* job list */ ],
  "artifacts": [ /* artifact list */ ]
}
```

### Artifacts

#### `GET /api/artifacts?run_id={run_id}`

List artifacts for a run.

**Response**:
```json
[
  {
    "id": "uuid",
    "type": "qc_summary",
    "uri": "supabase://artifacts/...",
    "bucket": "artifacts",
    "path": "user_id/run_id/qc_summary/qc_summary.json",
    "content_sha256": "sha256...",
    "created_at": "2024-..."
  }
]
```

### Storage

#### `POST /api/storage/signed-upload`

Get signed URL for upload.

**Request**:
```json
{
  "bucket": "datasets-raw",
  "path": "user_id/project_id/file.csv",
  "expiresIn": 120
}
```

**Response**:
```json
{
  "signedUrl": "https://..."
}
```

#### `POST /api/storage/signed-download`

Get signed URL for download.

**Request**:
```json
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

### AI Interpretation

#### `POST /api/ai/interpret-run`

Generate AI interpretation for a run.

**Request**:
```json
{
  "run_id": "uuid"
}
```

**Response**:
```json
{
  "interpretation_artifact": {
    "id": "uuid",
    "type": "interpretation",
    "uri": "supabase://artifacts/...",
    "created_at": "2024-..."
  }
}
```

### Health

#### `GET /api/health`

Health check endpoint.

**Response**:
```json
{
  "status": "ok",
  "timestamp": "2024-..."
}
```

## Error Responses

All errors follow this format:

```json
{
  "error": "Error message"
}
```

**Status Codes**:
- `200`: Success
- `201`: Created
- `400`: Bad Request
- `401`: Unauthorized
- `404`: Not Found
- `500`: Internal Server Error

## Rate Limiting

- **Default**: 100 requests per minute per user
- **Storage**: 10 uploads per minute per user

## See Also

- [Developer Guide](../developer/architecture.md) - System architecture
- [Supabase Guide](../developer/supabase_guide.md) - Database and storage

