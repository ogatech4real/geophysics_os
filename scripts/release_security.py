"""R10C3.2: reconcile a complete scan with the installed packages and release evidence.

This tool cannot waive findings, publish an image, authorize staging or deploy.
The old baseline is a comparison snapshot, not an allowlist.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import re
import sys
from pathlib import Path

# Re-use exactly the scanner summary used by the canonical release workflow.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "workers/python"))
from image_security_report import summarize  # noqa: E402

DIGEST = re.compile(r"[0-9a-f]{64}")
IMAGE = re.compile(r"sha256:[0-9a-f]{64}")
REVISION = re.compile(r"[0-9a-f]{40}")
BASELINE_REVISION = "2f8543928950b5a8f91d61b299b9475477672b11"
BASELINE_FILE = "docs/recovery/R10C31_security_baseline.json"
BASELINE_CANONICAL_SHA = "699b7c44dbd6681c1709ed4cffa4f89e5b1fd0205af3b14ed5b7bf269c53137f"
BASELINE_ARTIFACT_SHA = "31be2c1598f40f7edadf26f1fc79297139539b365e3895dab7e5b669eae2fd99"
RUNTIME_PROFILE = "ubuntu24-candidate"
BASE_REPOSITORY = re.compile(r"(?:docker\.io/(?:library/)?)?ubuntu@sha256:[0-9a-f]{64}")
# Documented vendor unresolved status; not a severity waiver. Removal requires
# reviewed vendor fix/not-affected evidence and an independently rerun gate.
VENDOR_HOLDS = (
    {"id": "CVE-2026-78410", "source_package": "util-linux",
     "vendor_tracker": "https://ubuntu.com/security/CVE-2026-78410",
     "reason": "Ubuntu 24.04 vendor status ignored, not demonstrated fixed"},
)
AUDIT_LEVELS = ("info", "low", "moderate", "high", "critical")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def normalized(name):
    require(isinstance(name, str) and bool(re.fullmatch(r"[A-Za-z0-9_.+-]+", name)), "Invalid package name")
    return re.sub(r"[-_.]+", "-", name).lower()


def package_map(lines, separator, key=lambda name: name):
    result = {}
    for line in lines:
        if not line.strip() or line.startswith("#"):
            continue
        name, sep, version = line.partition(separator)
        require(sep and name and version and not any(c.isspace() for c in name+version),
                "Malformed package inventory")
        name = key(name)
        require(name not in result, "Duplicate package inventory entry")
        result[name] = version
    require(bool(result), "Empty package inventory")
    return result


def debian_version(package):
    """Trivy separates epoch, upstream version and Debian revision."""
    version = package["Version"]
    epoch = package.get("Epoch") or 0
    release = package.get("Release")
    require(type(epoch) is int and epoch >= 0 and isinstance(version, str) and bool(version),
            "Invalid Debian package version")
    return (f"{epoch}:" if epoch else "") + version + (f"-{release}" if release else "")


def reconcile_inventory(raw, base, installed, frozen, locked, os_family="debian"):
    """Do not equate a short list of findings with complete scan coverage."""
    os_pkgs, python_pkgs = {}, {}
    source_pkgs = {}
    for group in raw["Results"]:
        kind, typ = group.get("Class"), group.get("Type")
        require((kind, typ) in {("os-pkgs", os_family), ("lang-pkgs", "python-pkg")},
                "Unreviewed scanner inventory class")
        packages = group.get("Packages") or []
        require(bool(packages), "Empty scanner package group")
        target = os_pkgs if kind == "os-pkgs" else python_pkgs
        group_packages = {}
        for p in packages:
            name = p["Name"] if kind == "os-pkgs" else normalized(p["Name"])
            version = debian_version(p) if kind == "os-pkgs" else p["Version"]
            require(bool(name and version) and name not in group_packages, "Invalid or duplicate scanned package")
            require(name not in target or target[name] == version, "Contradictory scanned package versions")
            target[name] = group_packages[name] = version
            if kind == "os-pkgs":
                source_pkgs[name] = p.get("SrcName") or name
        for finding in group.get("Vulnerabilities") or []:
            name = finding["PkgName"] if kind == "os-pkgs" else normalized(finding["PkgName"])
            require(group_packages.get(name) == finding["InstalledVersion"] and bool(finding["VulnerabilityID"]),
                    "Finding does not match scanned installed package")
    require(os_pkgs == installed, "OS scan inventory differs from dpkg installed inventory")
    require(base.keys() <= installed.keys(), "An installed base OS package was removed")
    require(all(frozen.get(k) == v for k, v in locked.items()), "Worker runtime differs from exact Python pins")
    require(python_pkgs == frozen,
            "Python scan inventory differs from complete installed runtime (including packaging tools)")
    return source_pkgs, {"base_os_packages": len(base), "worker_os_packages": len(installed),
                         "python_runtime_packages": len(frozen), "scanned_python_packages": len(python_pkgs),
                         "changed_os_packages": [{"package": k, "before": base.get(k), "after": v}
                                                 for k, v in sorted(installed.items()) if base.get(k) != v],
                         "removed_base_os_packages": 0}


def audit_counts(audit):
    require(audit.get("auditReportVersion") == 2 and isinstance(audit.get("vulnerabilities"), dict)
            and not audit.get("error"), "Invalid npm audit report")
    counts = audit["metadata"]["vulnerabilities"]
    require(set(counts) == set(AUDIT_LEVELS) | {"total"}
            and all(type(n) is int and n >= 0 for n in counts.values())
            and counts["total"] == sum(counts[k] for k in AUDIT_LEVELS),
            "Invalid npm audit severity counts")
    observed = dict.fromkeys(AUDIT_LEVELS, 0)
    for finding in audit["vulnerabilities"].values():
        severity = finding.get("severity")
        require(severity in observed, "Unknown npm audit severity")
        observed[severity] += 1
    require(observed == {k: counts[k] for k in AUDIT_LEVELS}, "npm audit summary disagrees with findings")
    # Existing low-or-higher command gate remains; R10C3 retains even info findings.
    return counts


def finding_key(f):
    return f["class"], f["package"], f["id"]


def baseline_findings(root):
    b = read_json(root / BASELINE_FILE)
    require(b["schema"] == "geophysics-os/security-baseline/v1"
            and b["source_revision"] == BASELINE_REVISION and b["ci_run_id"] == "53190706595"
            and b["artifact_id"] == 18421844969 and b["artifact_sha256"] == BASELINE_ARTIFACT_SHA
            and IMAGE.fullmatch(b["worker_image_id"]), "Incorrect R10C3.1 security comparison baseline")
    canonical = (json.dumps(b, indent=2, sort_keys=True) + "\n").encode("utf-8")
    require(hashlib.sha256(canonical).hexdigest() == BASELINE_CANONICAL_SHA, "Historical baseline content changed")
    findings = b["blocking_findings"]
    require(len(findings) == 54 and len({finding_key(f) for f in findings}) == 54
            and len({f["id"] for f in findings}) == 17
            and all(f["severity"] == "HIGH" and f["class"] == "os-pkgs" and f["fixed"] is None
                    for f in findings), "Invalid R10C3.1 comparison inventory")
    return b


def validate_runtime(evidence, revision, image):
    """Cross-check the exact built and executed runtime; reject profile substitution."""
    require(image["Config"]["Labels"]["org.geophos.runtime.profile"] == RUNTIME_PROFILE,
            "Wrong hardened runtime profile")
    base = (evidence / "base-image-digest.txt").read_text().strip()
    require(BASE_REPOSITORY.fullmatch(base) and image["Config"]["Labels"]["org.opencontainers.image.base.name"] == base,
            "Unexpected hardened base repository or digest")
    runtime = read_json(evidence / "runtime-qualification.json")
    version = runtime["python"]
    require(isinstance(version, list) and len(version) == 3
            and all(type(n) is int and n >= 0 for n in version) and version[:2] == [3, 12],
            "Wrong Python runtime")
    expected = {
        "schema": "geophysics-os/runtime-qualification/v1", "source_revision": revision,
        "os_id": "ubuntu", "os_version": "24.04", "architecture": "x86_64",
        "python": version, "venv": "/opt/geophos-venv", "uid": 10001, "gid": 10001,
        "root_read_only": True, "tmpfs": True,
        "tmp_mount_flags": ["nodev", "noexec", "nosuid", "rw"],
        "tmp_writable": True, "tmp_capacity_bytes": 128 * 1024 * 1024, "cap_eff": 0, "cap_bnd": 0, "no_new_privs": 1, "seccomp": 2,
    }
    require(json.dumps(runtime, sort_keys=True) == json.dumps(expected, sort_keys=True),
            "Incomplete hardened runtime execution evidence")
    require(re.fullmatch(r"Ubuntu 24\.04(?:\.\d+)? LTS", (evidence / "worker-os.txt").read_text().strip()),
            "Worker OS record differs from candidate profile")
    return runtime


def vendor_holds(sources):
    # Binary names are a second check if the scanner lacks SrcName metadata.
    util_linux = {"util-linux", "bsdutils", "libmount1", "libblkid1",
                  "libuuid1", "mount", "libsmartcols1", "util-linux-extra"}
    holds = []
    for hold in VENDOR_HOLDS:
        packages = sorted(p for p, s in sources.items() if s == hold["source_package"]
                          or (hold["source_package"] == "util-linux" and p in util_linux))
        if packages:
            holds.append(dict(hold, installed_packages=packages))
    return holds


def prior_observations(raw, prior_ids):
    """Keep every historical blocker reported by the new vendor, even at lower severity."""
    return [
        {"class": group["Class"], "id": f["VulnerabilityID"], "package": f["PkgName"],
         "installed": f["InstalledVersion"], "fixed": f.get("FixedVersion") or None,
         "status": f.get("Status"), "severity": f["Severity"]}
        for group in raw["Results"] for f in group.get("Vulnerabilities") or []
        if f["VulnerabilityID"] in prior_ids
    ]


def build_disposition(root, evidence):
    preflight = read_json(evidence / "release-preflight.json")
    revision = preflight["source_revision"]
    require(REVISION.fullmatch(revision), "Invalid source revision")
    images = read_json(evidence / "worker-image-inspect.json")
    require(isinstance(images, list) and len(images) == 1 and IMAGE.fullmatch(images[0]["Id"]),
            "Invalid built image identity")
    image = images[0]
    require(image["Config"]["Labels"]["org.opencontainers.image.revision"] == revision,
            "Image label differs from preflight source")
    runtime = validate_runtime(evidence, revision, image)
    raw = read_json(evidence / "image-vulnerabilities.json")
    created = datetime.fromisoformat(raw["CreatedAt"].replace("Z", "+00:00"))
    require(created.tzinfo is not None, "Scanner timestamp lacks timezone")
    summary = summarize(raw, image, expected_family="ubuntu", expected_version="24.04")
    require(summary == read_json(evidence / "image-scan-summary.json"),
            "Scan summary differs from full raw scan")
    base = package_map((evidence / "base-os-packages.tsv").read_text().splitlines(), "\t")
    installed = package_map((evidence / "worker-os-packages.tsv").read_text().splitlines(), "\t")
    frozen = package_map((evidence / "runtime-dependencies.txt").read_text().splitlines(), "==", normalized)
    locked = package_map((root / "workers/python/requirements-runtime-py312.lock").read_text().splitlines(), "==", normalized)
    engine = package_map((root / "engine/kernel/python/requirements.txt").read_text().splitlines(), "==", normalized)
    require(all(locked.get(k) == v for k, v in engine.items()), "Engine and worker pins differ")
    require(frozen == {**locked, "pip": "25.0.1"}, "Python runtime differs from exact lock and packaging tool")
    sources, inventories = reconcile_inventory(raw, base, installed, frozen, locked, os_family="ubuntu")
    audit = audit_counts(read_json(evidence / "web-audit.json"))
    archive_sha = (evidence / "worker-image-archive.sha256").read_text().strip()
    require(DIGEST.fullmatch(archive_sha), "Missing scanned worker archive digest")
    baseline = baseline_findings(root)
    before = {finding_key(f): f for f in baseline["blocking_findings"]}
    prior_ids = {f["id"] for f in before.values()}
    observed = prior_observations(raw, prior_ids)
    holds = vendor_holds(sources)
    current = {}
    for finding in summary["blocking_findings"] + [f for f in observed if f["severity"] not in ("HIGH", "CRITICAL")]:
        key = finding_key(finding)
        require(key not in current, "Duplicate blocking finding")
        entry = dict(finding)
        entry["comparison"] = "persistent" if key in before else "newly_reported"
        entry["historical_advisory"] = finding["id"] in prior_ids
        entry["blocking_reason"] = ("historical_high_advisory" if finding["severity"] not in ("HIGH", "CRITICAL")
                                    else "high_or_critical")
        entry["disposition"] = "upgrade_and_rescan_required" if finding["fixed"] else "blocked_no_scanner_reported_fix"
        if finding["class"] == "os-pkgs":
            entry["source_package"] = sources[finding["package"]]
            if re.fullmatch(r"CVE-\d{4}-\d{4,}", finding["id"]):
                entry["vendor_tracker"] = "https://ubuntu.com/security/" + finding["id"]
        current[key] = entry

    clear = not current and not holds and audit["total"] == 0
    return {
        "schema": "geophysics-os/security-disposition/v2", "source_revision": revision,
        "worker_image_id": image["Id"], "worker_archive_sha256": archive_sha,
        "runtime_profile": RUNTIME_PROFILE, "runtime_qualification": runtime,
        "raw_scan_sha256": sha256(evidence / "image-vulnerabilities.json"),
        "scan_created_at": created.astimezone(timezone.utc).isoformat(),
        "web_audit_sha256": sha256(evidence / "web-audit.json"),
        "comparison_source_revision": baseline["source_revision"],
        "comparison_baseline_sha256": sha256(root / BASELINE_FILE),
        "os": summary["os"], "image_severity_counts": summary["severity_counts"],
        "image_severity_counts_by_class": summary["severity_counts_by_class"],
        "web_runtime_audit": audit, "inventory_reconciliation": inventories,
        "blocking_findings": [current[k] for k in sorted(current)],
        "blocking_unique_ids": len({f["id"] for f in current.values()}),
        "historical_advisories_not_reported": sorted(prior_ids - {f["id"] for f in observed}),
        "historical_advisory_observations": sorted(observed, key=finding_key),
        "vendor_holds": holds,
        "persistent_blocking_findings": len(current.keys() & before.keys()),
        "new_blocking_findings": len(current.keys() - before.keys()),
        "baseline_findings_not_reported": [before[k] for k in sorted(before.keys() - current.keys())],
        "findings_not_reported_are_not_proven_fixed": True,
        "security_candidate_clear": clear,
        "status": "technical_scan_gate_clear" if clear else "blocked",
        "risk_exceptions_applied": 0, "external_staging_authorized": False,
        "deployment_authorized": False,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--require-clearance", action="store_true")
    args = parser.parse_args(argv)
    try:
        disposition = build_disposition(args.root, args.evidence)
        (args.evidence / "security-disposition.json").write_text(json.dumps(disposition, indent=2, sort_keys=True)+"\n",
                                                                 encoding="utf-8")
        print(json.dumps({k: v for k, v in disposition.items() if k not in
                          ("blocking_findings", "baseline_findings_not_reported", "inventory_reconciliation", "historical_advisory_observations")}, indent=2))
        return 1 if args.require_clearance and not disposition["security_candidate_clear"] else 0
    except (ValueError, OSError, KeyError, TypeError, AttributeError):
        print("R10C3.2 security contract rejected: incomplete, malformed or inconsistent evidence", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
