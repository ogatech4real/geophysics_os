# R10C3.1 — credential containment and cloud transition candidate

## Accepted baseline and remaining blockers

GitHub Release CI #28, run 53147701925, completed successfully on
`b49479ad6fc21c20304c217ef6b7d5890724a373`.
The retained exact-image disposition reports 54 HIGH (17 unique), zero
CRITICAL, 115 MEDIUM, 72 LOW and 23 UNKNOWN package findings. All HIGH
findings are persistent OS findings without a scanner-reported fixed
version. Functional success is not security clearance. The scanned worker
archive was not eligible for retention. The prior R10C3 technical and hosted
gates remain in force, including the full unfiltered image scan and web audit.

Do not switch distributions merely to make findings disappear. Ubuntu's
[USN-9444-1](https://ubuntu.com/security/notices/USN-9444-1) documents
a util-linux fix for Ubuntu 24.04; its
[CVE-2026-78410 status](https://ubuntu.com/security/CVE-2026-78410) still
identifies an ignored change on that release, so adopting Ubuntu has not
been justified as a complete remediation. Docker Hardened Images merit
a separately qualified Python 3.12/glibc assessment, but
[registry authentication is required](https://docs.docker.com/dhi/how-to/use/)
and a different OS package inventory must be accounted for, not exempted.
Keep Debian 13 and all numerical pins in this candidate; repeat the existing
signed upgrades and full scan as part of the required code-change CI, not
as a claim that vulnerabilities have been fixed. Do not start another
blind rebuild cycle. If the gate remains blocked, qualify an actual
vendor-supported alternative with exact inventories and all existing
scientific, runtime and operational gates, or await vendor-supported fixes.
No user risk exception has been granted.

## Mandatory credential containment (owner action)

Three historical reports contained a likely legacy service-role JWT. Neither
its validity nor live use has been verified. Treat it as exposed. The patch
does not include original secret values in deletion hunks; after applying
it locally run:

```cmd
py -3.14 scripts/release_credentials.py redact-legacy-docs
git add FLYIO_CONNECTION_ERROR_DIAGNOSIS.md FLYIO_DEPLOYMENT_DIAGNOSIS.md FLYIO_MERGE_DECISION.md
py -3.14 scripts/release_credentials.py check
```

This rewrites only the matched privileged key patterns within the named
historical documents, preserves bytes elsewhere, is idempotent and prints
paths only. The repository preflight refuses likely privileged Supabase
credentials remaining in tracked source. It is a scoped pattern check,
not a general-purpose secret scanner or history scrub. Do not copy, publish
or inspect old values in logs or diffs. The history remains exposed on
existing refs; redaction does not revoke keys.

Before any hosted staging, the owner must assess old project access and
audit records, disable/revoke compromised legacy keys (including JWT signing
key consequences and session invalidation where appropriate), remove them
from Fly/Vercel/local configuration, and verify invalidation without
sharing secret values in chat/Git. Coordinate any history rewrite and
credential-related disruption independently. Back up legacy data, Auth
and Storage with documented access and retention; do not delete or reset
the old project. Record containment/rotation evidence without values.

## Hosting contract

The provider-neutral `deploy/worker-contract.json` specifies unchanged
one CPU/512 MiB, linux/amd64, root build context. Continuous poller
remains the default and is unchanged; Fly config is an optional historical
rollback reference, not required for preflight. Google Cloud Run Worker
Pools can run the default command with one manually managed instance,
no public endpoint, and the existing private health/readiness probe
where supported. A running idle pool incurs charges.

Prefer Cloud Run Jobs for low-volume hosted staging. The **same retained
image** supports a non-HTTP worker invocation:

```sh
python -m worker.main --mode batch --max-jobs 4 --claim-window-seconds 120
```

An empty queue is normal exit zero; a claim/dependency/processing exception
is nonzero, not a false idle success. A completed workflow may be a
scientific failure recorded by the existing handler; inspect the DB job and
run statuses, not solely the Cloud Run execution status. Never fabricate
or manually reset leases. This command processes due claims serially,
does not launch a health server, never sleeps waiting for future due work,
and stops taking new claims at the elapsed claim window or maximum count.
The window is not a compute timeout. A termination stops further claims
where possible; an interrupted active claim is recovered by the existing
lease/retry mechanism. Provider timeout is the hard bound.

The staging candidate is a single task per execution, parallelism 1,
max-retries 0 (Supabase owns retry budgets), 240-second task timeout,
and an authenticated five-minute schedule. These are initial proposed
parameters, not qualified workload or latency limits. Different executions
can overlap, including delayed/duplicate schedule delivery; no global
singleton is promised. Atomic DB claiming, attempt-scoped objects and
lease fencing keep concurrent consumers from duplicating publication.
Monitor concurrent executions, budget, backlog age and failures. Start
with controlled on-demand executions and enable scheduling only after
staging evidence and owner approval. The interval adds up to five minutes
of nominal queue waiting plus startup/scheduling variability; retries and
expired leases are picked up on later executions. Do not deploy continuous
and batch simultaneously as a default. A sustained or large workload may
justify the worker pool instead.

## Security-qualified isolated deployment (not performed here)

1. Verify all seven CI jobs for the exact commit, current archive checksum,
   release evidence and security disposition; require actual security clear
   and reviewer approval including remaining severities. No archive will
   be retained if blockers persist.
2. Create a **new** Supabase staging project in an approved region, separate
   from the legacy and eventual production projects. Record the new/legacy
   refs out of Git; configure authentication site/redirect URLs, mail,
   rate limits and approved test identities. Verify the old project has
   not been selected. Use official [migration workflow](https://supabase.com/docs/guides/deployment/database-migrations).
   From the exact clean commit, operator confirms the selected new ref, then
   `supabase link --project-ref NEW_STAGING_REF`, `supabase migration list`,
   `supabase db push --dry-run`, and only after reviewing the complete
   expected chain `supabase db push`. Do not include historical seed data,
   use destructive reset, repair a migration ledger, or run on the old
   project. Compare the final ledger to CI (currently 0001–0027), verify
   RLS, private buckets and Auth separately. Backup/restore into a distinct
   isolated target is mandatory, not a destructive rollback migration.
3. Use the fresh **publishable** and individually named **secret** API keys
   recommended in [Supabase API keys](https://supabase.com/docs/guides/getting-started/api-keys).
   Keep existing application variable names for compatibility:
   NEXT_PUBLIC_SUPABASE_ANON_KEY receives the publishable key;
   SUPABASE_SERVICE_ROLE_KEY receives a server-only opaque secret key.
   Use separately named secrets for the worker and web backend. Set
   SUPABASE_URL and NEXT_PUBLIC_SUPABASE_URL to the exact new origin.
   A protected operator shell may run `release_preflight.py preflight
   --mode hosted-plan` with those values and
   GEO_EXPECTED_STAGING_SUPABASE_REF / GEO_LEGACY_SUPABASE_REF (both exact
   20-character project refs); it checks the new target differs from old.
   QA flags and AI must be unset. It authenticates nothing. The worker
   uses apikey-only for modern secret keys, keeps legacy JWT behavior for
   disposable CI. Actual hosted modern-key Auth, REST and Storage must
   be verified, including signed download and two-tenant denial.
4. After approval, create Google Cloud project/billing/region, private
   Artifact Registry, two least-privilege service accounts (worker and
   separate scheduler invoker) and Secret Manager key references. Keep
   the registry near Supabase. Load the verified retained Docker archive
   and compare image ID, tag and push those exact bytes, verify the
   registry manifest config digest equals the scanned local image ID.
   Deploy **by registry digest**, never rebuild the source for deployment.
   No public HTTP or broad IAM bindings. Google APIs and billing actions
   are outside the repository CI.
5. Conditional command template, only after owner authorizes actual
   resource names, credentials, costs and security review (official
   [Cloud Run Jobs](https://docs.cloud.google.com/run/docs/create-jobs)):

   ```sh
   gcloud run jobs create geophos-staging-ert --project=APPROVED_GCP_PROJECT \
     --region=APPROVED_REGION --image=VERIFIED_ARTIFACT_REGISTRY_IMAGE_AT_DIGEST \
     --service-account=APPROVED_WORKER_SERVICE_ACCOUNT \
     --command=python --args=-m,worker.main,--mode,batch,--max-jobs,4,--claim-window-seconds,120 \
     --cpu=1 --memory=512Mi --tasks=1 --parallelism=1 --max-retries=0 --task-timeout=240s \
     --set-env-vars=SUPABASE_URL=https://NEW_STAGING_REF.supabase.co \
     --set-secrets=SUPABASE_SERVICE_ROLE_KEY=APPROVED_SECRET_NAME:APPROVED_VERSION
   ```

   Use numeric secret version and explicit staging project; do not substitute
   an actual key in command history. Inspect deployed settings and security
   controls. Run initially with `gcloud run jobs execute geophos-staging-ert
   --project=APPROVED_GCP_PROJECT --region=APPROVED_REGION --wait`. The
   dedicated Scheduler service account requires roles/run.invoker on this
   job only, and OAuth for the Cloud Run API POST
   `https://run.googleapis.com/v2/projects/PROJECT/locations/REGION/jobs/JOB:run`.
   Follow [scheduled job guidance](https://docs.cloud.google.com/run/docs/execute/jobs-on-schedule).
   Budget alerts are not spend caps. Confirm region pricing, logging and
   egress before enabling a schedule.
6. Build separately for the isolated Vercel environment with the new public
   key/origin and server-only secret. Never promote the disposable build.
   Run full R10C3 hosted acceptance plus idle execution, delayed/overlapping
   schedule, provider timeout and full lease recovery, maximum-size inputs,
   sustained workload, cost and private runtime verification. Keep known good
   artifacts and rehearse cross-version rollback/restore. Disable legacy
   Fly consumers only once replacement and rollback are verified; if legacy
   credentials are exposed, containment takes precedence over continuity.
   No production users or external field data until separate sign-off.

## Disposable CI additions

The actual existing R10C2 operational test continues unchanged through its
original capacity, fault, interruption and rollback phases. Afterwards it
runs the same scanned container with the finite entrypoint, checks idle
exit, nonzero dependency fault without claim, a one-job cap leaving queued
work, two overlapping executions with distinct claims, three verified
published exports, cross-tenant denial, hardening/resource observations,
and an empty queue. The required `batch-readiness.json` is bound to exact
source, image and CI identity and checksummed into the final release index.
Local tests exercise limits, timing, errors, key-header semantics and
credential/configuration contracts; the actual Docker and real disposable
Supabase gates must still run in GitHub. Hosted scheduling and billing,
modern-key Auth/Storage, restore, full lease duration, and provider
deployment are not proven. No scientific scope change.

**Subsequent increment:** [R10C3.2 runtime qualification](R10C32_runtime_qualification.md) supersedes the R10C3.1 Debian candidate configuration; the vendor-hold and no-waiver boundary remain.
