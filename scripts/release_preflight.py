"""Offline R10C1 configuration check and CI evidence index.

This program does not contact services, deploy, read secret files or grant
release clearance. Configuration checks are structural, not authentication.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tomllib

REVISION = re.compile(r"[0-9a-f]{40}")
IMAGE_ID = re.compile(r"sha256:[0-9a-f]{64}")
BASE_DIGEST = re.compile(r"[A-Za-z0-9._:/-]+@sha256:[0-9a-f]{64}")
HOSTED_ORIGIN = re.compile(r"https://[a-z0-9][a-z0-9-]*\.supabase\.co")
LOCAL_ORIGIN = "http://127.0.0.1:54321"
SOURCE_FILES = (
    ".dockerignore",
    ".github/workflows/integration-r09a-ci.yml",
    "fly.toml",
    "workers/python/Dockerfile",
    "workers/python/requirements-runtime-py312.lock",
    "workers/python/image_security_report.py",
    "engine/kernel/python/requirements.txt",
    "apps/web/nextjs-app/.env.example",
    "apps/web/nextjs-app/package.json",
    "apps/web/nextjs-app/package-lock.json",
    "apps/web/nextjs-app/next.config.mjs",
    "scripts/release_preflight.py",
)
EVIDENCE_FILES = (
    "release-preflight.json",
    "base-image-digest.txt",
    "worker-image-inspect.json",
    "worker-runtime-identity.json",
    "worker-os.txt",
    "runtime-dependencies.txt",
    "image-vulnerabilities.json",
    "image-scan-summary.json",
    "migration-versions.txt",
    "web-build-id.txt",
)


class ContractError(ValueError):
    """Safe error message: never interpolate URL or credential values."""


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ContractError(message)


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def git(root: Path, *args: str) -> str:
    return subprocess.check_output(
        ["git", "-C", str(root), *args], stderr=subprocess.DEVNULL, text=True,
    )


def checkout_revision(root: Path, expected: str | None = None) -> str:
    revision = git(root, "rev-parse", "HEAD").strip()
    require(bool(REVISION.fullmatch(revision)), "Invalid checkout revision")
    require(expected is None or revision == expected, "Checkout is not the requested source revision")
    return revision


def validate_tracked_paths(paths: list[str]) -> None:
    require(not any(".idea" in (part.casefold() for part in Path(p).parts)
                    or p.casefold().endswith(".iml") for p in paths),
            "Machine-specific IDE metadata is tracked")
    names = [Path(p).name.casefold() for p in paths]
    require(not any((name == ".env" or name.startswith(".env.")) and
                    name != ".env.example" for name in names),
            "An environment file other than an example is tracked")
    require([p for p in paths if Path(p).name.casefold() == "fly.toml"] == ["fly.toml"],
            "Expected exactly the root Fly configuration")


def validate_fly(config: dict) -> dict:
    require(config.get("build") == {"dockerfile": "workers/python/Dockerfile"},
            "Worker must build using the root-context Dockerfile")
    require(config.get("env") == {"HEALTH_PORT": "8080"},
            "Fly environment must contain only the documented health port")
    require(config.get("processes") == {"app": "python -m worker.main"},
            "Unexpected worker process command")
    services = config.get("services", [])
    require(isinstance(services, list) and len(services) == 1,
            "Expected exactly one worker health service")
    service = services[0]
    require(service.get("processes") == ["app"] and service.get("internal_port") == 8080
            and service.get("protocol") == "tcp", "Worker health service port mismatch")
    require(service.get("auto_stop_machines") is False
            and service.get("auto_start_machines") is True
            and type(service.get("min_machines_running")) is int
            and service["min_machines_running"] >= 1,
            "Queue polling must not scale to zero")
    checks = service.get("http_checks", [])
    require(isinstance(checks, list) and len(checks) == 1
            and checks[0].get("path") == "/ready" and checks[0].get("method") == "GET",
            "Readiness must use /ready, not liveness")
    require(config.get("deploy", {}).get("strategy") == "rolling",
            "Unexpected worker deployment strategy")
    return {"dockerfile": config["build"]["dockerfile"], "build_context": ".",
            "health_port": 8080, "readiness_path": "/ready", "scale_to_zero": False}


def validate_web_template(text: str) -> None:
    required = {"NEXT_PUBLIC_SUPABASE_URL", "NEXT_PUBLIC_SUPABASE_ANON_KEY",
                "SUPABASE_SERVICE_ROLE_KEY"}
    seen = set()
    for line in text.splitlines():
        key, sep, value = line.partition("=")
        if sep and key in required:
            require(key not in seen and not value.strip(), "Web environment example must not contain credentials or origins")
            seen.add(key)
    require(seen == required, "Web environment example is incomplete")


def migration_index(root: Path, paths: list[str]) -> list[dict]:
    migrations = sorted(p for p in paths if p.startswith("supabase/migrations/")
                        and p.endswith(".sql"))
    require(len(migrations) >= 27, "Incomplete migration chain")
    indexed = []
    for i, path in enumerate(migrations, 1):
        match = re.fullmatch(r"supabase/migrations/(\d{4})_[^/]+\.sql", path)
        require(bool(match and match[1] == f"{i:04d}"), "Migration versions are not contiguous and unique")
        indexed.append({"version": match[1], "file": path, "sha256": sha256(root / path)})
    return indexed


def key_role_sanity(value: str, expected: str) -> None:
    # A legacy JWT role is an unverified structural hint, never an auth check.
    require(len(value) >= 16 and not any(c.isspace() for c in value)
            and value not in {"your-anon-key-here", "your-service-role-key-here"},
            "Missing, placeholder or malformed Supabase key")
    require(not (expected == "anon" and value.startswith("sb_secret_"))
            and not (expected == "service_role" and value.startswith("sb_publishable_")),
            "Supabase public and privileged keys are reversed")
    if value.count(".") == 2:
        try:
            payload = value.split(".")[1]
            decoded = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
            matches = isinstance(decoded, dict) and decoded.get("role") == expected
        except (ValueError, UnicodeError):
            matches = False
        require(matches, "Unexpected role in Supabase JWT configuration")


def validate_environment(env: dict, mode: str) -> dict:
    if mode == "repository":
        return {"mode": mode, "environment_checked": False}
    web = env.get("NEXT_PUBLIC_SUPABASE_URL", "")
    worker = env.get("SUPABASE_URL", "")
    require(web == worker, "Web and worker Supabase origins differ")
    if mode == "disposable":
        require(web == LOCAL_ORIGIN and env.get("GEO_R09A_QA") == "1",
                "Disposable preflight requires the exact guarded loopback origin")
    else:
        require(mode == "hosted-plan" and bool(HOSTED_ORIGIN.fullmatch(web))
                and not any(env.get(name) for name in
                            ("GEO_R09A_QA", "GEO_R09B_QA", "GEO_R10B_BROWSER_QA")),
                "Hosted planning needs an HTTPS Supabase origin with all QA modes disabled")
    anon = env.get("NEXT_PUBLIC_SUPABASE_ANON_KEY", "")
    service = env.get("SUPABASE_SERVICE_ROLE_KEY", "")
    require(anon != service, "Public and privileged Supabase keys must differ")
    key_role_sanity(anon, "anon")
    key_role_sanity(service, "service_role")
    require(not any(name.startswith("NEXT_PUBLIC_") and value == service
                    for name, value in env.items())
            and not any(env.get(name) for name in ("NEXT_PUBLIC_SUPABASE_SERVICE_ROLE_KEY",
                                                    "NEXT_PUBLIC_SUPABASE_SECRET_KEY",
                                                    "NEXT_PUBLIC_OPENAI_API_KEY")),
            "A privileged key is configured in the web public environment")
    require(not env.get("OPENAI_API_KEY"), "AI is not an enabled release workflow")
    require(env.get("HEALTH_PORT", "8080") == "8080", "Worker health port differs from Fly configuration")
    return {"mode": mode, "environment_checked": True, "matching_supabase_origins": True,
            "credentials_authenticated": False, "ai_enabled": False}


def preflight(root: Path, env: dict, mode: str, expected: str | None = None) -> dict:
    revision = checkout_revision(root, expected)
    require(not git(root, "status", "--porcelain", "--untracked-files=all").strip(),
            "Release preflight requires a clean committed checkout")
    paths = git(root, "ls-files", "-z").rstrip("\0").split("\0")
    validate_tracked_paths(paths)
    require(all(name in paths for name in SOURCE_FILES), "Release source file is not tracked")
    fly = validate_fly(tomllib.loads((root / "fly.toml").read_text(encoding="utf-8")))
    validate_web_template((root / "apps/web/nextjs-app/.env.example").read_text(encoding="utf-8"))
    return {
        "schema": "geophysics-os/release-preflight/v1", "source_revision": revision,
        "source_files": {name: sha256(root / name) for name in SOURCE_FILES},
        "migrations": migration_index(root, paths), "worker_configuration": fly,
        "environment": validate_environment(env, mode),
        "scientific_scope": "ert_qc_only", "field_inversion_qualified": False,
        "deployment_authorized": False,
    }


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def finalize(root: Path, evidence: Path, env: dict) -> dict:
    """Index evidence only after the disposable integration step succeeded."""
    revision = checkout_revision(root, env.get("GITHUB_SHA", ""))
    require(env.get("GITHUB_ACTIONS") == "true"
            and bool(re.fullmatch(r"[1-9][0-9]*", env.get("GITHUB_RUN_ID", "")))
            and bool(re.fullmatch(r"[1-9][0-9]*", env.get("GITHUB_RUN_ATTEMPT", ""))),
            "Final evidence index requires GitHub Actions run identity")
    before = load_json(evidence / "release-preflight.json")
    require(before["schema"] == "geophysics-os/release-preflight/v1"
            and before["source_revision"] == revision
            and before["environment"] == validate_environment(env, "disposable")
            and before["deployment_authorized"] is False, "Preflight is not the current disposable candidate")
    require(before["source_files"] == {name: sha256(root / name) for name in SOURCE_FILES},
            "Release source files changed after preflight")
    paths = git(root, "ls-files", "-z").rstrip("\0").split("\0")
    require(before["migrations"] == migration_index(root, paths), "Migration sources changed after preflight")
    versions = (evidence / "migration-versions.txt").read_text().splitlines()
    require(versions == [m["version"] for m in before["migrations"]],
            "Replayed migration ledger does not match the source chain")
    images = load_json(evidence / "worker-image-inspect.json")
    require(isinstance(images, list) and len(images) == 1, "Expected one built worker image")
    image = images[0]
    image_id = image.get("Id", "")
    require(bool(IMAGE_ID.fullmatch(image_id)) and image.get("Os") == "linux"
            and image.get("Architecture") == "amd64", "Invalid built worker image identity")
    config = image.get("Config", {})
    require(config.get("User") == "10001:10001"
            and config.get("Cmd") == ["python", "-m", "worker.main"]
            and (config.get("Labels") or {}).get("org.opencontainers.image.revision") == revision,
            "Worker image configuration or source label mismatch")
    runtime = load_json(evidence / "worker-runtime-identity.json")
    require(runtime == {"release_revision": revision, "worker_version": revision,
                        "engine_version": revision, "uid": 10001},
            "Running worker identity does not match the built source")
    base = (evidence / "base-image-digest.txt").read_text().strip()
    require(bool(BASE_DIGEST.fullmatch(base)), "Base image is not digest-pinned")
    scan = load_json(evidence / "image-scan-summary.json")
    raw_scan = load_json(evidence / "image-vulnerabilities.json")
    require(scan.get("image_id") == image_id and raw_scan.get("Metadata", {}).get("ImageID") == image_id,
            "Security evidence refers to a different image")
    counts = scan["severity_counts"]
    require(set(counts) == {"UNKNOWN", "LOW", "MEDIUM", "HIGH", "CRITICAL"}
            and all(type(n) is int and n >= 0 for n in counts.values()), "Invalid security counts")
    raw_counts = dict.fromkeys(counts, 0)
    require(isinstance(raw_scan.get("Results"), list) and bool(raw_scan["Results"]),
            "Missing raw scan results")
    for group in raw_scan["Results"]:
        for finding in group.get("Vulnerabilities") or []:
            severity = finding.get("Severity")
            require(severity in raw_counts, "Invalid raw scan severity")
            raw_counts[severity] += 1
    require(raw_counts == counts, "Image security counts differ from raw scan")
    blocked = counts["HIGH"] > 0 or counts["CRITICAL"] > 0
    require(scan["public_release_blocked"] is blocked, "Inconsistent image security gate")
    build_id = (evidence / "web-build-id.txt").read_text().strip()
    require(bool(re.fullmatch(r"[A-Za-z0-9_-]{1,128}", build_id))
            and (root / "apps/web/nextjs-app/.next/BUILD_ID").read_text().strip() == build_id,
            "Production web build identity changed during integration")
    require(all((evidence / name).is_file() and (evidence / name).stat().st_size > 0
                for name in EVIDENCE_FILES), "Incomplete release evidence")
    return {
        "schema": "geophysics-os/release-evidence/v1", "source_revision": revision,
        "ci": {"run_id": env["GITHUB_RUN_ID"], "run_attempt": env["GITHUB_RUN_ATTEMPT"],
               "scope": "disposable_release_job_evidence"},
        "worker": {"local_image_id": image_id, "base_digest": base, "registry_digest": None},
        "web": {"build_id": build_id, "artifact_deployed": False},
        "database": {"migration_versions": versions, "disposable_only": True},
        "image_security": {"severity_counts": counts, "public_release_blocked": blocked},
        "evidence_sha256": {name: sha256(evidence / name) for name in EVIDENCE_FILES},
        "scientific_scope": "ert_qc_only", "field_inversion_qualified": False,
        "external_staging_authorized": False, "deployment_authorized": False,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("preflight")
    check.add_argument("--mode", choices=("repository", "disposable", "hosted-plan"), default="repository")
    check.add_argument("--expected-revision")
    check.add_argument("--output", type=Path)
    final = sub.add_parser("finalize")
    final.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "preflight":
            result = preflight(args.root, os.environ, args.mode, args.expected_revision)
            output = args.output
        else:
            result = finalize(args.root, args.evidence, os.environ)
            output = args.evidence / "release-evidence.json"
        encoded = json.dumps(result, indent=2, sort_keys=True) + "\n"
        if output:
            output.write_text(encoded, encoding="utf-8")
        print(encoded, end="")
    except ContractError as error:
        print("Release contract rejected: " + str(error), file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.CalledProcessError):
        print("Release contract rejected: required Git, configuration or evidence is missing or malformed",
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
