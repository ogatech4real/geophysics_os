# Workers (external compute)

Vercel serverless functions are not designed for heavy geophysical inversion workloads.
This folder provides a baseline worker skeleton you can deploy separately.

Recommended deployment targets:
- Fly.io, Render, Railway
- Dedicated VM
- Kubernetes

Worker responsibilities:
- poll `public.jobs` for queued jobs
- lock job (optimistic locking)
- run plugin container (or python entrypoint)
- upload artifacts to Supabase Storage
- update `runs`, `jobs`, `artifacts` tables
