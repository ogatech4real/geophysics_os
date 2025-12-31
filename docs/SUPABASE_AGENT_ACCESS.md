# Supabase Access Requirements for AI Agents

## Overview

This document outlines what access and configurations an AI agent needs to work with Supabase for the Geophysics OS project, and what operations are achievable.

---

## 🔑 Required Credentials & Environment Variables

### For Web Application (Next.js)

**Environment Variables Needed:**
```bash
# Public (safe to expose in client-side code)
NEXT_PUBLIC_SUPABASE_URL=https://your-project.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=your-anon-key-here

# Private (server-side only)
SUPABASE_SERVICE_ROLE_KEY=your-service-role-key-here
```

**Where to Find:**
- Supabase Dashboard → Project Settings → API
- `NEXT_PUBLIC_SUPABASE_URL`: Project URL
- `NEXT_PUBLIC_SUPABASE_ANON_KEY`: `anon` `public` key
- `SUPABASE_SERVICE_ROLE_KEY`: `service_role` `secret` key (⚠️ **NEVER expose in client code**)

### For Python Workers

**Environment Variables Needed:**
```bash
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_SERVICE_ROLE_KEY=your-service-role-key-here
WORKER_ID=worker-001  # Optional, auto-generated if not set
```

---

## ✅ What an AI Agent CAN Do (Without Direct Database Access)

### 1. **Read & Analyze Existing Schema**
- ✅ Read migration files (`supabase/migrations/*.sql`)
- ✅ Understand current database structure
- ✅ Identify missing tables, columns, indexes
- ✅ Analyze RLS policies and security configurations

### 2. **Create Migration Files**
- ✅ Generate new SQL migration files
- ✅ Create missing tables (e.g., `datasets` table)
- ✅ Add missing columns, indexes, constraints
- ✅ Create functions, triggers, RLS policies
- ✅ Ensure migrations are idempotent and versioned

### 3. **Analyze & Fix Code Issues**
- ✅ Review API routes that reference database
- ✅ Identify schema mismatches (e.g., API expects `datasets` table that doesn't exist)
- ✅ Fix TypeScript types to match schema
- ✅ Update code to work with correct schema

### 4. **Create Configuration Files**
- ✅ Generate `.env.example` files
- ✅ Create Supabase CLI configuration (`supabase.toml`)
- ✅ Write setup scripts and documentation
- ✅ Create helper scripts for common operations

### 5. **Generate Test Data & Scripts**
- ✅ Create seed SQL files
- ✅ Generate test migration files
- ✅ Write validation queries
- ✅ Create database inspection scripts

---

## ❌ What an AI Agent CANNOT Do (Requires Live Access)

### 1. **Direct Database Operations**
- ❌ Cannot connect to your live Supabase database
- ❌ Cannot run migrations directly on production
- ❌ Cannot query or modify live data
- ❌ Cannot access your Supabase project without credentials

### 2. **Real-time Configuration**
- ❌ Cannot modify Supabase project settings via API
- ❌ Cannot create storage buckets automatically
- ❌ Cannot configure Auth settings
- ❌ Cannot view or modify environment variables in hosting platforms

### 3. **Live Testing**
- ❌ Cannot test migrations against your actual database
- ❌ Cannot verify RLS policies work correctly
- ❌ Cannot test authentication flows
- ❌ Cannot validate storage bucket access

---

## 🛠️ Recommended Workflow for AI Agent Assistance

### Phase 1: Analysis & File Generation (AI Can Do)
1. **Analyze Current State**
   - Read all migration files
   - Identify gaps (e.g., missing `datasets` table)
   - Review API routes for schema expectations

2. **Generate Missing Migrations**
   - Create `0009_datasets_table.sql` migration
   - Ensure proper foreign keys, indexes, RLS policies
   - Make migrations idempotent

3. **Update Code**
   - Fix any code that references missing schema
   - Add proper TypeScript types
   - Update documentation

### Phase 2: Manual Application (You Must Do)
1. **Apply Migrations**
   - Option A: Supabase Dashboard SQL Editor
     - Copy migration SQL
     - Paste into SQL editor
     - Execute
   - Option B: Supabase CLI
     ```bash
     supabase db push
     ```

2. **Verify Configuration**
   - Check environment variables are set
   - Verify storage buckets exist
   - Test authentication flow

3. **Validate**
   - Run test queries
   - Verify RLS policies work
   - Test API endpoints

---

## 📋 Specific Tasks an AI Agent Can Help With

### ✅ Task 1: Create Missing `datasets` Table Migration

**What Agent Can Do:**
- Analyze existing migrations to understand patterns
- Create `supabase/migrations/0009_datasets_table.sql` with:
  - Table definition matching API expectations
  - Foreign keys to `projects` and `workspace`
  - Proper indexes
  - RLS policies matching existing patterns
  - `created_by` column with default

**What You Must Do:**
- Apply the migration to your Supabase project
- Verify the table was created correctly

### ✅ Task 2: Generate Supabase CLI Configuration

**What Agent Can Do:**
- Create `supabase/config.toml` file
- Set up local development configuration
- Define project structure

**What You Must Do:**
- Link to your Supabase project: `supabase link --project-ref your-project-ref`
- Run migrations: `supabase db push`

### ✅ Task 3: Create Environment Variable Template

**What Agent Can Do:**
- Generate `.env.example` file
- Document all required variables
- Add comments explaining each variable

**What You Must Do:**
- Copy `.env.example` to `.env.local`
- Fill in your actual Supabase credentials
- Never commit `.env.local` to git

### ✅ Task 4: Generate Database Inspection Scripts

**What Agent Can Do:**
- Create SQL scripts to verify schema
- Generate queries to check RLS policies
- Create validation queries

**What You Must Do:**
- Run scripts in Supabase SQL editor
- Verify results match expectations

---

## 🔐 Security Considerations

### What Credentials Should Be Shared with AI Agent?

**✅ SAFE to Share:**
- Migration SQL files (already in repository)
- Code files (already in repository)
- Schema structure (public knowledge)
- `.env.example` templates (no real values)

**❌ NEVER Share:**
- `SUPABASE_SERVICE_ROLE_KEY` (bypasses all RLS)
- Production database credentials
- Actual environment variable values
- Supabase project passwords

### Best Practice:
- AI agent works with **file generation only**
- You apply changes manually after review
- Never give AI agent direct database access
- Always review generated migrations before applying

---

## 📝 Example: Creating the Missing `datasets` Table

### What AI Agent Will Generate:

```sql
-- supabase/migrations/0009_datasets_table.sql
-- Create datasets table to store uploaded geophysical data metadata

create table if not exists public.datasets (
  id uuid primary key default uuid_generate_v4(),
  workspace_id uuid not null references public.workspace(id) on delete cascade,
  created_by uuid not null default auth.uid(),
  project_id uuid references public.projects(id) on delete set null,
  method text not null,  -- e.g., 'ert', 'seismic', 'magnetics'
  format text not null,  -- e.g., 'csv', 'syscal', 'segy'
  raw_uri text not null,  -- Storage URI for raw file
  normalized_uri text,  -- Storage URI for normalized/canonical data
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- Indexes for common queries
create index if not exists idx_datasets_project on public.datasets(project_id);
create index if not exists idx_datasets_created_by on public.datasets(created_by);
create index if not exists idx_datasets_method on public.datasets(method);
create index if not exists idx_datasets_workspace on public.datasets(workspace_id);

-- Updated_at trigger
drop trigger if exists trg_datasets_updated on public.datasets;
create trigger trg_datasets_updated
before update on public.datasets
for each row execute function public.set_updated_at();

-- RLS policies (matching existing pattern)
alter table public.datasets enable row level security;

create policy "datasets_own_select" on public.datasets
for select to authenticated
using (
  workspace_id = public.current_workspace_id()
  and created_by = auth.uid()
);

create policy "datasets_own_insert" on public.datasets
for insert to authenticated
with check (
  workspace_id = public.current_workspace_id()
  and created_by = auth.uid()
);

create policy "datasets_own_update" on public.datasets
for update to authenticated
using (
  workspace_id = public.current_workspace_id()
  and created_by = auth.uid()
)
with check (
  workspace_id = public.current_workspace_id()
  and created_by = auth.uid()
);

create policy "datasets_own_delete" on public.datasets
for delete to authenticated
using (
  workspace_id = public.current_workspace_id()
  and created_by = auth.uid()
);
```

### What You Must Do:

1. **Review the migration** (ensure it matches your needs)
2. **Apply to Supabase:**
   - Option A: Copy SQL into Supabase Dashboard → SQL Editor → Run
   - Option B: Use CLI: `supabase db push`
3. **Verify:**
   ```sql
   -- Run in SQL editor to verify
   SELECT * FROM public.datasets LIMIT 0;
   SELECT * FROM pg_policies WHERE tablename = 'datasets';
   ```

---

## 🎯 Summary: Is It Achievable?

### ✅ YES - AI Agent Can:
- **Analyze** your codebase and identify issues
- **Generate** migration files, configs, and scripts
- **Fix** code that references missing schema
- **Create** comprehensive documentation
- **Prepare** everything needed for you to apply

### ❌ NO - AI Agent Cannot:
- **Access** your live Supabase database
- **Run** migrations directly
- **Test** against your actual database
- **Modify** your Supabase project settings

### 🎯 Best Approach:
1. **AI generates files** (migrations, configs, code fixes)
2. **You review** the generated files
3. **You apply** changes manually to your Supabase project
4. **You verify** everything works correctly

This approach gives you **full control** while leveraging AI for **code generation and analysis**.

---

## 📚 Additional Resources

- [Supabase CLI Documentation](https://supabase.com/docs/reference/cli)
- [Supabase Migration Guide](https://supabase.com/docs/guides/database/migrations)
- [Supabase RLS Guide](https://supabase.com/docs/guides/auth/row-level-security)
- [Supabase Storage Policies](https://supabase.com/docs/guides/storage/policies)

