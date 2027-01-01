# R10C3.4.1 — build-only pip and complete runtime inventory

## CI #32 observed evidence

- Revision: `7551b3f31bf1bffcd46eaa6739d757ea588a23eb`; run 53199956392; release job 164744593265; partial evidence artifact 18424743887.
- Downloaded evidence ZIP SHA-256: `71b1753b4bce51dbdb70c943a521102a71919f76d0c64b91382f0ce60ebe3499`.
- All six scientific jobs passed. The release job completed disposable migrations, SQL and worker tests, image build, runtime hardening, raw scan and web build. It failed at security inventory reconciliation, before browser/operational/batch acceptance and final evidence index.
- The original checker rejects the downloaded evidence with "Invalid or duplicate scanned package". Actual runtime metadata listed 44 distributions; Trivy reported 62 entries because pip 26.3.1 includes 18 vendored components in its SBOM. Several overlap ordinary installed distributions. Do not weaken this contract.
- Scan counts: 0 CRITICAL, 1 HIGH, 39 MEDIUM, 6 LOW, 0 UNKNOWN (46 observations, previously 68). Twenty-five former observations were absent; three new observations came from bundled setuptools 70.3.0: CVE-2025-47273 (HIGH), CVE-2026-59890 (MEDIUM), GHSA-xmj3-9gf7-h52w (LOW). All 92 base OS packages were retained; 105 installed OS packages in the worker. Web audit total 0.
- Independently reconciled OS source versions: 11 historical advisories verified against fixed versions, three vendor not-affected dispositions, three vendor holds (CVE-2026-159452, CVE-2026-54369, CVE-2026-78410). No security clearance or deployment authorization.

## Corrective increment

Create a separate installer venv, create the application venv using --without-pip, install exact existing pins from the installer using pip --python, and run dependency consistency checks from that installer. Copy only the application venv to the final stage. Generate installed distribution metadata directly in the image and compare it exactly against the lock. Reject importable or installed pip, setuptools, wheel and all duplicate/missing/extra distributions. Compare the full independent Trivy inventory against the installed metadata; retain the full raw scan and every previous blocker, including historical OS vendor holds. The checker emits fixed contract-rejection diagnostics rather than suppressing findings. No runtime scientific changes or additional registry credentials.

Expected application package count is 43. Removal of the three vendored observations is a hypothesis until the new image is actually built and scanned. A passing CI with a blocked disposition is not security clearance. All seven jobs, the release index and honest security disposition must be reviewed for the exact pushed revision before continuing. No hosted staging, public release or field inversion authorization.
