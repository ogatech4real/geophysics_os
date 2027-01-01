# R10C3.3 — historical vendor-advisory reconciliation

## Accepted CI #30 checkpoint

The functional baseline is [CI #30](https://github.com/ogatech4real/geophysics_os/actions/runs/53193938714),
source `aa1635761f707c7c4166adf4ed601db41515cbd5`, tree
`a51cf3e9bc3f7bc7bce3d32a591e2b025edd537a`. All seven jobs passed
and the release-tag enforcement and candidate archive retention steps
were skipped. Evidence artifact 18423297162, SHA-256
`397ab8b7d3edf7670310d24518bd1fa02d97bd25e23e24e1a82bed3cf74f1fb9`:
all 18 indexed evidence hashes, 34 source hashes and 27 migration
hashes were independently checked. Operational, batch and security
dispositions were recomputed against the exact source revision.

| Measure | CI #30 observation |
|---|---|
| Worker image ID | `sha256:88b27cce4a971c89fc5a7c443ffbb75ab067692f139b0766372bed9a1d3aa238` |
| Base | `ubuntu@sha256:541f4bc68ba6724c7bbf055e3f8e9fd1be134f690a5521a22e7904249ed82f09` |
| Runtime | Ubuntu 24.04.5 LTS; Python 3.12.3; UID/GID 10001; Linux amd64 |
| Hardened execution | Read-only root; 128 MiB writable restricted tmpfs; seccomp mode 2; zero capabilities; no new privileges |
| Inventory | 92 base OS, 108 worker OS and 44 Python packages; zero removed base OS packages |
| Raw image scan | 0 CRITICAL, 0 HIGH, 60 MEDIUM (52 OS, 8 Python), 8 LOW (7 OS, 1 Python), 0 UNKNOWN |
| Web dependency audit | 0 reported runtime findings |
| Capacity | Eight jobs, two workers, two tenants; 6.720 seconds, 71.43 jobs/min bounded batch; peak worker 154 MiB / 512 MiB |
| Resilience | 12 verified successful operational publications; DB/storage failure and recovery; retry exhaustion; kill/lease fencing; same-image rollback |
| Batch | Three verified publications, bounded claims, distinct concurrent claims, idle/failure exits |
| Scope | Disposable only; ERT QC only; no field inversion, hosted SLA, actual version rollback or database restore |

CI #29 had 54 HIGH, 115 MEDIUM, 72 LOW and 23 UNKNOWN. CI #30's
zero HIGH is an improvement in the raw candidate scan, not evidence of
equivalent vendor coverage or a finding-by-finding fix. No deployable
archive was retained; there is no registry digest.

## Independent vendor review (1 January 2027)

The frozen Ubuntu 24.04 review in
[R10C32_ubuntu_vendor_review.json](R10C32_ubuntu_vendor_review.json)
covers all 17 unique historical HIGH IDs, with the authoritative
Ubuntu tracker link and fixed source-package minimum where applicable.
This is a reviewed snapshot, not a live vendor API or a risk waiver.

CI #30's raw source inventory and reported package versions match the
vendor fixed minimum for 11 IDs; Ubuntu identifies three as not
affected. These are vendor-specific dispositions, not a claim that
the Debian advisories were all patched. Three unresolved cases remain:

| Advisory | Source package | CI #30 source version | Ubuntu 24.04 status |
|---|---|---|---|
| [CVE-2026-159452](https://ubuntu.com/security/CVE-2026-159452) | sqlite3 | 3.45.1-1ubuntu2.15 | Needs evaluation (not the obsolete sqlite package) |
| [CVE-2026-54369](https://ubuntu.com/security/CVE-2026-54369) | acl | 2.3.2-1build1.1 | Ignored; no demonstrated fix |
| [CVE-2026-78410](https://ubuntu.com/security/CVE-2026-78410) | util-linux | 2.39.3-9ubuntu6.7 | Ignored; no demonstrated fix |

R10C3.2 already held the util-linux case. R10C3.3 closes the gap
for all historical IDs. Ubuntu's ignored status is not a finding
of safety. No prior HIGH may be released merely because it is
missing from the latest raw scan or downgraded. The 68 residual
raw findings also require a documented residual-risk review before
any hosted staging approval.

## Change and acceptance contract

- Keep the exact Ubuntu runtime selection, Python pins, image build,
  non-root restrictions, operational/batch suites and 27 migrations.
  No package is removed; no advisory filtered or waived.
- Collect `worker-os-source-packages.tsv` from the **actual built
  image** with dpkg-query (installed binary name/version and source
  name/version), compare with every installed binary and scanner source
  record, and reject missing, contradictory or duplicate inventory.
  Names are from the current vendor; e.g. Ubuntu login is sourced from
  shadow, not Debian's util-linux. Do not force Debian's source mapping
  onto a different distribution.
- Require complete reviewed coverage of all historic IDs; compare
  source versions using Debian version ordering, not lexicographic
  comparisons. A fixed minimum that is not met is a blocker, as are
  ignored and unevaluated vendor advisories whose source packages
  are installed. Record all 17 outcomes, even package-absence cases.
- Preserve every raw historical finding regardless of severity. Keep
  the unwaived HIGH/CRITICAL and web audit gates.
- Evidence schema advances to release-evidence/v4 and
  security-disposition/v3. The index binds the reviewed file hash,
  independent package inventory and hold count. Retention of exact
  scanned archive remains conditional on technical clearance.
  Old CI #30 is not v4 evidence; no retroactive fabrication or
  new eligibility is implied. Expected outcome for the same observed
  source versions is three holds and security_candidate_clear=false.
- All seven new CI jobs must pass. Review
  `r10c33-release-evidence`, its indexed checksums and actual source
  inventory before accepting this increment. If the package versions
  or scanner details change, reassess the results rather than expect
  precisely the same counts. Re-review current vendor records before
  changing any reviewed status or approving stage eligibility.

## Exit sequence toward hosted staging

1. **Owner containment in parallel**: confirm the previously exposed
   legacy credentials were revoked/rotated, old deployment secrets
   removed, backup/retention verified, and credential history reviewed.
   Redaction alone is not revocation. Do not delete the old project.
2. **Resolve the three vendor holds**: obtain vendor-fixed source
   minima or a vendor-confirmed not-affected result for every case.
   If Ubuntu remains held, pre-screen publicly pullable maintained
   Linux amd64/glibc Python 3.12 candidates against all 17 advisories,
   full scanner OS/Python coverage, signed package updates, and
   unchanged numerical dependencies. Package absence is acceptable
   only as an authentic maintained base inventory, not stripping or
   a disguised suppression. A new distro needs its own complete vendor
   mapping and contract; do not relabel this Ubuntu review.
   A vendor fix without adequate scanner coverage is insufficient.
   Do not repeatedly rebuild the same held image hoping for a green scan.
3. **Qualify the selected candidate once**: the complete seven-job CI
   suite, exact source/image, fresh complete scan, zero unwaived
   blockers and residual review, versioned archive with verified
   checksum, and offline staging-check are prerequisites to handoff.
   Do not publish an independently rebuilt image under the same name.
4. **R10D isolated hosted staging, separately approved**: create a new
   staging Supabase project, not production or legacy; link only the
   confirmed new ref; dry-run and apply the complete migration chain
   0001–0027; verify ledger, RLS/tenant isolation, Storage, Auth,
   test identities and modern publishable/secret key roles. Keep
   credentials outside Git. Configure a separate hosted web build
   with the new project values; never transfer the disposable web build.
5. **Google Cloud worker**: transfer the exact retained candidate into
   an approved Artifact Registry repository, record its registry digest
   and verify digest-specific security. Use an isolated Cloud Run Job
   with 1 CPU, 512 MiB, 1 task, parallelism 1, retries 0, timeout 240 s,
   max 4 claims and a 120 s claim window. Start with controlled manual
   executions; exercise actual provider resource and permission limits
   and document differences from the Docker sandbox. Verify least-
   privilege access, queue transitions, successful/failure/retry,
   concurrency and end-to-end ZIP hashes. Then qualify the proposed
   five-minute authenticated schedule, backlog age and cost; do not
   run the continuous poller alongside it by default.
6. **Complete hosted acceptance**: verify cross-tenant denial from the
   real web UI, expired/stale lease recovery, scheduler overlap and
   interruption, real previous-version rollback, database/Storage
   backup restore in a separate target, incident runbook, budget and
   monitored queue health. Public preview requires explicit owner
   approval after evidence review. ERT QC only; field inversion remains
   a separate scientific gate.

No live credentials, cloud resource provisioning, migration execution,
registry upload, Fly.io changes or hosted deployment were performed
by this increment. CI success is functional acceptance, not an
authorization to act on a cloud account.
