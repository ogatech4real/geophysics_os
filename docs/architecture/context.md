# Architecture context (Supabase + Vercel)

## Control Plane
- Implemented as Next.js route handlers under `apps/web/nextjs-app/src/app/api`
- Supabase Postgres is the source of truth
- Uses Supabase Auth for identity (placeholders provided)

## Data Plane
- Uses `jobs` table and artifact/provenance tables to track work
- Serverless routes can enqueue jobs; external workers execute heavy compute

## Scientific Core
- Python kernel + plugin ecosystem remain independent
- Production path: containerized plugin execution + artifact upload to Supabase Storage
