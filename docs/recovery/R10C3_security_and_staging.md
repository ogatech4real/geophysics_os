# R10C3 — Security disposition and isolated staging qualification

## Accepted operational checkpoint (CI #27)

**Accepted:** `b11f8c437f796aae98d665c003b2a9b675d22b9d`, branch
`recovery/release-baseline`, [Release CI #27](https://github.com/ogatech4real/geophysics_os/actions/runs/53139750329),
attempt 1. All seven jobs succeeded; the release job logged 22 preflight,
222 worker and 34 web contract tests, actual Chromium and worker
integration, and zero npm runtime audit vulnerabilities.
The [retained artifact](https://github.com/ogatech4real/geophysics_os/actions/runs/53139750329/artifacts/18402725115)
was downloaded and matched GitHub's SHA-256
`23b4af6a918172c355103c3424e402a2dc5fa79810009910bca7ead88e17880d`.
Every file indexed by `release-evidence.json` matched its checksum;
the operational report was independently revalidated. The artifact
retention expires 31 January 2027; its historical security comparison
snapshot is checked in separately (not an allowlist).

| R10C2 observed result | Measurement |
|---|---:|
| Capacity: concurrent tenants / workers / jobs | 2 / 2 / 8 |
| Capacity elapsed (bounded batch; includes worker start) | 7.239 s |
| Observed batch throughput (not hosted SLA) | 66.31 jobs/min |
| Maximum capacity queue / run time | 6.689 s / 1.169 s |
| Highest capacity worker cgroup peak | 159.45 MiB of 512 MiB |
| Highest worker peak across drills | 170.02 MiB of 512 MiB |
| OOM kills | 0 |
| Database path readiness recovery | 4.046 s |
| Storage path readiness recovery | 3.017 s |
| Storage failed retry budget | 3 attempts, 35.496 s, no artifacts/revision, HTTP 409 export |
| Hard-interruption recovery (accelerated fixture deadline) | 12.330 s, attempt 2, stale renewal/publication rejected |
| Successful verified jobs including resilience phases | 12 |
| Same-image rollback | retained manifest SHA-256 unchanged; fresh run succeeded |

These results close the disposable R10C2 milestone. They do not prove
maximum upload throughput, sustained production capacity, real service
failure outside the worker path, full five-minute lease recovery time,
cross-version rollback, database restore or field inversion.

## Actual security disposition at the accepted checkpoint

The exact scanned image was
`sha256:a817cd3c7ece456a52b08630dca1bc8b82844f447fd88d7ed9a4c0ce9bc82ae7`
on Debian 13.8, linux/amd64. Its scanner reported 54 HIGH, 0 CRITICAL,
115 MEDIUM, 72 LOW and 23 UNKNOWN package findings; 17 unique HIGH
advisories, all OS packages, 0 with a reported fixed version, and zero
HIGH/CRITICAL Python findings. The web runtime audit in the job log was
clean. These findings are not resolved by functional CI.

| Source package family | HIGH package findings |
|---|---:|
| util-linux | 36 |
| sqlite3 | 7 |
| ncurses | 4 |
| glibc | 2 |
| systemd | 2 |
| dpkg | 1 |
| acl | 1 |
| perl | 1 |
| Total | 54 |

The comparison snapshot `R10C2_security_baseline.json` records every
blocking installed package and advisory, the exact source, image and
artifact identity, raw scan and summary SHA-256, and scanner-reported
fix status. Counts are *package findings*, not 54 distinct CVEs.
The Debian source trackers confirm the importance of distribution-specific
status: on review, [util-linux CVE-2026-76642](https://security-tracker.debian.org/tracker/CVE-2026-76642)
and [glibc CVE-2026-146838](https://security-tracker.debian.org/tracker/source-package/glibc)
still identified affected Trixie versions; fixes in another release or
a vendor's lower urgency classification do not establish a fix in this
image or an accepted risk exception. No assertion of exploitability or
non-exploitability is made for individual deployment paths.

## R10C3 candidate — actual changes and acceptance

1. Keep the accepted Debian 13/Python 3.12 glibc runtime and all numerical
   dependency pins. Apply available upgrades from the signed configured
   stable/security package sources at image build time. Fail on APT
   refresh errors; no distro mixing, package stripping, package database
   removal or vulnerability ignore lists. Build fresh from the resolved
   base digest; record the installed OS inventories before/after and full
   Python runtime pins. A base digest alone no longer identifies a
   reproducible rebuild, because updates can change; keep the exact
   scanned archive and its checksum if the technical gate clears.
2. Re-run all existing seven-job gates, including R10C2 actual fault/load
   scenarios. Disposable operational workers drop all Linux capabilities
   and set no-new-privileges; verify effective/bounding capability and
   no-new-privileges values of the actual process PID 1. This is a
   defense-in-depth control, not a waiver, and is not proof of equivalent
   hosted enforcement. Existing one CPU / 512 MiB limits stay intact.
3. Reconcile the complete Trivy Debian inventory (including epochs and
   Debian revisions) to installed dpkg package names and versions, ensure
   no package present in the selected base disappears, reconcile the
   complete installed Python freeze (including packaging tools via
   `pip freeze --all`) and exact numerical pins with scan
   coverage, and verify each finding's installed version. Recompute the
   existing scanner summary from raw data and compare it exactly. Retain
   npm runtime audit JSON without removing the existing low-or-higher
   command gate. Record each current HIGH/CRITICAL finding as persistent
   or newly reported, whether a fix is reported, and the next action.
   A previously reported finding absent from the new scan is not
   automatically proven fixed; retain it for review.
4. Require and checksum `security-disposition.json`, package inventories,
   web audit and scanned worker archive SHA-256 in the final release
   evidence. Verify the same archive bytes before and after scan and
   again before the final index; test the same local image ID. The
   canonical artifact is now `r10c3-release-evidence`.
5. Technical candidate gate is clear **only** with zero HIGH/CRITICAL
   image findings and zero npm runtime audit findings, no risk exceptions.
   Branch candidate CI may succeed with known image blockers and retains
   the blocked disposition for engineering. Version-tag CI fails with
   unresolved blockers after collecting disposition/evidence; there is
   no publishing or deployment step. The exact scanned worker tar is
   retained as `r10c3-scanned-worker-candidate` only after the release
   job succeeds and clears the technical gate on a recovery-branch push.
   Even then the other six jobs must be verified and a human must review
   remaining severities and explicitly approve the separate staging target.
   A clear technical gate is not a security sign-off.

Available upgrades may not remediate any current blockers. If the new
scan still records unfixed HIGH/CRITICAL findings, halt external staging
and seek actual vendor-supported fixed versions or qualify a different
supported glibc-based Python 3.12 candidate using the **same** full gates.
Do not perform repeated cosmetic rebuilds, reduce scanner coverage,
mix Debian releases, infer unreachable code, downgrade severity or treat
non-root/capability controls as automatic exceptions. No risk
acceptance has been authorized. An alternate base must complete full
dependency, inventory, numerical, browser and operational parity.

## Offline candidate handoff (only after technical clearance)

The retained worker archive is a Docker save archive, **not a registry
digest**. The disposable web build embeds local public Supabase settings,
so its build ID is evidence of that test build, not a hosted web artifact.
It must not be promoted. Neither a registry push nor a hosted build
occurs in this workflow.

Download both artifacts for the exact new successful Release CI run,
extract them outside the checkout, verify all seven job conclusions in
GitHub, then check source/receipt consistency and scanned archive bytes:

```cmd
py -3.14 scripts/release_preflight.py staging-check --evidence "C:\path\to\release-evidence" --worker-archive "C:\path\to\worker-image.tar"
```

The offline check verifies all evidence checksums against the release
index, exact clean checkout/migrations/configuration, source/image,
security disposition, runtime identity, hardened operational evidence
and archive SHA-256. A blocked, stale (more than 72 hours old), incomplete,
foreign or altered result is refused. A clean result still sets
`complete_workflow_status_verified`, `hosted_web_artifact_qualified`,
`hosted_staging_qualified`, `external_staging_authorized` and
`deployment_authorized` to false. It is not a signed attestation;
authenticate the original GitHub run and archive, and recheck security
immediately before any later hosted action. After approval, load the
verified archive, compare its local image ID, transfer that exact image
to an authorized private registry, verify the resulting immutable
registry manifest digest and use that digest for any subsequent deploy.
A rebuild from a floating tag is not an equivalent artifact.

## Conditional hosted staging runbook and exit criteria

**Not executed or authorized by this patch.** The R10C3 milestone has
a security gate and a hosted acceptance gate. Passing the first does not
pass the second. Obtain explicit approval of the staging project, apps,
registry, authorized test accounts, data and spend before use; use only
synthetic or separately authorized data. Do not use production URLs,
secrets or live user records and never put credentials in Git or CI
artifacts.

| Stage | Required evidence before progression |
|---|---|
| Isolated identities | Separate Supabase project and Storage, separate Fly worker app, isolated web environment and non-production auth users; independently reviewed target identities, origin matching and secret references. All QA flags and AI off. |
| Security & artifacts | Exact successful Release CI, fresh full scans/disposition and reviewed remaining findings, explicit reviewer approval, verified worker registry digest; separately build the same web source for the intended staging public environment (no service key in public variables), retain exact hosted build artifact/digest, rerun security and web tests against that artifact. Never deploy the loopback build. |
| Database & backup | Replay the contiguous reviewed migration chain in the empty staging DB, compare ledger and RLS/Storage authorization, retain pre-cutover backup and a tested **separate isolated** restore target with measured RPO/RTO. No destructive reversal or migrations in production. |
| Worker deployment | Start one 512 MiB / one CPU candidate worker by immutable registry digest, verify exact source, process readiness/liveness, non-root and available hosted privilege restrictions; compare against CI, not assume Fly enforces Docker flags. Avoid public worker exposure except controlled platform health checks. Review actual configuration before deploying. |
| End-to-end acceptance | Two isolated authenticated tenants, CSV and native JSON registration, queue, successful ERT QC, SHA-256 verified export, tenant and unsupported-feature denials; one malformed/failed run must not publish. No field data unless authorized. |
| Operational rehearsal | Repeat bounded load and dependency-path interruption in staging without disrupting shared services, then measure a full-duration lease interruption, sustained workload and representative maximum-size supported input; capture peak resource use, queue/run timings and actual recovery. Qualify limits only from observed data. |
| Cross-version rollback | Retain both reviewed worker and web artifacts by immutable digest, prove schema compatibility, pause candidate queue consumers before replacement, preserve immutable publications; roll back to known-good exact artifacts, verify historical exports and fresh work. If there is no previous qualified artifact, establish a known-good staged baseline first. Test backup restoration into an isolated target; measure recovery objectives and data integrity. |
| Acceptance record | Document exact stage identifiers without credentials, build and registry digests, migrations, security disposition, operational results, limitations, rollback/restore and explicit owner approval. Only then may R10C3 hosted staging be marked accepted. R11 public release remains separate. |

No hosting provider API or deployment command is triggered by R10C3
candidate CI. Do not use historical deployment instructions as permission.

## Local regression

```cmd
py -3.14 -m unittest discover -s scripts/tests -p "test_release_*.py"
node --test apps/web/nextjs-app/tests/r10c2-operational.test.mjs
```

After committing, run repository preflight. CI remains pinned to Python
3.12 and the existing Node version; the local Python 3.14 check is
offline only. New images, installed-package inventories, the hardened
containers and hosted tests are not established by local unit tests.
