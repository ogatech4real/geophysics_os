# R10A acceptance matrix

| Gate | Automated evidence |
|---|---|
| Engine physics and compatibility | Full regression Python 3.10/3.11/3.12 and scientific readiness guard |
| Scientific bounded scope | Existing isolated Python 3.12 SimPEG forward, sensitivity, inversion, robustness and non-uniqueness checks |
| Database authorization and integrity | Disposable Supabase PostgreSQL 17; migrations 0001–0027 and all seven SQL contracts |
| Python worker | Full suite Python 3.12 with runtime pins plus QA dependencies; retained dedicated manual component CI |
| Web | npm ci (no fallback), typecheck, lint, contract tests, production build and runtime dependency audit |
| Public capability | SQL direct rejection and authenticated/anonymous HTTP checks for unsupported method, format, workflow, AI and ZIP |
| Runtime identity | Non-root image, base digest, commit-based worker/engine version, pinned packages and pip check |
| Availability and runtime queue | Real worker main loop consumes first successful and attempt-2 retry/reclaimed lease fixtures; outage gives live but not ready |
| Image security | Full scan JSON and severity summary. HIGH/CRITICAL findings block version tags. Review findings even if candidate passes. |

The live integration workflow runs only against a guarded disposable local project. It must not be pointed at live credentials or hosted Supabase. Do not deploy based on passing local unit tests alone. R10B adds full browser user journey and export; R10C adds staging capacity/security/rollback checks. No new field inversion qualification is asserted.

## Local candidate evidence (1 January 2027)

- Python 3.12 engine: 282 tests and 30 subtests passed.
- Isolated Python 3.12 worker: 213 tests passed; pip check passed.
- Web: 17 contract tests, typecheck, lint and production build passed.
- PostgreSQL 17-compatible local PGlite emulation: all 27 migrations and seven
  SQL contracts passed. This is not a substitute for the real Supabase stack.
- Workflow YAML and Bash syntax validated locally.

Docker build, image scanner findings, actual Supabase Auth/Storage, real queue
execution by the release image and the retained scientific/multi-version CI
matrix remain acceptance checks in GitHub Actions. The local candidate results
do not imply production security clearance or field inversion qualification.
