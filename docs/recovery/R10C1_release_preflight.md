# R10C1 — Offline deployment preflight and release evidence

**Starting checkpoint:** R10B, `cc1b987c751a1a7184e811188f19b1630e7b4d05`,
[CI 53127361576](https://github.com/ogatech4real/geophysics_os/actions/runs/53127361576).
All seven R10B jobs passed; 222 worker tests, 28 web contract tests,
real browser QC and verified ZIP export, including failure and isolation.
R10C1.1 was accepted in all seven release jobs at 5f930a1 (CI #26). R10C2 extends its evidence index; see [operational readiness](R10C2_operational_readiness.md).
It makes no new scientific admission or deployment claim.

## Repository and configuration

The root `fly.toml` is the single worker configuration candidate; its
historical app name, region, health service exposure and VM sizes are not
an approved target or measured capacity. The worker is built from the
repository root with the existing pinned runtime dependencies and a
resolved base-image digest. Keep the queue polling process running;
`/health` is liveness and `/ready` checks dependencies. R10C2/R10C3 must
evaluate service exposure, resource sizing and recovery before hosting.

Remove tracked JetBrains `.idea` metadata and ignore it and non-example
environment files. This is source hygiene, not a history rewrite or full
secret audit. The patch deletes tracked IDE configuration from the
checkout; back it up outside the repository beforehand if needed.
IDEs can regenerate ignored local files. Do not commit provider secrets.

The preflight is offline and uses only the Python standard library.
Release CI is pinned to Python 3.12; the offline script requires at least
Python 3.11 (including `tomllib` and `hashlib.file_digest`). Developers
without 3.12 may try their installed newer Python, e.g. Windows
`py -3.14`, for offline checks only. Do not change the pinned worker
image or scientific environments on that account. Python 3.10 is not
sufficient for this script. The release CI result is authoritative.

```bash
python -m unittest discover -s scripts/tests -p test_release_preflight.py
python scripts/release_preflight.py preflight --mode repository
```

Run repository preflight after committing the patch, from a clean
checkout. It checks exact Git revision, tracked-source hygiene, blank
web environment template, Fly build/process/readiness/no-scale-to-zero
contract, source lock/config/script hashes and ordered complete migration
chain (0001–0027 at this checkpoint). The repository mode checks no
credentials or service availability. Never place generated evidence or
secret configuration inside the tracked source.

The disposable mode is exclusively invoked by release CI after it has
verified the local migration ledger and provided the local Auth/Storage
configuration. Even `supabase --version` is invoked only after entering
the disposable project: the pinned CLI can generate
`supabase/.temp/cli-latest`. The source checkout must remain clean;
CI #25 identified the root-working-directory problem and R10C1.1
corrects it without relaxing the cleanliness gate. Web and worker origins must match the exact guarded
loopback URL. It rejects missing, equal, placeholder or obviously
misclassified keys, QA/AI mode misuse and incompatible health port.
No origin, key or secret value appears in the generated record.

For planning a future hosted configuration only, the offline check can
be run by an authorized operator in a secure local environment after
injecting the documented variables (see [ENV_VARIABLES](../ENV_VARIABLES.md)):

```bash
python scripts/release_preflight.py preflight --mode hosted-plan
```

This validates the common standard HTTPS Supabase origin supported by
the current web CSP and checks key separation/structural role hints.
It does not authenticate keys, inspect a secret manager, connect to a
service, or authorize a deployment. Do not paste credentials into
commands, issue comments or logs. A legacy JWT role hint is unverified,
not a trust decision. No actual hosted credentials are used in R10C1.

## Release evidence contract

The existing Release CI (seven jobs) remains authoritative. R10C1 adds
checks before starting the disposable service stack and a final evidence
index after browser/worker/Supabase integration has succeeded. It uses
the existing image scan and does not weaken any HIGH/CRITICAL gate.

The artifact `r10c1-release-evidence` includes:
- `release-preflight.json`: exact source revision, relevant tracked file
  SHA-256 hashes, migration filenames/versions/digests, non-secret
  worker configuration contract and redacted preflight result.
- `migration-versions.txt`: actual applied disposable migration ledger
  (must exactly match the source chain).
- `base-image-digest.txt`, `worker-image-inspect.json`,
  `worker-runtime-identity.json`, `worker-os.txt`, and
  `runtime-dependencies.txt`: the built Linux/amd64 worker ID, digest
  of the base, image label and embedded source/worker/engine revision,
  non-root UID and resolved runtime.
- `web-build-id.txt`: the Next.js production build ID captured after
  build and checked unchanged after authentic browser integration.
- `image-vulnerabilities.json` and `image-scan-summary.json`: complete
  existing scan evidence. Image ID, security severity counts and
  blocking disposition must reconcile.
- `release-evidence.json`: final source/run identity and SHA-256
  index of those exact evidence files. It is generated only after the
  disposable integration step passes in that job.

The index is a reproducibility record, not a signed provenance statement
or proof that the other six independent jobs passed. The local worker
image ID is **not** a registry digest and the web build ID is **not** an
immutable web deployment artifact digest; neither can be used to
authorize a hosted rollout. The record explicitly denies external
staging and deployment even if the image scan is clean. Registry
publication, exact web deployable artifact and an isolated hosted
acceptance record belong in R10C3 after security clearance.

## Acceptance and stop conditions

1. Targeted offline unit tests, clean configuration preflight and the
   full seven-job Release CI pass on the exact R10C1 candidate revision.
2. Reconcile `release-evidence.json` with the actual run, source revision,
   migration ledger, image/runtime identity, build identity and complete
   scan. Preserve the artifact (30-day CI retention).
3. Confirm ERT QC only, verified export and all existing scientific,
   tenant, queue, retry and lifecycle tests remain intact.
4. Review R10A3/R10B security findings again against this image. HIGH or
   CRITICAL findings remain release-blocking; no external staging, tags,
   real credential use, production migration or registry publication.
5. R10C1.1 is accepted on the exact CI #26 revision. R10C2 is the
   next candidate, with one bounded operational package covering worker-path
   dependency outages, resource limits, workload performance, restart and
   same-image configuration rollback.
   R10C3 is security disposition and isolated hosted staging, contingent
   on clearance and authorization. Independent measured-data inversion
   qualification remains a separate workstream.

No licences or external-data rights are established by this patch.
Review licensing, previous repository history and privacy/security before
external distribution. Historical Fly/production guides are not current
deployment instructions.
