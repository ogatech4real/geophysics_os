# Operational scripts

- `release_preflight.py`: offline release configuration and R10C3 CI evidence contract.
  Run from a clean committed repository using the standard library on Python 3.11 or newer (CI uses Python 3.12; newer local interpreters are for offline checks only):
  `python scripts/release_preflight.py preflight --mode repository`.
  No service credentials or network access are required for that mode.
- See [R10C1 release preflight](../docs/recovery/R10C1_release_preflight.md)
  and [R10C2 operational readiness](../docs/recovery/R10C2_operational_readiness.md)
  for acceptance tests and limitations. Do not point disposable fixtures
  at a hosted project.

- `release_security.py`: audited installed-package/scan reconciliation and
  unwaived technical security disposition; used by CI only on actual
  evidence. See [R10C3 security and staging](../docs/recovery/R10C3_security_and_staging.md).
- `release_preflight.py staging-check`: offline verification of retained
  complete evidence and the exact scanned worker archive, only after
  technical clearance. Does not authorize, publish or deploy anything.

- `release_credentials.py redact-legacy-docs`: local redaction of likely
  Supabase service-role values from three historical tracked reports. Follow
  with `git add` of those three paths and `release_credentials.py check`.
  This neither rotates keys nor rewrites Git history.
- R10C3.1: see [the fresh Supabase and Cloud Run transition](../docs/recovery/R10C31_cloud_transition.md)
  for the provider-neutral profile, finite mode, exact image handoff, and
  security/hosted acceptance prerequisites.

- R10C3.4: see [historical dependency remediation](../docs/recovery/R10C34_dependency_remediation.md).
- R10C3.4.1: see [CI #32 diagnosis and build-only pip correction](../docs/recovery/R10C341_build_only_pip.md).
  CI retains evidence v5 and disposition v4. The new dependency and
  build-stage remediation does not release the three unresolved vendor holds.

- R10C3.5: isolated [public vendor-package probe](../docs/recovery/R10C35_vendor_probe.md). It cannot clear the canonical worker or authorize deployment.

- R10C3.6: `release_runtime_eligibility.py <probe-evidence> --revision <exact-revision>` independently replays the full probe and reviews all 17 historical advisories plus dormant seed metadata. Use `--historical-replay` only for unchanged earlier artifacts with a different review checkout; `--require-package-clearance` fails while a package hold remains. See [runtime eligibility](../docs/recovery/R10C36_runtime_eligibility.md). No probe can authorize a worker handoff.
