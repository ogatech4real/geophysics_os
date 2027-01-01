# Operational scripts

- `release_preflight.py`: offline R10C1 configuration and CI evidence contract.
  Run from a clean committed repository using Python 3.12:
  `python scripts/release_preflight.py preflight --mode repository`.
  No service credentials or network access are required for that mode.
- See [R10C1 release preflight](../docs/recovery/R10C1_release_preflight.md)
  for acceptance tests and limitations. Do not point disposable fixtures
  at a hosted project.
