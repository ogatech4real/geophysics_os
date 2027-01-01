"""Offline regression tests for R10C1 (no services or real credentials)."""

import base64
import copy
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
    validate_tracked_paths, validate_web_template,
)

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
        env["SUPABASE_URL"] = env["NEXT_PUBLIC_SUPABASE_URL"] = "https://fixture-project.supabase.co"
        self.assertFalse(validate_environment(env, "hosted-plan")["credentials_authenticated"])
        for value in ("http://fixture-project.supabase.co", LOCAL, "https://supabase.co.evil.invalid",
                      "https://fixture-project.supabase.co/path", "https://user@fixture-project.supabase.co",
                      "https://fixture-project.supabase.co:443", "https://fixture-project.supabase.co?x=1"):
            with self.subTest(value=value), self.assertRaises(ContractError):
                validate_environment({**env, "SUPABASE_URL": value, "NEXT_PUBLIC_SUPABASE_URL": value}, "hosted-plan")
        for qa_flag in ("GEO_R09A_QA", "GEO_R09B_QA", "GEO_R10B_BROWSER_QA"):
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
        self.write(self.root / ".gitignore", ".next/\n")
        self.write(self.root / "fly.toml", FLY)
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
            "worker-image-inspect.json": [{
                "Id": self.image, "Os": "linux", "Architecture": "amd64",
                "Config": {"User": "10001:10001", "Cmd": ["python", "-m", "worker.main"],
                           "Labels": {"org.opencontainers.image.revision": self.revision}},
            }],
            "worker-runtime-identity.json": {"release_revision": self.revision,
                                              "worker_version": self.revision,
                                              "engine_version": self.revision, "uid": 10001},
            "image-vulnerabilities.json": {"Metadata": {"ImageID": self.image},
                                           "Results": [{"Vulnerabilities": [{"Severity": "HIGH"}]}]},
            "image-scan-summary.json": {"image_id": self.image, "public_release_blocked": True,
                                        "severity_counts": {"UNKNOWN": 0, "LOW": 0, "MEDIUM": 0, "HIGH": 1, "CRITICAL": 0}},
        }
        for name, value in self.values.items():
            self.put_json(name, value)
        for name, contents in {
            "base-image-digest.txt": "python@sha256:" + "b" * 64,
            "worker-os.txt": "Debian 13",
            "runtime-dependencies.txt": "fixture==1.0",
            "migration-versions.txt": "\n".join(x["version"] for x in self.before["migrations"]),
            "web-build-id.txt": "fixture-build-id",
        }.items():
            self.write(self.evidence / name, contents + "\n")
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
        for value in (ANON, SERVICE, LOCAL):
            self.assertNotIn(value, json.dumps(result))

    def test_clean_scan_still_does_not_authorize_deployment(self):
        raw = copy.deepcopy(self.values["image-vulnerabilities.json"])
        raw["Results"][0]["Vulnerabilities"] = []
        self.put_json("image-vulnerabilities.json", raw)
        summary = copy.deepcopy(self.values["image-scan-summary.json"])
        summary["severity_counts"]["HIGH"] = 0
        summary["public_release_blocked"] = False
        self.put_json("image-scan-summary.json", summary)
        self.assertFalse(self.check()["deployment_authorized"])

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
