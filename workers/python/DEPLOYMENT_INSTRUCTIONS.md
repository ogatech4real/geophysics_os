# Fly.io Deployment Instructions

> **Historical reference only.** Do not run the deployment, credential or database commands below. The current [R10C1 release preflight](../../docs/recovery/R10C1_release_preflight.md) supersedes this guide. External staging and public release are blocked pending separate security and operational clearance.


## ⚠️ Important: Deploy from Repository Root

The Dockerfile needs access to the `engine` directory, so you **must deploy from the repository root**, not from `workers/python`.

## Deployment Steps

### Step 1: Navigate to Repository Root

```bash
# If you're in workers/python, go to repo root
cd ../..

# Or if you're already at repo root, you're good
```

### Step 2: Set Secrets (if not already set)

```bash
fly secrets set SUPABASE_URL="https://your-project.supabase.co"
fly secrets set SUPABASE_SERVICE_ROLE_KEY="your-service-role-key"
```

### Step 3: Deploy from Repository Root

```bash
# Deploy using the config and dockerfile in workers/python
fly deploy --config workers/python/fly.toml --dockerfile workers/python/Dockerfile
```

**Or** if you've already configured the app:

```bash
# Just deploy (Fly.io will use the config from the app)
fly deploy --dockerfile workers/python/Dockerfile
```

## Why Deploy from Root?

The Dockerfile needs to copy:
- `workers/python/requirements.txt`
- `workers/python/worker/` directory
- `engine/kernel/python/geophos_engine/` directory

Docker's build context is the directory where you run `fly deploy`. If you deploy from `workers/python`, Docker can't access `../../engine` because it's outside the build context.

## Alternative: Deploy from workers/python (Not Recommended)

If you must deploy from `workers/python`, you would need to:
1. Copy the engine code into `workers/python/` before building
2. Update the Dockerfile paths accordingly

But deploying from repo root is simpler and cleaner.
