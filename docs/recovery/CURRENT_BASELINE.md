# Current baseline and checkpoint

- Last independently validated functional checkpoint: 21c8934782f213e319341512a8aabd5dbed93eab (recovery/release-baseline), R10A2. All seven Release CI jobs passed.
- R09C3B2 scientific checkpoint: c167ac41ddc224660b86f687714fc9db9b0c1d84 (recovery/scientific-baseline).
- Functional CI evidence: https://github.com/ogatech4real/geophysics_os/actions/runs/53085909835 (seven jobs). Worker 213 tests, web 24 contract tests; real Auth/Storage, queue retry, lease recovery and native package failure paths passed. The test harness waited for the real proxy quota reset.
- Prior local regression: 282 engine tests plus 30 subtests; 206 worker tests passed.
- R10A2 image evidence: scan of Debian 12.15 contained 88 HIGH and 2 CRITICAL package findings (34 unique advisory IDs), all OS packages, zero with a reported fixed version. Public release remains blocked.
- R10A3 candidate: official Python 3.12 slim Debian 13 base, same runtime/engine pins, complete OS and Python scan inventory and image identity verification. New image scan and integration evidence are pending; no public clearance or hosted deployment is asserted.
- Next: R10B QC workbench (browser lifecycle + manifest-backed export) after R10A3 candidate validation. If OS findings remain, retain the external-staging/public-release block and review the specific findings without delaying unrelated local QC work. Obtain measured ERT dataset and permission for the bounded R09C4 benchmark separately.
- Public workflow: ert_qc@0.1.0 only. Supported input: 1 byte–20 MiB ERT CSV (csv, auto-detect, syscal) or explicit ert-observation-package/v1 JSON (DC ERT). Legacy CSV may include IP observations, but IP inversion is not enabled. Excel and other formats are deferred pending separate qualification.
- The scientific SimPEG environment remains separate; field inversion is not enabled and the current worker image does not install research-only SimPEG dependencies.
