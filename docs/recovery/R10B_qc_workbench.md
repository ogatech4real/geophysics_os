# R10B — ERT QC workbench and verified portable export

**Starting checkpoint:** `5a5fd0c946b7a7b51e61e880fa5d8492aff63c02`, release
CI run 53087245372 (all seven jobs passed). R10B was functionally accepted at `cc1b987c751a1a7184e811188f19b1630e7b4d05`,
[CI 53127361576](https://github.com/ogatech4real/geophysics_os/actions/runs/53127361576).
It does not authorize deployment or reopen scientific inversion research.

## User journey

1. In an authenticated project, select the supported ERT format and file.
   Submission identifies upload, verified registration and queue creation.
2. Run details shows initial loading, auto-refreshes queued/running jobs, and
   stops polling at succeeded/failed. Errors are not displayed as success.
3. On a successful committed ERT QC run, the UI reads a verified QC summary,
   reports available statistics/flags and offers a verified ZIP. The existing
   scientific readiness restriction remains visible.
4. Failed or incomplete runs cannot export. Retry verification is available
   when a committed file cannot be retrieved or its hash does not match.

## Export contract (geophysics-os/ert-qc-export/v1)

`GET /api/runs/export-manifest?run_id=<uuid>` is authenticated, owner-scoped
and RLS-scoped. It rejects absent, foreign, uncommitted, unsupported or
inconsistent publications. It reconciles the exact run configuration hash,
input snapshot, per-run QC revision, succeeded job completion manifest, and
artifact rows. It never uses the mutable dataset's latest normalized URI.

The descriptor supplies a portable manifest plus separate private object
locations. Each download is authorized through the existing signed-download
route, with a 120-second maximum TTL. The browser restricts signed URLs to
the configured Supabase origin and storage path, rejects redirects, bounds
actual streamed bytes and verifies SHA-256 before assembling the ZIP.
No service-role key, signed URL or transport token is embedded in the ZIP.

| File | Meaning |
|---|---|
| manifest.json | Run, input/revision identity, configuration and hash, attempt, versions, publication timestamp, scope and file digests/lengths |
| input/raw.csv or input/raw.json | Exact immutable input snapshot |
| data/normalized.json | Exact normalized dataset for the selected run |
| qc/qc_summary.json | Committed QC summary |
| qc/plots/qc_plot_*.png | Published QC preview plots, if present |

Archive entries use fixed safe names, fixed ZIP timestamp and stable order.
The client measures the normalized file length after checking its committed
digest. All files must verify before the download starts; no partial ZIP.
Limits: 32 MiB per file, 64 MiB combined data, 1 MiB portable manifest.
Large exports outside the bounds fail explicitly, rather than silently
truncating data. Legacy server-generated ZIP remains disabled. A QC preview
plot is not an inversion, depth image or validated subsurface interpretation.
The manifest records `field_inversion_qualified: false`.

## Acceptance gate

- Node contract tests: committed linkage, historical revision, invalid and
  foreign records, bounded streams, tampering, safe names, deterministic ZIP,
  exact contents and measured lengths.
- CI installs the locked Playwright Chromium only in the disposable job.
  An ordinary fresh authenticated tenant opens the actual project, uploads a
  valid CSV, observes the queued status, and a real built release worker
  consumes the job. The browser waits for success and verified summary,
  downloads the ZIP, and checks every byte digest and length against its
  manifest, original fixture and database revision. A foreign tenant sees no
  run/export; anonymous export returns 401. A malformed CSV leads to failed
  status without export. Existing native-package tests additionally verify
  that an older run exports its original revision after reprocessing.
- The test-only build permits the exact disposable loopback Supabase origin
  in CSP; production CSP is unchanged.
- Retain all existing scientific, worker, database, web and image scan gates.
  Real integration evidence passed in the accepted R10B CI run; retain the gate for subsequent candidates.

## Release state

R10A3 removed the previous two CRITICAL findings and reduced HIGH package
findings from 88 to 54 (17 unique OS advisory IDs, no reported fixed version).
The scan does not grant external deployment security clearance. Keep the
existing release gate. R10B is accepted; progress to R10C disposable
operational readiness and independently track the OS findings;
never point these fixtures at hosted credentials. Field inversion awaits
measured-data qualification (R09C4 and subsequent operational gate).
