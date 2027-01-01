# GeophysicsOS R10C3.1 — apply and verify

**Base:** `b49479ad6fc21c20304c217ef6b7d5890724a373`, branch
`recovery/release-baseline`, Release CI #28 successful.
This is a locally verified candidate, not a hosted release or a security sign-off.

## Windows CMD workflow

Download/extract the patch into Downloads. Run in the existing local repository.
The earlier status showed an untracked file with the literal name
`tatus --short`. Inspect it first; if it is an accidental scratch file,
move it outside the repository. Do not blindly delete unknown content.

```cmd
cd /d C:\ProjectFiles\GeophysicsOS-Recovery
git fetch origin
git switch recovery/release-baseline
git pull --ff-only origin recovery/release-baseline
git status --short
git rev-parse HEAD
```

Proceed only if clean and exact HEAD above. Use a different path in the next
commands if extracting into a subfolder.

```cmd
git apply --check --index "%USERPROFILE%\Downloads\r10c31-security-and-cloud-transition.patch"
git apply --index "%USERPROFILE%\Downloads\r10c31-security-and-cloud-transition.patch"
py -3.14 scripts/release_credentials.py redact-legacy-docs
git add FLYIO_CONNECTION_ERROR_DIAGNOSIS.md FLYIO_DEPLOYMENT_DIAGNOSIS.md FLYIO_MERGE_DECISION.md
py -3.14 scripts/release_credentials.py check
git diff --cached --check
git --no-pager diff --cached --stat
py -3.14 -m unittest discover -s scripts/tests -p "test_release_*.py"
```

Do not continue if any command fails. Do **not** print the full staged diff:
deleted lines in the three legacy reports could reveal historical keys.
The patch deliberately excludes those secret-bearing deletion hunks. Applying
the patch plus running redaction is the complete increment.

```cmd
git commit -m "feat: deliver R10C3.1 security hygiene and cloud transition"
py -3.14 scripts/release_preflight.py preflight --mode repository
git status --short
git push origin recovery/release-baseline
```

Push only if preflight passes and status is empty. Existing CI still runs the
full seven-job release workflow. Return new commit and run status; review
`r10c31-release-evidence`, especially `security-disposition.json`,
`batch-readiness.json` and the final `release-evidence.json`.

## Verification observed in the delivery workspace

- Exact base confirmed against GitHub branch; CI #28 success.
- Fresh checkout: git apply --check --index and git apply --index success.
- Post-apply redaction modified only three legacy docs; recheck clean.
- Patch scanned for likely Supabase privileged credentials: no matches.
- Local resulting staged diff: 29 files, 800 insertions, 47 deletions.
- Offline release suite: **44 passed** in the fresh patched checkout.
- Lightweight finite worker suite: **9 passed** in the fresh checkout.
- Full exact Python 3.12.16 worker pins regression: **231 passed**,
  including those nine tests; pip check passed.
- Engine regression: **282 passed and 30 subtests passed**.
- Web contract suite: **34 passed**; npm ci, typecheck, lint and
  production build with disposable fixture config passed.
- npm runtime audit: **zero vulnerabilities** at the local audit time.
- Workflow YAML parsed, 11 explicit Bash steps syntax checked,
  modified JS syntax checked and Python compiled.
- Actual finite entrypoint called with unavailable loopback dependency:
  exit 1 (no false idle success).
- Committed-tree repository preflight succeeded with 27 contiguous
  migrations and deployment_authorized=false.
- No migrations or numerical dependency pins changed.

Docker/Trivy/Supabase local stack were not available in this execution
environment. The new built-image integration, full seven-job CI matrix,
and fresh security disposition must be verified by GitHub Actions.
Hosted modern-key Auth/REST/Storage, cloud jobs/scheduling, migration
on the isolated target, production capacity, rollback/restore and owner
approval remain pending. Local tests do not establish them.

## Non-negotiable security condition

The prior retained scan still reports 54 HIGH OS package findings, 17
unique advisories, zero CRITICAL; none of the HIGH findings reported a
fix. The patch preserves the unwaived security gate. A green branch CI
may therefore record a blocked disposition. Rotation/revocation of
potentially exposed credentials on the legacy Supabase project is
separate owner action. Do not delete the old Supabase project or disable
Fly.io blindly; no cloud resources were provisioned. Follow the patched
`docs/recovery/R10C31_cloud_transition.md` for the approved sequence.
