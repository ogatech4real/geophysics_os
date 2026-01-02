# Security Implementation Plan: Public Sign-Up Hardening

**Date:** 2026-01-01  
**Status:** 📋 IMPLEMENTATION PLAN (Not Yet Executed)  
**Purpose:** Comprehensive security hardening plan to make Geophysics OS safe for public sign-up without breaking existing workflows

---

## Executive Summary

This plan addresses critical security vulnerabilities identified in the current codebase to enable safe public sign-up. The implementation will enforce strict data isolation, prevent cross-user data leakage, mitigate bot abuse, and contain costs while maintaining engine purity and existing workflow functionality.

**Key Principles:**
- ✅ Engine stays server-only (no browser imports, no leaking secrets)
- ✅ Supabase RLS-first (database-level enforcement)
- ✅ Defense in depth (API routes + RLS + middleware)
- ✅ Zero breaking changes to existing workflows
- ✅ Per-user tenancy by default (one workspace per user)

---

## Security Audit Findings

### ✅ **Good: Engine Code Isolation**
- **Status:** SECURE
- Engine code (`engine/kernel/python/`) is NOT exposed to frontend
- No imports of engine code in Next.js app
- Engine runs only in Python workers (server-side)

### ✅ **Good: Storage Path Validation**
- **Status:** PARTIALLY SECURE
- Storage signed URLs enforce user prefix (`auth.uid() + "/"`)
- Bucket allowlist needed (currently accepts any bucket from client)

### ⚠️ **Critical: RLS Policies**
- **Status:** VULNERABLE
- Current RLS uses `current_workspace_id()` which returns a SINGLE global workspace
- All authenticated users share the same workspace
- Policies check `created_by = auth.uid()` BUT workspace is shared
- **Risk:** Users can see each other's data if they guess IDs (RLS may not catch all cases)

### ⚠️ **Critical: API Route Authorization**
- **Status:** VULNERABLE
- API routes check auth but don't verify ownership
- `/api/runs/details` fetches run without verifying `created_by`
- `/api/ai/interpret-run` fetches run without verifying ownership
- RLS should protect, but defense-in-depth requires explicit checks

### ⚠️ **Critical: No Rate Limiting**
- **Status:** VULNERABLE
- No rate limiting on any API endpoints
- **CRITICAL:** No rate limiting on auth initiation endpoints (magic link/OTP requests)
- Bot abuse possible (signup, login link spam, run creation, AI calls)
- Cost blowout risk from AI endpoint abuse
- Auth endpoint spam degrades email deliverability

### ⚠️ **Critical: No Trust Tier Gating**
- **Status:** VULNERABLE
- No trust-tier gating for expensive operations
- No account age checks
- Bots can create accounts and immediately abuse expensive endpoints
- **Note:** Passwordless auth (magic link/OTP) means email confirmation happens via login, not separate verification step

### ⚠️ **Critical: No Usage Caps**
- **Status:** VULNERABLE
- No daily usage limits for AI endpoints
- No cost containment for expensive operations
- Free tier abuse possible

### ⚠️ **Critical: Storage Bucket Allowlist**
- **Status:** VULNERABLE
- Storage routes accept arbitrary `bucket` from client
- Should hardcode/allowlist buckets

### ⚠️ **Critical: No Security Headers**
- **Status:** VULNERABLE
- No CSP, X-Frame-Options, or other security headers
- XSS and clickjacking risks

### ⚠️ **Critical: No Audit Logging**
- **Status:** VULNERABLE
- No logging of security events
- Cannot detect attacks or abuse patterns

---

## Part 0: Tenancy Model Decision

### Decision: **Model A (Per-User Tenancy) with Workspace Abstraction**

**Rationale:**
- Safest for public sign-up
- Simplest to implement
- Each user gets their own workspace automatically
- Future: Can add multi-user workspaces as separate feature

**Implementation:**
- On user signup: Create unique workspace for user
- Store workspace_id in user metadata or separate `user_workspaces` table
- Update RLS policies to use per-user workspace
- Migrate existing data: Assign each user their own workspace

**Schema Changes:**
```sql
-- New table: user_workspaces (one-to-one: user -> workspace)
CREATE TABLE public.user_workspaces (
  user_id uuid PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
  workspace_id uuid NOT NULL REFERENCES public.workspace(id) ON DELETE CASCADE,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE(workspace_id)
);

-- Function: get_user_workspace_id() (SECURITY DEFINER with safe search_path)
CREATE OR REPLACE FUNCTION public.get_user_workspace_id()
RETURNS uuid
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
  SELECT workspace_id
  FROM public.user_workspaces
  WHERE user_id = auth.uid()
$$;
```

**Migration Strategy:**
1. Create `user_workspaces` table
2. For each existing user: create workspace + link
3. For new users: trigger creates workspace on signup
4. Update RLS policies to use `get_user_workspace_id()` instead of `current_workspace_id()`

---

## Part 1: Supabase RLS Hardening (Highest Priority)

### 1.1 Current State Analysis

**Current RLS Policies:**
- Use `current_workspace_id()` which returns SINGLE global workspace
- Check `created_by = auth.uid()` for ownership
- **Problem:** All users share workspace, so policies are weaker than intended

**Tables Requiring RLS:**
- `runs` ✅ (has RLS, but shared workspace)
- `artifacts` ✅ (has RLS, but shared workspace)
- `projects` ✅ (has RLS, but shared workspace)
- `jobs` ✅ (has RLS, but shared workspace)
- `datasets` ⚠️ (need to check if exists and has RLS)

### 1.2 Migration: Per-User Workspace Model

**File:** `supabase/migrations/0014_per_user_workspace.sql`

**Changes:**
1. Create `user_workspaces` table
2. Create `get_user_workspace_id()` function (security-definer)
3. Migrate existing users (create workspace per user)
4. Update RLS policies to use per-user workspace
5. Add trigger for new user signup
6. **CRITICAL:** Add DB triggers to stamp `created_by` and `workspace_id` on INSERT
7. **CRITICAL:** Add constraints to prevent UPDATE of ownership fields
8. **CRITICAL:** Add indexes for RLS performance

**Key Policies:**
```sql
-- Example: runs_own_select
-- Short-term: check both workspace_id and created_by (1:1 user-workspace)
-- Future: workspace_id alone will be sufficient for team workspaces
CREATE POLICY "runs_own_select" ON public.runs
FOR SELECT TO authenticated
USING (
  workspace_id = public.get_user_workspace_id()
  AND created_by = auth.uid()  -- Keep for now, remove when teams added
);
```

**DB Triggers (Non-Negotiable):**
```sql
-- Trigger to stamp created_by and workspace_id on INSERT
-- Prevents client-side spoofing entirely
-- CRITICAL: SECURITY DEFINER functions must set search_path
CREATE OR REPLACE FUNCTION public.stamp_tenant_fields()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
  NEW.created_by := auth.uid();
  NEW.workspace_id := public.get_user_workspace_id();
  RETURN NEW;
END;
$$;

CREATE TRIGGER stamp_runs_tenant_fields
  BEFORE INSERT ON public.runs
  FOR EACH ROW
  EXECUTE FUNCTION public.stamp_tenant_fields();

-- Repeat for artifacts, projects, jobs, datasets
```

**RLS on user_workspaces (Prevent Enumeration):**
```sql
-- Enable RLS on user_workspaces to prevent users from enumerating other users' workspace mappings
ALTER TABLE public.user_workspaces ENABLE ROW LEVEL SECURITY;

CREATE POLICY "user_workspaces_self_select"
ON public.user_workspaces
FOR SELECT TO authenticated
USING (user_id = auth.uid());
```

**Constraints:**
```sql
-- Prevent updating ownership fields
CREATE OR REPLACE FUNCTION public.prevent_tenant_field_updates()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
  IF OLD.created_by IS DISTINCT FROM NEW.created_by THEN
    RAISE EXCEPTION 'Cannot update created_by';
  END IF;
  IF OLD.workspace_id IS DISTINCT FROM NEW.workspace_id THEN
    RAISE EXCEPTION 'Cannot update workspace_id';
  END IF;
  RETURN NEW;
END;
$$;

CREATE TRIGGER prevent_runs_tenant_updates
  BEFORE UPDATE ON public.runs
  FOR EACH ROW
  EXECUTE FUNCTION public.prevent_tenant_field_updates();
```

**Indexes (Performance Critical):**
```sql
-- RLS performance indexes
CREATE INDEX IF NOT EXISTS idx_runs_workspace_id ON public.runs(workspace_id);
CREATE INDEX IF NOT EXISTS idx_runs_created_by ON public.runs(created_by);
CREATE INDEX IF NOT EXISTS idx_runs_workspace_created ON public.runs(workspace_id, created_by);

-- Repeat for artifacts, projects, jobs, datasets
```

### 1.3 Defense Policies (Prevent Tampering)

**DB-Level Enforcement (Primary Defense):**
- **Triggers stamp ownership fields** on INSERT (prevents client spoofing)
- **Triggers block updates** to ownership fields (prevents tampering)
- **Constraints enforce NOT NULL** on ownership fields

**RLS Policies (Secondary Defense):**
- RLS policies enforce workspace_id match on SELECT/INSERT/UPDATE/DELETE
- Policies use `WITH CHECK` to prevent inserting rows with wrong workspace_id
- Policies use `USING` to prevent accessing rows from other workspaces

**Example:**
```sql
-- RLS policy (defense-in-depth, but triggers are primary)
CREATE POLICY "runs_own_insert_defense" ON public.runs
FOR INSERT TO authenticated
WITH CHECK (
  workspace_id = public.get_user_workspace_id()
  AND created_by = auth.uid()
);

-- Note: DB triggers will stamp these fields anyway, but RLS provides defense-in-depth
```

### 1.4 Datasets Table RLS

**Check if `datasets` table exists and add RLS if missing:**
- Add `workspace_id` and `created_by` columns
- Enable RLS
- Create policies matching other tables

### 1.5 Deliverables

- [ ] Migration `0014_per_user_workspace.sql`
- [ ] `get_user_workspace_id()` function with `SECURITY DEFINER` and `SET search_path = public`
- [ ] DB triggers to stamp `created_by` and `workspace_id` on INSERT (with `SET search_path = public`)
- [ ] DB triggers to prevent UPDATE of ownership fields
- [ ] Indexes on all RLS filter columns (workspace_id, created_by, composite)
- [ ] RLS on `user_workspaces` table (prevent enumeration)
- [ ] Updated RLS policies for all tables
- [ ] Signup trigger for workspace creation
- [ ] Test: User A cannot see User B's data
- [ ] Test: Client cannot spoof `created_by` or `workspace_id` (triggers enforce)

---

## Part 2: Auth Onboarding Hardening (Passwordless-Compatible)

### 2.1 Trust Tier Gate (Passwordless-Compatible)

**CRITICAL CORRECTION:** For passwordless auth (magic link/OTP), email confirmation happens via login, not a separate verification step. Frame this as "trust tiering" not "email verification UX".

**Gate expensive actions until ALL of these are true:**
- User is authenticated (has active session)
- Account age >= 10 minutes (configurable, prevents immediate abuse)
- Daily usage limit not exceeded
- Turnstile/anti-abuse score is acceptable (if available)

**Optional (only if Supabase doesn't confirm emails via magic link reliably):**
- `user.email_confirmed_at IS NOT NULL`

**Implementation:**
- Create trust tier check helper
- Block expensive endpoints until trust tier requirements met
- Show UI message: "Account must be at least 10 minutes old to use AI features"

**Endpoints Requiring Trust Tier:**
- `/api/ai/*` (AI interpretation) - **REQUIRED**
- `/api/runs` POST (run creation - optional, can be lenient)
- `/api/storage/*` (storage access - optional)

### 2.2 CAPTCHA for Signup AND Login Initiation

**CRITICAL:** Rate limit auth initiation endpoints (where bots attack)

**Implementation:**
- Use Cloudflare Turnstile (easiest, free tier)
- Add to signup form
- **ALSO add to login initiation** (magic link/OTP request)
- Verify token server-side before creating account or sending magic link

**Files:**
- `apps/web/nextjs-app/src/app/login/page.tsx` (add Turnstile widget)
- `apps/web/nextjs-app/src/app/api/auth/signup/route.ts` (verify token)
- `apps/web/nextjs-app/src/app/api/auth/magic-link/route.ts` (verify token + rate limit)

### 2.3 Anti-Abuse Controls

**Store in `auth.users` metadata or new table:**
- `signup_ip` (from request headers)
- `user_agent`
- `created_at`
- `email_confirmed_at` (set by Supabase on magic link completion)

**Block Patterns:**
- Multiple signups from same IP (rate limit: 3/hour)
- Suspicious user agents (bot patterns)
- Email domain patterns (temporary email services - optional, but high ROI)

### 2.4 Auth Endpoint Abuse Controls (CRITICAL - Most Important for Public Signup)

**This is where bots attack: auth initiation endpoints**

**Rate Limits (Per IP + Per Email):**
- **Magic link / OTP initiation:** 3/min per IP, 5/hour per email
- **OTP resend:** 2/min per IP, 3/hour per email
- **Signup:** 3/hour per IP, 1/day per email

**Implementation:**
- **CRITICAL:** Per-email rate limiting must be done in **route handlers**, not middleware
  - Middleware runs on Edge and cannot safely parse request body
  - Route handlers can normalize email and rate limit by `email:<normalized>` in Upstash
- IP-based rate limiting can be done in middleware (already implemented)
- Log all auth initiation attempts to `security_events` table (in route handlers)
- Detect burst patterns (e.g., 10+ requests in 1 minute from same IP)

**Files:**
- `apps/web/nextjs-app/src/middleware.ts` (IP-based rate limiting for auth endpoints)
- `apps/web/nextjs-app/src/lib/rate-limit/auth-limits.ts` (auth-specific limiters)
- `apps/web/nextjs-app/src/app/api/auth/magic-link/route.ts` (per-email rate limit + Turnstile + logging)
- `apps/web/nextjs-app/src/app/api/auth/signup/route.ts` (per-email rate limit + Turnstile + logging)

**Example Route Handler Implementation:**
```typescript
// apps/web/nextjs-app/src/app/api/auth/magic-link/route.ts
export async function POST(req: Request) {
  const body = await req.json();
  const email = normalizeEmail(body.email); // Normalize email
  
  // Per-email rate limiting (in route handler, not middleware)
  const emailLimiter = await emailRateLimit.limit(`email:${email}`);
  if (!emailLimiter.success) {
    await logSecurityEvent(supabase, "rate_limit_hit", "login", {
      email,
      limiter: "auth_email",
    }, null, null, req, "auth_email");
    return NextResponse.json({ error: "Rate limit exceeded" }, { status: 429 });
  }
  
  // IP-based rate limiting (already done in middleware, but can double-check here)
  // ... rest of handler
}
```

**Temporary Email Domain Blocklist (Optional but High ROI):**
- Block known temporary email services
- Store in config or DB table
- Return friendly error: "Please use a permanent email address"

### 2.5 Deliverables

- [ ] Trust tier gate helper (account age + usage limits)
- [ ] Cloudflare Turnstile on signup AND login initiation
- [ ] Auth endpoint rate limiting (per IP + per email)
- [ ] Signup metadata tracking
- [ ] Burst pattern detection
- [ ] Temporary email blocklist (optional)

---

## Part 3: Next.js API Route Hardening

### 3.1 Current State Analysis

**API Routes Requiring Hardening:**
- `/api/runs` (GET, POST)
- `/api/runs/details` (GET)
- `/api/runs/download-zip` (POST)
- `/api/artifacts` (GET)
- `/api/storage/signed-upload` (POST)
- `/api/storage/signed-download` (POST)
- `/api/ai/interpret-run` (POST)
- `/api/datasets` (GET, POST)
- `/api/projects` (GET, POST)
- `/api/jobs` (GET)

**Issues Found:**
- No explicit ownership verification (relies on RLS only)
- No rate limiting
- No payload size limits
- No request validation beyond basic checks

### 3.2 Auth Helper Function

**Create:** `apps/web/nextjs-app/src/lib/auth/require-auth.ts`

```typescript
export async function requireAuth(supabase: any) {
  const { data: authData, error: authErr } = await supabase.auth.getUser();
  if (authErr || !authData.user) {
    throw new Error("Unauthorized");
  }
  return authData.user;
}

/**
 * Trust tier gate: requires authenticated session + account age + usage limits.
 * For passwordless auth, email confirmation happens via login, not separate verification.
 * Optional: check email_confirmed_at only if Supabase doesn't confirm emails via magic link reliably.
 */
export async function requireTrustTier(
  supabase: any,
  minAgeMinutes: number = 10
) {
  const user = await requireAuth(supabase);
  
  // Check account age
  const accountAge = Date.now() - new Date(user.created_at).getTime();
  const minAgeMs = minAgeMinutes * 60 * 1000;
  if (accountAge < minAgeMs) {
    throw new Error(`Account must be at least ${minAgeMinutes} minutes old`);
  }
  
  // Optional: email confirmation check (only if needed)
  // if (!user.email_confirmed_at) {
  //   throw new Error("Email confirmation required");
  // }
  
  return user;
}
```

### 3.3 Ownership Verification Pattern (Efficient)

**CRITICAL CORRECTION:** Don't create extra DB queries. Rely on RLS + minimal select.

**Better Pattern:**
- Use RLS for row access (database-level enforcement)
- Use `.select("id").eq("id", runId).single()` under user session
- If RLS blocks access, query returns nothing → forbidden
- No separate "ownership verification helper" query required

**Create:** `apps/web/nextjs-app/src/lib/auth/verify-ownership.ts`

```typescript
/**
 * Verify ownership by attempting to select row under user session.
 * RLS will block if user doesn't own the row.
 * Returns true if row exists and user has access, false otherwise.
 */
export async function verifyRunOwnership(
  supabase: any,
  runId: string
): Promise<boolean> {
  // Minimal query: RLS enforces access
  const { data, error } = await supabase
    .from("runs")
    .select("id")  // Only select id, not full row
    .eq("id", runId)
    .single();
  
  // If RLS blocks, data will be null
  return !error && data !== null;
}
```

**Benefits:**
- Defense-in-depth (RLS + explicit check)
- Efficient (no extra query, just minimal select)
- Consistent error handling

### 3.4 Update All API Routes

**Pattern for each route:**
1. Call `requireAuth()` or `requireTrustTier()` (for expensive ops)
2. Validate request schema (zod) and payload size
3. Validate ID format (UUID check)
4. Use RLS-protected query (defense-in-depth, but efficient)
5. Use server-side user_id (never trust client)
6. Consistent error shaping (avoid leaking table names / SQL errors)
   - **Note:** Return 404 for forbidden resource access to avoid resource enumeration

**Example: `/api/runs/details`**
```typescript
import { z } from "zod";

const RunIdSchema = z.string().uuid();

export async function GET(req: Request) {
  const supabase = supabaseServer();
  const user = await requireAuth(supabase);
  
  const url = new URL(req.url);
  const run_id = url.searchParams.get("run_id");
  
  // Validate UUID format
  const validatedId = RunIdSchema.safeParse(run_id);
  if (!validatedId.success) {
    return NextResponse.json({ error: "Invalid run_id format" }, { status: 400 });
  }
  
  // RLS-protected query: if user doesn't own, returns null
  const { data: run, error: runErr } = await supabase
    .from("runs")
    .select("*")
    .eq("id", validatedId.data)
    .single();
  
  if (runErr || !run) {
    // Return 404 for forbidden access to avoid resource enumeration
    // (Don't leak whether run exists or user lacks access)
    return NextResponse.json({ error: "Run not found" }, { status: 404 });
  }
  
  // RLS already verified ownership, proceed
  // ... rest of handler
}
```

**Request Validation Helpers:**
```typescript
// apps/web/nextjs-app/src/lib/validation/request.ts
export function validatePayloadSize(body: any, maxSizeBytes: number): void {
  const size = JSON.stringify(body).length;
  if (size > maxSizeBytes) {
    throw new Error(`Payload too large: ${size} bytes (max: ${maxSizeBytes})`);
  }
}

export function validateUUID(id: string, fieldName: string): string {
  const uuidRegex = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
  if (!uuidRegex.test(id)) {
    throw new Error(`Invalid ${fieldName} format`);
  }
  return id;
}
```

### 3.5 Deliverables

- [ ] `require-auth.ts` helper
- [ ] `require-trust-tier.ts` helper (account age + usage limits)
- [ ] Efficient ownership verification pattern (RLS + minimal select)
- [ ] Request validation helpers (zod schemas, UUID validation, payload size)
- [ ] Updated all API routes with validation + RLS-protected queries
- [ ] Consistent error shaping (no info disclosure)

---

## Part 4: Rate Limiting Middleware

### 4.1 Rate Limiting Strategy

**Approach:** Use Upstash Redis (best) or Vercel Edge Config (ok)

**Why Upstash:**
- Persistent across deployments
- Per-user and per-IP limits
- Free tier available
- Easy integration

### 4.2 Implementation

**Create:** `apps/web/nextjs-app/src/lib/rate-limit.ts`

```typescript
import { Ratelimit } from "@upstash/ratelimit";
import { Redis } from "@upstash/redis";

const redis = new Redis({
  url: process.env.UPSTASH_REDIS_REST_URL!,
  token: process.env.UPSTASH_REDIS_REST_TOKEN!,
});

// Per-IP rate limiter
export const ipRateLimit = new Ratelimit({
  redis,
  limiter: Ratelimit.slidingWindow(30, "1 m"), // 30 req/min per IP
  analytics: true,
});

// Per-user rate limiter
export const userRateLimit = new Ratelimit({
  redis,
  limiter: Ratelimit.slidingWindow(60, "1 m"), // 60 req/min per user
  analytics: true,
});
```

### 4.3 Middleware Integration

**Update:** `apps/web/nextjs-app/src/middleware.ts`

**Rate Limits by Endpoint:**
- **Auth endpoints (CRITICAL):**
  - `/api/auth/signup`: 3/hour per IP, 1/day per email
  - `/api/auth/magic-link`: 3/min per IP, 5/hour per email
  - `/api/auth/otp-resend`: 2/min per IP, 3/hour per email
- **Expensive endpoints:**
  - `/api/ai/*`: 10 req/min per user, 5 req/min per IP
  - `/api/storage/signed-upload`: 20 req/min per user, 10 req/min per IP (stricter)
  - `/api/storage/signed-download`: 30 req/min per user, 15 req/min per IP
- **Standard endpoints:**
  - `/api/runs` POST: 20 req/min per user, 10 req/min per IP
  - `/api/runs` GET: 60 req/min per user, 30 req/min per IP
  - Other endpoints: 60 req/min per user, 30 req/min per IP

**Note on Public Endpoints:**
- Do NOT rate-limit public docs pages unless under attack
- Rate-limit only: `/api/auth/*`, `/api/ai/*`, `/api/storage/*`, `/api/runs/*` (write-heavy)

**Implementation:**
```typescript
export async function middleware(req: NextRequest) {
  // ... existing auth checks ...
  
  const path = req.nextUrl.pathname;
  
  // Stable IP extraction (Vercel-compatible)
  const forwardedFor = req.headers.get("x-forwarded-for");
  const ip = forwardedFor ? forwardedFor.split(",")[0].trim() : (req.ip ?? "unknown");
  
  // Rate limit auth endpoints (CRITICAL - where bots attack)
  // Note: Per-email rate limiting must be done in route handlers (not middleware)
  // because middleware runs on Edge and cannot safely parse request body
  if (path.startsWith("/api/auth/")) {
    const { success, limit, remaining } = await ipRateLimit.limit(`auth:${ip}`);
    if (!success) {
      // Do NOT write to DB from middleware (Edge runtime constraints)
      // Logging will happen in route handlers
      return NextResponse.json(
        { error: "Rate limit exceeded" },
        { status: 429, headers: { "X-RateLimit-Limit": limit.toString() } }
      );
    }
  }
  
  // Rate limit expensive endpoints (if authenticated)
  if (user && path.startsWith("/api/ai/")) {
    const { success, limit, remaining } = await userRateLimit.limit(`ai:${user.id}`);
    if (!success) {
      // Do NOT write to DB from middleware (Edge runtime constraints)
      // Logging will happen in route handlers
      return NextResponse.json(
        { error: "Rate limit exceeded" },
        { status: 429, headers: { "X-RateLimit-Limit": limit.toString() } }
      );
    }
  }
  
  // ... rest of middleware ...
}
```

### 4.4 Fallback (No Upstash)

**If Upstash not available:**
- Use in-memory limiter (resets on deploy)
- Or Vercel Edge Config (limited but better than nothing)

### 4.5 Deliverables

- [ ] Rate limiting utility (`rate-limit.ts`)
- [ ] Updated middleware with rate limits (IP-based only)
- [ ] Per-email rate limiting in auth route handlers (not middleware)
- [ ] Environment variables for Upstash
- [ ] Fallback implementation
- [ ] Test: Rate limit triggers correctly
- [ ] Test: Per-email rate limiting works in auth routes

---

## Part 5: Storage Signed URL Hardening

### 5.1 Bucket Allowlist

**Current Issue:** Accepts arbitrary `bucket` from client

**Fix:** Hardcode allowed buckets

**Update:** `apps/web/nextjs-app/src/app/api/storage/signed-upload/route.ts`

```typescript
const ALLOWED_BUCKETS = ["artifacts", "datasets-raw", "datasets-norm"] as const;

export async function POST(req: Request) {
  // ... auth check ...
  
  const body = await req.json().catch(() => ({}));
  const bucket = body.bucket as string;
  const path = body.path as string;
  
  if (!bucket || !path) {
    return NextResponse.json({ error: "bucket and path are required" }, { status: 400 });
  }
  
  // CRITICAL: Enforce bucket allowlist
  if (!ALLOWED_BUCKETS.includes(bucket as any)) {
    return NextResponse.json({ error: "Invalid bucket" }, { status: 400 });
  }
  
  // ... rest of handler ...
}
```

### 5.2 Path Validation Enhancement

**Current:** Checks `path.startsWith(uidPrefix)`

**Enhance:**
- Validate path format (no `..`, no absolute paths)
- Enforce file extensions (for uploads)
- Max path length
- Sanitize path (remove dangerous characters)

**Update:** `apps/web/nextjs-app/src/lib/storage/validate-path.ts`

```typescript
export function validateStoragePath(path: string, userId: string): { valid: boolean; error?: string } {
  // Must start with user ID
  const uidPrefix = userId + "/";
  if (!path.startsWith(uidPrefix)) {
    return { valid: false, error: "Path must start with user ID" };
  }
  
  // No path traversal
  if (path.includes("..") || path.includes("//")) {
    return { valid: false, error: "Invalid path format" };
  }
  
  // Max length
  if (path.length > 500) {
    return { valid: false, error: "Path too long" };
  }
  
  return { valid: true };
}
```

### 5.3 Content-Type Enforcement

**For Uploads:**
- Only allow safe MIME types per bucket
- Reject executables, HTML, JS files
- Validate file extension matches content-type

**Update:** `apps/web/nextjs-app/src/lib/storage/allowed-types.ts`

```typescript
const ALLOWED_TYPES_BY_BUCKET: Record<string, string[]> = {
  "artifacts": [
    "application/json",
    "image/png",
    "image/jpeg",
    "application/pdf",
    "application/zip",
    "application/x-hdf5",
    // ... other safe types
  ],
  "datasets-raw": [
    "text/csv",
    "application/json",
    "text/plain",
    // ... data file types
  ],
  "datasets-norm": [
    "application/json",
    "text/plain",
  ],
};

export function isAllowedContentType(bucket: string, contentType: string): boolean {
  const allowed = ALLOWED_TYPES_BY_BUCKET[bucket];
  if (!allowed) return false;
  return allowed.includes(contentType);
}
```

### 5.4 File Size Limits

**Enforce max file size per bucket:**
- `artifacts`: 100 MB max
- `datasets-raw`: 500 MB max
- `datasets-norm`: 50 MB max

### 5.5 Expanded Threat Model (Additional Hardening)

**Signed URL TTL Limits:**
- Upload URLs: 60 seconds (short-lived)
- Download URLs: 120 seconds (slightly longer for user convenience)
- Prevent URL reuse/abuse

**File Count Limits:**
- Max files per run: 100
- Max files per day per user: 1000
- Track in `usage_limits` table

**Object Key Prefix Scheme:**
- Enforce strict prefix: `userId/runId/...` or `userId/datasetId/...`
- Prevent random key generation under user root
- Reject paths that don't match expected patterns

**Disallow Dangerous File Types:**
- Block HTML, SVG, JS files in `artifacts` bucket
- Prevent XSS-by-file-upload attacks
- Whitelist safe types only (JSON, PNG, PDF, ZIP, etc.)

**Implementation:**
```typescript
// Enforce prefix scheme
const ALLOWED_PREFIXES = [
  `${userId}/`,  // User root (for datasets)
];

// For run artifacts, require: userId/runId/...
if (bucket === "artifacts") {
  const runIdMatch = path.match(new RegExp(`^${userId}/([^/]+)/`));
  if (!runIdMatch) {
    return NextResponse.json({ error: "Invalid artifact path format" }, { status: 400 });
  }
}

// Check file count limits
const fileCount = await getFileCountForRun(supabase, userId, runId);
if (fileCount >= 100) {
  return NextResponse.json({ error: "File count limit exceeded" }, { status: 429 });
}
```

### 5.6 Deliverables

- [ ] Bucket allowlist enforcement
- [ ] Enhanced path validation
- [ ] Content-type enforcement (whitelist safe types)
- [ ] File size limits
- [ ] Signed URL TTL limits (60s upload, 120s download)
- [ ] File count limits (per run, per day)
- [ ] Object key prefix scheme enforcement
- [ ] Block dangerous file types (HTML, SVG, JS)
- [ ] Test: Reject invalid buckets/paths/types/prefixes

---

## Part 6: AI / Expensive Routes Cost Containment

### 6.1 Usage Limits Table

**Create:** `supabase/migrations/0015_usage_limits.sql`

```sql
CREATE TABLE public.usage_limits (
  user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  day date NOT NULL DEFAULT CURRENT_DATE,
  ai_requests int NOT NULL DEFAULT 0,
  ai_tokens_used bigint NOT NULL DEFAULT 0,
  run_creations int NOT NULL DEFAULT 0,
  storage_uploads_mb bigint NOT NULL DEFAULT 0,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (user_id, day)  -- Composite primary key (allows multiple days per user)
);

CREATE INDEX idx_usage_limits_user_day ON public.usage_limits(user_id, day);
```

### 6.2 Usage Limits Configuration

**Free Tier Limits (configurable):**
- AI requests: 50/day
- AI tokens: 100,000/day
- Run creations: 100/day
- Storage uploads: 1 GB/day

### 6.3 Usage Check Helper

**Create:** `apps/web/nextjs-app/src/lib/usage/check-limits.ts`

```typescript
export async function checkUsageLimit(
  supabase: any,
  userId: string,
  limitType: "ai_requests" | "ai_tokens" | "run_creations" | "storage_uploads_mb",
  amount: number
): Promise<{ allowed: boolean; remaining: number; limit: number }> {
  const today = new Date().toISOString().split("T")[0];
  
  // Get or create usage record
  const { data: usage, error } = await supabase
    .from("usage_limits")
    .select("*")
    .eq("user_id", userId)
    .eq("day", today)
    .single();
  
  if (error && error.code !== "PGRST116") { // Not found is ok
    throw error;
  }
  
  const current = usage?.[limitType] ?? 0;
  const limits = {
    ai_requests: 50,
    ai_tokens: 100000,
    run_creations: 100,
    storage_uploads_mb: 1024, // 1 GB
  };
  
  const limit = limits[limitType];
  const remaining = Math.max(0, limit - current);
  const allowed = (current + amount) <= limit;
  
  return { allowed, remaining, limit };
}
```

### 6.4 Update AI Endpoint

**Update:** `apps/web/nextjs-app/src/app/api/ai/interpret-run/route.ts`

```typescript
export async function POST(req: Request) {
  const supabase = supabaseServer();
  // Use trust tier gate (account age + usage limits), not email verification
  const user = await requireTrustTier(supabase, 10); // Require 10 min account age
  
  // Check usage limit
  const { allowed, remaining } = await checkUsageLimit(
    supabase,
    user.id,
    "ai_requests",
    1
  );
  
  if (!allowed) {
    return NextResponse.json(
      { error: "Daily AI request limit exceeded", remaining },
      { status: 429 }
    );
  }
  
  // ... rest of handler ...
  
  // Increment usage after successful call
  await incrementUsage(supabase, user.id, "ai_requests", 1);
  // Also track tokens if available from OpenAI response
}
```

### 6.5 Trust Tier Gate (Combines Account Age + Usage Limits)

**Note:** Account age check is now part of `requireTrustTier()` helper (see Part 3.2).
No separate `requireAccountAge()` function needed.

### 6.6 Deliverables

- [ ] `usage_limits` table migration
- [ ] Usage check helpers
- [ ] Updated AI endpoint with limits
- [ ] Account age checks
- [ ] Test: Limits enforced correctly

---

## Part 7: Frontend Data Exposure Audit

### 7.1 Environment Variables Audit

**Check all env vars:**
- ✅ `NEXT_PUBLIC_SUPABASE_URL` - OK (public)
- ✅ `NEXT_PUBLIC_SUPABASE_ANON_KEY` - OK (public, RLS-protected)
- ✅ `SUPABASE_SERVICE_ROLE_KEY` - OK (server-only, not NEXT_PUBLIC_)
- ✅ `OPENAI_API_KEY` - OK (server-only)

**Action:** Verify no secrets are prefixed with `NEXT_PUBLIC_`

### 7.2 Service Role Key Usage

**Current:** Used in `apps/web/nextjs-app/src/lib/supabase/admin.ts`

**Check:** Only used server-side, never exposed to client

**Action:** Audit all usages of `supabaseAdmin()` to ensure server-only

### 7.3 API Response Sanitization

**Ensure API responses don't leak:**
- User IDs (OK to return, but be consistent)
- Internal IDs (OK)
- Error messages (sanitize to avoid info disclosure)

### 7.4 Deliverables

- [ ] Environment variable audit report
- [ ] Service role key usage audit
- [ ] API response sanitization review

---

## Part 8: Security Headers

### 8.1 Next.js Headers Configuration (Phased Approach)

**CRITICAL CORRECTION:** CSP with `unsafe-inline` and `unsafe-eval` is not "hardened", it's "baseline". Split into two phases.

**Phase 0 (Now): Minimal Headers (Low Risk)**
- X-Frame-Options, nosniff, referrer-policy, permissions-policy, HSTS
- Basic CSP (with unsafe-inline/eval for compatibility)
- Label as "transitional" with path to strict CSP

**Phase 1 (After Stabilizing): Strict CSP with Nonces**
- Remove `unsafe-eval`
- Replace `unsafe-inline` with nonce-based scripts (Next.js supports with work)
- Tighten `connect-src` to only what you use

**Update:** `apps/web/nextjs-app/next.config.mjs`

```javascript
const nextConfig = {
  reactStrictMode: true,
  experimental: {
    optimizePackageImports: ["framer-motion"],
  },
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          {
            key: "X-Frame-Options",
            value: "DENY",
          },
          {
            key: "X-Content-Type-Options",
            value: "nosniff",
          },
          {
            key: "Referrer-Policy",
            value: "strict-origin-when-cross-origin",
          },
          {
            key: "Permissions-Policy",
            value: "camera=(), microphone=(), geolocation=()",
          },
          {
            key: "Content-Security-Policy",
            // PHASE 0: Transitional CSP (allows unsafe-inline/eval for Next.js compatibility)
            // TODO: Phase 1 - Replace with nonce-based strict CSP
            value: [
              "default-src 'self'",
              "script-src 'self' 'unsafe-eval' 'unsafe-inline'", // Phase 0: Needed for Next.js
              "style-src 'self' 'unsafe-inline'", // Phase 0: Needed for Tailwind
              "img-src 'self' data: https:",
              "font-src 'self' data:",
              "connect-src 'self' https://*.supabase.co https://api.openai.com",
              "frame-src 'self' https://challenges.cloudflare.com", // Turnstile
            ].join("; "),
          },
          {
            key: "Strict-Transport-Security",
            value: "max-age=31536000; includeSubDomains", // Only if HTTPS
          },
        ],
      },
    ];
  },
};
```

### 8.2 Phase 1: Strict CSP (Future)

**After UI stabilizes, implement strict CSP:**
- Use Next.js nonce support
- Remove `unsafe-eval` and `unsafe-inline`
- Tighten `connect-src` to exact domains needed
- Test thoroughly (CSP breaks are hard to debug)

### 8.3 Deliverables

- [ ] Updated `next.config.mjs` with Phase 0 headers (minimal, low risk)
- [ ] Label CSP as "Phase 0 transitional"
- [ ] Test: Headers present in responses
- [ ] CSP compatibility check (ensure app still works)
- [ ] Document Phase 1 plan (strict CSP with nonces)

---

## Part 9: Observability & Audit Logging

### 9.1 Security Events Table

**Create:** `supabase/migrations/0016_security_events.sql`

```sql
CREATE TABLE public.security_events (
  id uuid PRIMARY KEY DEFAULT uuid_generate_v4(),
  event_type text NOT NULL, -- 'rate_limit_hit', 'blocked_request', 'suspicious_signup', etc.
  user_id uuid REFERENCES auth.users(id) ON DELETE SET NULL,
  workspace_id uuid REFERENCES public.workspace(id) ON DELETE SET NULL,
  ip_address inet,
  user_agent text,
  endpoint text,
  action text, -- 'signup', 'login', 'initiate_ai', 'signed_upload', etc.
  rate_limit_bucket text, -- Which limiter triggered (e.g., 'auth_ip', 'ai_user')
  request_id text, -- Correlation ID for tracing
  details jsonb,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_security_events_type ON public.security_events(event_type);
CREATE INDEX idx_security_events_user ON public.security_events(user_id);
CREATE INDEX idx_security_events_workspace ON public.security_events(workspace_id);
CREATE INDEX idx_security_events_created ON public.security_events(created_at);
CREATE INDEX idx_security_events_action ON public.security_events(action);
CREATE INDEX idx_security_events_request_id ON public.security_events(request_id);
```

**Daily Security Digest Query:**
```sql
-- Query for daily triage
SELECT 
  event_type,
  action,
  COUNT(*) as count,
  COUNT(DISTINCT ip_address) as unique_ips,
  COUNT(DISTINCT user_id) as unique_users
FROM public.security_events
WHERE created_at >= CURRENT_DATE
GROUP BY event_type, action
ORDER BY count DESC;
```

### 9.2 Audit Logging Helper

**CRITICAL:** Do NOT write to DB from middleware (Edge runtime constraints). Logging should happen in API route handlers.

**Create:** `apps/web/nextjs-app/src/lib/audit/log-event.ts`

```typescript
import { randomUUID } from "crypto";

/**
 * Log security events. Call from API route handlers, NOT middleware.
 * Middleware runs on Edge and cannot reliably write to Supabase DB.
 */
export async function logSecurityEvent(
  supabase: any,
  eventType: string,
  action: string,
  details: Record<string, any>,
  userId?: string,
  workspaceId?: string,
  req?: Request,
  rateLimitBucket?: string
) {
  const requestId = randomUUID(); // Correlation ID
  
  // Extract IP (stable strategy for Vercel)
  const forwardedFor = req?.headers.get("x-forwarded-for");
  const ip = forwardedFor ? forwardedFor.split(",")[0].trim() : null;
  
  await supabase.from("security_events").insert({
    event_type: eventType,
    action,
    user_id: userId,
    workspace_id: workspaceId,
    ip_address: ip,
    user_agent: req?.headers.get("user-agent") ?? null,
    endpoint: req?.url ?? null,
    rate_limit_bucket: rateLimitBucket,
    request_id: requestId,
    details,
  });
  
  return requestId; // Return for correlation
}
```

**Alternative (Fire-and-Forget):**
If you need logging from middleware, use a lightweight internal HTTP endpoint:
```typescript
// In middleware (fire-and-forget, don't await)
fetch(`${process.env.NEXT_PUBLIC_APP_URL}/api/security/log`, {
  method: "POST",
  body: JSON.stringify({ eventType, action, ... }),
}).catch(() => {}); // Ignore errors
```

### 9.3 Logging Points

**Log events at:**
- Rate limit hits (with `rate_limit_bucket` and `action`)
- Blocked requests (403, 401) (with `action` and `endpoint`)
- Suspicious signup patterns (with `action: 'signup'` and burst detection)
- Auth initiation attempts (with `action: 'login'` or `'signup'`)
- Storage access attempts (with `action: 'signed_upload'` or `'signed_download'`)
- AI endpoint calls (with `action: 'initiate_ai'`)
- Failed auth attempts (with `action: 'auth_failed'`)

**Correlation IDs:**
- Generate `request_id` at request start
- Pass through middleware → API route → logging
- Enables tracing request flow across services

### 9.4 Deliverables

- [ ] `security_events` table migration (with correlation_id, rate_limit_bucket, action, workspace_id)
- [ ] Audit logging helper (with correlation ID support)
- [ ] Logging in API route handlers (NOT middleware - Edge runtime constraints)
- [ ] Daily security digest query
- [ ] Test: Events logged correctly with all metadata

---

## Part 10: Implementation Order & Timeline

### Phase 1: Critical RLS & Tenancy (Week 1)
1. ✅ Create per-user workspace migration
2. ✅ Update RLS policies
3. ✅ Test data isolation
4. ✅ Migrate existing data

**Deliverables:**
- Migration `0014_per_user_workspace.sql`
- Updated RLS policies
- Test: User A cannot see User B's data

### Phase 2: API Route Hardening (Week 1-2)
1. ✅ Create auth helpers
2. ✅ Add ownership verification to all routes
3. ✅ Update storage routes with allowlists
4. ✅ Test all routes

**Deliverables:**
- Updated API routes
- Test: All routes verify ownership

### Phase 3: Rate Limiting (Week 2)
1. ✅ Set up Upstash Redis (or fallback)
2. ✅ Implement rate limiting middleware
3. ✅ Test rate limits
4. ✅ Monitor for false positives

**Deliverables:**
- Rate limiting middleware
- Test: Rate limits trigger correctly

### Phase 4: Cost Containment (Week 2-3)
1. ✅ Create usage_limits table
2. ✅ Implement usage checks
3. ✅ Update AI endpoint
4. ✅ Add account age checks

**Deliverables:**
- Usage limits system
- Test: Limits enforced

### Phase 5: Auth Hardening (Week 3) — Passwordless Compatible
1. ✅ Trust tier gate (account age + usage limits)
2. ✅ CAPTCHA on signup AND login initiation
3. ✅ Auth endpoint rate limiting (per IP + per email)
4. ✅ Signup metadata tracking
5. ✅ Burst pattern detection
6. ✅ Temporary email blocklist (optional)

**Deliverables:**
- Trust tier gating for expensive operations
- CAPTCHA on signup and login initiation
- Auth endpoint rate limits
- Test: Bots blocked, auth spam prevented

### Phase 6: Security Headers & Logging (Week 3)
1. ✅ Add security headers
2. ✅ Create audit logging
3. ✅ Add logging points
4. ✅ Test observability

**Deliverables:**
- Security headers
- Audit logging system
- Test: Events logged

---

## Part 11: Testing & Validation

### 11.1 Acceptance Criteria Tests

**Test 1: Data Isolation**
- Create accounts A and B
- User A creates run
- User B attempts to access User A's run_id
- **Expected:** 403 Forbidden (or RLS blocks, returns empty)

**Test 2: Storage Isolation**
- User A requests signed URL for `user-b/path/file`
- **Expected:** 400 Bad Request (invalid path prefix)

**Test 3: Rate Limiting**
- Send 100 requests to `/api/ai/interpret-run` in 1 minute
- **Expected:** Rate limit triggers after threshold

**Test 4: Usage Limits**
- User makes 51 AI requests in one day
- **Expected:** 51st request returns 429 with "Daily limit exceeded"

**Test 5: Trust Tier Gate**
- Create account, immediately attempt AI endpoint
- **Expected:** 403 "Account must be at least 10 minutes old"
- Wait 10 minutes, attempt again
- **Expected:** Success (if usage limits allow)

**Test 6: Existing Workflows**
- Normal user creates run, uploads dataset, views results
- **Expected:** All workflows function normally

### 11.2 Security Audit Checklist

- [ ] No engine code in frontend
- [ ] No secrets in `NEXT_PUBLIC_*` env vars
- [ ] RLS policies enforce per-user isolation
- [ ] API routes verify ownership explicitly
- [ ] Rate limits configured and working
- [ ] Storage bucket allowlist enforced
- [ ] Usage limits enforced
- [ ] Trust tier gating required for expensive ops (account age + usage limits)
- [ ] Security headers present
- [ ] Audit logging functional

---

## Part 12: Risk Mitigation

### 12.1 Breaking Changes

**Risk:** Changes might break existing workflows

**Mitigation:**
- Test all workflows after each phase
- Deploy to staging first
- Gradual rollout (feature flags if needed)
- Rollback plan for each migration

### 12.2 Performance Impact

**Risk:** Rate limiting and checks might slow down API

**Mitigation:**
- Use efficient rate limiting (Redis)
- Cache user workspace_id
- Optimize RLS policies (indexes)
- Monitor performance metrics

### 12.3 False Positives

**Risk:** Legitimate users hit rate limits

**Mitigation:**
- Set reasonable limits (not too strict)
- Monitor and adjust based on real usage patterns
- Provide clear error messages with remaining count
- Support channel for appeals
- Consider tiered limits (free vs paid)

### 12.4 Auth Endpoint Abuse

**Risk:** Bots spam magic link/OTP requests

**Mitigation:**
- Strict rate limits on auth initiation (3/min per IP, 5/hour per email)
- CAPTCHA on login initiation (not just signup)
- Temporary email blocklist
- Monitor burst patterns and auto-block suspicious IPs

---

## Part 13: Deployment Checklist

### Pre-Deployment
- [ ] All migrations tested on staging
- [ ] RLS policies verified
- [ ] API routes tested
- [ ] Rate limits tested
- [ ] Usage limits tested
- [ ] Security headers verified
- [ ] Audit logging tested

### Deployment
- [ ] Run migrations in order
- [ ] Deploy Next.js app
- [ ] Verify environment variables
- [ ] Test signup flow
- [ ] Test existing user workflows
- [ ] Monitor error rates

### Post-Deployment
- [ ] Monitor security_events table
- [ ] Check rate limit hit rates
- [ ] Verify usage limits working
- [ ] Review audit logs daily (first week)

---

## Part 14: Future Enhancements (Post-MVP)

### 14.1 Multi-User Workspaces
- Add `workspace_members` table
- Role-based access (owner, member, viewer)
- Invite system
- Workspace settings
- **Note:** RLS policies designed to support this (workspace_id is primary control)

### 14.2 Advanced Abuse Detection
- ML-based anomaly detection
- IP reputation checking
- Device fingerprinting
- Behavioral analysis
- Auto-block suspicious IPs after threshold

### 14.3 Enhanced Monitoring
- Real-time alerts (Slack/email)
- Dashboard for security metrics
- Automated response (auto-block suspicious IPs)
- Security event correlation and analysis

### 14.4 Strict CSP (Phase 1)
- Remove `unsafe-eval` and `unsafe-inline`
- Implement nonce-based script loading
- Tighten `connect-src` to exact domains
- Full CSP compliance

---

## Summary

This implementation plan addresses all critical security vulnerabilities while maintaining engine purity and existing workflow functionality. The phased approach ensures systematic hardening without breaking changes.

**Key Deliverables:**
1. Per-user workspace model (RLS isolation) + DB triggers (prevent spoofing)
2. API route validation + RLS-protected queries (efficient defense-in-depth)
3. Rate limiting (bot abuse prevention) + **auth endpoint rate limits (CRITICAL)**
4. Usage caps (cost containment)
5. Trust tier gating (account age + usage limits, passwordless-compatible)
6. Storage hardening (path/bucket validation + TTL + prefix scheme + file count limits)
7. Security headers Phase 0 (minimal, low risk) + Phase 1 plan (strict CSP)
8. Audit logging (observability with correlation IDs and actionable signals)

**Timeline:** 3 weeks (phased implementation)

**Risk Level:** Low (all changes are additive, no breaking changes to workflows)

**Critical Additions (Based on Review):**
- ✅ DB triggers to stamp ownership fields (prevent client spoofing)
- ✅ Auth endpoint rate limiting (where bots attack)
- ✅ Trust tier gating (passwordless-compatible, not "email verification")
- ✅ Efficient ownership verification (RLS + minimal select, no extra queries)
- ✅ Expanded storage threat model (TTL, file count, prefix scheme)
- ✅ Phased CSP approach (Phase 0 minimal, Phase 1 strict)
- ✅ Enhanced audit logging (correlation IDs, actionable signals)

---

---

## Part 15: Cursor Instruction Note (Drop-in Guidance)

**For Implementation:** Use this concise directive when ready to implement.

### Implementation Checklist

1. **Per-User Tenancy:**
   - Implement `user_workspaces` table + `get_user_workspace_id()` function with `SECURITY DEFINER` and `SET search_path = public`
   - Add DB triggers to stamp `created_by = auth.uid()` and `workspace_id = get_user_workspace_id()` on INSERT for all tenant tables (runs, artifacts, projects, jobs, datasets)
   - All trigger functions must include `SET search_path = public` (prevents object shadowing attacks)
   - Block UPDATE of `created_by`/`workspace_id` at DB layer (triggers or constraints)
   - Add indexes on `(workspace_id)`, `(created_by)`, `(workspace_id, created_by)` for all tenant tables
   - Enable RLS on `user_workspaces` with self-select policy (prevent enumeration)

2. **Rate Limiting:**
   - Add IP-based rate limiting in middleware for auth endpoints
   - Add per-email rate limiting in auth route handlers (NOT middleware - Edge cannot parse body safely)
   - Add rate limiting for AI endpoints (10 req/min per user, 5 req/min per IP)
   - Add rate limiting for signed upload/download endpoints (stricter than general APIs)
   - Use Upstash Redis (or fallback to in-memory)
   - Do NOT write to DB from middleware (Edge runtime constraints)

3. **Trust Tier Gating:**
   - Block `/api/ai/*` unless: authenticated AND account age >= 10 minutes AND daily usage limit not exceeded
   - Create `requireTrustTier()` helper (replaces `requireVerifiedEmail()`)
   - Remove all `requireVerifiedEmail()` usage, replace with `requireTrustTier()`
   - Optional: require `email_confirmed_at` only if Supabase doesn't confirm emails via magic link reliably

4. **Storage Hardening:**
   - Enforce bucket allowlist (hardcode: "artifacts", "datasets-raw", "datasets-norm")
   - Enforce safe MIME types (whitelist only)
   - Enforce short TTL for signed URLs (60s upload, 120s download)
   - Enforce object key prefix scheme: `userId/runId/...` for artifacts (validate runId via RLS check)
   - Enforce file count limits (100 per run, 1000 per day per user)
   - Block dangerous file types (HTML, SVG, JS) in artifacts bucket

5. **Security Headers:**
   - Phase 0 (now): Minimal headers (X-Frame-Options, nosniff, referrer-policy, permissions-policy, HSTS)
   - Phase 0 CSP: Basic with `unsafe-inline`/`unsafe-eval` (label as transitional)
   - Phase 1 (future): Strict CSP with nonces (remove unsafe-*)

6. **Audit Logging:**
   - Create `security_events` table with `correlation_id` (request_id), `rate_limit_bucket`, `action`, `workspace_id`
   - Log security events in API route handlers (NOT middleware - Edge runtime constraints)
   - Log at: rate limit hits, blocked requests, auth initiation, storage access, AI calls
   - Create daily security digest query for triage

### Key Non-Negotiables

- ✅ DB triggers stamp ownership fields (prevent client spoofing) with `SET search_path = public`
- ✅ Auth endpoint rate limiting (IP in middleware, per-email in route handlers)
- ✅ Trust tier gating (passwordless-compatible, not "email verification UX")
- ✅ Remove all `requireVerifiedEmail()` usage, replace with `requireTrustTier()`
- ✅ Efficient ownership verification (RLS + minimal select, no extra queries)
- ✅ Storage prefix scheme enforcement (validate runId via RLS)
- ✅ CSP labeled as Phase 0 transitional
- ✅ No DB writes from middleware (Edge runtime constraints)
- ✅ RLS on `user_workspaces` (prevent enumeration)
- ✅ Composite primary key on `usage_limits` (user_id, day)

---

**Status:** 📋 Ready for Review (REVISED - Passwordless-Compatible)  
**Next Step:** Review and approve plan, then begin Phase 1 (RLS & Tenancy)

