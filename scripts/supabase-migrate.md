# Applying migrations

Option A — Dashboard SQL editor:
- Open Supabase project → SQL editor
- Paste contents of `supabase/migrations/0001_init.sql`
- Run

Option B — Supabase CLI:
- `supabase init`
- Put migrations in `supabase/migrations/`
- `supabase db push`
