# R10A worker deployment candidate (not deployment authorization)

The historical Fly.io deployment guides predate R10A. Use the repository root
`fly.toml` as the sole configuration candidate. Do not follow legacy commands
that build from `workers/python` or deploy its deleted Fly configuration.

Release CI is the reference build. From the repository root, in a Bash shell
with Docker available, the equivalent local candidate build is:

```bash
docker pull python:3.12-slim-bookworm
base="$(docker image inspect python:3.12-slim-bookworm --format '{{index .RepoDigests 0}}')"
revision="$(git rev-parse HEAD)"
docker build --pull --build-arg "PYTHON_BASE=$base" --build-arg "SOURCE_REVISION=$revision" -f workers/python/Dockerfile -t "geophos-worker:$revision" .
```

Use a clean committed checkout. CI records the exact base digest, image identity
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
