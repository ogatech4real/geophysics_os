# GeophysicsOS — Recovery audit and R09C readiness decision
**Date:** 31 December 2026  
**Baseline:** `main` at `4f8f145c793116d57564b924b01857c4f500af0c`  
**Candidate:** `recovery/integration-baseline` at `4d41d2906836306f9c3b1ce6613a1a4d09a509ad`  
**Owner:** Adewale Ogabi | **Assessment:** engineering and scientific readiness review

## 1. Decision
**GO** for further development from the cumulative recovery branch; **NO-GO** for unrestricted inversion, production deployment, or broad multi-physics/AI expansion. The recovered product is an integration-tested ERT quality-control platform, not yet an independently validated geophysical inversion product. The first deliverable should be a traceable ERT vertical slice: import measured data, validate it, inspect QC, perform a scientifically defensible inversion, interpret results with appropriate limits, and export sufficient evidence to reproduce the result.

Do not restart the project, replace the architecture, merge the old Fly.io branch, or indiscriminately reset hosted infrastructure. Preserve the working baseline; consolidate testing and establish scientific and input-revision contracts first.

### Evidence and scope
- GitHub comparison: candidate is 24 commits ahead, zero behind the original main, 94 files changed, +13,240/-1,303 lines (lockfile changes contribute substantially). [Compare](https://github.com/ogatech4real/geophysics_os/compare/4f8f145...4d41d29), [candidate](https://github.com/ogatech4real/geophysics_os/commit/4d41d2906836306f9c3b1ce6613a1a4d09a509ad).
- Read source at the exact candidate via GitHub and checked matching Git blob hashes for key engine, worker, enqueue and publication modules in the audit workspace. Reviewed relevant database migrations, workflows, web APIs, parsers, prior audit documentation, Dockerfile and Fly configuration. The local mirror is a subset, not a full independent checkout of every historical file.
- [Latest live integration CI run](https://github.com/ogatech4real/geophysics_os/actions/runs/52951692233): success on the candidate; reviewed job evidence. Earlier [atomic lifecycle CI](https://github.com/ogatech4real/geophysics_os/actions/runs/52946910708) and prior supplied terminal/CI records establish milestones.
- Independently executed a targeted numerical observability diagnostic against matching ERT forward and Gauss–Newton sources. This is not a full independent re-execution of the CI suite, field validation, penetration test, secret-history scan, load test, hosted-project inspection or production deployment.
- No source, branch, tag, hosted database, deployment or customer records modified by this audit.

## 2. Recovery trajectory
| Stage | Original issue | Evidence of progress |
|---|---|---|
| Engine | Test collection failed; after import repair, 47 passed and 5 failed | ERT signed geometry and homogeneous response corrected; seismic direct-path layered time repaired; 84 passed + 30 subtests on pinned Python 3.10.11; subsequent engine CI green. Commits 2d7bd69, f1d860d, e7b681c, d7bad95. |
| Worker | Incorrect retry classification, geometry restrictions, brittle mocks and flaky ingestion hashes | Retry, canonical geometry, tests and deterministic normalization corrected; 154 passed twice in isolated QA; cross-platform worker CI added (8899acb). |
| DB | Existing hosted schema/data state and authorization not trusted | Disposable PG17 migration replay, tenant/storage/RPC authorization and provisioning contracts added; migrations 0020/0021 (e99e2c0, 68b8e64). |
| Web | Initially failed build/lint, inconsistent dependency installation | Lockfile, Next 16, Supabase and Zod migrations, session/schema tests and security audit gate (535f27b). |
| R09A | No proven complete auth/storage handoff | Live isolated Supabase sign-in, tenant isolation and raw file contract (3d237d0). |
| R09B.1 | Queue and ERT QC handoff not dependable | Atomic run/job enqueue and real ERT ingestion/QC/plots (e14093e after harness and state-contract repairs). |
| R09B.2A | Non-atomic claim and completion | Atomic claim, retry and lifecycle state transitions (dbf7bf1). |
| R09B.2B | Worker failure/staleness and externally written files could create ambiguous publication | Renewable leases, fenced immutable staging and atomic DB publication, corrected legacy fixture (3966b0b, 4d41d29). |

Latest CI: 187 worker tests, 16 web contract tests, 24 migrations on real disposable Supabase PostgreSQL 17, five SQL contract scripts, web build, reported zero vulnerabilities in the npm production audit, live auth/storage and ERT lifecycle checks. The worker suite grew from an earlier 154 passing tests to 187; earlier engine suite evidence is not a fresh full engine run on this exact head. CI does not establish live production stability or full security.

The historical hosted R07C audit showed six failed jobs, zero successful jobs, six runs with no dataset reference, four dataset rows with empty raw and normalized locations, four raw objects, five artifact objects but no artifact records. Tenant/workspace reference integrity was clean in that sample (one user/workspace). We have permission to discard the old application records; the live hosted project has not thereby been changed. The development/CI project is disposable and separate from hosted resources.

## 3. Architecture and capability maturity
Preserve the present separation: Next.js control plane → Supabase identity/tenant data and transactional queue → Python compute worker → independent scientific engine → attempt-scoped storage and fenced publication. Avoid coupling solver physics to web or API state.

| Capability | Evidence | Status |
|---|---|---|
| Auth and tenant separation | Real isolated two-user integration and SQL privilege/ownership contracts | Integration validated within tested scenarios |
| ERT ingestion and normalization | Actual CSV bytes; raw/normalized digest; canonical data; invalid/forged inputs fail | Integration validated for tested formats, not universal |
| ERT QC | Live synthetic five measurements 12.5, 15.2, 18.7, 20.1, 22.3; mean 17.76; three PNG plots and hashes | Working vertical slice; needs representative instrument datasets |
| Workflow reliability | Competing claim, delayed retry, expired lease re-claim, replay and stale result rejection | Integration validated with bounded fixtures |
| ERT half-space forward | Exact analytical recovery and polarity tests | Valid for stated homogeneous/planar approximation |
| Seismic layered direct path | Analytical regression tests | Baseline only; not refracted-ray solver |
| ERT heterogeneous inversion | Existing code and numerical tests, but rank-deficient forward and synthetic handler | Blocked for real data |
| Other geophysical methods, UQ, joint inversion | Modules and registries exist; not supported by recovered allowlist | Research code; unqualified |
| ZIP/AI interpretation | Legacy UI/API/worker paths | Not requalified; known contract conflicts |
| Hosted operation | Docker/Fly configs exist; prior hosted processing failed | Not certified |

Only `ert_qc`, `qc_placeholder`, and `ert_ip_placeholder` are permitted by enqueue, worker and publication allowlists; the placeholders are plumbing demonstrations rather than validated methods. Do not advertise them as scientific workflows. The QC preview deliberately labels measurement-index plotting rather than physical depth. Retain that honesty.

## 4. Priority findings and evidence

### P0: spatial inversion is not scientifically identifiable with current forward
`engine/kernel/python/geophos_engine/forward/ert_2d.py` lines 1–7, 36–52, 183–215: the legacy key `ert:ert_2d_fdm:1.0.0` is an analytical half-space forward, not an FDM. A vector uses the first value; a grid uses its arithmetic mean. Forward data do not encode the spatial distribution of heterogeneous resistivity. `inversion/gauss_newton.py` sends a vector to this solver and computes finite-difference Jacobian columns.

Independent diagnostic: eight surface electrodes at x=0,...,7 m, five ordered Wenner-like arrays (a=i,b=i+3,m=i+1,n=i+2). Each prediction vector was [50,50,50,50,50] ohm-m for:
- homogeneous 50;
- vector [50,100,200,400];
- grid [[10,90],[50,50]];
- grid [[90,10],[50,50]].

The 5×4 finite-difference Jacobian at [50,100,200,400] was five repetitions of [1,0,0,0], to eight decimals. Numerical rank 1; column norms about [2.23607,0,0,0]. Three parameter columns have zero sensitivity. A regularizer cannot restore observational information missing from the forward. A small residual or a visually attractive section is not proof of valid recovery.

Retain the half-space as an analytical benchmark. Develop/qualify a separate spatially sensitive, explicitly named and versioned forward implementation, preferably by evaluating a well-established scientific ERT backend against an in-house implementation before committing to either. Compare license, portability, dependency footprint, accuracy and numerical cost. Do not substitute an unqualified solver or write a new solver merely for appearance.

### P0: inversion handler substitutes synthetic measurements
`workers/python/worker/workflows/ert_inversion.py` around lines 92, 145–165 and 280–330: 2D branch explicitly builds example geometry, generates observations from the forward model, and starts with an example prior. 3D has synthetic fallback too. The dataset query asks for `raw_sha256`, but migration 0010 defines `raw_dataset_sha256`; correct and contract-test the actual schema before enabling. No fallback from field data to fabricated measurements. A separately labelled synthetic teaching/test mode is acceptable. A failed or nonconverging scientific computation must never be labelled successful inversion.

### P0: immutable scientific inputs/revisions
`0020_worker_tenant_storage_security.sql` lines 137–169 permits owners to update/delete raw objects. `0024_leased_workflow_publication.sql` lines 211–225 updates the dataset's one normalized pointer and both hashes on each QC publication, using a run/attempt-scoped object. The read policy (lines 251–260) and signed-download route check that current pointer. A later successful QC run on the same dataset can therefore replace the accessible normalized reference for the earlier run, and a raw object can change before processing. QC artifact hashes are useful evidence but not a recoverable immutable input revision. Test this two-run case. Establish append-only/versioned inputs, verified digest at acceptance, explicit run→revision pinning and retention of historical referenced bytes. Reject digest drift. Define deletion and orphan cleanup separately. Inversion must consume a specific QC-approved immutable normalized revision, with raw hash, parser/schema/solver/config versions and units/coordinate conventions.

### P0/P1: optimizer consistency and scientific diagnostics
`engine/kernel/python/geophos_engine/inversion/misfit.py` defines 0.5||W r||², while `gauss_newton.py` lines 135–162 use a single weight in gradient/system matrix; for general non-unit weights this is inconsistent unless weight semantics are redefined consistently. The regularization matrix is scaled identity (lines 339–354), not necessarily the Hessian of its described smoothness penalty. Convergence may be declared for small misfit change even at an unacceptable residual, and final misfit is taken from history rather than recomputed after a last update. Qualify observation uncertainty, derivative tests, explicit mesh connectivity, stable positive/log parameterization, objective acceptance, stopping reason, residual recomputation and meaningful resolution/coverage diagnostics. Reject non-finite and invalid geometry/error models and distinguish solver termination from acceptable fit.

### P1: one release gate, not branch-specific green lights
`.github/workflows/ci.yml` still contains legacy Node 20 web job with `npm ci || npm install` and bare PostgreSQL 15 replay rather than disposable Supabase with strict fail-on-error. Engine/worker/database/web recovery workflows are bound largely to their own branch and the latest integration workflow is bound to the integration branch. A green recovery run does not prove the PR/main workflow or runtime image. Replace legacy jobs with one reusable release gate across PR/main/candidate; no lockfile fallback; explicit pinned supported runtimes; full engine and worker suites, SQL and live integration; web lint/types/build/contracts/audit; build and smoke actual container. Retain failed logs and test summaries. Add Python dependency vulnerability scan and action/image provenance. Record exact commit and resolved package versions, not only defaults `0.1.0` and `dev`.

### P1: readiness and deployment parity not established
`workers/python/Dockerfile` uses Python 3.11-slim, installs two worker requirement files (several open lower-bound dependencies), and copies engine code rather than installing its pinned requirements. The isolated integration/QA installs additional pinned engine/dev requirements. Resolve runtime dependencies into a reproducible lock/constraints set and test same image/config as deployment. Root `fly.toml` and nested config differ in Dockerfile path; use root build context and one authoritative configuration. Both specify 512 MB shared CPU; measure memory/time before accepting inversion. `worker/health.py` returns 200 for /ready unconditionally; distinguish process liveness from actual queue/database/storage readiness and recent heartbeat, and prove shutdown, worker death, recovery after service restart, prolonged heartbeat and resource limits. Expired work is reclaimed by active polling; an outage of all workers needs operational alerting. Attempt artifacts can remain after crashes: implement a reference-aware retention/GC dry run before deletion.

### P1: exports, optional AI, capability truth
ZIP endpoint `api/runs/download-zip/route.ts` signs conventional bundle path, not a fenced committed manifest member. AI interpretation endpoint uses user-session direct upload/insert; migrations 0020/0021 restrict generated storage/artifact writes, and 0024 restricts visibility to published references. This is a source-level contract conflict, not a newly executed failing test. Keep these features disabled/unadvertised until requalified against publication and authorization. Add authorized export based on committed manifests, including raw/normalized/solver config/observations/predictions/residuals/model/mesh/diagnostics and checksums. AI stays optional, auditable and advisory; avoid sending field data externally by default, require explicit consent, deterministic validation, source-linked interpretations, cost/rate limits and prompt/data privacy tests. Existing AI fallback redaction is not proof of confidentiality. No promise of support for any arbitrary format; instrument adapters need fixture-based validation.

## 5. Proposed delivery roadmap — acceptance gates
| Gate | Work | Exit evidence |
|---|---|---|
| R09C.0 | Scientific + input-revision readiness and one coherent CI gate. Select backend; establish explicit 2D ERT scope and version bindings. | Failing observability regression becomes passing only with spatial sensitivity; no synthetic field fallback; immutable revision tests; candidate full CI green; clear benchmark protocol. |
| R09C.1 | Implement physically defensible forward/inverse path, small supported arrays and bounded mesh. | Homogeneous analytic benchmark; two different anomaly positions give distinguishable observations; independent synthetic comparator, mesh refinement, derivative and noise tests, uncertainty/coverage and fit gate. Predeclare tolerances and limitations; no inverse crime as only validation. |
| R09C.2 | Integrate the validated real-data inversion into current queue/publication. | Owner's exact normalized revision read/hash validated; missing/bad/cross-tenant data rejected; required scientific artifacts atomically committed; lease/abort/retry tested; no false success. |
| R09D | Scientific result UI, export and operational refinement. | Correctly labelled units/coordinates, measured vs predicted, residuals, model/coverage, downloadable reproducible bundle; QC warnings and failure states visible. |
| R10 | Hosted staging and controlled release. | Fresh hosted project or approved cleanup after stopping old workers; apply versioned migrations; identical tested image and web commit; actual user upload→QC→inversion→export; queue recovery/monitoring and rollback rehearsal. |
| R11 | Expand one validated method/instrument at a time. | New adapter fixtures, scientific benchmark, integration contract, user docs and evidence before enabling. IP next only if real chargeability data and appropriate physics are validated; seismic/GPR/EM/gravity/magnetics follow demand/evidence. AI and joint inversion remain optional extensions. |

R09C.0 should not be a feature patch that simply flips an allowlist. First create a regression that demonstrates the present rank problem; define a named approved forward/inverse capability and immutable input contract. Do not require full Jacobian column rank for a realistic underdetermined inverse; require meaningful sensitivity to represented structures and disclose resolution limits. Use independent reference data/models and documented acceptable tolerances. Separate exploratory research from supported product functions.

## 6. Hosted data, release and governance
- Keep the recovery branch and tag the verified R09B.2B checkpoint after confirming remote HEAD and status. No force pushing. Review the cumulative changes, then use a PR to integrate only after PR checks are coherent. Retain previous checkpoint branches/tags.
- Existing IDE changes are user-local; avoid staging `.idea` accidentally. No blanket `git add .` for recovery patches.
- The user explicitly does not need old application data. Prefer a clean isolated hosted staging project where feasible. Otherwise identify the exact hosted project, stop any old worker, preserve required platform configuration (Auth redirects, SMTP, storage settings, secrets, DNS, billing/project identity) and migration history as appropriate; use supported deletion/reset procedures and verify new schema. Do not restore unwanted historical failed jobs/data. Do not treat dropping only public tables as a complete Supabase reset; storage blobs, auth and migration ledger have independent lifecycle. No delete until target/impact are confirmed and cutover plan is ready.
- Supabase service-role keys are trusted server/worker secrets; no exposure to browser or shared logs. Since repo is public, perform a secret-history scan and rotate any exposed credential; do not claim clean history without evidence. Review actual hosting config and current access policies separately.
- Existing README and 2025 readiness/deployment docs contain broad claims and older assumptions. Update capability matrix, architecture, quick start and recovery changelog; avoid calling every method production-ready. Package versions and build SHA must identify the actual scientific run.
- Product positioning now: "Reproducible geophysical data ingestion and quality-control platform, with scientifically validated ERT inversion in development." After R09C/R09D/R10 acceptance, upgrade the claim to supported ERT processing and inversion within declared bounds.

## 7. Immediate recommendation
1. Preserve candidate 4d41d29; confirm no unexpected non-IDE changes and that GitHub Actions success corresponds to this exact SHA.
2. Freeze feature expansion and do not delete hosted data or deploy yet.
3. Author R09C.0 as the focused scientific/immutable-input readiness work. Decision on established backend vs native spatial solver based on a benchmark and deployment-cost spike, not taste. In parallel within the plan, reconcile CI into the release gate before a merge.
4. Proceed to observed-data inversion only after these checks; use real anonymized or synthetic-labelled instrument fixtures, then demonstrate on staging.

**Audit conclusion:** The recovery has established a strong platform foundation. It has not yet established a defensible multi-physics inversion product. The next productive step is to prove one scientific workflow completely rather than increase the number of implemented or advertised workflows.
