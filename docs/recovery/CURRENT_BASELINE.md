# Current baseline and checkpoint

- Last independently validated functional checkpoint: 5a5fd0c946b7a7b51e61e880fa5d8492aff63c02 (recovery/release-baseline), R10A3. All seven Release CI jobs passed.
- R09C3B2 scientific checkpoint: c167ac41ddc224660b86f687714fc9db9b0c1d84 (recovery/scientific-baseline).
- Functional CI evidence: https://github.com/ogatech4real/geophysics_os/actions/runs/53087245372 (seven jobs). Real Auth/Storage, queue retry, lease recovery and native package failure paths passed.
- Prior local regression: 282 engine tests plus 30 subtests; 206 worker tests passed.
- R10A2 image evidence: scan of Debian 12.15 contained 88 HIGH and 2 CRITICAL package findings (34 unique advisory IDs), all OS packages, zero with a reported fixed version. Public release remains blocked.
- R10A3 validated: Debian 13.8 linux/amd64, 54 HIGH and zero CRITICAL package findings (17 unique blocking advisory IDs); all HIGH findings were OS packages without a reported fixed version. No HIGH/CRITICAL Python findings. External staging and public release remain blocked. Do not interpret a green functional workflow as clearance.
- Current candidate: R10B QC workbench (browser lifecycle + manifest-backed export). Pending real browser, worker and Supabase CI acceptance. Retain the external-staging/public-release block. Obtain measured ERT dataset and permission for the bounded R09C4 benchmark separately.
- Public workflow: ert_qc@0.1.0 only. Supported input: 1 byte–20 MiB ERT CSV (csv, auto-detect, syscal) or explicit ert-observation-package/v1 JSON (DC ERT). Legacy CSV may include IP observations, but IP inversion is not enabled. Excel and other formats are deferred pending separate qualification.
- The scientific SimPEG environment remains separate; field inversion is not enabled and the current worker image does not install research-only SimPEG dependencies.
