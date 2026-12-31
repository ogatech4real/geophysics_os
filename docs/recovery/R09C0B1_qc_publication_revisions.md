# R09C.0B1 — Append-only QC publication revisions

Base: `recovery/scientific-baseline` at `5f08c4ab9559c2d9d10a4b78700ea1706679450e`.
R09C.0A: all four GitHub Actions jobs passed (run 52983990804).

## Problem and decision

Before this change, every ERT QC success overwrites the single
`datasets.normalized_uri` and its hashes. Although normalized objects are
written to different attempt-scoped paths, the Storage RLS gate and
signed-download API authorize only the current dataset pointer. As a result
a second QC run can make the original run's normalized bytes inaccessible.

Migration 0025 introduces an append-only `public.dataset_qc_revisions` table.
One record is created for each new successful ERT QC run, not for each attempt.
The identity is the run ID; declarative composite foreign keys tie the record
to the same dataset, project and tenant as the run. The captured data are:

- dataset, run, project, owner and workspace IDs;
- successful attempt;
- raw SHA-256 observed by the worker and normalized SHA-256;
- exact attempt/hash-scoped normalized URI and QC summary SHA-256;
- submitted config hash, workflow, worker and engine version, publication time.

The existing dataset row remains a compatibility pointer to the last
successfully **published** QC result, not necessarily the most recently
submitted run. Never use that pointer to determine which input or normalized
bytes a particular earlier run processed.

## Transaction, access and lifecycle contract

The unchanged, service-only `publish_workflow_outputs` RPC performs the
existing manifest, lease and object-location checks. The revision insert is
in the same transaction as the artifact inserts, dataset pointer and
succeeded job/run state. Failure to insert the revision rolls all of those
changes back. Identical acknowledgement after a success does not insert a
second row; stale attempts cannot publish. Failed, queued and placeholder
runs do not create QC revisions.

Authenticated callers may select only their own successful-run revisions via
RLS. They cannot create, update, delete or truncate them. The trusted
service role can select/insert but not modify/delete/truncate them; an
additional row-level mutation trigger rejects ordinary updates/deletes.
Database administrators are still trusted, as in all prior migrations.
Storage byte retention still depends on the existing create-only worker
publication and private bucket controls, and on operators not deleting or
overwriting retained objects.

The signed-download API first resolves normalized locations by exact
committed revision, then uses the legacy exact current pointer fallback.
The Storage SDK's restrictive publication policy makes the same previous-run
references accessible while continuing to reject abandoned attempt objects
and cross-tenant access. Other bucket policies are unchanged.

Run details include `dataset_revision` (object or null). Legacy runs, failed
runs and non-ERT placeholder runs may return null. No historical revision
is invented from mutable dataset pointers. No hosted data are deleted or
backfilled. The database and web change must be deployed together if/when
the complete recovery release is approved. Stop old workers and quiesce
writes during a future hosted migration. Retained parent deletion is
deliberately restricted; a separately authorized retention/erasure procedure
must coordinate database and object removal. Do not apply to hosted Supabase
in this phase.

## Validation

The existing R09B.2B disposable SQL test is extended, not weakened:
- table privileges, successful revision identity and stale/replay behaviour;
- a forced final revision-write failure rolls back artifact rows, normalized
  pointer and succeeded state;
- a second successful run creates a second revision, keeps the first
  normalized object readable, and crosses neither tenant boundary;
- unpublished attempt-scoped normalized objects are not readable;
- ordinary service-role updates/deletes of published revisions are denied.

The real Auth/Storage/queue integration now performs a second QC workflow
for the same dataset, verifies hashes of both normalized objects, downloads
the older object via signed HTTP and direct Storage SDK, checks owner-only
revision visibility, and checks that abandoned/replayed attempts cannot
publish extra revisions. The CI replay must explicitly include 0025.

Local verification: every migration 0001–0025 replayed on embedded PostgreSQL
17.5 (PGlite 0.3.16) with synthetic Supabase Auth/Storage catalog and role
stubs; all five SQL contract scripts passed. This is actual PostgreSQL SQL
execution, not a real Supabase Auth or Storage HTTP simulation. The complete
disposable Supabase CI integration remains the authoritative acceptance gate.
Web contract tests (16), type checking, lint and production build passed on the local Node
24.24.0 environment using the exact pinned application dependency versions.
The unchanged local engine suite passed 89 tests and 30 subtests; the worker suite passed 188 tests (both Python 3.12.16 with isolated pinned dependencies and no hosted endpoints). CI retains its existing Node 26 and Python 3.10/3.11/3.12 jobs.

## Remaining blockers — R09C.0B2 and R09C.1

This phase establishes **output history**, not a fully immutable acquisition
input. The raw hash records what the worker processed; the existing raw
registration does not yet prove bytes at registration or pin them at enqueue.
Do not advertise end-to-end immutable dataset provenance or enable inversion.

R09C.0B2 must define a verified raw-input revision contract (including raw
object identity/hash, parser and schema versions), prevent browser mutation
of pinned bytes, persist a run's pinned input revision at enqueue, and
validate the downloaded bytes before processing. It must address concurrent
registration/enqueue, altered or missing raw data, stale claims, trusted
worker access, and cross-tenant scope in disposable Supabase. No migration
should silently mark old rows as scientifically qualified.

Further scientific input gates must explicitly validate electrode arrays,
units, coordinate convention, observation errors and normalized schema.
R09C.1 independently qualifies field inversion on pinned QC inputs using
the candidate solver and documented numerical benchmarks. Existing field
inversion remains intentionally disabled. No runtime or dependency changes
are introduced by R09C.0B1.
