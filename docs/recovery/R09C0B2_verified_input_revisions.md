# R09C.0B2 — Verified ERT input registration and run pinning

## Scope

A QC publication now has two separately retained identities: a registered input
and a per-run normalized output. The recovered ERT/IP registration API reads
the source object through the authenticated user client, checks size, hashes
the actual bytes with SHA-256, stages a private non-upsert snapshot, downloads
it again to verify equality, then invokes a service-only transaction that
creates both dataset and input revision. Each new registration creates a new
dataset/revision ID. Source filenames are retained for deterministic detection.

The snapshot is addressed by owner, dataset ID and digest in the private
`datasets-input` bucket. A browser can read only an exact, committed,
tenant-owned snapshot. It cannot upload, overwrite, move or delete it. The
original `datasets-raw` location remains a mutable upload/compatibility
pointer, not a scientific source of truth.

## Run and publication contract

- The supported ERT QC API and enqueue RPC reject unverified datasets.
- The database pins a verified input in `runs.input_revision_id` after
  tenant stamping. The ID cannot be changed. Direct legacy rows without a
  pin cannot execute or publish qualified ERT QC.
- The worker fetches the pinned record using dataset, owner, workspace and
  project identity; it checks the exact snapshot path, digest and size.
- Downloaded bytes are verified before profiling, parsing or any external
  detection. Verified ERT QC disables AI-assisted fallback. Existing
  standalone ingestion behavior is unchanged.
- Publication rejects a raw digest that does not match the pinned revision.
  The immutable QC revision records the input ID. The run details API
  exposes both the input and output revision, independently of latest
  normalized dataset pointers.
- Missing or corrupt bytes cause explicit failure, no artifact publication;
  renewable leases, retries and exact publication acknowledgement remain.

## Validation

The migration chain and SQL contracts exercise registration privileges,
atomicity, visibility and pinning. The live synthetic Supabase gate changes
the original source after enqueue, checks successful processing of the
original bytes, proves tenant isolation and browser write denial, and
simulates privileged corruption/loss of the snapshot. The worker tests
verify failure before profiling and absence of AI fallback.

## Boundaries and operational decisions

- 20 MiB per ERT raw input is a conservative recovery-stage limit checked
  using source metadata and the downloaded bytes. The SDK download is
  buffered, not a streaming hard cap against concurrent source replacement.
- The service role is trusted. SQL checks registered metadata and staged
  object existence, not the physical byte store. Physical deletion or
  alteration by an administrator is detected by the worker, not prevented
  by database RLS. A successful historical publication retains its
  provenance but cannot guarantee storage availability indefinitely.
- Storage and SQL are separate services. Failed or ambiguous registration
  may leave an unregistered private snapshot; never delete it on ambiguous
  acknowledgement. A later controlled orphan reclamation process is needed.
- Historical dataset and QC rows are not backfilled with invented provenance.
  Existing ERT inputs must be registered again from the actual source bytes.
- Non-ERT registration and legacy placeholders are not scientifically
  qualified by this gate. No inversion capability or production deployment
  is enabled. Physical model validation remains a separate next milestone.
- Do not apply migration 0026 to hosted Supabase until the disposable CI
  gate and release-readiness review have been accepted.
