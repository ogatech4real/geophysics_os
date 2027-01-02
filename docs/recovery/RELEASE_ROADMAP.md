# GeophysicsOS product delivery roadmap

Stop discretionary synthetic qualification at R09C3B2. Preserve the wider architecture but deliver a truthful ERT workbench first.

| Landmark | Work | Exit evidence |
|---|---|---|
| L0 / R09C3B2 | Synthetic forward, sensitivity, bounded inversion, robustness, non-uniqueness | Six-job CI passed at c167ac41 |
| L1 / R10A | Canonical release CI, image parity, dependency readiness, capability gate | R10A3 all seven jobs passed at 5a5fd0c; external deployment blocked by image findings |
| L2 / R10B | QC user journey, accurate status, versioned manifest export | R10B accepted at cc1b987; all seven jobs passed including real-browser success/failure and cross-tenant export tests |
| L3 / R09C4 | One independent numerical implementation comparison plus independently constrained measured/controlled benchmark | Frozen criteria, authorized data and held-out evidence; otherwise release QC only |
| L4 / R09D | Observed ERT integration via immutable input and QC, worker queue and publication | Actual measured job, residual/model output, bounded resources and scientific limitations |
| L5a / R10C1 | Offline preflight, repository hygiene, deployment configuration and disposable CI evidence | R10C1.1 accepted at 5f930a1 (CI #26): exact source, migration ledger, local image, scan, runtime and web build evidence |
| L5b / R10C2 | Disposable operational resilience, capacity, recovery and rollback rehearsal | R10C2 accepted at b11f8c4 (CI #27): eight-job/two-tenant/two-worker load, resource evidence, real fault/retry/lease recovery and same-image rollback |
| L5c / R10C3 | Security disposition and isolated hosted staging (only after clearance) | R10C3 candidate: signed package updates, full installed-inventory/scan reconciliation, unwaived security gate and exact archive retention if clear; then separately approved registry/web artifacts, isolated hosted acceptance and rollback/restore. Blocked until clearance. |
| L5d / R10C3.1 | Credential containment, provider-neutral worker and fresh Supabase transition | Mandatory redaction/check, verified finite execution in disposable CI, current unwaived image gate; owner-led credential revocation and actual cloud qualification remain pending |
| L5d.2 / R10C3.2 | Public maintained runtime qualification and security remediation | CI #30 accepted at aa16357: zero raw HIGH/CRITICAL; hardened disposable operations and batch passed; archive not retained because vendor clearance blocked. |
| L5d.3 / R10C3.3 | Reconcile all historical vendor advisories and independent source versions | CI #31 accepted at 68fb389; 17 historical IDs reconciled, three genuine vendor holds and 68 residual scan findings. No archive retained. |
| L5d.4 / R10C3.4 | Remediate available dependency fixes and build-only attack surface | CI #32 failed inventory reconciliation: 25 previous rows disappeared, three new vendored setuptools rows appeared. Six scientific jobs passed; full release evidence incomplete. |
| L5d.4.1 / R10C3.4.1 | Correct build-only installer leakage | CI #33 accepted at c971c161: 43 exact packages, all seven jobs passed, 43 residual scan observations with no HIGH/CRITICAL/UNKNOWN. Three genuine vendor holds; no archive retained. |
| L5d.5 / R10C3.5 | Public Wolfi package prequalification | Canonical CI #34 accepted at cc565cb; separate probe run 53204619511 failed before job allocation, no package/scan evidence. |
| L5d.5.1 / R10C3.5.1 | Restore isolated probe execution | Initialize evidence at runner step, test execution-context contract, require util-linux 2.42.4. Canonical CI #35 accepted at fe3b9cf; signed public probe built and completed scan, but rejected the documented current package repository URL. No canonical runtime replacement or authorization. |
| L5d.5.2 / R10C3.5.2 | Correct public repository contract and capture seed-wheel evidence | Original probe replay verifies three target fixes and 45 OS packages, zero raw findings. Require documented public base repository and image-bound installer seed metadata in new runs. CI #36 and probe #3 passed at fbaf456; seed vendor manifest and BOM available. Full historical review uncovered additional holds. |
| L5d.6 / R10C3.6 | Full historical vendor and seed-wheel eligibility gate | 17 advisory reviews; 11 verified, 3 absent, 3 holds on current Wolfi base; seed metadata reconciled. Block migration until exact fixes are independently documented; no blind repetitive probing. After clearance, qualify a complete installer-free worker and every existing operational/security gate. |
| L5e-A / R10D-A | Isolated cloud foundation, processing disabled | Fresh staging target (owner-authorized), exact ledger and RLS/Auth/Storage, protected web-only staging; no worker or scheduler. Candidate 0028 gate requires full disposable CI and separate hosted verification. |
| L5e-B / R10D-B | Fully qualified secure worker | Exact maintained runtime, strict security and archive clearance; no waiver. |
| L5e / R10D | Separate authorized hosted staging | Fresh migrated and isolated project, exact registry and web artifacts, scheduler/worker qualification, tenant tests and rollback/restore. Blocked until security clearance. |
| L6 / R11A/B | Documentation, onboarding, final audit, release from main | Reviewed security findings, licensing/data permissions, acceptance and tagged source/image |

QC preview may be released after L1/L2 and applicable hosted/pilot gates, including image security clearance. R10A3 is a targeted base-image qualification, not a new scientific milestone. Remaining image findings block external staging and release, not unrelated disposable product and operational-readiness development. Measured inversion remains disabled until L3/L4 pass. No arbitrary 3D/topography, IP inversion, other modalities, generic file ingestion, AI interpretation or nonlinear uncertainty claims in initial release. No public release from a recovery branch alone.

Estimated sessions are guidance, not deadlines. If data procurement delays inversion, deliver the QC preview without weakening the scientific gate.
