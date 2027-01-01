# GeophysicsOS product delivery roadmap

Stop discretionary synthetic qualification at R09C3B2. Preserve the wider architecture but deliver a truthful ERT workbench first.

| Landmark | Work | Exit evidence |
|---|---|---|
| L0 / R09C3B2 | Synthetic forward, sensitivity, bounded inversion, robustness, non-uniqueness | Six-job CI passed at c167ac41 |
| L1 / R10A | Canonical release CI, image parity, dependency readiness, capability gate | R10A2 all seven jobs pass; R10A3 candidate image re-scan and functional CI pending |
| L2 / R10B | QC user journey, accurate status, versioned manifest export | Real-browser success/failure and cross-tenant export tests |
| L3 / R09C4 | One independent numerical implementation comparison plus independently constrained measured/controlled benchmark | Frozen criteria, authorized data and held-out evidence; otherwise release QC only |
| L4 / R09D | Observed ERT integration via immutable input and QC, worker queue and publication | Actual measured job, residual/model output, bounded resources and scientific limitations |
| L5 / R10C | Hosted disposable staging, capacity, failure recovery and rollback | Exact tested image/commit/schema, migration/auth/storage checks, service health and pilot evidence |
| L6 / R11A/B | Documentation, onboarding, final audit, release from main | Reviewed security findings, licensing/data permissions, acceptance and tagged source/image |

QC preview may be released after L1/L2 and applicable hosted/pilot gates, including image security clearance. R10A3 is a targeted base-image qualification, not a new scientific milestone. Remaining image findings block external staging and release, not unrelated local R10B development. Measured inversion remains disabled until L3/L4 pass. No arbitrary 3D/topography, IP inversion, other modalities, generic file ingestion, AI interpretation or nonlinear uncertainty claims in initial release. No public release from a recovery branch alone.

Estimated sessions are guidance, not deadlines. If data procurement delays inversion, deliver the QC preview without weakening the scientific gate.
