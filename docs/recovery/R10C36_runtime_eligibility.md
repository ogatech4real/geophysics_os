# R10C3.6 — consolidated alternate-runtime security disposition

## Independently accepted baseline (2 January 2027)

Source `fbaf4567644f8f6c292469ba07581abba784fea4`, CI #36 run 53210020410, all seven jobs passed. Evidence artifact 18429094398, ZIP SHA-256 `09c2217e6155dd37f4dd03010c8b7a1d46accc12ec487ea413bc41ec2922bb0f`. Verified all 19 indexed evidence files, 37 tracked source hashes and 27 migration hashes and reproduced the complete security disposition exactly. Canonical Ubuntu worker unchanged, 38 MEDIUM, five LOW, zero HIGH/CRITICAL/UNKNOWN, three historical vendor holds. Eight-job capacity 7.294 s. No candidate image archive retained.

Public Wolfi probe #3 run 53210020339, job 164776470012; artifact 18429743032, SHA-256 `eef3f074b3abd4553451000fa3a41d3d40c0f916fac4c2410662c46ba1992cb7`; image ID `sha256:a96fafb632002a9290b50e65dd0cb9a229989b31238b9a0bcc2b985915e759b0`. Digest-resolved public base `cgr.dev/chainguard/wolfi-base@sha256:b21adfae7b9dbb0d111b082ad484b38ec007d86b3bdc5b67b2bdeafbeebb82d1`. Verified 24 base packages preserved, all 45 OS packages reconciled, all three target checks passed, zero raw scan findings. The approved public repository and installer metadata are present. Original vendor probe report reproduced exactly before modifying source.

## Complete historical review, not just three targets

The 17 previous HIGH advisory IDs are deliberately preserved. The machine-readable review records independent references and package-origin mapping, conservative fixed minima or explicit holds. Results for the actual #3 artifact: 11 fixed upstream minima, three absent sources (systemd, dpkg, perl), three unresolved holds.

| Advisory | Probe installed source | Disposition |
|---|---|---|
| CVE-2026-154739 | sqlite 3.55.0-r0 | Upstream 3.55.0 affected; no verified fixed signed Wolfi package |
| CVE-2026-154740 | sqlite 3.55.0-r0 | Upstream 3.55.0 affected; no verified fixed signed Wolfi package |
| CVE-2026-146838 | glibc-2.44 2.44-r43 | Affected upstream range includes 2.44; exact branch fix ancestry or vendor disposition not established |

SQLite chronology at https://www.sqlite.org/chronology.html identifies 3.55.0 as latest published release; 3.56.0 is still marked pending in draft chronology. Debian security trackers https://security-tracker.debian.org/tracker/CVE-2026-154739 and https://security-tracker.debian.org/tracker/CVE-2026-154740 explicitly identify 3.55.0 as affected and list unresolved Debian source fixes. Exact Wolfi recipe blob `0db5bc68df76b21a71508ac1ac0ef2029b4715f6` (3.55.0-r0) fetches the upstream release without a recorded security patch for these advisories. Its historical advisory file blob `e19b0cfbc7a1c9a33bf325b0a73673933257b9f4` lacks these two IDs. A missing scanner observation is not a fix. For glibc, Debian tracker https://security-tracker.debian.org/tracker/CVE-2026-146838 links the upstream fix. Wolfi recipe blob `18567a67db99f48cfbdd3002de73415462f2a4d1` pins branch commit `f30fb2c1e9d4c5f469ea1d3fd84b30544dc6c434`; the fix ancestry was not independently established. Do not claim it vulnerable beyond the available evidence, or clear it by version alone.

## Seed-wheel disposition

`py3-pip-wheel 26.3.1-r0` owns `pip-26.3.1-py3-none-any.whl`. Wheel SHA-256 `e51d2d930ea22da4b19fec2595e08071b4af3d8527b3bec35810e7ada1a4b095`; 18 vendored component versions reconcile exactly between manifest and embedded CycloneDX BOM (root pip excluded from the vendor count). setuptools 70.3.0 is below the reviewed upstream fixed minimum for CVE-2025-47273 (78.1.1), CVE-2026-59890 (83.0.0), and GHSA-xmj3-9gf7-h52w (84.1.0). These are metadata comparisons, not assertions that every vulnerable code path exists or is reachable within the wheel. The exact Wolfi py3-pip advisory file blob `bc50763840841469d6d04baeec7cb6681c7d79da` records CGA-p6wh-jxvc-2c6c (CVE-2025-47273), detection at setuptools 70.3.0 and pending-upstream-fix. No documented fixed event was present. The vendor Python recipe requires the pip seed package. Never satisfy that dependency using an empty dummy package, silently remove signed package-owned files, omit known components from a scan, or accept the presence of build-only installers in the final worker.

## Decision and next gate

Do not replace the canonical Ubuntu image with this Wolfi composition. Both have unresolved historical vendor holds. Avoid repeating probes merely because CI is green. Keep the canonical application functional and unmodified. The existing probe may be run when signed vendor packages/advisories change; it will now emit a separate `runtime-eligibility.json`. A valid evidence workflow can be green while eligibility is blocked. Re-run a strict review of retained evidence using:

```cmd
py -3.14 scripts/release_runtime_eligibility.py PATH_TO_EXTRACTED_PROBE --revision fbaf4567644f8f6c292469ba07581abba784fea4 --historical-replay --require-package-clearance
```

The current artifact deliberately exits 1 in strict mode. Use no history-replay override for live evidence. The script cannot authorize staging even if every package review clears.

Next: establish exact signed fixed package availability for all three Wolfi holds; independently review all installed-origin versions. Design an installer-free final runtime using a supported package split or fully independently attested assembly: any Python payload copied from a build image must be complete, identity-bound and independently scanned with package provenance; no missing OS inventory coverage. Do not introduce a self-maintained CPython/SQLite package without an explicit maintenance and security decision. When the package gate clears, consolidate full exact-lock worker build, same-image scans, non-root and read-only execution, operational resilience, capacity, batch and rollback evidence into a single qualification increment. Only a separately accepted complete worker can proceed to R10D isolated hosted staging.

Public alternatives remain imperfect: Fedora 45's published sqlite 3.54.1-2.fc45 changelog does not demonstrate fixes for these three relevant SQLite CVEs (https://packages.fedoraproject.org/pkgs/sqlite/sqlite/fedora-45-updates.html). SUSE's CVE-2026-154740 tracker remains pending (https://www.suse.com/security/cve/CVE-2026-154740.html). Do not restart distro migration based on a single advisory or assume paid registry access resolves missing fixes. Hosted staging and production remain unauthorized.
