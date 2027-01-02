# R10D-A — isolated cloud foundation (candidate)

Owner approved a fresh Supabase free-tier staging project in London, not a
worker deployment. The original 0001–0027 migration chain and scientific
ERT-QC-only contract are unchanged. CI #39 accepted the integration baseline,
not the vendor security gate. The new 0028 migration adds fail-closed processing
admission independently of worker security qualification.

## Execution hold

On migration, the single `public.workflow_execution_gate` row is false.
There is no public or authenticated/service-role write privilege on it, and
it has RLS. Statement-level triggers deny new runs, jobs and legacy ingestions,
including direct inserts or RPC paths and service-role callers. The existing
tenant and scientific gates, worker functions and publication checks remain
unchanged. Missing gate state, denied reads or app connectivity errors do not
enable processing. The web reads the gate server-side, registers verified
datasets only while it is closed and returns HTTP 503 if a run is requested.
The database trigger is the ultimate admission check.

This is **not** a live worker stop mechanism. Do not apply to the legacy target
or an active processing environment; quiesce workers and drain queues before
migration or a deliberate gate transition. No worker or scheduler may be
deployed for foundation staging. Do not enable the gate, issue worker
credentials or create queues until separate R10D-B exact-image qualification,
fresh security evidence and owner authorization. No automatic enable statement
exists in a migration or hosted workflow. The only automated enable is the
guarded disposable loopback CI stack after asserting the default-disabled
contract. Do not use `migration repair` or rewrite the original ledger.

## Acceptance and hosted sequence

1. Verify the new project reference separately from legacy, PG major 17,
   existing exact ledger 0001–0027, no Auth users, jobs, runs or real data.
   Replay 0028 only after reviewed exact-commit full CI and explicit approval
   using the pinned Supabase CLI, preserving contiguous migration versions.
2. Verify exact ledger 0001–0028, the single false row, invoker trigger
   definitions, RLS and role grants. Run provider security advisors, check
   private buckets, Auth workspace provisioning, positive dataset registration
   and negative cross-tenant controls with synthetic data. Do not expose keys.
3. GitHub currently reports Vercel status checks on recovery commits. Both
   repository and Next.js root configurations therefore explicitly disable
   automated Git deployments on `recovery/**` (not main). Confirm actual
   connected project protection and root directory before pushing, and verify
   no new deployment was created. Existing deployments are not deleted or
   changed by this source policy. Use only a separately authorized protected
   preview deployment, no
   production alias, from the exact reviewed web build with fresh audit, modern
   publishable/public and distinct server secret configuration. Verify access
   protection externally. The new project is not a public pilot.
4. Test two authorized synthetic identities using real HTTP/Storage and
   confirm direct RPC and API enqueue denial plus zero processing rows.
   No customer data, public sign-up, worker or scheduler. After full worker
   clearance separately review and authorize enabling the gate in an approved
   isolated environment. Hosted rollback/restore and full R10D remain pending.

## Candidate CI requirements

Replay every migration on disposable PostgreSQL 17, prove disabled, missing
state and role-denial behavior; enable once in the guarded loopback stack for
unchanged legacy SQL and integration suites. In live integration briefly close
the gate before processing, register real synthetic input, prove HTTP, direct
RPC and direct insert denial and empty processing tables; reopen **only** in
the disposable environment and rerun the original full scientific, security,
browser, operational and batch gates. Unchanged vendor holds still block full
worker clearance even if all functional jobs pass. No hosted result is
asserted by this candidate document.
