# R10A worker deployment candidate (not deployment authorization)

For the current release-engineering procedure, see [R10C1 release preflight](R10C1_release_preflight.md). This remains historical worker build context and does not authorize hosted deployment.

The historical Fly.io deployment guides predate R10A. Use the repository root
`fly.toml` as the sole configuration candidate. Do not follow legacy commands
that build from `workers/python` or deploy its deleted Fly configuration.

Release CI is the reference build. From the repository root, in a Bash shell
with Docker available, the equivalent local candidate build is:

```bash
docker pull --platform linux/amd64 python:3.12-slim-trixie
base="$(docker image inspect python:3.12-slim-trixie --format '{{index .RepoDigests 0}}')"
revision="$(git rev-parse HEAD)"
docker build --pull --platform linux/amd64 --build-arg "PYTHON_BASE=$base" --build-arg "SOURCE_REVISION=$revision" -f workers/python/Dockerfile -t "geophos-worker:$revision" .
```

Use a clean committed checkout. CI records the exact base digest, OS/platform, image identity
and runtime dependencies; a later build is a new candidate and must be scanned
and tested again. No live service secrets belong in build arguments or the image.

The runtime exposes /health for liveness and /ready for cached read-only
dependency checks. Readiness requires access to the jobs table and the
datasets-input, datasets-norm and artifacts buckets. Test real queue execution
and authenticated publication separately; readiness alone is not sufficient.

Do not deploy or link a hosted Supabase project at R10A. Inspect the candidate
CI and image vulnerability report first. Hosted staging, resource sizing,
migration cutover, exact registry image digest, rollback and secret injection
are R10C acceptance requirements. HIGH/CRITICAL findings must be resolved
before external staging; a passing candidate job is not release clearance.

## R10A3 operating-system security candidate

R10A2 passed real functional CI, but its Debian 12.15 image was not cleared
for public use (88 HIGH and 2 CRITICAL package findings, 34 unique IDs).
Select the maintained Debian 13 (Trixie) variant of the official Python
3.12 image, rather than changing Python or the numerical dependencies.

The Debian security tracker records both previously reported critical
issues as fixed in Trixie:
- https://security-tracker.debian.org/tracker/CVE-2025-7458
- https://security-tracker.debian.org/tracker/CVE-2023-45853

This justifies the candidate change; it does not guarantee a clean worker
image. The final scan must match the built image identity and include both
OS and Python inventories. All HIGH/CRITICAL findings remain blocking,
whether a fix is reported or not. Inspect the per-package and unique-ID
summary before external staging. Do not delete system libraries, suppress
findings, or weaken the gate merely to produce a green CI result.
