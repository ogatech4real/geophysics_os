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
