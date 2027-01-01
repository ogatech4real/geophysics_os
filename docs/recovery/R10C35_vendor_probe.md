# R10C3.5 — public vendor package prequalification

## Accepted CI #33, no deployment authorization

Revision `c971c161d2b3493f6a2fd4281a2a8ed9fc303728`; run 53201963620, seven jobs successful; artifact 18427256688, ZIP SHA-256 `7a6fd5806a2510932a70e9249789831ae272b1ddecce91ba4f5c037c713210f3`. All 19 indexed file hashes, 37 tracked-source hashes and 27 migration hashes independently verified; security disposition rebuilt exactly from raw evidence. Image ID `sha256:9211e2a82e32b3ce897f4740e0722cae54ff5f69ee8fc2ad0a4fe305b7a4d51c`. 43/43 installed/scanned Python packages, 105 OS packages, all 92 base retained. 0 critical, high or unknown; 38 medium and five low observations. Pillow 13.0.0 CVE-2026-137940 is the one Python medium observation, no fix reported by CI. All eleven targeted Python advisories not reported; web audit zero. Twelve operational and three batch verified jobs; eight-job capacity 8.309 seconds with two workers. Historical vendor dispositions: eleven fixed minima verified, three not affected, three holds. No retained image archive. No field inversion, hosted staging, public release, security clearance or deployment authorized.

## CI #34 and isolated probe startup correction (R10C3.5.1)

Canonical commit `cc565cb7b2dbcfd269673ac9899a29328cdf19bd`, run 53204621147, seven jobs passed; artifact 18427438853 and ZIP SHA-256 `a51b8e696eccc09d28c99a9f93509ae3cc553b4ea891f5d7f4303ec0808586de`. All 19 indexed evidence hashes, 37 tracked-source hashes and 27 migration hashes verified; complete security disposition independently rebuilt. The 43 Python distributions and 105 OS packages reconcile, all 92 base packages preserved; zero CRITICAL/HIGH/UNKNOWN, 38 MEDIUM, 5 LOW. Twelve operational and three batch verified jobs, eight-job capacity 6.197 seconds; three vendor holds, no candidate archive.

Separate run 53204619511 (workflow attempt #1) concluded failure with zero jobs and no artifacts. The workflow definition references runner.temp in job-level env, outside the allowed contexts documented at https://docs.github.com/en/actions/reference/workflows-and-actions/contexts#context-availability. This identifies a startup-definition error consistent with the observed failure; no package transaction or scan took place. Initialize the evidence path in the first runner step using RUNNER_TEMP and GITHUB_ENV, and retain the initial revision marker with the partial evidence. The existing step-level artifact path is permitted. No change to canonical worker or its security policy.

Rechecked the three Ubuntu advisory trackers; their Noble dispositions are unchanged. The util-linux vendor note identifies upstream 2.42.4 as the complete fix for the legacy bind-source path. Adopt 2.42.4 conservatively instead of the earlier 2.42.3 minimum; no other target clearance conditions change.

## CI #35 and public repository reconciliation (R10C3.5.2)

Canonical commit `fe3b9cf4adccda0f5f437252eb1150d67c063b95`; run 53206786298, seven jobs passed; artifact 18429281190, ZIP SHA-256 `9e9f0348eac894293c9a74f2135fc91514c8f7b020effe9c1e2c2c9d0d5eb991`. All 19 indexed artifact hashes, 37 source hashes and 27 migration hashes verified; identical security disposition rebuilt. Ubuntu worker unchanged: 38 medium, five low, zero critical/high/unknown; 17 historical vendor reviews include three holds. Eight-job capacity 6.201 s; no candidate image retained. External staging remains blocked.

Separate run 53206786470, job 164766228171, built the probe, verified Python linkage and scanned successfully. Reconciliation alone rejected the expected package repository. Artifact 18428521086, ZIP SHA-256 `0067e137edb79c7e1bb92c628450c6a03918ced22751bf8a72a8081adee46fdd`; actual configured repository `https://apk.cgr.dev/chainguard`, documented for free Wolfi images at https://www.chainguard.dev/docs/chainguard/containers/building-and-modifying/packages/package-model (public package repository; no additional secrets). Image ID `sha256:667cc51081679ae0c1d3ff0a491b81e7cb789651cb3771736c89d91f827ffead`. Corrected offline reconciliation of the unchanged artifacts accepts all 24 base packages, all 45 installed/scanned packages including origins, sqlite-libs 3.55.0-r0, libacl1 2.4.0-r6, libblkid/libmount/libuuid 2.42.4-r4, Python 3.12.16 linked to SQLite 3.55.0 and OpenSSL 4.0.5. Zero raw scan findings across every severity. All three target fixed-version checks pass.

The scanner emitted only the OS package group. The APK database includes `py3-pip-wheel 26.3.1-r0`, owning `/usr/share/python-wheels/pip-26.3.1-py3-none-any.whl`. Its vendored packages were not assessed by the raw OS-only scan. R10C3.5.2 inventories the wheel and embedded vendor manifest/BOM without importing or installing the wheel, in the same disposable image under a non-root read-only network-disabled process. New probe runs require this additional image-bound evidence; historical replay does not fabricate it. No scanner filtering or acceptance of risk.

Next, review seed-wheel metadata and all 17 historical advisories for the proposed replacement profile, then qualify the complete exact-lock worker, same-image operational resilience and unwaived full scan. Do not change the canonical Ubuntu worker or release gate until the replacement satisfies those requirements. No field inversion or hosted staging authorization.

## Current vendor research (1 January 2027)

| Advisory | Noble status and CI #33 source | Upstream fixed minimum | Wolfi recipe version |
|---|---|---|---|
| CVE-2026-159452 | sqlite3 3.45.1-1ubuntu2.15, needs evaluation | 3.55.0 | 3.55.0 |
| CVE-2026-54369 | acl 2.3.2-1build1.1, upstream API changes considered too intrusive to backport | 2.4.0 | 2.4.0 |
| CVE-2026-78410 | util-linux 2.39.3-9ubuntu6.7, backport declined | 2.42.4 (conservative vendor-note minimum) | 2.42.4 |

Vendor references: https://ubuntu.com/security/CVE-2026-159452, https://ubuntu.com/security/CVE-2026-54369, https://ubuntu.com/security/CVE-2026-78410.
Independent fixed upstream release evidence: https://security-tracker.debian.org/tracker/CVE-2026-159452, https://security-tracker.debian.org/tracker/CVE-2026-54369, https://security-tracker.debian.org/tracker/CVE-2026-78410. Debian stable still lacks all three requisite fixes; Debian testing/unstable is not an accepted production base.

Public Wolfi recipes directly retrieved from wolfi-dev/os (Git blob IDs):
- sqlite.yaml: 0db5bc68df76b21a71508ac1ac0ef2029b4715f6, packages sqlite-libs.
- acl.yaml: b3869bfc3281e6a5b409aea8b9bf6d2ed0b8ebec, package libacl1.
- util-linux.yaml: f6fdc7eef1f87a9919a6eaf1b70fed58e31f0959, package libmount.
- python-3.12.yaml: 11f8bb36c52d1fa645ba44380a2dae57c768f08b, Python 3.12.16 git maintenance version; python-3.12-base requires py3-pip-wheel.
- py3-pip.yaml: 47c9aafdb846932cb0cb02597ba601576b35ac4e, pip 26.3.1 with vendor modifications.
- Base documentation: https://images.chainguard.dev/directory/image/wolfi-base/overview.

A published source recipe is not proof of a signed package being available or installed, or of the complete scan result. Wolfi is a promising candidate but not a qualified worker. The wheel seed dependency is an explicit design concern given CI #32; do not silently remove system files or declare it harmless. An upstream-version probe is not a complete Wolfi vendor review.

## Isolated execution

On the next push the separate **GeophysicsOS R10C3.5 public vendor probe** workflow downloads the digest-resolved public Wolfi base, installs the three target libraries and Python 3.12 via the base's signed repositories, and records complete APK inventory, origin/version, linked Python SQLite version, raw Trivy scan and exact image/archive identity. It does not copy or execute application code, provision Supabase, use secrets, publish an image, or modify the canonical release workflow. The three deliberately installed probe libraries are not a proposed worker dependency list.

Retain and inspect `r10c35-public-vendor-probe` even if the isolated job fails:
- Every target-origin binary must meet the corrected upstream version and no target advisory may be reported, irrespective of severity.
- Independently reconcile every OS package and source version against the unfiltered scan. Any historical recurrence, UNKNOWN, HIGH or CRITICAL blocks the probe.
- The seed package, all residual raw findings, and remaining 14 historical advisory dispositions are review inputs, not waivers.
- A passing probe provides evidence for the three target versions only. It does not imply security clearance. If the package versions fail, scan coverage fails, or seed-wheel provenance cannot be resolved, do not change the canonical worker.

If the package screen passes, select a seed-free maintained Python 3.12 runtime strategy, review all 17 historical IDs against the actual alternative distribution, requalify the full exact pip-free application lock, hardening, disposable migration, UI, operational fault/capacity and batch tests on one candidate image, and retain the exact archive only when the complete canonical security gate clears. No provider credentials or hosted migration before authorization. A fresh signed vendor fix on Ubuntu would instead be simpler if it becomes available.
