# GeophysicsOS
## Recovery audit update and product release roadmap
**Date:** 1 January 2027  
**Prepared for:** Adewale Ogabi — GeophysicsOS product and research development  
**Original baseline:** `main`, `4f8f145c793116d57564b924b01857c4f500af0c`  
**Audited candidate:** `recovery/scientific-baseline`, `c167ac41ddc224660b86f687714fc9db9b0c1d84`  
**Previous review:** `4d41d29`, R09B2B integration checkpoint

## 1. Executive decision

**Accept R09C3B2 as the completion of the present synthetic scientific qualification programme. Transition immediately to release engineering.** The recovery work has materially improved the system: scientific computation, data integrity, tenant isolation, queue behaviour and reproducibility have become testable rather than merely aspirational. It would now be counterproductive to continue expanding synthetic research without a specific release requirement.

The repository is **a credible ERT research and integration baseline, not yet a publicly deployable, field-qualified inversion product**. The latest successful CI verifies a strong disposable-stack integration and bounded numerical qualification; it does not establish that the hosted application, production worker image or field inversion service is operational. The default branch remains at the original pre-recovery commit. Those gaps must drive the next sprint.

Recommended first product: **GeophysicsOS ERT Workbench — reproducible DC electrical resistivity survey ingestion, quality control, processing provenance and, following independent validation, limited 2.5D regularized inversion.** Deliver a controlled QC preview first if field qualification is delayed. Do not claim universal file ingestion, arbitrary topography, 3D inversion, or calibrated field uncertainty. Preserve the multi-physics architecture without promising unsupported methods.

**Decision:** No new solver development, nonlinear uncertainty campaign, infrastructure rewrite or additional modality until the release foundation and vertical slice are accepted. One bounded external scientific qualification programme is justified before observed-data inversion is enabled.

## 2. Evidence and limits of the audit

- [Current branch](https://github.com/ogatech4real/geophysics_os/tree/recovery/scientific-baseline) and [audited commit](https://github.com/ogatech4real/geophysics_os/commit/c167ac41ddc224660b86f687714fc9db9b0c1d84).
- [Latest successful GitHub Actions run](https://github.com/ogatech4real/geophysics_os/actions/runs/53077547239): all six jobs completed successfully. Includes engine Python 3.10/3.11, disposable Supabase integration and isolated Python 3.12 scientific jobs (forward/sensitivity/inversion, robustness and non-uniqueness evidence).
- [Full change comparison](https://github.com/ogatech4real/geophysics_os/compare/4f8f145...c167ac4): 36 commits ahead and zero behind original main; 141 files changed, approximately 20,948 additions and 1,824 deletions. Includes documentation, lockfiles and numerical evidence; counts are not measures of product completion.
- [Since previous audit](https://github.com/ogatech4real/geophysics_os/compare/4d41d29...c167ac4): 12 additional commits and 63 changed files. The prior audit was at 24 commits ahead of main.
- Fresh local regression rerun against the reconstructed latest source: **282 engine tests passed, 30 subtests passed; 206 worker tests passed.** Selected crucial source blobs were checked against GitHub. This local source mirror was not a full independent clone/history audit; conclusions are based on the repository comparison, selected source inspection, local numerical outputs and GitHub CI records.
- Scientific output artifacts are available from the successful run, with the workflow's 14-day retention. Preserve the useful machine-readable qualification evidence with the release record before that retention window expires.
- No live hosted Supabase, web host or worker deployment was verified in this audit. No new production data, secrets, configuration or repository branches were changed. No claim of exhaustive security testing, full browser E2E, image vulnerability clearance or independent field validation is made.

## 3. Recovery history: what changed and why it mattered

| Stage | Original problem | Delivered result | Release implication |
|---|---|---|---|
| R05/R06 — Engine | Collection prevented by wrong import; 5 physics failures after collection; 47 passing tests | Analytic ERT half-space/polarity and layered seismic corrections; 84 passing tests plus 30 subtests at first baseline | Legacy kernel restored; not a complete physical validation of all methods |
| R06 — Worker | Retry classification, invalid geometry assumptions, unstable canonical serialization; 9 failing tests of 138 after retry fixes | Permanent/transient classification, survey geometry, GPR/worker test corrections, deterministic ERT ingestion; repeated 154-pass QA | Reliable isolated worker baseline |
| R07 — Database | Hosted historical queue contained six failures and no successful jobs; missing dataset links and orphan-like storage evidence | Disposable PostgreSQL 17/Supabase replay, migration 0020 tenant/storage security and 0021 privileges/integrity/provisioning | Rebuild schema from source, do not preserve broken historical state merely because it exists |
| R08 — Web | Non-reproducible dependencies, build faults, vulnerable dependencies | Lockfile, Next.js 16 migration, Supabase/Zod updates, lint/type/build and security checks | Buildable web application; not proof of an entire browser user journey |
| R09A — Integration | Auth, upload/download and tenant boundaries unproven | Real disposable-stack auth, cross-tenant isolation and storage tests | First working integrated boundary |
| R09B1 — ERT QC | Frontend/worker/queue disconnect | Atomic enqueue (0022), actual ERT processing and normalization handoff | A real operational QC path in integration |
| R09B2A/B — Lifecycle | Claims, retries and artifact publication could become inconsistent | Atomic lifecycle (0023), renewable leases and fencing (0024), publish transaction and expiry/retry tests | Foundation for reliable long-running compute |
| R09C0 — Scientific readiness | Legacy inversion could be mistaken for defensible science | Fail-closed inversion gate, candidate SimPEG spike in isolated environment | Stop presenting unqualified output as reliable inversion |
| R09C0B1/B2 — Provenance | Mutable dataset/QC pointers and input ambiguity | Immutable QC revisions (0025), verified ERT raw input revisions (0026), run-specific provenance | Reproducible input-to-result chain |
| R09C1A/B — Observation contract | Arbitrary CSV/QC acceptance cannot establish physically meaningful inversion observations | Explicit signed ABMN observation package, units, uncertainty and geometrical admission | Input admission is not a claim of field acquisition verification |
| R09C2A/B — Numerical forward and sensitivities | Averages and simplistic physics cannot resolve lateral variations | 2.5D DC forward with signed responses, independently checked sensitivity/Jacobian and whitening | Candidate mathematical machinery defensible within documented domain |
| R09C3A — Inversion | No bounded, qualified reconstruction | Bounded regularized solver with synthetic holdout/refined-mesh evidence | Candidate inverse solver; same-backend synthetic validation only |
| R09C3B1/B2 — Robustness and limitations | Single-case success, non-uniqueness and uncertainty claims risk overstatement | Seven truth cases, holdouts, nonlinear non-uniqueness witness and conditional linearized sampling | Sufficient boundary for ending the present synthetic qualification work |

Current regression coverage has expanded beyond the original 84 engine and 154 worker test milestones. The scientific additions were appropriate because they removed false scientific claims, not simply because they added tests.

## 4. Scientific maturity and stop rule

### R09C3A: inversion qualification

The final refined-mesh synthetic benchmark passed 20/20 checks. It used 74 training and 19 held-out measurement configurations. Final held-out weighted RMS was approximately 1.738; the initial misfit was approximately 35.7. The log-model RMSE ratio was 0.344. A homogeneous 65 ohm-m reference yielded approximately 64.85 ohm-m. Earlier failed/coarse evidence was retained. Independent measurement configurations and meshes are valuable, but their predictions come from the same simulation backend; do not describe this as independently validated field physics.

### R09C3B1: robustness

Seven synthetic truth cases, 69 checks, and 7/7 independent-mesh screens passed. The documented geometry used 59 training configurations, 13 holdouts and 144 model parameters. Worst reported holdout RMS was approximately 1.223 (benchmark acceptance bound 2.5). This improves confidence in the specific benchmark domain; it is not universal field performance.

### R09C3B2: non-uniqueness and conditional uncertainty

All 19 qualification checks passed. The local sensitivity rank was 56 in a 144-parameter configuration (88-dimensional local numerical null space; the 59-observation count already implies at least 85 null dimensions). Effective degrees of freedom were approximately 21.335. A materially different alternating-model witness (local model ratio about 3.04) produced very small training and held-out prediction differences (~0.00859 and ~0.01198 sigma). The 4,096 draws quantify a local conditional Gaussian approximation. Centered conditional coverage was ~94.85%; coverage of the actual synthetic truth was ~89.10% on average and could be substantially worse locally (~11.28% minimum in the reported evidence).

**Scientific conclusion:** fitting data is not equivalent to uniquely recovering subsurface truth. Conditional linearized sampling must not be marketed as calibrated field uncertainty. The solver remains gated and explicitly synthetic at present. A green CI does not authorize changing a synthetic flag to admit measured data.

The next essential scientific task is one **independent implementation comparison and one genuinely measured or controlled benchmark**, with a frozen protocol, defensible data origin/permission and independent physical constraints. A separately implemented pyGIMLi comparison is a candidate, not yet validated in this repository: [2.5D ERT example](https://www.pygimli.org/_examples_auto/3_ert/plot_04_ert_2_5d_potential/). Use homogeneous, two-layer and lateral anomaly cases, common coordinates, signed ABMN order and units, independently converged meshes, predeclared tolerances, and no post hoc adjustment of the acceptance bar. Select measured flat-surface DC ERT data with electrode positions, signed observations or raw current and voltage, documented repeatability/noise, instrument metadata and geological/laboratory reference where available. Hold a second independent geometry or dataset aside. Validate the domain and resource limit explicitly; do not silently downsample a real survey or synthesize missing measurements.

Current candidate limits include flat-surface node-aligned electrodes, DC 2.5D geometry, 96 observations, 256 parameter cells, 10,000 computational cells, and finite evaluation and iteration budgets. These are existing research contract limits, not a commercially useful capacity claim. Establish the supported operating envelope before admitting pilot data. Topography, arbitrary electrodes, full 3D, IP inversion and advanced nonlinear uncertainty are later qualifications.

**Stop rule:** after the bounded independent comparison and measured benchmark reach the predeclared acceptance gate, integrate the observed-data solver and release. Additional numerical studies are research backlog items unless a failure reveals a defect that blocks the initial product.

## 5. Priority findings and release blockers

| Priority | Finding / actual source evidence | Required work | Closure evidence |
|---|---|---|---|
| P0 | **Release CI and main are behind.** The latest integration workflow only covers the named integration/scientific branches and manual dispatch. The older main/PR CI still uses Node 20, a lockfile fallback to npm install and bare PostgreSQL 15 instead of Supabase PG17. SQL replay there lacks strict ON_ERROR_STOP. | One canonical required release workflow covering PR/main and release candidates; consolidate or retire overlapping legacy checks, use lockfiles, strict migration replay and actual disposable Supabase services. | Reviewable PR against main; complete green current stack; documented required checks and release provenance. |
| P0 | **Runtime parity unproven.** Dockerfile uses Python 3.11-slim and loosely constrained packages; scientific stack isolated on Python 3.12. Duplicate Fly configs, 512 MB shared VM settings, no production container run in current six jobs. Readiness endpoint returns unconditional success; image version defaults are insufficient. | Use pinned runtime constraints and digest/commit identity, build and test the actual deployment image with real worker polling, dependency and image scans, truthful readiness and resource caps. Test simplest compatible runtime before deciding on a separate compute process. Consolidate deployment configuration and measure memory/CPU. | Same immutable tested image runs on disposable stack; intentional DB/storage outage, restart, lease reclamation, and successful compute; actual build/engine/worker identity recorded. |
| P0 | **Capability overstatement and UX mismatch.** Registry and runs API restrict enabled workflows, but ProjectHub still offers unsupported methods; placeholders and physics pages risk confusing concept illustrations with implementation. | Single authoritative capability catalogue; hide unsupported choices, enforce API admission before upload/enqueue, validate file/size and clearly distinguish native observation package from legacy QC. No public placeholder result. | Browser and API tests for supported ERT and denied unsupported choices; honest capability matrix, no misleading claim. |
| P0 | **Run lifecycle is not an adequate user experience.** Run details load once and can show a not-found state before fetch resolves. | Loading/queued/running/failure/success states, bounded polling or refresh, retry guidance and actual run/artifact revision links. | Real-browser flow with one successful and one failed run; pending display and recovery. |
| P0 | **Export not aligned to committed publications.** ZIP route constructs an older owner/run/bundle path rather than resolving the immutable committed manifest. AI interpretation uses older direct upload/insert behaviour, at odds with worker-only publication. These are source-level incompatibility findings, not separately reproduced hosted failures. | Disable both unavailable paths server-side and UI until corrected; implement manifest-backed authorized export with hashes/config/provenance. Defer AI, including any external data disclosure, until a separate gated feature. | Correct ZIP/report download, hash checks, wrong tenant denied, immutable old revision export; no successful unqualified AI/ZIP action. |
| P0 for inversion beta | **Observed field solver still gated.** SimPEG inversion code specifically requires synthetic inputs; isolated tests do not run a measured inversion end to end. | Bounded independent comparator and measured dataset validation, then a distinct admitted observed-data workflow consuming the exact immutable approved input and QC revision. | Independent comparison and measured acceptance, real worker job with signed predictions, residuals and model; failure/nonconvergence handled without false success; tenant-safe export. |
| P0 before external users | **Hosted staging and operational readiness unknown.** Historical hosted audit was a failed-data state; fresh isolated CI is not deployed service. | Isolated hosted staging; migration and auth configuration validated; pause obsolete workers; staged release, two-tenant user journey, monitoring, recovery, load and rollback; privacy, licensing and support review. | Documented smoke, incident rehearsal, release checklist and sign-off on exact service/image/schema versions. |

### Keep the architecture

Retain the Next.js web application, Supabase identity/database/storage and Python worker/engine. Do not introduce a new database, queue service, Kubernetes or platform abstraction to solve release problems that the existing architecture can address. The qualified solver is a versioned computational dependency, not a reason to rewrite the product. Evaluate Python 3.12 parity for a unified worker only if the existing dependency and runtime tests support it; otherwise use an explicitly isolated, pinned compute process with equivalent lifecycle/resource controls.

### Security and deployment decision

The prior R07C report found one user/workspace, five projects, six failed jobs/runs, four datasets with missing raw/normalized location references, five artifact-bucket objects and no artifact rows; this describes the old project state, not today's verified database. The user's permission to discard unwanted historical application data is recorded. It does not imply that auth/configuration or a different Supabase project can be destroyed. Prefer a clean staging project and recorded migration ledger; preserve essential configuration (auth redirects, SMTP, domain, region, credentials as secure references, billing and deployment settings). Explicitly confirm the target and pause legacy workers before any hosted reset/cutover. Storage deletion should use supported service mechanisms. Do not run destructive cleanup as part of this audit.

The repository is public. Conventional root LICENSE and SECURITY.md were not located in the reviewed source paths; check whether equivalent documents exist elsewhere, establish rights to distribute code and fixtures, review third-party licenses and write a reporting/support policy. Inspect full repository history and images for exposed secrets; no secret values belong in documentation or chat, and rotate any exposed credentials. Dependency audit successes are useful but not penetration testing or proof of no vulnerabilities. Define dataset privacy, retention/deletion, cost controls, rate and resource limits before allowing external access.

## 6. Finite roadmap — from recovery to publishable product

The order below is a proposal, not a claim these stages have been implemented. Product foundations are the primary critical path. Scientific data procurement can proceed alongside product work, without opening a new endless experiment sequence.

| Landmark | Work package and tangible output | Mandatory exit gate |
|---|---|---|
| L0 — Achieved | R09C3B2 scientific checkpoint; audit and release scope | Latest six-job CI green; preserve commit and benchmark evidence; stop discretionary synthetic expansion |
| L1 — **R10A release foundation (NEXT)** | Canonical PR/main release CI; reproducible tested worker image; capability truth; public unsupported features fail closed; actual versions; audit/package documentation | Full current-stack gate green on candidate PR; built image smoke incl. actual poll/claim; security scan reviewed; no unsupported workflow exposed |
| L2 — R10B ERT QC product slice | Working browser flow, lifecycle UX, authorized committed-manifest export, actionable errors and versioned reproducibility bundle | Fresh authenticated user → project → supported valid upload → QC → queue/result → download; invalid input/other tenant denied; repeat identical input; old revision reproducible |
| L3 — R09C4 bounded external qualification | One independent numerical comparison programme and approved measured/controlled dataset; field-domain and resource contract | Predeclared acceptance criteria met on common signed geometry, independent held-out evidence, no scientifically indefensible calibration; record data permissions and limitations; if blocked, release QC only |
| L4 — R09D observed-data ERT integration | Real versioned observed-data solver run, QC revision handoff, numerical model/residual outputs, diagnostics and reproducibility manifest | Measured run through existing queue/leases and atomic publication, independent reference evidence, bounded resource use, no false success; authorized visualization and export |
| L5 — R10C hosted release candidate | Clean isolated hosted staging, migration replay, web/worker same tested versions, browser/tenant/expiry/restart/performance tests, alerting and rollback | All relevant security, scientific and runtime gates green; release candidate deployed; actual capacity, operational limits, cost and recovery documented |
| L6 — Controlled beta then v1 | Invite a small number of consenting pilot users, obtain feedback, publish documentation and a release from main | Pilot defects resolved; release notes, limits, terms/privacy and support in place; exact release commit/image/schema tagged and rollback tested |

**Release A (QC preview):** After L1/L2 and the applicable L5/L6 checks, admit only supported QC and provenance workflows. Clearly label no field inversion. This is usable by geophysicists for preparation and QA, and can be piloted without waiting for measured inversion qualification.

**Release B (ERT research beta → first v1 target):** L1–L6, including L3/L4. Scoped 2.5D DC ERT, not universal geophysics. Before asserting production-grade field inversion, require approved representative measured benchmark evidence, acceptance of the stated limits, and pilot experience. If measurements cannot be obtained, keep the QC release and postpone this feature rather than lower scientific criteria.

For planning: allocate roughly 1–2 focused engineering sessions to release foundation, 1–2 to QC journey/export, 2–3 to external qualification (after data is available), 2–3 to observed-data integration, and 1–2 to staging/release. These estimates are directional and conditional on no major defect, solver compatibility, data availability and hosting access; pilot feedback needs its own window. Do not use estimates as fixed publication deadlines. A small number of outcome-focused work packages is preferable to dozens of tiny research milestones.

## 7. Release acceptance — definition of done

- [ ] Main/release branch required checks include current engine, worker, web, database, integration, scientific scope and image checks. Tests rerun on the exact release candidate after merge. No npm install fallback or migration errors hidden.
- [ ] Docker/worker runtime matches tested pins. Actual worker version, engine version, workflow version and image/commit available on each run. Readiness checks distinguish process liveness and service availability.
- [ ] Browser journey on hosted configuration proves registration/auth, workspace provisioning, project, supported upload, verified raw and normalized bytes, queue states, artifact view and authorized download. Wrong-tenant access, bad inputs, expired leases, restart, replay and failure produce safe outcomes.
- [ ] Result export contains input and output hashes, source revision IDs, schema and coordinate convention, QC, configuration hash and software versions. In inversion release, include observed/predicted signed values, weighting, residuals, geometry/mesh/model coordinates and convergence/non-uniqueness limitations. Every exported object belongs to a committed authorized manifest.
- [ ] UI/docs accurately show supported inputs, modes, range of geometries, data sizes, units, scientific limitations and error handling. Disabled backend capabilities are not selectable. AI is excluded unless separately approved and qualified.
- [ ] Inversion only: observed-data gate uses verified run-specific approved QC revision and actual measured evidence; no auto fallback to simulated data, finite budgets, well-defined nonconvergence behaviour and clear scientific claim.
- [ ] Hosted staging schema and storage verified against migration ledger; no production secret leakage; data isolation and permissions tested; dependency/image risks assessed; restore/rollback procedure rehearsed. Measure time-to-result and memory for largest supported pilot case and concurrent/queued work; publish measured limits rather than aspirational capacity.
- [ ] Product onboarding, example dataset with permission, quick-start, supported-format table, reproducibility instructions, issue/security contact, licensing, retention/privacy and release notes ready; pilot feedback recorded and critical issues closed.

## 8. Public release and research dissemination are different

The original public GitHub repository and a green research branch do not themselves constitute a deployed product. Open a release PR using the consolidated descendant branch, not multiple independent historical merges. Keep earlier recovery branches and tags as audit history. The older Fly.io launch PR #1 should be reviewed separately, not merged blindly. After L1/L2 and the appropriate hosted gates, merge a reviewed candidate to main with the correct checks and only then publish a tagged release with matching immutable image and schema evidence. Do not deploy unqualified inversion.

The synthetic numerical programme also has legitimate research value. Retain benchmark scripts, exact dependency constraints, coarse/failed evidence, final robustness results and non-uniqueness witness in an appropriately versioned scientific release record. A future paper or technical note should distinguish analytical checks, independent mesh/holdout testing, independent implementation comparison, and actual field validation. Treat research extension as a separate backlog rather than delaying a scoped usable product indefinitely.

## 9. Immediate action

1. Preserve the validated R09C3B2 commit (use an annotated checkpoint tag only if that name does not already point to a different commit; no history rewrite). Save the expiring evidence artifacts in the project release record.
2. Start **R10A — Release foundation and capability alignment** from the validated scientific baseline. No new simulation campaign. Review existing deployment/CI definitions against the latest source, design a canonical release check, bring the actual worker image into it, and make public capability handling truthful.
3. In parallel, obtain an appropriate measured/controlled ERT dataset and metadata. If the measured-data path is blocked, deliver the QC preview rather than stall.
4. Continue only against the exit gates above. Every new proposed feature must either close a release blocker or be deferred.

## 10. Source inspection index (audited revision)

- [Previous recovery audit, preserved on the scientific branch](https://github.com/ogatech4real/geophysics_os/blob/c167ac41/GeophysicsOS_Recovery_Audit_R09C_Readiness_2026-12-31.md).
- [Scientific readiness and qualifications](https://github.com/ogatech4real/geophysics_os/tree/c167ac41/docs/recovery); [benchmarks](https://github.com/ogatech4real/geophysics_os/tree/c167ac41/engine/kernel/python/benchmarks).
- [Integration/scientific CI](https://github.com/ogatech4real/geophysics_os/blob/c167ac41/.github/workflows/integration-r09a-ci.yml); [legacy CI](https://github.com/ogatech4real/geophysics_os/blob/c167ac41/.github/workflows/ci.yml).
- [Dockerfile](https://github.com/ogatech4real/geophysics_os/blob/c167ac41/workers/python/Dockerfile); [worker health](https://github.com/ogatech4real/geophysics_os/blob/c167ac41/workers/python/worker/health.py); [worker config](https://github.com/ogatech4real/geophysics_os/blob/c167ac41/workers/python/worker/config.py); [root Fly config](https://github.com/ogatech4real/geophysics_os/blob/c167ac41/fly.toml).
- [Workflow registry](https://github.com/ogatech4real/geophysics_os/blob/c167ac41/apps/web/nextjs-app/src/lib/workflows/registry.ts); [runs endpoint](https://github.com/ogatech4real/geophysics_os/blob/c167ac41/apps/web/nextjs-app/src/app/api/runs/route.ts); [ProjectHub](https://github.com/ogatech4real/geophysics_os/blob/c167ac41/apps/web/nextjs-app/src/app/projects/%5Bid%5D/ProjectHubClient.tsx).
- [ZIP endpoint](https://github.com/ogatech4real/geophysics_os/blob/c167ac41/apps/web/nextjs-app/src/app/api/runs/download-zip/route.ts); [AI endpoint](https://github.com/ogatech4real/geophysics_os/blob/c167ac41/apps/web/nextjs-app/src/app/api/ai/interpret-run/route.ts).
- [Migrations](https://github.com/ogatech4real/geophysics_os/tree/c167ac41/supabase/migrations) and [SQL tests](https://github.com/ogatech4real/geophysics_os/tree/c167ac41/supabase/tests); [candidate inversion solver](https://github.com/ogatech4real/geophysics_os/blob/c167ac41/engine/kernel/python/geophos_engine/ert_simpeg_inversion.py).
- [Legacy Fly.io PR](https://github.com/ogatech4real/geophysics_os/pull/1).

**Final recommendation:** Accept the recovery evidence but reject the assumption that further synthetic sophistication is the highest-value next activity. The product now needs a release-grade vertical slice, one decisive external scientific gate, and a verified deployed service. R10A is the next productive step.
