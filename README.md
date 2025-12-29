# Geophysics OS (Supabase + Vercel)

This repository is a **future-ready Geophysics OS scaffold** optimized for:
- **Supabase** (Postgres + Auth + Storage)
- **Vercel** (Next.js app + serverless API routes)
- **GitHub** (CI, governance, plugin ecosystem)

It includes:
- A modern **AI-forward UI** (neon accent + motion) built with **Next.js App Router**
- A **Control Plane** implemented as Next.js API routes using **Supabase** as the system-of-record
- A **Data Plane** baseline using **Supabase Jobs table** + serverless runner hooks (placeholders)
- A clean **physics-first kernel** (Python) + **plugin template** architecture for modalities

> Timestamp: 2025-12-28T23:11:42Z

## Deployment model
- UI + API: Vercel
- Database/Auth/Storage: Supabase
- Long-running compute: recommended via external worker (GitHub Actions runner, Fly.io, Render, Railway, or Kubernetes).
  This repo includes a **worker skeleton** you can deploy separately later.

## Local dev (recommended)
### 1) Install deps
- Node 18+ (or 20)
- Supabase CLI (optional but recommended)

### 2) Configure environment
Copy:
```bash
cp apps/web/nextjs-app/.env.example apps/web/nextjs-app/.env.local
```
Fill in values from your Supabase project settings.

### 3) Run Next.js
```bash
cd apps/web/nextjs-app
npm install
npm run dev
```

## Supabase schema/migrations
- `supabase/migrations/` contains SQL migrations
- Use Supabase Dashboard SQL editor or Supabase CLI to apply

## Vercel
This repo includes `vercel.json` pointing Vercel to `apps/web/nextjs-app`.


## Tenant model
Configured for **single-tenant** (one workspace). Timestamp: 2025-12-29T07:19:04Z
