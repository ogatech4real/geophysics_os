# Current baseline and checkpoint

- Last independently validated functional checkpoint: cc1b987c751a1a7184e811188f19b1630e7b4d05 (recovery/release-baseline), R10B. All seven Release CI jobs passed.
- R09C3B2 scientific checkpoint: c167ac41ddc224660b86f687714fc9db9b0c1d84 (recovery/scientific-baseline).
- Functional CI evidence: https://github.com/ogatech4real/geophysics_os/actions/runs/53127361576 (seven jobs). 222 worker tests, 28 web contract tests; real Auth/Storage, queue/retry/lease recovery, Chromium upload, worker completion, verified QC summary and ZIP hashes, cross-tenant denial and failed-run export denial.
- Prior local regression: 282 engine tests plus 30 subtests; 206 worker tests passed.
- R10A2 image evidence: scan of Debian 12.15 contained 88 HIGH and 2 CRITICAL package findings (34 unique advisory IDs), all OS packages, zero with a reported fixed version. Public release remains blocked.
- R10A3 validated: Debian 13.8 linux/amd64, 54 HIGH and zero CRITICAL package findings (17 unique blocking advisory IDs); all HIGH findings were OS packages without a reported fixed version. No HIGH/CRITICAL Python findings. External staging and public release remain blocked. Do not interpret a green functional workflow as clearance.
- R10B scan again reported 54 HIGH and 0 CRITICAL package findings (OS; no HIGH/CRITICAL Python findings). No external staging or public clearance.
- Current candidate: R10C1 release preflight, repository hygiene and exact disposable-run evidence index. Local targeted tests and patch compatibility do not accept the candidate. Await the complete seven-job Release CI on the applied R10C1 revision. R10C2 adds operational resilience, capacity and rollback; R10C3 requires security clearance and isolated hosted staging acceptance. Obtain measured ERT dataset and permission for the bounded R09C4 benchmark separately.
- Public workflow: ert_qc@0.1.0 only. Supported input: 1 byte–20 MiB ERT CSV (csv, auto-detect, syscal) or explicit ert-observation-package/v1 JSON (DC ERT). Legacy CSV may include IP observations, but IP inversion is not enabled. Excel and other formats are deferred pending separate qualification.
- The scientific SimPEG environment remains separate; field inversion is not enabled and the current worker image does not install research-only SimPEG dependencies.
