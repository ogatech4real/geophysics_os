# Fly.io Settings: Working Directory & Config Path Guide

> **Historical reference only.** Do not run the deployment, credential or database commands below. The current [R10C1 release preflight](../../docs/recovery/R10C1_release_preflight.md) supersedes this guide. External staging and public release are blocked pending separate security and operational clearance.


## Overview

For the Geophysics OS worker, you need to configure Fly.io to:
- **Current Working Directory**: Repository root (where `fly.toml` is located)
- **Config Path**: `fly.toml` (in repository root)

This is because the Dockerfile needs access to both `workers/python/` and `engine/` directories.

---

## Configuration Options

### Option 1: Via Fly.io Dashboard (Recommended for CI/CD)

1. **Go to Fly.io Dashboard**
   - Navigate to: https://fly.io/dashboard
   - Select your app: `geophysics-os-worker`

2. **Settings → Build & Deploy**
   - **Working Directory**: Leave empty (defaults to repo root) OR set to `.` (repo root)
   - **Config Path**: `fly.toml` (relative to working directory)
   - **Dockerfile Path**: `workers/python/Dockerfile` (already set in `fly.toml`)

3. **Save Settings**

**Note:** The `dockerfile` path is already configured in `fly.toml` under `[build]`, so Fly.io will use it automatically.

---

### Option 2: Via CLI (Current Setup)

When deploying via CLI, the working directory and config path are determined by:
- **Where you run the command** (working directory)
- **`--config` flag** (config path)

#### Recommended: Deploy from Repository Root

```bash
# Navigate to repository root
cd /path/to/geophysics_os-1

# Deploy (Fly.io uses current directory as working directory)
flyctl deploy -a geophysics-os-worker --config fly.toml
```

**What this does:**
- **Working Directory**: Repository root (where you run the command)
- **Config Path**: `fly.toml` (in repository root)
- **Dockerfile**: `workers/python/Dockerfile` (specified in `fly.toml`)

---

### Option 3: Via GitHub Actions / CI/CD

If using GitHub Actions, configure in `.github/workflows/`:

```yaml
- name: Deploy to Fly.io
  working-directory: .  # Repository root
  run: |
    flyctl deploy \
      --app geophysics-os-worker \
      --config fly.toml \
      --remote-only
```

---

## Current Configuration

### Repository Structure

```
geophysics_os-1/                    ← Repository root (working directory)
├── fly.toml                        ← Config file (use this)
├── workers/
│   └── python/
│       ├── Dockerfile              ← Referenced in fly.toml
│       ├── fly.toml                ← Alternative config (not used)
│       └── worker/
└── engine/
    └── kernel/
        └── python/
            └── geophos_engine/     ← Needed by Dockerfile
```

### fly.toml (Repository Root)

```toml
[build]
  dockerfile = "workers/python/Dockerfile"  # Relative to repo root
```

**This means:**
- Build context = Repository root (where `fly.toml` is)
- Dockerfile = `workers/python/Dockerfile` (relative to repo root)
- Docker can access both `workers/python/` and `engine/`

---

## Fly.io Dashboard Settings

### If Using Fly.io Dashboard for Deployments:

1. **Go to App Settings**
   - Dashboard → `geophysics-os-worker` → Settings

2. **Build & Deploy Section**
   - **Working Directory**: `.` (or leave empty for default)
   - **Config File**: `fly.toml`
   - **Dockerfile**: (auto-detected from `fly.toml`)

3. **Source**
   - If connected to GitHub:
     - **Repository**: `your-org/geophysics_os`
     - **Branch**: `main` (or your default branch)
     - **Working Directory**: `.` (repo root)
     - **Config Path**: `fly.toml`

---

## Verification

### Check Current Settings

```bash
# Check app config
flyctl config show -a geophysics-os-worker

# Check build settings
flyctl status -a geophysics-os-worker
```

### Verify Build Context

The Dockerfile should be able to access:
- ✅ `workers/python/requirements.txt` → `COPY workers/python/requirements.txt .`
- ✅ `engine/kernel/python/geophos_engine/` → `COPY engine/kernel/python/geophos_engine ./geophos_engine`

If you see errors like "file not found" during build, the working directory is incorrect.

---

## Troubleshooting

### Error: "Dockerfile not found"

**Problem:** Working directory is wrong.

**Solution:**
- Ensure you're deploying from repository root
- Or set working directory to `.` in Fly.io dashboard

### Error: "engine/kernel/python/geophos_engine not found"

**Problem:** Build context doesn't include `engine/` directory.

**Solution:**
- Deploy from repository root (not from `workers/python/`)
- Or update Fly.io dashboard working directory to `.`

### Error: "workers/python/Dockerfile not found"

**Problem:** Config path or dockerfile path is wrong.

**Solution:**
- Use `fly.toml` from repository root (has correct `dockerfile = "workers/python/Dockerfile"`)
- Don't use `workers/python/fly.toml` (has `dockerfile = "Dockerfile"` which won't work from repo root)

---

## Summary

| Setting | Value | Notes |
|---------|-------|-------|
| **Working Directory** | `.` (repo root) | Where `fly deploy` is run from |
| **Config Path** | `fly.toml` | In repository root |
| **Dockerfile Path** | `workers/python/Dockerfile` | Specified in `fly.toml` |
| **Build Context** | Repository root | Allows access to both `workers/` and `engine/` |

**Key Point:** Always deploy from repository root, not from `workers/python/`.
