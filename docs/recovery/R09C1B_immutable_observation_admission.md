# R09C.1B — Immutable native ERT observation admission

Parent baseline: R09C.1A, commit `42bc653ac6b43dab47b15dd46ed0aed435910bb9`,
validated in GitHub Actions run 52999052113 (all four jobs).

## Scope

The flat-surface 2.5D DC ERT numerical observation contract now has an
explicit, versioned route through verified input registration, the leased
ERT QC workflow and immutable per-run publication. No migration, new
database privileges, storage bucket, inversion solver or external AI
service is added. Legacy CSV/Excel QC remains on its existing path and
cannot acquire scientific admission by changing a job, configuration or
mutable metadata. Field inversion remains fail-closed.

This gate admits the **structure and mapping** of a package; it does not
authenticate a claimed field survey, certify its uncertainties, guarantee
model resolution or qualify inversion.

## Native input contract

The registration format is exactly `ert-observation-package/v1`; use
method `ert`, a JSON file and the existing project-scoped dataset
registration endpoint. This format is deliberately explicit, rather than
auto-detected by heuristics or an LLM. The Project Hub provides a native
format shortcut and a clearly synthetic example download. The same
example is the analytical CI fixture:
`apps/web/nextjs-app/public/examples/ert-observation-package-v1.json`.

The exact envelope keys are:

- `schema_version`: `ert-observation-package/v1`.
- `acquisition`: exactly `data_origin`, `source_reference`,
  `coordinate_reference`, `uncertainty`.
- `observation_document`: the unchanged
  [ert-observations/v1 contract](R09C1A_ert_observation_contract.md).

The acquisition declarations are:

| Field | Required value |
| --- | --- |
| data_origin | `measured` or `synthetic` (declared, not verified) |
| source_reference | Printable 1–512 character reference to survey/export or synthetic generator |
| coordinate_reference | Printable 1–512 character description of the local line origin / flat surface datum |
| uncertainty.method | `instrument_reported`, `repeat_statistics`, `declared_model`, or `synthetic_model` |
| uncertainty.reference | Printable 1–512 character explanation/reference for absolute one-sigma errors |

Measured data cannot declare synthetic-model uncertainty, and synthetic
data cannot declare instrument-reported uncertainty. Repeat statistics
and declared uncertainty models may apply to either origin. The
references do not verify their own accuracy: they are preserved as
declarations inside the immutable package, not resolved, fetched or
interpreted as executable input. Keep personally identifying and sensitive
site details out of reference strings where possible.

Every numerical row must still contain its standard deviation in the
declared measurement units. No invented uncertainties, coordinate
guesses, synthetic replacements, rounding or sign repair are permitted.
Both raw and deterministic normalized JSON are bounded to 20 MiB. The
nested document retains explicit integer IDs, ABMN order, measurement
representation, SI units and full binary64 precision. No client
qualification flags or unknown keys are accepted. Byte registration
itself is **not** observation admission.

## End-to-end admission and publication

1. An authenticated caller registers an ERT JSON source with the explicit
   package format. The existing server verifies/authenticates access to
   the raw object, stages and reads back a hash-scoped immutable snapshot,
   and atomically stores its revision.
2. The existing enqueue RPC pins that input revision. The worker verifies
   the authoritative run, project, owner, workspace, method, immutable
   registration format, snapshot URI, exact size and SHA-256 before
   deserializing. Caller config cannot switch this path.
3. The native package validator uses strict bounded UTF-8 JSON with
   duplicate keys and non-finite numeric values rejected. It validates
   the acquisition envelope and original scientific observation contract.
   Any failure publishes no artifacts or normalized revision; no fallback
   to CSV, generic parsing, AI or generated observations.
4. Success emits exactly one QC summary for native admission. It records
   validated observation count, referenced electrode count, ordered ABMN
   count, apparent resistivity bounds and uncertainty bounds. These
   metrics do not claim coverage, physical resolution or model quality.
   Legacy QC plots/spacing heuristics based on electrode IDs are
   deliberately not used for this format. Free-form acquisition reference
   text stays inside the native raw/normalized package, not the QC summary.
5. The existing fenced atomic publication stages normalized package
   bytes under the attempt/hash path, reads them back, links to the exact
   input revision and commits the run-specific QC revision and summary
   hash. Reprocessing the same input generates identical normalized
   bytes, though each run has its own publication URI. Any source
   replacement after registration cannot change the pinned package.
6. The run details view shows native admission only when the published
   QC summary and normalized revision are linked to the verified input
   and the recorded hashes. Older/legacy QC remains unqualified. No
   inversion action is made available.

## Qualification states

- Legacy publication: `qc_only`, observation contract false, field
  inversion false.
- Native successful publication: `observation_contract_admitted`,
  observation contract true, field inversion false,
  acquisition_provenance_verified false.
- Invalid native input: terminal failed run, no qualified revision, no
  publication. A transient Storage error retains existing retry semantics.

The normalized package is a **solver-facing observation input**, not a
model. Later stages must use the immutable per-run revision, verify its
hash and raw-input linkage, independently re-validate the package and
check the solver's own domain/qualification conditions. Never trust only
the QC summary label, mutable dataset metadata or latest normalized URI.

## Validation

Automated local tests cover analytical polarity, reciprocal ordering,
nonsequential IDs including 0, uncertainty precision, canonical
round-trip, acquisition reference preservation, duplicate keys, invalid
units, invalid/missing uncertainty and explicit origin. Worker tests
cover authoritative format dispatch, snapshot hash verification before
decoding, failure without legacy fallback, identical repeated normalized
bytes, attempt-scoped publication manifests, and retryable Storage errors.

The disposable-stack integration workflow checks real Auth/Storage
registration, source replacement, native byte/hash and provenance
preservation, tenant isolation, two independent publications and
failure without artifacts for invalid uncertainty or mislabeled legacy
bytes. It also confirms inversion is still rejected. The live CI
gate must pass before R09C.1B is accepted.

## Next gate

R09C.2 will develop a physically validated forward adapter for the
admitted signed DC transfer resistance observations, with mapping and
independent mesh-convergence evidence. R09C.3 is a separate inversion
qualification gate. R09C.4 tests measured-data claims and operational
publication. Do not treat the synthetic demonstration package as measured
field-data evidence, and do not push to hosted Supabase or deploy from
this scientific development branch merely because contract CI is green.

R09C.1B was accepted at `363dd00` (CI run `53003467272`). See
[R09C.2A isolated forward adapter](R09C2A_ert_forward_adapter.md) for the
next synthetic numerical qualification gate; inversion remains blocked.
