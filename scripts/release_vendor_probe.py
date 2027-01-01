"""R10C3.5 public Wolfi package prequalification, never a release gate."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys

from release_security import baseline_findings, read_json, sha256, require, SecurityContractError

# Debian and upstream advisories independently identify these upstream fixes.
# Require util-linux 2.42.4 conservatively: Ubuntu vendor notes distinguish
# the incomplete earlier fix on the legacy bind-source path.
# This test applies only to the official signed Wolfi package transaction,
# not arbitrary version strings in another distribution.
TARGETS = {
    "CVE-2026-159452": ("sqlite-libs", "sqlite", (3, 55, 0)),
    "CVE-2026-54369": ("libacl1", "acl", (2, 4, 0)),
    "CVE-2026-78410": ("libmount", "util-linux", (2, 42, 4)),
}
SEVERITIES = ("UNKNOWN", "LOW", "MEDIUM", "HIGH", "CRITICAL")
BASE = re.compile(r"cgr\.dev/chainguard/wolfi-base@sha256:[0-9a-f]{64}")
IMAGE = re.compile(r"sha256:[0-9a-f]{64}")
PACKAGE = re.compile(r"[A-Za-z0-9_.+-]+")
SHA = re.compile(r"[0-9a-f]{64}")
REVISION = re.compile(r"[0-9a-f]{40}")
VERSION = re.compile(r"[A-Za-z0-9_.+~-]+")
UPSTREAM = re.compile(r"(\d+)\.(\d+)\.(\d+)(?:-r\d+)?")
PUBLIC_WOLFI_REPOSITORY = "https://apk.cgr.dev/chainguard"
PROBE_FILES = (
    "base-image-digest.txt", "base-apk-installed.txt", "probe-image-inspect.json",
    "probe-apk-installed.txt", "probe-os-release.txt", "probe-repositories.txt", "probe-python.json",
    "probe-image-archive.sha256", "probe-vulnerabilities.json",
)


def parse_apk_installed(text):
    """Read the APK database directly, including every package's origin."""
    packages = {}
    for block in re.split(r"\n\s*\n", text.strip()):
        fields = {}
        for line in block.splitlines():
            if line[:2] in {"P:", "V:", "o:"}:
                key, val = line[:1], line[2:]
                require(key not in fields, "Duplicate APK inventory field")
                fields[key] = val
        require(set(fields) == {"P", "V", "o"}, "Incomplete APK package metadata")
        name, version, origin = fields["P"], fields["V"], fields["o"]
        require(PACKAGE.fullmatch(name) and PACKAGE.fullmatch(origin)
                and VERSION.fullmatch(version) and name not in packages, "Invalid or duplicate APK package")
        packages[name] = (version, origin)
    require(bool(packages), "Empty APK inventory")
    return packages


def upstream_at_least(version, minimum):
    match = UPSTREAM.fullmatch(version)
    # Do not treat an RC, git snapshot or local suffix as a fixed upstream release.
    return bool(match and tuple(map(int, match.groups())) >= minimum)


def reconcile_scan(raw, image_id, installed):
    meta = raw["Metadata"]
    require(meta["ImageID"] == image_id and meta["OS"]["Family"] == "wolfi",
            "Scan image or distribution identity differs")
    scanned = {}
    findings = []
    counts = dict.fromkeys(SEVERITIES, 0)
    for group in raw["Results"]:
        kind, typ = group["Class"], group["Type"]
        require((kind, typ) in {("os-pkgs", "wolfi"), ("lang-pkgs", "python-pkg")},
                "Unexpected scan package class")
        group_packages = {}
        for p in group.get("Packages") or []:
            name = p["Name"]
            version = p["Version"] + ("-" + p["Release"] if p.get("Release") else "")
            require(bool(PACKAGE.fullmatch(name) and VERSION.fullmatch(version)) and name not in group_packages,
                    "Invalid or duplicate scan package")
            group_packages[name] = version
            if kind == "os-pkgs":
                require(name not in scanned, "Duplicate OS scan package")
                origin = p.get("SrcName")
                require(isinstance(origin, str) and p.get("SrcVersion") == version,
                        "Scanner APK source metadata missing or inconsistent")
                scanned[name] = (version, origin)
        require(bool(group_packages), "Empty scan inventory group")
        for f in group.get("Vulnerabilities") or []:
            name, version, severity = f["PkgName"], f["InstalledVersion"], f["Severity"]
            require(group_packages.get(name) == version and severity in SEVERITIES and bool(f["VulnerabilityID"]),
                    "Scan finding does not match complete package inventory")
            counts[severity] += 1
            findings.append({"id": f["VulnerabilityID"], "package": name, "severity": severity,
                             "version": version, "class": kind})
    require(scanned == installed, "Full OS scan differs from independent APK metadata")
    return counts, findings


def assess_targets(installed, findings):
    results = []
    for advisory, (binary, origin, minimum) in TARGETS.items():
        require(binary in installed and installed[binary][1] == origin,
                "Required target library missing or origin differs")
        members = {k: v for k, (v, o) in installed.items() if o == origin}
        fixed = all(upstream_at_least(v, minimum) for v in members.values())
        reported = any(f["id"] == advisory for f in findings)
        results.append({"id": advisory, "origin": origin, "minimum_upstream_version": ".".join(map(str, minimum)),
                        "installed_packages": members, "upstream_fixed_versions_verified": fixed,
                        "still_reported": reported, "target_passed": fixed and not reported})
    return results


def validate_repositories(text):
    # The current public Wolfi base uses this documented unauthenticated
    # endpoint. Reject alternate/mixed repositories rather than trust hosts
    # by substring or silently rewrite the base's configuration.
    repositories = [line.strip().rstrip("/") for line in text.splitlines()
                    if line.strip() and not line.lstrip().startswith("#")]
    require(repositories == [PUBLIC_WOLFI_REPOSITORY], "Unexpected probe package repository")
    return repositories


def build_report(evidence, revision, root, *, require_seed_inventory=False):
    require(REVISION.fullmatch(revision), "Invalid source revision")
    base = (evidence / "base-image-digest.txt").read_text().strip()
    archive = (evidence / "probe-image-archive.sha256").read_text().strip()
    require(BASE.fullmatch(base) and SHA.fullmatch(archive), "Invalid public base or archive digest")
    images = read_json(evidence / "probe-image-inspect.json")
    require(isinstance(images, list) and len(images) == 1, "Invalid probe image list")
    image = images[0]
    require(IMAGE.fullmatch(image["Id"]) and image["Os"] == "linux" and image["Architecture"] == "amd64",
            "Invalid probe image platform")
    labels = image["Config"]["Labels"]
    require(labels["org.opencontainers.image.revision"] == revision
            and labels["org.opencontainers.image.base.name"] == base
            and labels["org.geophos.runtime.profile"] == "wolfi-vendor-probe", "Probe image identity differs")
    os_lines = (evidence / "probe-os-release.txt").read_text().splitlines()
    require(any(line in ('ID=wolfi', 'ID="wolfi"') for line in os_lines), "Probe OS is not Wolfi")
    repositories = validate_repositories((evidence / "probe-repositories.txt").read_text())
    base_repositories = evidence / "base-probe-repositories.txt"
    if base_repositories.exists() or require_seed_inventory:
        require(validate_repositories(base_repositories.read_text()) == repositories, "Base repository configuration differs")
    initial = parse_apk_installed((evidence / "base-apk-installed.txt").read_text())
    installed = parse_apk_installed((evidence / "probe-apk-installed.txt").read_text())
    require(initial.keys() <= installed.keys(), "Base package removed from probe")
    require("python-3.12-base" in installed and installed["python-3.12-base"][1] == "python-3.12",
            "Required Python vendor package not installed")
    py = read_json(evidence / "probe-python.json")
    require(len(py["python"]) == 3 and py["python"][:2] == [3, 12]
            and all(type(v) is int and v >= 0 for v in py["python"])
            and isinstance(py["openssl"], str) and bool(py["openssl"]), "Wrong probe Python runtime")
    require(upstream_at_least(py["sqlite"], TARGETS["CVE-2026-159452"][2]),
            "Python is linked to a SQLite version below the reviewed fix")
    counts, findings = reconcile_scan(read_json(evidence / "probe-vulnerabilities.json"), image["Id"], installed)
    targets = assess_targets(installed, findings)
    previous = {f["id"] for f in baseline_findings(root)["blocking_findings"]}
    historical = sorted({f["id"] for f in findings if f["id"] in previous})
    # Wolfi's Python package currently depends on a seed-wheel package. Record
    # this explicitly; this is not an approved final worker composition.
    installer_packages = sorted(k for k in installed if re.search(r"(^|[-0-9])(?:pip|setuptools|wheel)(?:-|$)", k))
    seed_file = evidence / "probe-seed-inventory.json"
    seed_inventory = None
    if seed_file.exists() or require_seed_inventory:
        seed_inventory = read_json(seed_file)
        require(seed_inventory["schema"] == "geophysics-os/probe-seed-wheel/v1"
                and seed_inventory["source_revision"] == revision
                and seed_inventory["probe_image_id"] == image["Id"]
                and seed_inventory["security_clearance"] is False,
                "Seed wheel evidence identity or clearance differs")
        wheels = seed_inventory["wheels"]
        require(isinstance(wheels, list) and bool(wheels)
                and all(isinstance(w, dict) and SHA.fullmatch(w["sha256"])
                        and type(w["size_bytes"]) is int and w["size_bytes"] > 0
                        and w["name"].endswith(".whl") for w in wheels)
                and len({w["name"] for w in wheels}) == len(wheels),
                "Malformed seed wheel inventory")
        require(any(w["name"].startswith("pip-") and w["vendor_manifest"]
                    and w["vendor_bom"] for w in wheels), "Missing pip vendor metadata")
    evidence_files = PROBE_FILES + tuple(f for f in
        ("base-probe-repositories.txt", "probe-seed-inventory.json") if (evidence / f).exists())
    target_pass = all(t["target_passed"] for t in targets)
    scan_blocked = bool(counts["CRITICAL"] or counts["HIGH"] or counts["UNKNOWN"] or historical)
    return {
        "schema": "geophysics-os/public-vendor-probe/v1", "source_revision": revision,
        "base_digest": base, "probe_image_id": image["Id"], "archive_sha256": archive,
        "evidence_sha256": {f: sha256(evidence / f) for f in evidence_files},
        "source_sha256": {f: sha256(root / f) for f in (
            ".github/workflows/r10c35-vendor-probe.yml", "deploy/vendor-probe/Dockerfile",
            "scripts/release_vendor_probe.py", "scripts/tests/test_release_vendor_probe.py",
            "scripts/release_security.py", "docs/recovery/R10C31_security_baseline.json",
            "scripts/release_probe_seed_inventory.py",
        )},
        "base_package_count": len(initial), "probe_package_count": len(installed),
        "base_packages_removed": 0, "python_linkage": py,
        "package_repositories": repositories,
        "base_repository_verified": base_repositories.exists(),
        "seed_inventory_collected": seed_inventory is not None,
        "targets": targets, "three_target_versions_passed": target_pass,
        "severity_counts": counts, "historical_advisories_reported": historical,
        "raw_scan_blocked": scan_blocked, "installer_related_os_packages": installer_packages,
        "installer_seed_requires_resolution": bool(installer_packages),
        "status": "three_target_probe_passed" if target_pass and not scan_blocked else "blocked",
        "complete_historical_vendor_review": False, "application_runtime_qualified": False,
        "security_candidate_clear": False, "deployment_authorized": False,
        "external_staging_authorized": False, "risk_exceptions_applied": 0,
    }


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("evidence", type=Path)
    p.add_argument("--revision", required=True)
    p.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    p.add_argument("--require-seed-inventory", action="store_true",
                   help="Require new probe evidence; omit only when replaying historical artifacts")
    a = p.parse_args(argv)
    try:
        report = build_report(a.evidence, a.revision, a.root, require_seed_inventory=a.require_seed_inventory)
        (a.evidence / "vendor-probe-disposition.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
        print(json.dumps(report, indent=2))
        # Availability and scan blockers fail this isolated job, never canonical CI.
        return 0 if report["status"] == "three_target_probe_passed" else 1
    except SecurityContractError as e:
        print(f"Public vendor probe rejected: {e}", file=sys.stderr)
        return 1
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        print("Public vendor probe rejected: malformed or incomplete evidence", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
