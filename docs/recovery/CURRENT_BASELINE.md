# Current baseline and checkpoint

- Last independently accepted checkpoint: c167ac41ddc224660b86f687714fc9db9b0c1d84 (recovery/scientific-baseline), R09C3B2.
- Successful CI: https://github.com/ogatech4real/geophysics_os/actions/runs/53077547239 (six jobs).
- Prior local regression: 282 engine tests plus 30 subtests; 206 worker tests passed.
- R10A candidate: branch recovery/release-baseline; no acceptance recorded until its Release CI passes and image scan summary is examined. No claim that main or a hosted service has been updated.
- Next after acceptance: R10B QC workbench (browser lifecycle + manifest-backed export). Obtain measured ERT dataset and permission for the bounded R09C4 benchmark separately.
- Public workflow: ert_qc@0.1.0 only. Supported input: 1 byte–20 MiB ERT CSV (csv, auto-detect, syscal) or explicit ert-observation-package/v1 JSON (DC ERT). Legacy CSV may include IP observations, but IP inversion is not enabled. Excel and other formats are deferred pending separate qualification.
- The scientific SimPEG environment remains separate; field inversion is not enabled and the current worker image does not install research-only SimPEG dependencies.
