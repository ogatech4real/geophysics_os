# R10C3.4 — dependency remediation and outstanding vendor holds

Historical candidate: CI #32 failed complete inventory reconciliation. The installer design is superseded by [R10C3.4.1](R10C341_build_only_pip.md); vendor holds remain.

## Accepted CI #31 evidence, 1 January 2027

Source: `68fb38904cabb3e599892238f9befc3a4b6aebe4`, tree
`3f3016600f2c2c27df5c4eb9eea53c812efbe6c3`.
[CI #31](https://github.com/ogatech4real/geophysics_os/actions/runs/53197258683)
passed all seven jobs. Evidence artifact 18424693338, ZIP SHA-256
`4112f570ead0810271200b51359903466bd4d73ff0434d679434befa994943dd`.
Independently verified all 19 indexed evidence hashes, 35 source-file
hashes, 27 migration hashes and recomputed security, operational and
batch dispositions from the retained inputs.

- Image `sha256:70d20f75d6f4041971f33d3b5736b4ebfbd57c7c5ad96f1571dc0e49ddc350d5`;
  Ubuntu 24.04 LTS, Python 3.12.3, Linux amd64, non-root and restricted
  filesystem/kernel execution accepted. 92 base OS packages, 108 final
  OS packages, 44 Python runtime packages; no removed base packages.
- Image raw scan: 0 CRITICAL, 0 HIGH, 60 MEDIUM, 8 LOW, 0 UNKNOWN;
  npm runtime audit 0. Eight jobs in 6.693 s, 71.72 jobs/min in the
  bounded test; worker peak memory 148.4 MiB (512 MiB allocation);
  12 verified operational and three batch publications.
- No candidate archive retained, no registry digest, no hosted
  staging or release authorization, no field inversion qualification.

All 17 historical HIGH IDs were independently reconciled: 11 fixed
source-version minima verified; three vendor-confirmed not affected;
three vendor holds remain. Neither a clean high-severity scan nor
the disposable tests resolve the following advisories:

| Source | CVE | Observed source version | Ubuntu disposition |
|---|---|---|---|
| sqlite3 | CVE-2026-159452 | 3.45.1-1ubuntu2.15 | needs evaluation |
| acl | CVE-2026-54369 | 2.3.2-1build1.1 | ignored |
| util-linux | CVE-2026-78410 | 2.39.3-9ubuntu6.7 | ignored |

## Implemented change: 25 actionable scan rows

The 68 findings are package/advisory observations, not 68 unique CVEs.
CI #31 reports these actionable groups:

| Runtime package | CI #31 observations | Remediation |
|---|---:|---|
| pip (PyPI) | 5 MEDIUM, 1 LOW | 25.0.1 -> 26.3.1 |
| requests (PyPI) | 2 MEDIUM | 2.32.3 -> 2.34.2 |
| python3-pip-whl (Ubuntu) | 14 MEDIUM, 2 LOW | Never install in final stage |
| python3-setuptools-whl (Ubuntu) | 1 MEDIUM | Never install in final stage |
| Others | 38 MEDIUM, 5 LOW | Vendor fixes or separate risk review still needed |

Reviewed against the actual raw CI #31 scan. The eight PyPI advisory
fixed minima are 25.3, 26.2.0, 26.1, 26.1, 26.1.2 and 26.0 for
pip (CVE-2025-8869, CVE-2026-13346, CVE-2026-3219, CVE-2026-6357,
CVE-2026-8643, CVE-2026-1703), and 2.32.4 and 2.33.0 for Requests
(CVE-2024-47081, CVE-2026-25645). See
[pip release notes](https://pip.pypa.io/en/stable/news/),
[PSF advisory](https://github.com/advisories/GHSA-qwm4-qh6w-59xr),
[Requests release notes](https://github.com/psf/requests/releases),
and [Requests advisory](https://github.com/advisories/GHSA-gc5v-m9x4-r6x2).

The final runtime derives from the same signed, upgraded Ubuntu base
as the independent builder stage. Install python3.12-venv only in the
builder at the base interpreter's exact package version. Copy only the
virtual environment, not the builder's OS packages or dpkg database.
All installed base packages remain; no packages stripped, scanner
filter, fabricated inventory, distribution mixing, registry secret or
waiver. CI independently reconciles the final package inventory with
the scanner, proves the builder-only packages are absent, verifies the
two upgraded versions and blocks recurrence of the targeted advisories.
The full raw scan and all 17 historical vendor dispositions remain.
UNKNOWN severity also blocks the technical gate.

The target is up to 25 fewer scan rows, **not a measured result**.
If the database, base packages and other findings are unchanged this
would leave 43 observations (38 MEDIUM and 5 LOW). The actual next scan
may differ. Pillow CVE-2026-137940 is still reported against 13.0.0;
no 13.1.0 wheel was available in the tested public package index.
Do not lower the severity gate to simulate closure.

## Registry decision and exit criteria

Docker Hardened Images Community requires authentication
([Docker documentation](https://docs.docker.com/dhi/how-to/use/)).
Authentication is acceptable in principle with a scoped read-only
credential stored privately in CI, but not a remediation in itself.
The [DHI Debian 13 SQLite advisory](https://osv.dev/vulnerability/DHI-r2jz-vr6c-vjax-e4dc)
still lists affected versions without a demonstrated fix; DHI should
not be selected solely to eliminate a reported hold. Debian stable
also remains vulnerable according to its
[tracker](https://security-tracker.debian.org/tracker/CVE-2026-159452).
Amazon Linux 2023 still has pending SQLite remediation; rolling
alternatives would need full independent vendor and scanner coverage.
No alternate registry or spending is authorized by this patch.

The three Ubuntu holds are not remediated by this increment. Do not
change their status without vendor-confirmed fixed minima or
not-affected evidence, or a fully requalified maintained alternative
with verifiable source-package provenance for all 17 historical IDs.
The existing strict gate remains the decision authority. If the
remaining vendor fixes are unavailable, hold the release rather than
repeat cosmetic image switches. Conduct an owner residual-severity
review, confirm revocation/rotation of legacy credentials and review
history before staging. In parallel, plan the new isolated Supabase
project and Cloud Run Jobs without using live credentials or migrating
hosted data.

After push, require all seven CI jobs and review
`r10c34-release-evidence`. The expected index schema is v5, security
disposition v4. Check actual package inventory, all eight target
advisories, complete raw severity counts, three vendor statuses,
scientific and operational evidence. If the holds remain, archive
retention and release tags must remain blocked. No hosted staging,
production migration, or inversion acceptance is authorized.
