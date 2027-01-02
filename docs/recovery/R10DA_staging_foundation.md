# R10D-A — isolated cloud foundation (hosted migration verified; advisor candidate)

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

## Hosted migration verification and advisor correction

On 2 January 2027, CI #41 for recovery baseline `16a3f8cce9675dafcecabf01ca64365973790b13`
passed all seven jobs. The new staging project was migrated with rollback
rehearsal, explicit transaction-local path for the existing UUID extension,
and atomic execution plus canonical version/name/statement history. Independent
read-only verification matched all 28 versions and all 459 SQL statements to
the accepted source. All 14 public tables use RLS, all four buckets are private,
no Auth users/runs/jobs/ingestions exist, and the single gate row is false.
The old project was not used or changed.

Hosted security advisors reported seven invoker function search paths and one
authenticated-callable definer. Migration 0029 is a single forward-only source
candidate, with no grant or data changes and no gate toggle. Pin all seven
paths and convert the exact workspace lookup to invoker: its body still filters
by auth.uid(), and the underlying user_workspaces SELECT policy restricts
readers to their own row, without recursion. Preserve the service-role-only
metrics functions. The disposable SQL contract tests both tenant identities,
no subject, real project/dataset registration, cross-tenant reads, metric
execution, and disabled queue state, along with existing full CI gates.

Performance advisor observations (16 uncovered FKs, 18 RLS initplans, 46
unused indexes on empty state and 2 duplicate sets) are recorded for measured
load review, not blanket index deletion or policy edits. No health finding.
Do not equate security advisor warnings with an exploitation incident.
0029 is not applied until the exact candidate and merge CI pass and the owner
approves the forward-only hosted operation. Recheck the advisor after applying.
Protected web staging and actual hosted synthetic Auth/Storage acceptance,
worker qualification and hosted rollback/restore remain separate gates.
