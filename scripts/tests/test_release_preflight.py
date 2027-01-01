"""Offline release regression tests (no services or real credentials)."""

import base64
import copy
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from release_preflight import (  # noqa: E402
    ContractError, EVIDENCE_FILES, SOURCE_FILES, finalize, key_role_sanity,
    migration_index, preflight, sha256, validate_environment, validate_fly,
    validate_tracked_paths, validate_web_template, staging_check, validate_worker_configuration,
)
from release_security import BASELINE_FILE, VENDOR_REVIEW_FILE, build_disposition, summarize

LOCAL = "http://127.0.0.1:54321"
ANON = "fixture-public-key-not-real"
SERVICE = "fixture-service-key-not-real"
TEMPLATE = "NEXT_PUBLIC_SUPABASE_URL=\nNEXT_PUBLIC_SUPABASE_ANON_KEY=\nSUPABASE_SERVICE_ROLE_KEY=\n"
FLY = """
[build]
dockerfile = "workers/python/Dockerfile"
[env]
HEALTH_PORT = "8080"
[processes]
app = "python -m worker.main"
[[services]]
processes = ["app"]
internal_port = 8080
protocol = "tcp"
auto_stop_machines = false
auto_start_machines = true
min_machines_running = 1
[[services.http_checks]]
path = "/ready"
method = "GET"
[deploy]
strategy = "rolling"
[[vm]]
cpu_kind = "shared"
cpus = 1
memory_mb = 512
"""


def local_env():
    return {
        "GEO_R09A_QA": "1", "NEXT_PUBLIC_SUPABASE_URL": LOCAL, "SUPABASE_URL": LOCAL,
        "NEXT_PUBLIC_SUPABASE_ANON_KEY": ANON, "SUPABASE_SERVICE_ROLE_KEY": SERVICE,
    }


def jwt(role):
    # Deliberately fake signature: only unverified role sanity is being tested.
    payload = base64.urlsafe_b64encode(json.dumps({"role": role}).encode()).decode().rstrip("=")
    return "eyJhbGciOiJIUzI1NiJ9." + payload + ".fake"


class ConfigurationTests(unittest.TestCase):
    def test_repository_mode_does_not_read_credentials(self):
        self.assertEqual(validate_environment({}, "repository"),
                         {"mode": "repository", "environment_checked": False})

    def test_disposable_configuration_is_redacted(self):
        result = validate_environment(local_env(), "disposable")
        self.assertTrue(result["environment_checked"])
        self.assertFalse(result["credentials_authenticated"])
        for value in (ANON, SERVICE, LOCAL):
            self.assertNotIn(value, json.dumps(result))

    def test_hosted_plan_is_offline_and_requires_https_without_qa_flags(self):
        env = local_env()
        env.pop("GEO_R09A_QA")
        env["GEO_EXPECTED_STAGING_SUPABASE_REF"] = "a" * 20
        env["GEO_LEGACY_SUPABASE_REF"] = "b" * 20
        env["NEXT_PUBLIC_SUPABASE_ANON_KEY"] = "sb_publishable_" + "x" * 28
        env["SUPABASE_SERVICE_ROLE_KEY"] = "sb_secret_" + "y" * 28
        env["SUPABASE_URL"] = env["NEXT_PUBLIC_SUPABASE_URL"] = "https://" + "a" * 20 + ".supabase.co"
        self.assertFalse(validate_environment(env, "hosted-plan")["credentials_authenticated"])
        for value in ("http://fixture-project.supabase.co", LOCAL, "https://supabase.co.evil.invalid",
                      "https://fixture-project.supabase.co/path", "https://user@fixture-project.supabase.co",
                      "https://fixture-project.supabase.co:443", "https://fixture-project.supabase.co?x=1"):
            with self.subTest(value=value), self.assertRaises(ContractError):
                validate_environment({**env, "SUPABASE_URL": value, "NEXT_PUBLIC_SUPABASE_URL": value}, "hosted-plan")
        for bad in ({"GEO_LEGACY_SUPABASE_REF": "a" * 20}, {"GEO_EXPECTED_STAGING_SUPABASE_REF": "c" * 20},
                    {"GEO_LEGACY_SUPABASE_REF": ""}, {"SUPABASE_SERVICE_ROLE_KEY": SERVICE},
                    {"NEXT_PUBLIC_SUPABASE_ANON_KEY": ANON}):
            with self.subTest(bad=list(bad)), self.assertRaises(ContractError):
                validate_environment({**env, **bad}, "hosted-plan")
        for qa_flag in ("GEO_R09A_QA", "GEO_R09B_QA", "GEO_R10B_BROWSER_QA", "GEO_R10C2_QA"):
            with self.subTest(qa_flag=qa_flag), self.assertRaises(ContractError):
                validate_environment({**env, qa_flag: "1"}, "hosted-plan")

    def test_disposable_guard_and_configuration_rejections(self):
        variants = [
            {"SUPABASE_URL": "https://fixture-project.supabase.co"},
            {"GEO_R09A_QA": "0"},
            {"NEXT_PUBLIC_SUPABASE_URL": LOCAL + "/", "SUPABASE_URL": LOCAL + "/"},
            {"NEXT_PUBLIC_SUPABASE_ANON_KEY": SERVICE},
            {"SUPABASE_SERVICE_ROLE_KEY": ""},
            {"SUPABASE_SERVICE_ROLE_KEY": "your-service-role-key-here"},
            {"NEXT_PUBLIC_SUPABASE_ANON_KEY": "sb_secret_fake_secret_value"},
            {"SUPABASE_SERVICE_ROLE_KEY": "sb_publishable_fake_public_value"},
            {"OPENAI_API_KEY": "fixture-ai-key"},
            {"NEXT_PUBLIC_SOME_ALIAS": SERVICE},
            {"NEXT_PUBLIC_SUPABASE_SECRET_KEY": "fixture-secret"},
            {"NEXT_PUBLIC_OPENAI_API_KEY": "fixture-ai-key"},
            {"HEALTH_PORT": "8081"},
        ]
        for variant in variants:
            with self.subTest(variant=list(variant)), self.assertRaises(ContractError):
                validate_environment({**local_env(), **variant}, "disposable")

    def test_legacy_jwt_roles(self):
        key_role_sanity(jwt("anon"), "anon")
        key_role_sanity(jwt("service_role"), "service_role")
        for value in (jwt("service_role"), jwt("authenticated"), "malformed.payload.signature"):
            with self.subTest(), self.assertRaises(ContractError):
                key_role_sanity(value, "anon")

    def test_tracked_hygiene(self):
        validate_tracked_paths(["fly.toml", "apps/web/.env.example"])
        for path in (".idea/workspace.xml", ".IDEA/x", "worker.iml", ".env", ".ENV.local", "apps/web/.env.production", "worker/fly.toml"):
            with self.subTest(path=path), self.assertRaises(ContractError):
                validate_tracked_paths(["fly.toml", path])

    def test_worker_contract_without_fly_dependency(self):
        validate_tracked_paths(["deploy/worker-contract.json"])
        root = Path(__file__).resolve().parents[2]
        config = json.loads((root / "deploy/worker-contract.json").read_text())
        self.assertEqual(validate_worker_configuration(config)["batch"]["max_retries"], 0)
        for key, value in (("max_retries", 3), ("public_ingress", True), ("task_timeout_seconds", 999)):
            bad = copy.deepcopy(config)
            bad["batch"][key] = value
            with self.subTest(key=key), self.assertRaises(ContractError):
                validate_worker_configuration(bad)

    def test_template_must_be_blank_and_complete(self):
        validate_web_template(TEMPLATE)
        for text in (TEMPLATE.replace("SUPABASE_SERVICE_ROLE_KEY=", "SUPABASE_SERVICE_ROLE_KEY=fixture"),
                     TEMPLATE + "NEXT_PUBLIC_SUPABASE_ANON_KEY=\n",
                     TEMPLATE.replace("NEXT_PUBLIC_SUPABASE_URL=\n", "")):
            with self.subTest(), self.assertRaises(ContractError):
                validate_web_template(text)

    def test_fly_contract(self):
        import tomllib
        config = tomllib.loads(FLY)
        self.assertEqual(validate_fly(config)["health_port"], 8080)
        mutations = [
            ("build", {"dockerfile": "Dockerfile"}),
            ("env", {"HEALTH_PORT": "8080", "SUPABASE_SERVICE_ROLE_KEY": "fixture"}),
            ("processes", {"app": "echo bad"}),
            ("services", []),
            ("vm", [{"cpu_kind": "shared", "cpus": 2, "memory_mb": 512}]),
        ]
        for key, value in mutations:
            with self.subTest(key=key), self.assertRaises(ContractError):
                validate_fly({**config, key: value})
        for key, value in (("internal_port", 8081), ("auto_stop_machines", True),
                           ("min_machines_running", 0), ("http_checks", [{"path": "/health", "method": "GET"}])):
            bad = copy.deepcopy(config)
            bad["services"][0][key] = value
            with self.subTest(key=key), self.assertRaises(ContractError):
                validate_fly(bad)


def operational_fixture(revision, image):
    def uid(n):
        return f"00000000-0000-4000-8000-{n:012x}"

    def wid(n):
        return "r10c2-" + uid(n)

    def metrics(n):
        return {"worker_id": wid(n), "memory_limit_bytes": 512 * 1024 * 1024,
                "memory_peak_bytes": 120 * 1024 * 1024, "oom_kill": 0,
                "cpu_usage_usec": 1000000, "cpu_max": "100000 100000", "elapsed_ms": 45000,
                "security": {"cap_eff": 0, "cap_bnd": 0, "no_new_privs": 1, "seccomp": 2},
                "filesystem": {"root_read_only": True, "tmpfs": True, "tmp_capacity_bytes": 128 * 1024 * 1024, "tmp_mount_flags": ["nodev", "noexec", "nosuid", "rw"]}}

    def run(n, tenant, worker, rows=5, attempt=1, fmt="csv"):
        return {"run_id": uid(n), "job_id": uid(n+100), "tenant": uid(tenant),
                "worker_id": wid(worker), "format": fmt, "rows": rows, "bytes": 128,
                "attempt": attempt, "queue_ms": 2, "run_ms": 12000,
                "raw_sha256": "a" * 64, "manifest_sha256": f"{n:064x}",
                "verified_files": 6 if fmt == "csv" else 3}

    runs = [run(i+1, 1000+i//4, 1010+i%2, (5,500,5000,8)[i%4],
                fmt="ert-observation-package/v1" if i%4 == 3 else "csv") for i in range(8)]
    transition = {"health": 200, "not_ready": 503, "recovered_ready": 200,
                  "observed_failure_ms": 15000, "recovery_ms": 5000, "rejected_requests": 5}
    return {
        "schema": "geophysics-os/operational-readiness/v2", "source_revision": revision,
        "worker_image_id": image, "ci_run_id": "123", "ci_run_attempt": "1",
        "scope": "disposable_only", "scientific_scope": "ert_qc_only",
        "deployment_authorized": False, "status": "passed",
        "profile": {"memory_bytes": 512*1024*1024, "cpu_count": 1},
        "capacity": {"jobs": 8, "tenants": 2, "simultaneous_claims": 2, "wall_ms": 20000,
                     "workers": [metrics(1010), metrics(1011)], "runs": runs},
        "dependencies": {"worker": metrics(1010),
                         "database": {**transition, "queued_attempts_during_fault": 0,
                                      "rejected_claims": 2, "run": run(9,1002,1010)},
                         "storage": {**transition, "retry_observed": True, "rejected_input_downloads": 4,
                                     "run": run(10,1002,1010,500,2),
                                     "exhaustion": {"run_id": uid(11), "job_id": uid(111),
                                                    "attempts": 3, "status": "failed",
                                                    "revision_count": 0, "artifact_count": 0,
                                                    "export_status": 409, "elapsed_ms": 45000}}},
        "interruption": {"signal": "KILL", "exit_code": 137, "interrupted_worker_id": wid(1012),
                         "claim_attempt": 1, "uncommitted_publications": 0,
                         "lease_deadline_accelerated": True, "real_backoff_observed": True,
                         "stale_renewal_rejected": True, "stale_publication_rejected": True,
                         "recovery_ms": 20000, "run": run(12,1002,1013,attempt=2)},
        "rollback": {"kind": "same_image_direct_route_single_replica", "replicas": 1,
                     "previous_manifest_sha256": runs[0]["manifest_sha256"],
                     "retained_manifest_sha256": runs[0]["manifest_sha256"],
                     "version_rollback_tested": False, "database_restore_tested": False,
                     "worker": metrics(1013), "run": run(13,1000,1013)},
    }



class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "repo"
        self.root.mkdir()
        self.evidence = Path(self.temp.name) / "evidence"
        self.evidence.mkdir()
        for name in SOURCE_FILES:
            self.write(self.root / name, "fixture\n")
        self.write(self.root / BASELINE_FILE, (Path(__file__).resolve().parents[2] / BASELINE_FILE).read_text())
        self.write(self.root / VENDOR_REVIEW_FILE, (Path(__file__).resolve().parents[2] / VENDOR_REVIEW_FILE).read_text())
        pins = "numpy==2.0.1\nscipy==1.14.0\npydantic==2.8.2\nrequests==2.34.2\n"
        self.write(self.root / "workers/python/requirements-runtime-py312.lock", pins)
        self.write(self.root / "engine/kernel/python/requirements.txt", pins.replace("requests==2.34.2\n", ""))
        self.write(self.root / ".gitignore", ".next/\n")
        self.write(self.root / "fly.toml", FLY)
        self.write(self.root / "deploy/worker-contract.json", (Path(__file__).resolve().parents[2] / "deploy/worker-contract.json").read_text())
        self.write(self.root / "apps/web/nextjs-app/.env.example", TEMPLATE)
        for i in range(1, 28):
            self.write(self.root / f"supabase/migrations/{i:04d}_fixture.sql", f"-- {i}\n")
        self.git("init", "-q")
        self.git("add", ".")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "Fixture")
        self.revision = self.git("rev-parse", "HEAD").strip()
        self.env = {**local_env(), "GITHUB_ACTIONS": "true", "GITHUB_SHA": self.revision,
                    "GITHUB_RUN_ID": "123", "GITHUB_RUN_ATTEMPT": "1"}
        self.before = preflight(self.root, self.env, "disposable", self.revision)
        self.image = "sha256:" + "a" * 64
        self.values = {
            "release-preflight.json": self.before,
            "operational-readiness.json": operational_fixture(self.revision, self.image),
            "worker-image-inspect.json": [{
                "Id": self.image, "Os": "linux", "Architecture": "amd64",
                "Config": {"User": "10001:10001", "Cmd": ["python", "-m", "worker.main"],
                           "Labels": {"org.opencontainers.image.revision": self.revision,
                                      "org.geophos.runtime.profile": "ubuntu24-candidate",
                                      "org.opencontainers.image.base.name": "ubuntu@sha256:" + "b" * 64}},
            }],
            "worker-runtime-identity.json": {"release_revision": self.revision,
                                              "worker_version": self.revision,
                                              "engine_version": self.revision, "uid": 10001},
            "runtime-qualification.json": {
                "schema": "geophysics-os/runtime-qualification/v1", "source_revision": self.revision,
                "os_id": "ubuntu", "os_version": "24.04", "architecture": "x86_64",
                "python": [3, 12, 3], "venv": "/opt/geophos-venv", "uid": 10001, "gid": 10001,
                "root_read_only": True, "tmpfs": True, "tmp_mount_flags": ["nodev", "noexec", "nosuid", "rw"],
                "tmp_writable": True, "tmp_capacity_bytes": 128 * 1024 * 1024, "cap_eff": 0, "cap_bnd": 0, "no_new_privs": 1, "seccomp": 2,
            },
            "image-vulnerabilities.json": {
                "CreatedAt": datetime.now(timezone.utc).isoformat(),
                "Metadata": {"ImageID": self.image, "OS": {"Family": "ubuntu", "Name": "24.04"}},
                "Results": [
                    {"Class": "os-pkgs", "Type": "ubuntu", "Packages": [
                        {"Name": "libsqlite3-0", "Version": "1.0", "Release": "2", "Epoch": 1, "SrcName": "sqlite3", "SrcVersion": "1.0", "SrcEpoch": 1, "SrcRelease": "2"}],
                     "Vulnerabilities": [{"Severity": "HIGH", "PkgName": "libsqlite3-0",
                                          "VulnerabilityID": "CVE-2026-119373", "InstalledVersion": "1:1.0-2"}]},
                    {"Class": "lang-pkgs", "Type": "python-pkg",
                     "Packages": [{"Name": k, "Version": v} for k, v in
                                  (("numpy", "2.0.1"), ("scipy", "1.14.0"), ("pydantic", "2.8.2"), ("pip", "26.3.1"), ("requests", "2.34.2"))]},
                ],
            },
            "web-audit.json": {"auditReportVersion": 2, "vulnerabilities": {},
                               "metadata": {"vulnerabilities": dict.fromkeys(
                                   ("info", "low", "moderate", "high", "critical", "total"), 0)}},
        }
        source = self.values["operational-readiness.json"]
        runs = [copy.deepcopy(source["capacity"]["runs"][i]) for i in (0, 4, 7)]
        runs[1]["worker_id"] = source["interruption"]["run"]["worker_id"]
        runs[2]["worker_id"] = source["capacity"]["workers"][1]["worker_id"]
        self.values["batch-readiness.json"] = {
            "schema": "geophysics-os/batch-readiness/v2", "source_revision": self.revision,
            "worker_image_id": self.image, "ci_run_id": "123", "ci_run_attempt": "1",
            "scope": "disposable_only", "deployment_authorized": False,
            "profile": source["profile"], "idle_exit": 0, "dependency_failure_exit": 1,
            "attempts_preserved_during_fault": True, "claim_limit": 1, "limit_exit": 0,
            "queued_after_limit": 1, "simultaneous_distinct_claims": 2, "overlap_exits": [0, 0],
            "overlap_resources": source["capacity"]["workers"][0], "runs": runs, "queue_empty": True,
        }
        self.values["image-scan-summary.json"] = summarize(self.values["image-vulnerabilities.json"],
                                                            self.values["worker-image-inspect.json"][0], expected_family="ubuntu", expected_version="24.04")
        for name, value in self.values.items():
            self.put_json(name, value)
        for name, contents in {
            "base-image-digest.txt": "ubuntu@sha256:" + "b" * 64,
            "worker-os.txt": "Ubuntu 24.04 LTS",
            "runtime-dependencies.txt": pins.strip() + "\npip==26.3.1",
            "base-os-packages.tsv": "libsqlite3-0\t1:1.0-1",
            "worker-os-packages.tsv": "libsqlite3-0\t1:1.0-2",
            "worker-os-source-packages.tsv": "libsqlite3-0\t1:1.0-2\tsqlite3\t1:1.0-2",
            "migration-versions.txt": "\n".join(x["version"] for x in self.before["migrations"]),
            "web-build-id.txt": "fixture-build-id",
        }.items():
            self.write(self.evidence / name, contents + "\n")
        self.archive = self.evidence / "worker-image.tar"
        self.archive.write_bytes(b"fixture archive bytes; not a live Docker image")
        self.write(self.evidence / "worker-image-archive.sha256", sha256(self.archive) + "\n")
        self.put_json("security-disposition.json", build_disposition(self.root, self.evidence))
        self.build = self.root / "apps/web/nextjs-app/.next/BUILD_ID"
        self.write(self.build, "fixture-build-id")

    @staticmethod
    def write(path, text):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.root), *args], text=True, stderr=subprocess.DEVNULL)

    def put_json(self, name, value):
        self.write(self.evidence / name, json.dumps(value))

    def check(self):
        return finalize(self.root, self.evidence, self.env)

    def test_preflight_hashes_source_and_migrations(self):
        self.assertEqual(self.before["source_revision"], self.revision)
        self.assertEqual(len(self.before["migrations"]), 27)
        self.assertEqual(self.before["source_files"]["fly.toml"], sha256(self.root / "fly.toml"))
        self.assertFalse(self.before["deployment_authorized"])

    def test_provider_neutral_preflight_without_fly(self):
        self.git("rm", "fly.toml")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "Retire Fly")
        result = preflight(self.root, {}, "repository")
        self.assertNotIn("fly.toml", result["source_files"])
        self.assertEqual(result["worker_configuration"]["batch"]["tasks"], 1)

    def test_tracked_credential_blocks_preflight(self):
        secret = "sb_secret_" + "x" * 43
        self.write(self.root / "fixture.md", secret)
        self.git("add", "fixture.md")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "Fixture")
        with self.assertRaises(ContractError) as err:
            preflight(self.root, {}, "repository")
        self.assertNotIn(secret, str(err.exception))

    def test_wrong_revision_or_dirty_tree_rejected(self):
        with self.assertRaises(ContractError):
            preflight(self.root, self.env, "disposable", "0" * 40)
        self.write(self.root / "fly.toml", FLY + "# changed\n")
        with self.assertRaises(ContractError):
            preflight(self.root, self.env, "disposable")

    def test_missing_or_duplicate_migrations_rejected(self):
        paths = self.git("ls-files", "-z").rstrip("\0").split("\0")
        with self.assertRaises(ContractError):
            migration_index(self.root, [p for p in paths if "0012_fixture" not in p])
        with self.assertRaises(ContractError):
            migration_index(self.root, paths + ["supabase/migrations/0001_fixture.sql"])

    def test_valid_evidence_does_not_authorize_deployment(self):
        result = self.check()
        self.assertEqual(result["worker"]["local_image_id"], self.image)
        self.assertIsNone(result["worker"]["registry_digest"])
        self.assertTrue(result["image_security"]["public_release_blocked"])
        self.assertFalse(result["external_staging_authorized"])
        self.assertFalse(result["deployment_authorized"])
        self.assertFalse(result["field_inversion_qualified"])
        self.assertEqual(set(result["evidence_sha256"]), set(EVIDENCE_FILES))
        self.assertEqual(result["operational_readiness"]["verified_successful_jobs"], 12)
        self.assertFalse(result["operational_readiness"]["version_rollback_tested"])
        self.assertFalse(result["operational_readiness"]["database_restore_tested"])
        for value in (ANON, SERVICE, LOCAL):
            self.assertNotIn(value, json.dumps(result))

    def clean_scan(self, unrelated=True):
        raw = copy.deepcopy(self.values["image-vulnerabilities.json"])
        raw["Results"][0]["Vulnerabilities"] = []
        if unrelated:
            # A separate synthetic candidate with no historical source packages, not
            # removal from the original base or a waiver of any actual advisory.
            raw["Results"][0]["Packages"] = [{"Name": "fixture-lib", "Version": "1.0",
                                              "SrcName": "fixture-lib", "SrcVersion": "1.0"}]
            self.write(self.evidence / "base-os-packages.tsv", "fixture-lib\t1.0\n")
            self.write(self.evidence / "worker-os-packages.tsv", "fixture-lib\t1.0\n")
            self.write(self.evidence / "worker-os-source-packages.tsv", "fixture-lib\t1.0\tfixture-lib\t1.0\n")
        self.put_json("image-vulnerabilities.json", raw)
        self.put_json("image-scan-summary.json", summarize(raw, self.values["worker-image-inspect.json"][0], expected_family="ubuntu", expected_version="24.04"))
        self.put_json("security-disposition.json", build_disposition(self.root, self.evidence))

    def test_clean_scan_still_does_not_authorize_deployment(self):
        self.clean_scan()
        result = self.check()
        self.assertTrue(result["security_disposition"]["security_candidate_clear"])
        self.assertFalse(result["deployment_authorized"])
        self.assertFalse(result["external_staging_authorized"])

    def test_security_disposition_preserves_and_classifies_blockers(self):
        disposition = build_disposition(self.root, self.evidence)
        self.assertEqual(disposition["persistent_blocking_findings"], 1)
        self.assertEqual(disposition["new_blocking_findings"], 0)
        self.assertEqual(disposition["blocking_findings"][0]["disposition"], "blocked_no_scanner_reported_fix")
        self.assertTrue(disposition["findings_not_reported_are_not_proven_fixed"])
        self.assertFalse(disposition["security_candidate_clear"])
        self.assertEqual(disposition["risk_exceptions_applied"], 0)
        raw = copy.deepcopy(self.values["image-vulnerabilities.json"])
        raw["Results"][0]["Vulnerabilities"][0].update(
            VulnerabilityID="CVE-2026-999999", FixedVersion="1:1.1-1")
        self.put_json("image-vulnerabilities.json", raw)
        self.put_json("image-scan-summary.json", summarize(raw, self.values["worker-image-inspect.json"][0], expected_family="ubuntu", expected_version="24.04"))
        disposition = build_disposition(self.root, self.evidence)
        self.assertEqual(disposition["persistent_blocking_findings"], 0)
        self.assertEqual(disposition["new_blocking_findings"], 1)
        self.assertEqual(disposition["blocking_findings"][0]["disposition"], "upgrade_and_rescan_required")
        self.assertFalse(disposition["security_candidate_clear"])

    def test_prior_high_reclassified_medium_still_blocks(self):
        raw = copy.deepcopy(self.values["image-vulnerabilities.json"])
        raw["Results"][0]["Vulnerabilities"][0]["Severity"] = "MEDIUM"
        self.put_json("image-vulnerabilities.json", raw)
        self.put_json("image-scan-summary.json", summarize(raw, self.values["worker-image-inspect.json"][0],
                                                           expected_family="ubuntu", expected_version="24.04"))
        disposition = build_disposition(self.root, self.evidence)
        self.assertFalse(disposition["security_candidate_clear"])
        self.assertEqual(disposition["blocking_findings"][0]["blocking_reason"], "historical_high_advisory")
        self.put_json("security-disposition.json", disposition)
        result = self.check()
        self.assertFalse(result["image_security"]["raw_high_critical_blocked"])
        self.assertTrue(result["image_security"]["public_release_blocked"])

    def test_unclassified_scan_finding_blocks(self):
        self.clean_scan()
        raw = json.loads((self.evidence / "image-vulnerabilities.json").read_text())
        raw["Results"][1]["Vulnerabilities"] = [{"Severity": "UNKNOWN", "PkgName": "requests",
                                               "InstalledVersion": "2.34.2", "VulnerabilityID": "CVE-2026-999999"}]
        self.put_json("image-vulnerabilities.json", raw)
        self.put_json("image-scan-summary.json", summarize(raw, self.values["worker-image-inspect.json"][0], expected_family="ubuntu", expected_version="24.04"))
        disposition = build_disposition(self.root, self.evidence)
        self.assertFalse(disposition["security_candidate_clear"])
        self.assertEqual(disposition["blocking_findings"][0]["blocking_reason"], "unclassified_severity")

    def test_targeted_python_advisory_still_reported_blocks(self):
        self.clean_scan()
        raw = json.loads((self.evidence / "image-vulnerabilities.json").read_text())
        raw["Results"][1]["Vulnerabilities"] = [{"Severity": "LOW", "PkgName": "pip",
                                               "InstalledVersion": "26.3.1", "VulnerabilityID": "CVE-2026-1703"}]
        self.put_json("image-vulnerabilities.json", raw)
        self.put_json("image-scan-summary.json", summarize(raw, self.values["worker-image-inspect.json"][0], expected_family="ubuntu", expected_version="24.04"))
        disposition = build_disposition(self.root, self.evidence)
        self.assertFalse(disposition["security_candidate_clear"])
        self.assertFalse(disposition["runtime_remediation"]["remediation_gate_clear"])

    def test_known_vendor_holds_block_without_scanner_finding(self):
        self.clean_scan(unrelated=False)
        raw = json.loads((self.evidence / "image-vulnerabilities.json").read_text())
        raw["Results"][0]["Packages"] = [
            {"Name": "libsqlite3-0", "Version": "3.45.1", "Release": "1ubuntu2.15",
             "SrcName": "sqlite3", "SrcVersion": "3.45.1", "SrcRelease": "1ubuntu2.15"},
            {"Name": "libmount1", "Version": "2.39.3", "Release": "9ubuntu6.7",
             "SrcName": "util-linux", "SrcVersion": "2.39.3", "SrcRelease": "9ubuntu6.7"},
            {"Name": "libacl1", "Version": "2.3.2", "Release": "1build1.1",
             "SrcName": "acl", "SrcVersion": "2.3.2", "SrcRelease": "1build1.1"},
        ]
        self.write(self.evidence / "worker-os-packages.tsv",
                   "libsqlite3-0\t3.45.1-1ubuntu2.15\nlibmount1\t2.39.3-9ubuntu6.7\nlibacl1\t2.3.2-1build1.1\n")
        self.write(self.evidence / "worker-os-source-packages.tsv",
                   "libsqlite3-0\t3.45.1-1ubuntu2.15\tsqlite3\t3.45.1-1ubuntu2.15\n"
                   "libmount1\t2.39.3-9ubuntu6.7\tutil-linux\t2.39.3-9ubuntu6.7\n"
                   "libacl1\t2.3.2-1build1.1\tacl\t2.3.2-1build1.1\n")
        self.put_json("image-vulnerabilities.json", raw)
        self.put_json("image-scan-summary.json", summarize(raw, self.values["worker-image-inspect.json"][0],
                                                           expected_family="ubuntu", expected_version="24.04"))
        disposition = build_disposition(self.root, self.evidence)
        self.assertFalse(disposition["security_candidate_clear"])
        self.assertEqual({a["id"] for a in disposition["vendor_holds"]},
                         {"CVE-2026-159452", "CVE-2026-54369", "CVE-2026-78410"})
        self.assertEqual(len(disposition["historical_vendor_assessments"]), 17)
        self.put_json("security-disposition.json", disposition)
        self.assertEqual(self.check()["security_disposition"]["vendor_hold_count"], 3)

    def test_source_inventory_is_mandatory_and_independent(self):
        path = self.evidence / "worker-os-source-packages.tsv"
        original = path.read_text()
        for line in ("", original + original, original.replace("sqlite3\t", "other\t"),
                     original.replace("sqlite3\t1:1.0-2", "sqlite3\t1:1.0-3")):
            with self.subTest(line=line):
                self.write(path, line)
                with self.assertRaises(ValueError):
                    build_disposition(self.root, self.evidence)
        self.write(path, original)
        raw = copy.deepcopy(self.values["image-vulnerabilities.json"])
        raw["Results"][0]["Packages"][0]["SrcVersion"] = "0.1"
        self.put_json("image-vulnerabilities.json", raw)
        with self.assertRaisesRegex(ValueError, "source versions differ"):
            build_disposition(self.root, self.evidence)

    def test_wrong_runtime_or_sandbox_evidence_rejected(self):
        for key, value in (("root_read_only", False), ("tmpfs", False), ("tmp_mount_flags", ["rw"]),
                           ("uid", 0), ("seccomp", 0), ("python", [3, 14, 0]), ("os_version", "22.04")):
            self.put_json("runtime-qualification.json", {**self.values["runtime-qualification.json"], key: value})
            with self.subTest(key=key), self.assertRaises(ContractError):
                self.check()

    def test_operational_filesystem_evidence_mandatory(self):
        report = copy.deepcopy(self.values["operational-readiness.json"])
        report["capacity"]["workers"][0]["filesystem"]["root_read_only"] = False
        self.put_json("operational-readiness.json", report)
        with self.assertRaisesRegex(ContractError, "filesystem hardening"):
            self.check()

    def test_web_audit_finding_blocks_even_if_image_clean(self):
        self.clean_scan()
        audit = copy.deepcopy(self.values["web-audit.json"])
        audit["vulnerabilities"]["example"] = {"severity": "info"}
        audit["metadata"]["vulnerabilities"].update(info=1, total=1)
        self.put_json("web-audit.json", audit)
        disposition = build_disposition(self.root, self.evidence)
        self.assertFalse(disposition["security_candidate_clear"])
        self.put_json("security-disposition.json", disposition)
        self.put_json("release-evidence.json", self.check())
        with self.assertRaisesRegex(ContractError, "Technical security gate blocks"):
            staging_check(self.root, self.evidence, self.archive)

    def test_staging_check_blocks_known_findings_even_with_matching_archive(self):
        self.put_json("release-evidence.json", self.check())
        with self.assertRaisesRegex(ContractError, "Technical security gate blocks"):
            staging_check(self.root, self.evidence, self.archive)

    def test_staging_check_clean_only_qualifies_inputs_and_checks_exact_archive(self):
        self.clean_scan()
        self.put_json("release-evidence.json", self.check())
        review = staging_check(self.root, self.evidence, self.archive)
        self.assertTrue(review["technical_security_gate_clear"])
        for key in ("complete_workflow_status_verified", "hosted_staging_qualified",
                    "hosted_web_artifact_qualified", "external_staging_authorized", "deployment_authorized",
                    "version_rollback_tested", "database_restore_tested"):
            self.assertFalse(review[key])
        self.archive.write_bytes(b"changed")
        with self.assertRaisesRegex(ContractError, "archive"):
            staging_check(self.root, self.evidence, self.archive)

    def test_staging_check_rejects_stale_scan(self):
        self.values["image-vulnerabilities.json"]["CreatedAt"] = "2020-01-01T12:00:00Z"
        self.clean_scan()
        self.put_json("release-evidence.json", self.check())
        with self.assertRaisesRegex(ContractError, "stale"):
            staging_check(self.root, self.evidence, self.archive)

    def test_staging_check_rejects_checksum_tampering(self):
        self.clean_scan()
        self.put_json("release-evidence.json", self.check())
        self.write(self.evidence / "web-build-id.txt", "changed")
        with self.assertRaisesRegex(ContractError, "checksum"):
            staging_check(self.root, self.evidence, self.archive)

    def test_security_disposition_and_archive_are_mandatory(self):
        original = build_disposition(self.root, self.evidence)
        self.put_json("security-disposition.json", {**original, "security_candidate_clear": True})
        with self.assertRaisesRegex(ContractError, "Security disposition"):
            self.check()
        self.put_json("security-disposition.json", original)
        self.archive.write_bytes(b"changed")
        with self.assertRaisesRegex(ContractError, "archive"):
            self.check()

    def test_source_and_ledger_changes_rejected(self):
        self.write(self.root / "fly.toml", FLY + "# altered\n")
        with self.assertRaises(ContractError):
            self.check()
        self.write(self.root / "fly.toml", FLY)
        self.write(self.evidence / "migration-versions.txt", "0001\n")
        with self.assertRaises(ContractError):
            self.check()

    def test_different_build_or_base_digest_rejected(self):
        self.write(self.build, "rebuild")
        with self.assertRaises(ContractError):
            self.check()
        self.write(self.build, "fixture-build-id")
        self.write(self.evidence / "base-image-digest.txt", "python:3.12-slim")
        with self.assertRaises(ContractError):
            self.check()

    def test_invalid_image_label_platform_or_identity_rejected(self):
        name = "worker-image-inspect.json"
        for key, value in (("Architecture", "arm64"), ("Id", "sha256:fixture")):
            bad = copy.deepcopy(self.values[name])
            bad[0][key] = value
            self.put_json(name, bad)
            with self.subTest(key=key), self.assertRaises(ContractError):
                self.check()
        bad = copy.deepcopy(self.values[name])
        bad[0]["Config"]["Labels"]["org.opencontainers.image.revision"] = "0" * 40
        self.put_json(name, bad)
        with self.assertRaises(ContractError):
            self.check()

    def test_worker_version_override_rejected(self):
        runtime = {**self.values["worker-runtime-identity.json"], "worker_version": "override"}
        self.put_json("worker-runtime-identity.json", runtime)
        with self.assertRaises(ContractError):
            self.check()

    def test_scan_id_counts_and_blocking_status_reconciled(self):
        name = "image-scan-summary.json"
        for change in ({"image_id": "sha256:" + "c" * 64}, {"public_release_blocked": False},
                       {"severity_counts": {"UNKNOWN": 0, "LOW": 0, "MEDIUM": 0, "HIGH": 2, "CRITICAL": 0}}):
            with self.subTest(keys=list(change)):
                self.put_json(name, {**self.values[name], **change})
                with self.assertRaises(ContractError):
                    self.check()

    def test_operational_evidence_is_mandatory(self):
        (self.evidence / "operational-readiness.json").unlink()
        with self.assertRaises(ContractError):
            self.check()

    def test_operational_identity_and_scope_rejected(self):
        original = self.values["operational-readiness.json"]
        for change in ({"source_revision": "b"*40}, {"worker_image_id": "sha256:"+"b"*64},
                       {"ci_run_attempt": "2"}, {"ci_run_id": "124"}, {"status": "failed"},
                       {"scope": "hosted"}, {"deployment_authorized": True},
                       {"profile": {"memory_bytes": 1024, "cpu_count": 1}}):
            with self.subTest(change=list(change)):
                self.put_json("operational-readiness.json", {**original, **change})
                with self.assertRaises(ContractError):
                    self.check()

    def test_operational_capacity_and_integrity_rejected(self):
        original = self.values["operational-readiness.json"]
        for path, value in (
            (("capacity", "simultaneous_claims"), 1),
            (("capacity", "wall_ms"), 360001),
            (("capacity", "workers", 0, "memory_peak_bytes"), 512*1024*1024),
            (("capacity", "workers", 1, "oom_kill"), 1),
            (("capacity", "workers", 0, "cpu_max"), "200000 100000"),
            (("capacity", "workers", 0, "security", "cap_bnd"), 1),
            (("dependencies", "worker", "security", "no_new_privs"), 0),
            (("rollback", "worker", "security", "cap_eff"), 1),
            (("capacity", "runs", 0, "verified_files"), 5),
            (("capacity", "runs", 0, "rows"), 6),
            (("capacity", "runs", 1, "job_id"), original["capacity"]["runs"][0]["job_id"]),
            (("capacity", "runs", 1, "manifest_sha256"), "missing"),
            (("dependencies", "database", "queued_attempts_during_fault"), 1),
            (("dependencies", "database", "not_ready"), 200),
            (("dependencies", "storage", "run", "attempt"), 1),
            (("dependencies", "storage", "exhaustion", "attempts"), 2),
            (("dependencies", "storage", "exhaustion", "artifact_count"), 1),
            (("interruption", "stale_publication_rejected"), False),
            (("interruption", "run", "attempt"), 1),
            (("interruption", "lease_deadline_accelerated"), False),
            (("rollback", "retained_manifest_sha256"), "d"*64),
            (("rollback", "version_rollback_tested"), True),
            (("rollback", "database_restore_tested"), True),
        ):
            with self.subTest(path=path):
                bad = copy.deepcopy(original)
                parent = bad
                for key in path[:-1]:
                    parent = parent[key]
                parent[path[-1]] = value
                self.put_json("operational-readiness.json", bad)
                with self.assertRaises(ContractError):
                    self.check()

    def test_batch_evidence_is_mandatory_and_bound_to_image(self):
        batch = copy.deepcopy(self.values["batch-readiness.json"])
        for key, value in (("worker_image_id", "sha256:" + "b" * 64),
                           ("queued_after_limit", 0), ("dependency_failure_exit", 0),
                           ("overlap_exits", [0, 1]), ("deployment_authorized", True)):
            bad = {**batch, key: value}
            self.put_json("batch-readiness.json", bad)
            with self.subTest(key=key), self.assertRaises(ContractError):
                self.check()
        self.put_json("batch-readiness.json", batch)
        self.assertEqual(self.check()["batch_readiness"]["verified_jobs"], 3)

    def test_missing_evidence_or_non_ci_rejected(self):
        self.env["GITHUB_ACTIONS"] = "false"
        with self.assertRaises(ContractError):
            self.check()
        self.env["GITHUB_ACTIONS"] = "true"
        (self.evidence / "runtime-dependencies.txt").unlink()
        with self.assertRaises(ContractError):
            self.check()


if __name__ == "__main__":
    unittest.main()
