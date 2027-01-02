# Release acceptance matrix

| Gate | Automated evidence |
|---|---|
| Engine physics and compatibility | Full regression Python 3.10/3.11/3.12 and scientific readiness guard |
| Scientific bounded scope | Existing isolated Python 3.12 SimPEG forward, sensitivity, inversion, robustness and non-uniqueness checks |
| Database authorization and integrity | Disposable Supabase PostgreSQL 17; migrations 0001–0027 and all seven SQL contracts |
| Python worker | Full suite Python 3.12 with runtime pins plus QA dependencies; retained dedicated manual component CI |
| Web | npm ci (no fallback), typecheck, lint, contract tests, production build and runtime dependency audit |
| Public capability | SQL direct rejection and authenticated/anonymous HTTP checks for unsupported method, format, workflow, AI and legacy ZIP |
| R10B workbench and export | Real Chromium uploads, queue status, built-image QC success/failure, signed file verification, ZIP hash inspection, cross-tenant denial, immutable historical revision; R10B CI accepted |
| R10C1 release contract | Offline repository/environment checks, unit regressions, exact migration ledger and source hashes, built-image and runtime identity, web build ID and scan evidence; accepted at 5f930a1 (CI #26) |
| Runtime identity | Non-root image, base digest, commit-based worker/engine version, pinned packages and pip check |
| Availability and runtime queue | Real worker main loop consumes first successful and attempt-2 retry/reclaimed lease fixtures; outage gives live but not ready |
| Image security | Full scan JSON, exact built-image identity, OS/Python inventory and counts by class/package. HIGH/CRITICAL findings block version tags. Review findings even if candidate passes. |

The live integration workflow runs only against a guarded disposable local project. It must not be pointed at live credentials or hosted Supabase. Do not deploy based on passing local unit tests alone. R10B tests the full browser user journey and export; R10C adds staging capacity/security/rollback checks. No new field inversion qualification is asserted.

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

## Verified R10A2 functional checkpoint (1 January 2027)

GitHub Actions run 53085909835 at 21c8934782f213e319341512a8aabd5dbed93eab
passed all seven jobs. It included 213 worker and 24 web contract tests, real
Supabase migration/auth/storage validation, and production-image queue execution.
The quota-aware integration retry waited about 37 seconds for the real reset.
The scan recorded 88 HIGH and 2 CRITICAL OS-package findings; public release
remains blocked.

## R10A3 candidate acceptance

The official Python 3.12 slim Trixie image replaces Bookworm; all runtime
and scientific Python pins remain unchanged. Verify Linux/amd64, Debian 13,
numerical imports and exact scan image identity. The scanner must return OS
and Python package inventories, including the runtime numerical dependencies.
Retain unfiltered JSON, severity counts by class, unique advisory counts,
blocking findings and reported fix availability. A green candidate workflow
is functional evidence, not public release authorization.

Local tests of the report parser and the previous real scan do not establish
the new candidate's vulnerability counts. The new Docker build, scanner and
real integration run must be executed in CI before accepting this candidate.


## Verified R10A3 functional checkpoint (1 January 2027)

[Release CI run 53087245372](https://github.com/ogatech4real/geophysics_os/actions/runs/53087245372)
at `5a5fd0c946b7a7b51e61e880fa5d8492aff63c02` passed all seven jobs.
The retained scan for Debian 13.8 linux/amd64 recorded 54 HIGH, zero CRITICAL,
115 MEDIUM, 72 LOW and 23 UNKNOWN package findings. The 54 HIGH findings span
17 unique advisory IDs, all in OS packages without a reported fixed version;
no HIGH/CRITICAL Python package findings. External staging and public version
tags remain blocked, independent of functional CI.

## R10B acceptance contract (prior to CI)

The portable export manifest derives from the exact input and QC revision,
successful workflow job completion manifest and committed artifact rows.
The web-contract tests check linkage rejection, bounded stream hashing,
deterministic ZIP bytes, required files and hash/length verification. Actual
browser, Storage and release-image integration were required for acceptance
and are verified in the R10B checkpoint below. See [R10B workbench](R10B_qc_workbench.md).

## Verified R10B functional checkpoint (1 January 2027)

[Release CI run 53127361576](https://github.com/ogatech4real/geophysics_os/actions/runs/53127361576)
at `cc1b987c751a1a7184e811188f19b1630e7b4d05` passed all seven jobs.
The release job reported 222 passing worker tests and 28 passing web contract
tests. Its logs explicitly confirm real Chromium upload, observed queue,
authentic worker completion, verified QC summary, exact ZIP hashes and
cross-tenant denial; a failed browser run has no export or successful QC
publication. The image scan again reported 54 HIGH and 0 CRITICAL findings
(all HIGH in OS packages, none HIGH/CRITICAL in Python packages). This
is functional acceptance only; external staging and public release remain blocked.

## R10C1 candidate acceptance

The offline preflight, repository hygiene, configuration and evidence
contract must be exercised by unit tests and the complete existing release
workflow. CI must retain `r10c1-release-evidence` including the final
`release-evidence.json` after the existing real integration succeeds.
Locally passing targeted tests or a syntactically valid patch do not
establish actual image, database, browser or hosted readiness on R10C1.
Review the exact run and all seven jobs before recording acceptance.


## R10C1 CI #25 failure and R10C1.1 corrective candidate

[Release CI run 53133318302](https://github.com/ogatech4real/geophysics_os/actions/runs/53133318302)
at `88f7828d76d72a705fa9050351b573be1f001795` passed all six independent
engine/scientific jobs, 19 preflight unit tests, the initial clean checkout
check, and actual PostgreSQL 17 migration replay. The release job stopped
at the second preflight with a dirty checkout, before worker/image/web tests.
The failed step did not print the changed filenames. In the pinned
[Supabase CLI v2.84.2](https://github.com/supabase/cli/blob/v2.84.2/cmd/root.go#L143-L179),
`--version` always checks for upgrades and writes the
[project-local cache](https://github.com/supabase/cli/blob/v2.84.2/internal/utils/misc.go#L61-L77)
when the current directory has a Supabase project; CI had called it from
the repository root. The corrective candidate moves the version check
into the disposable project and checks source cleanliness after preparation.
The original strict preflight is unchanged; no cache is globally ignored
or deleted and no runtime or numerical gate is relaxed. CI remains pinned
to Python 3.12 regardless of the developer's local interpreter.
R10C1.1 subsequently passed all seven release jobs at 5f930a1
([CI #26](https://github.com/ogatech4real/geophysics_os/actions/runs/53136911740));
the final evidence index was retained. Security findings remain blocking.

## R10C2 acceptance (CI #27 passed on b11f8c4)

| Gate | Required observed evidence |
|---|---|
| Capacity / integrity | Eight queued jobs, two authenticated tenants and distinct simultaneous worker claims; CSV 5/500/5,000 rows per tenant plus native example; exact artifact download hashes and tenant denial |
| Resource constraints | Two actual candidate containers, 512 MiB and one CPU each, cgroup peak memory below cap, zero OOM, CPU and queue/run/batch timing |
| Dependency failure | Separate DB and Storage-path 503 faults, liveness 200 and readiness 503 then 200; queued claim preserved, actual storage retry succeeds and persistent outage exhausts three attempts without publication |
| Worker interruption | Real SIGKILL after claimed lease, fixture-only deadline acceleration, actual requeue/backoff, attempt-two publication and stale fence rejection |
| Operational rollback | Same image with one replica and original route; preserved historical manifest/file hashes and fresh successful run; no cross-version or database restore claim |
| Evidence | All seven canonical Release CI jobs; validated operational report and exact checksummed R10C2 release index |
| Exclusions | No production or hosted test, 20 MiB/max-scale/soak claim, full lease-duration timing, cross-version rollback, backup restore, inversion or security clearance |

See [R10C2 operational readiness](R10C2_operational_readiness.md) for
fault boundaries, retry budgets, measurement scope and staging prerequisites.

## R10C3 candidate acceptance — security and isolated staging

The actual CI #27 evidence and security review are recorded in
[R10C3 security and staging](R10C3_security_and_staging.md).
R10C2 artifact SHA-256 and every indexed file were independently verified.
The 54 HIGH OS findings remain blockers (17 unique advisories).

| Gate | Required evidence |
|---|---|
| Available security updates | Fresh stable/security updates, unchanged Python/numerical pins, complete before/after dpkg inventory and raw scan |
| Scan coverage | Exact scanner/installed OS inventory, locked and frozen Python inventory reconciliation, complete summary, per-finding disposition; no package stripping or waivers |
| Defense in depth | Actual R10C2 worker PID 1 zero effective/bounding capabilities and no-new-privileges; existing CPU/memory/QC/failure/tenant tests unchanged |
| Web runtime | Existing npm audit gate, retained raw JSON and disposable web build identity |
| Technical handoff | Zero HIGH/CRITICAL image and zero npm runtime findings; exact archive checksum and source/image identities; branch CI may record blocked state, tag CI must fail with blockers |
| Artifacts/review | Mandatory final indexed evidence after real integration. Cleared worker archive retention only; no registry deployment, hosted web artifact or security authorization from CI |
| Hosted staging | Explicit isolated target approval plus verified registry/web artifacts, migration/auth/storage checks, two tenants, hosted operational load/recovery, cross-version restore/rollback and reviewed release evidence |

External staging and public release remain blocked unless and until all
applicable gates are actually observed and authorized. No capability or
scientific scope change.

## R10C3.1 candidate gates

- Mandatory tracked-source credential pattern hygiene, no secret-bearing patch; separate owner-led revocation/history response.
- Provider-neutral runtime contract and exact new staging origin plan; actual hosted credentials not authenticated by offline preflight.
- Existing seven release jobs plus actual finite image execution, idle/fault exit, bounded/overlapping claims and three verified exports. Required batch evidence checked against source/image and indexed.
- Existing image and web security gate unchanged. Fresh hosted Supabase, modern key compatibility, scheduled execution, backup/restore and rollback are not yet established. See [transition runbook](R10C31_cloud_transition.md).

## R10C3.2 gates (disposable acceptance CI #30; security blocked)

- All seven release jobs must pass for the exact pushed revision. Preserve scientific blocker, full 0001–0027 replay, Auth/Storage, browser workbench and 12 successful operational plus three batch publications.
- Resolve public Ubuntu 24.04 base digest; build once with signed upgrades and exact Python wheels; verify installed OS and Python inventories against raw, unfiltered Trivy results.
- Verify same-image Python 3.12 and UID/GID 10001, seccomp filter, zero capabilities, no privilege escalation, read-only root, writable 128 MiB nodev/nosuid/noexec tmpfs; retain and revalidate evidence.
- Retain CI #29 comparison across vendor authority/severity, known vendor hold, all raw findings, web runtime audit, archive hash and disposition. A green functional run is not release clearance.
- No hosted deployment, live credential authentication, scheduler SLA, version rollback, backup restoration or field inversion qualification is asserted.


## R10C3.3 historical vendor gate (CI #31 accepted; security blocked)

- Require the actual built image source-package inventory; reconcile exact binaries, source names and source versions against independent dpkg and raw scanner records.
- Review all 17 prior HIGH IDs; compare vendor source-version minima with Debian ordering; retain any ignored/unevaluated installed source as a blocker, even when absent from raw findings. No risk exceptions or removed packages.
- Retain v4 release index, v3 security disposition and reviewed source hash. Missing, changed or incomplete evidence rejects handoff. CI #30 old schema remains a historical record only.
- All seven jobs must pass for exact pushed revision. No hosted staging until technical clearance, fresh vendor and remaining-severity review, exact archive and separate owner approval.

## R10C3.4.1 dependency remediation gate (CI #33 accepted; vendor holds remain)

- CI #32 failed the previous complete inventory contract; do not treat its partial evidence as release acceptance.
- Install pip only in the separate build environment, use it to check the application dependency graph, and copy only the application venv. The final image must contain the exact application lock (43 distributions), Requests 2.34.2 and unchanged scientific pins; pip, setuptools and wheel must not be present as installed or importable tools. Do not install the three Ubuntu venv/seed packages in the final stage; retain all base OS packages.
- Independent final-runtime metadata, lock and complete Trivy package inventory must agree exactly. Reject duplicate names, missing/extra packages and targeted recurrence; retain all raw findings, dpkg binary/source evidence, eleven targeted Python observations, UNKNOWN, HIGH/CRITICAL and all historical vendor holds. Non-zero web audit blocks clearance.
- Revalidate all seven jobs, 27 migrations, actual image health/identity and hardening, web/browser integration, capacity, fault recovery, tenant fencing and batch acceptance. Index v5 and disposition v4; no hosted staging or archive retention unless the unwaived technical gate clears.

## R10C3.5.1 separate public vendor probe (CI #34 canonical accepted; probe did not start)

- Keep canonical Ubuntu worker, runtime locks, migration, scanner and authorization code unchanged.
- Pull publicly, resolve exact Wolfi base digest, install signed official packages, retain complete base and probe APK metadata and image/archive identity. Check every target-origin member against its reviewed upstream fixed minimum, actual Python 3.12 SQLite linkage, full unfiltered scan and historical advisory recurrence. Reject missing, duplicate, mismatched or incomplete OS inventory; UNKNOWN/HIGH/CRITICAL or historical recurrence blocks the isolated probe.
- The probe has no application code, Supabase, provider credentials, image publication, or staging authority. Record the vendor seed-wheel dependency and other findings; separately qualify a final worker only after reviewing all 17 historical advisories and ensuring no build-tool leakage. A passing probe is package evidence only.

- R10C3.5.1 regression: runner context must be absent from the probe job-level environment. First runner step initializes the disposable evidence directory via RUNNER_TEMP and exports it via GITHUB_ENV. Require actual probe image/scan evidence before further runtime decisions. Reject util-linux 2.42.3 even if it is the intermediate upstream fix; conservative minimum 2.42.4.

## R10C3.5.2 repository reconciliation and dormant seed evidence

- CI #35 canonical passed; recompute all 19 indexed evidence, 37 source and 27 migration hashes and exact security disposition. Preserve all existing gates.
- Original isolated vendor probe artifact 18428521086: after correcting the expected public repository URL, replay unchanged evidence and reconcile all 45 installed OS packages with raw scan, 24 base packages retained, fixed minima for SQLite, ACL and util-linux, Python 3.12.16 linked SQLite 3.55.0, zero raw scan findings. This is target prequalification only.
- Verify only the documented public HTTPS repository is enabled in the base and probe; reject mixed, private, legacy, non-HTTPS and spoofed endpoints. New probe runs require exact image-bound seed-wheel metadata and its evidence hash. Reject absent/malformed identity, missing or duplicate wheels and missing vendor metadata; test archive-reading without executing code. Historical replay can omit new artifacts, explicitly recording that they were not collected.
- A zero OS-only scan is not evidence of absence of vulnerabilities in a dormant wheel, nor does it resolve all historical advisory reviews. Qualify and reconcile the complete actual worker and seed-wheel disposition before clearance.

## R10C3.6 full historical vendor and seed-wheel eligibility

- CI #36 canonical and probe #3 accepted as evidence checkpoints, not security clearance. Reconstruct the original reports and verify both artifact SHA-256s. Reconcile new live or historical probe inputs without modifying the original evidence; historical replay explicitly reports review-source drift.
- Require one review for each of the 17 immutable historical advisory IDs and source origins; check all installed distribution-origin members against documented upstream minima or exact reviewed vendor versions. Do not infer a fix from scanner omission, version increments, absence of a required origin, Ubuntu not-affected status, or an unreviewed branch snapshot. Any historical recurrence, even LOW, holds eligibility.
- Current probe: 11 fixed upstream minima, three proven OS source-origin absences (systemd, dpkg, perl), three unresolved historical holds. Compare all 18 vendored dependencies from the seed manifest and BOM, corroborate wheel version with the APK package, and report the three setuptools metadata-version conditions. Installer remains build-only; technical worker qualification, deployment and external staging are always false for a probe.
- Contract tests must exercise complete review coverage, false-green zero-scan case, version bump without proof, missing origin, newly present source, recurrence, seed mismatch/duplicate, evidence substitution and historical-source replay. CLI strict package-clearance mode returns nonzero when held; ordinary pipeline evidence collection succeeds if reports are valid and retains a separate explicit blocked status.

## R10D-A candidate foundation gate

- Preserve 0001–0027 byte-for-byte; add contiguous 0028 with default-closed execution gate. Prove authenticated and service-role writes cannot enable it and direct inserts/RPC cannot enqueue, fail closed on missing gate.
- Only guarded disposable CI can toggle the hold for existing acceptance suites. Verify actual dataset registration, closed API, direct RPC, direct table admission, project-page disclosure and zero processing rows, then rerun all original full-release acceptance gates.
- Hosted qualification requires new project, ledger and gate verification, private preview protection, synthetic tenants and separate approvals. No worker credentials, job deployment or scheduler until the existing strict R10D-B security gate clears. See R10DA_staging_foundation.md.

## R10D-A hosted advisor correction (candidate 0029)

- Require all seven flagged function paths pinned to pg_catalog, pg_temp;
  require get_user_workspace_id() invoker, no anon execute, authenticated
  own-only mapping SELECT and existing service-role access.
- Run disposable two-tenant workspace/project/dataset isolation and null-JWT
  denial, plus service-only metrics RPCs before enabling local workload
  admission. Rerun all existing seven CI jobs with 29 contiguous migrations.
- After separate hosted approval, verify exact ledger, false gate, no queue
  rows, security advisors and real protected web/tenant/storage tests.
  Do not qualify hosted worker, restore/rollback or external staging from
  this candidate. Empty-database index/plan advisories remain workload review.
