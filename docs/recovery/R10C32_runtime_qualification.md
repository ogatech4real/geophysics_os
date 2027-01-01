# R10C3.2 — hardened public runtime qualification

> CI #30 accepted the disposable runtime, not staging. See [R10C3.3 independent vendor review](R10C33_vendor_advisory_reconciliation.md) for all 17 historical IDs and three unresolved holds. The artifact names and schemas below describe the original R10C3.2 gate.

## Baseline and objective

R10C3.1 CI #29 passed all seven jobs for
`2f8543928950b5a8f91d61b299b9475477672b11` (run 53190706595).
Artifact 18421844969, SHA-256
`31be2c1598f40f7edadf26f1fc79297139539b365e3895dab7e5b669eae2fd99`,
contains the checked release index and 17 indexed files. The raw scan had
54 HIGH (17 unique IDs), zero CRITICAL, 115 MEDIUM, 72 LOW, 23 UNKNOWN.
No HIGH/CRITICAL Python or runtime npm findings were reported. Security
remained blocked; no scanned-image archive was eligible for retention.
The snapshot in R10C31_security_baseline.json preserves all 54 findings;
the prior R10C2 snapshot is not deleted.

## One public, independently qualified runtime

The default worker image now builds from public `ubuntu:24.04`, pinned
to the actual pulled registry digest in disposable CI. No additional
registry credentials are required. Signed Ubuntu repository updates
and Python 3.12 plus its venv are installed with apt; scientific and
worker package pins remain unchanged, including numpy, scipy, pydantic.
The isolated venv pins pip to 25.0.1 (the CI #29 observed version);
full inventory is scanned, including OS-managed Python and packaging
packages. No package stripping, manual suppression, distro mixing,
or scanner-side severity override is permitted.

Ubuntu is a candidate, not a security certification. The prior Debian
image's distribution support is not a reason to ignore its findings.
Ubuntu has published [USN-9444-1](https://ubuntu.com/security/notices/USN-9444-1)
for util-linux and other vendor-specific fixes. However
[CVE-2026-78410](https://ubuntu.com/security/CVE-2026-78410) is documented
as ignored for Ubuntu 24.04 as of the transition review. That is not
proof of remediation. The candidate will remain blocked while the
affected source family is installed and this reviewed hold remains.
A genuine documented fix or verified not-affected disposition, with
exact installed version and independently rerun evidence, is required
before changing the hold. Do not interpret absence from a scan as proof
of a vendor fix. If the hold persists, a different maintained public
runtime or vendor fix is required; do not start a hosted trial anyway.

## Qualification and release evidence

The exact built image must be Linux amd64, Ubuntu 24.04, Python 3.12
venv, UID/GID 10001, and carry the exact source revision and base digest.
CI runs a no-network in-image probe with no credentials: read-only root,
bounded writable 128 MiB /tmp tmpfs with nodev/nosuid/noexec, zero
effective/bounding capabilities, no privilege escalation, and seccomp
filter mode. The continuous operational, batch, browser and actual
queue worker launches use the same restricted filesystem and privilege
settings. Kernel evidence on capacity/recovery and overlapping batch
workers is checked rather than inferred from Docker flags alone.
The bounded CPU/memory profile is unchanged. The earlier scientific
work and ERT QC scope are unchanged.

The new evidence artifact is `r10c32-release-evidence`. Inspect
`release-evidence.json` (v3), `runtime-qualification.json`,
`security-disposition.json` (v2), raw image scan, complete inventories,
migration ledger, web audit and operational/batch readiness reports.
The security disposition blocks on any HIGH/CRITICAL, any of the 17
prior HIGH advisory IDs still reported even at lower/unknown severity,
the documented vendor hold, or any npm runtime finding. It retains
comparisons by package/advisory and lists prior IDs not reported;
not reported does not mean fixed. No risk exceptions are applied.
Raw counts remain separately visible from the stronger gate.
Candidate functional CI can complete even when security is blocked;
release tags fail and no exact worker archive is retained in that case.

If technical clearance is eventually proven, only the exact tested
archive can be passed to a separate review; verify checksums, current
scan age, the entire seven-job result and remaining severities. The
provider-neutral deployment contract explicitly does not claim that
Cloud Run provides identical Docker filesystem or kernel controls;
validate provider sandbox and compensating controls separately rather
than retroactively waiving disposable hardening.

## Hosted boundary

No change to migration files, scientific handlers or public scope.
No credentials, hosted calls, resource creation, Fly deletion, new
Supabase migration, registry push or Cloud Run execution are included.
Owner-led legacy secret revocation and history review remain
mandatory. R10D is separately authorized isolated staging only
after security clearance, then exact artifact promotion, new Supabase
migration, real hosted tenant/storage/worker checks, restore and
version rollback; public release is later.
