"""R10C3.6: alternate runtime adoption decision, not production clearance.

Reconcile raw image evidence against every historical blocker. A successful
evidence-processing exit is distinct from the report's eligibility decision.
"""
from __future__ import annotations

import argparse
import json
import os
from datetime import date
from pathlib import Path
import re
import sys

from release_security import (BASELINE_REVISION, baseline_findings, normalized,
                              read_json, require, sha256, SecurityContractError)
from release_vendor_probe import (build_report, parse_apk_installed, reconcile_scan,
                                  upstream_at_least, REVISION, SHA)

REVIEW = "docs/recovery/R10C36_wolfi_runtime_review.json"
MODES = {"minimum_upstream", "verified_exact_vendor_version", "absence_required",
         "hold_no_verified_fixed_package", "hold_unverified_vendor_patch"}
ORIGINS = {"ncurses": "ncurses", "sqlite3": "sqlite", "glibc": "glibc",
           "acl": "acl", "util-linux": "util-linux", "systemd": "systemd",
           "dpkg": "dpkg", "perl": "perl"}
VERSION = re.compile(r"[0-9]+(?:\.[0-9]+){2}")
APK_VERSION = re.compile(r"[A-Za-z0-9_.+~-]+")
SEED_ADVISORIES = {
    "CVE-2025-47273": ("78.1.1", "https://github.com/advisories/GHSA-5rjg-fvgr-3xxf"),
    "CVE-2026-59890": ("83.0.0", "https://github.com/advisories/GHSA-h35f-9h28-mq5c"),
    "GHSA-xmj3-9gf7-h52w": ("84.1.0", "https://github.com/advisories/GHSA-xmj3-9gf7-h52w"),
}


def version_tuple(value):
    require(isinstance(value, str) and VERSION.fullmatch(value), "Invalid reviewed upstream version")
    return tuple(map(int, value.split(".")))


def component_matches(origin, historical):
    # A versioned glibc train (or new perl train) is not absence.
    name = ORIGINS[historical]
    return origin == name or origin.startswith(name + "-")


def historical_assessments(review, baseline, installed, findings):
    require(review["schema"] == "geophysics-os/wolfi-runtime-review/v1"
            and review["comparison_source_revision"] == BASELINE_REVISION
            and date.fromisoformat(review["reviewed_on"]).isoformat() == review["reviewed_on"]
            and REVISION.fullmatch(review["evidence_source_revision"]), "Invalid alternate-runtime review")
    expected = {f["id"]: f["source_package"] for f in baseline["blocking_findings"]}
    entries = review["advisories"]
    require(len(expected) == 17 and isinstance(entries, list) and len(entries) == len(expected)
            and {a["id"]: a["historical_source"] for a in entries} == expected,
            "Alternate-runtime review must cover exactly all historical advisories")
    results = []
    for entry in entries:
        advisory, source, mode = entry["id"], entry["historical_source"], entry["assessment"]
        minimum, exact = entry["minimum_upstream"], entry["reviewed_vendor_versions"]
        require(source in ORIGINS and mode in MODES and isinstance(exact, list)
                and entry["reference"] == "https://security-tracker.debian.org/tracker/" + advisory
                and isinstance(entry["notes"], str) and bool(entry["notes"]),
                "Invalid historical review entry")
        require((mode == "minimum_upstream") == (minimum is not None)
                and (mode == "verified_exact_vendor_version") == bool(exact)
                and all(isinstance(v, str) and APK_VERSION.fullmatch(v) for v in exact)
                and len(exact) == len(set(exact)), "Invalid reviewed version predicate")
        members = {k: {"version": v, "origin": o} for k, (v, o) in sorted(installed.items())
                   if component_matches(o, source)}
        still_reported = any(f["id"] == advisory for f in findings)
        if still_reported:
            status = "blocked_historical_recurrence"
        elif mode == "minimum_upstream":
            floor = version_tuple(minimum)
            status = ("fixed_upstream_version_verified" if members and all(
                upstream_at_least(p["version"], floor) for p in members.values())
                else "blocked_missing_or_below_minimum")
        elif mode == "verified_exact_vendor_version":
            status = ("exact_vendor_fix_verified" if members and all(
                p["version"] in exact for p in members.values()) else "blocked_unreviewed_vendor_version")
        elif mode == "absence_required":
            status = "source_origin_absent" if not members else "blocked_unreviewed_source_present"
        else:
            # A newer revision alone does not prove an unverified fix.
            status = "blocked_" + mode.removeprefix("hold_")
        results.append({**entry, "installed_members": members, "still_reported": still_reported,
                        "result": status})
    return results


def seed_assessment(seed, report, review, installed):
    require(seed["source_revision"] == report["source_revision"]
            and seed["probe_image_id"] == report["probe_image_id"]
            and seed["security_clearance"] is False, "Seed evidence identity differs")
    wheels = seed["wheels"]
    require(isinstance(wheels, list) and len(wheels) == 1, "Unreviewed seed wheel composition")
    wheel = wheels[0]
    apk_seed = installed.get("py3-pip-wheel")
    require(apk_seed is not None and apk_seed[1] == "py3-pip"
            and re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+-r[0-9]+", apk_seed[0]),
            "Missing or invalid signed installer seed package")
    require(wheel["name"] == "pip-" + apk_seed[0].rsplit("-r", 1)[0] + "-py3-none-any.whl"
            and SHA.fullmatch(wheel["sha256"]) and type(wheel["size_bytes"]) is int
            and wheel["size_bytes"] > 0, "Invalid seed metadata")
    manifest = {}
    for line in wheel["vendor_manifest"].splitlines():
        if not line.strip():
            continue
        match = re.fullmatch(r"\s*([A-Za-z0-9_.+-]+)==([A-Za-z0-9_.+~-]+)\s*", line)
        require(match, "Malformed vendored manifest entry")
        name, version = normalized(match[1]), match[2]
        require(name not in manifest, "Duplicate vendored dependency")
        manifest[name] = version
    bom = {}
    root_count = 0
    for component in wheel["vendor_bom"]["components"]:
        name, version = normalized(component["name"]), component.get("version")
        if name == "pip" and version is None:
            root_count += 1
            continue
        require(isinstance(version, str) and APK_VERSION.fullmatch(version) and name not in bom,
                "Malformed or duplicate seed BOM entry")
        bom[name] = version
    require(root_count == 1 and manifest == bom and bool(manifest)
            and "setuptools" in manifest, "Seed manifest and BOM do not reconcile")
    version = version_tuple(manifest["setuptools"])
    advisory_rows = []
    for advisory, (fixed, reference) in SEED_ADVISORIES.items():
        advisory_rows.append({"id": advisory, "declared_setuptools_version": manifest["setuptools"],
                              "upstream_fixed_minimum": fixed, "reference": reference,
                              "metadata_below_upstream_minimum": version < version_tuple(fixed)})
    # Metadata is not proof of the exact vulnerable code in a vendored subset.
    # The vendor record for CVE-2025-47273 is pending-upstream-fix; regardless
    # of future versions, installers must not be incorporated into the worker.
    return {"wheel": wheel["name"], "sha256": wheel["sha256"], "vendored_dependencies": manifest,
            "manifest_bom_equal": True, "targeted_advisories": advisory_rows,
            "vendor_advisory": review["vendor_sources"]["pip_advisories"],
            "runtime_installer_absence_required": True, "seed_security_cleared": False}


def build_eligibility(evidence, revision, root, *, historical_replay=False):
    probe = build_report(evidence, revision, root, require_seed_inventory=True)
    archived = read_json(evidence / "vendor-probe-disposition.json")
    # Historical artifacts are replayed with a new review policy and may be
    # from older workflow source. Never ignore changes to image/evidence data.
    require({k: v for k, v in archived.items() if k != "source_sha256"} ==
            {k: v for k, v in probe.items() if k != "source_sha256"},
            "Archived probe disposition differs from independently recomputed evidence")
    source_equal = archived["source_sha256"] == probe["source_sha256"]
    require(source_equal or historical_replay, "Current probe source checksums differ")
    installed = parse_apk_installed((evidence / "probe-apk-installed.txt").read_text())
    _, findings = reconcile_scan(read_json(evidence / "probe-vulnerabilities.json"),
                                 probe["probe_image_id"], installed)
    review = read_json(root / REVIEW)
    historical = historical_assessments(review, baseline_findings(root), installed, findings)
    seed = seed_assessment(read_json(evidence / "probe-seed-inventory.json"), probe, review, installed)
    holds = [a for a in historical if a["result"].startswith("blocked_")]
    package_gate = probe["three_target_versions_passed"] and not probe["raw_scan_blocked"] and not holds
    return {"schema": "geophysics-os/wolfi-runtime-eligibility/v1",
            "source_revision": revision, "probe_image_id": probe["probe_image_id"],
            "raw_probe_status": probe["status"], "raw_probe_severity_counts": probe["severity_counts"],
            "probe_disposition_sha256": sha256(evidence / "vendor-probe-disposition.json"),
            "probe_evidence_sha256": probe["evidence_sha256"],
            "review_policy_sha256": sha256(root / REVIEW),
            "review_source_sha256": {name: sha256(root / name) for name in
                (REVIEW, "scripts/release_runtime_eligibility.py",
                 "scripts/tests/test_release_runtime_eligibility.py",
                 ".github/workflows/r10c35-vendor-probe.yml")},
            "probe_source_matches_current_checkout": source_equal,
            "historical_replay": historical_replay,
            "historical_vendor_assessments": historical,
            "historical_hold_count": len(holds),
            "historical_holds": [a["id"] for a in holds],
            "package_historical_gate_clear": package_gate,
            "installer_seed": seed,
            "ready_to_design_full_worker_candidate": package_gate,
            "full_worker_qualification_required": True,
            "worker_migration_eligible": False, "security_candidate_clear": False,
            "external_staging_authorized": False, "deployment_authorized": False,
            "risk_exceptions_applied": 0,
            "status": "ready_for_full_worker_qualification" if package_gate else "blocked_vendor_review"}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--historical-replay", action="store_true")
    parser.add_argument("--require-package-clearance", action="store_true")
    args = parser.parse_args(argv)
    try:
        report = build_eligibility(args.evidence, args.revision, args.root,
                                   historical_replay=args.historical_replay)
        output = args.evidence / "runtime-eligibility.json"
        output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps({k: report[k] for k in ("status", "historical_holds",
              "package_historical_gate_clear", "worker_migration_eligible", "deployment_authorized")}, indent=2))
        if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
            with open(summary, "a", encoding="utf-8") as stream:
                stream.write("\n## R10C3.6 full historical vendor review\n")
                stream.write(f"Package eligibility: **{report['status']}**. ")
                stream.write("Historical holds: " + (", ".join(report["historical_holds"]) or "none") + ".\n\n")
                stream.write("Installer seed remains build-only; no worker migration, external staging or deployment authorized.\n")
        return int(args.require_package_clearance and not report["package_historical_gate_clear"])
    except SecurityContractError as error:
        print(f"Runtime eligibility rejected: {error}", file=sys.stderr)
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        print("Runtime eligibility rejected: malformed or incomplete evidence", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
