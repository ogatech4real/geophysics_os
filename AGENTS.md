# GeophysicsOS release engineering

Read docs/recovery/CURRENT_BASELINE.md, RELEASE_ROADMAP.md, ENGINEERING_DECISIONS.md and VALIDATION_MATRIX.md before work. Confirm current branch, commit and CI state. These records distinguish accepted checkpoints from candidates.

- Close one release milestone at a time. Prefer a consolidated implementation, regression tests and concise runbook.
- Inspect changed/relevant source first, not the entire repository on every turn. Rerun full automated regression gates; investigate failures by root cause.
- Public admission is currently ERT QC only: verified legacy CSV or explicitly declared DC ERT observation package JSON. Research handlers, placeholders, inversion, AI and legacy ZIP must not be exposed as operational results.
- No synthetic replacement of observed data. Keep immutable input and per-run output revisions, tenant ownership, queue fencing, hashes, honest failure and provenance.
- Keep original validated scientific checks and evidence. Extend scientific qualification only for a demonstrated release requirement.
- No production migrations, destructive cleanup, credential handling or hosted deployment during candidate validation. Use disposable Supabase only. Do not add production secrets to Git or CI.
- Build from repo root and test the same worker image to be distributed. Retain image identity, dependency resolution and security scan evidence. Review scan findings before external users.
- Update acceptance record after actual evidence, not merely after patch application. No unreviewed main merge or public version tag.
