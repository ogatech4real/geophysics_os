"""Release CI image-scanning evidence. No filtering or vulnerability overrides."""

from __future__ import annotations

import argparse
from collections import Counter
import json
import os
from pathlib import Path


SEVERITIES = ("UNKNOWN", "LOW", "MEDIUM", "HIGH", "CRITICAL")


def summarize(report: dict, image: dict, expected_debian_major: str = "13", *, expected_family: str = "debian", expected_version: str | None = None) -> dict:
    """Verify scan identity and coverage, then count all reported findings."""
    metadata = report.get("Metadata") or {}
    os_info = metadata.get("OS") or {}
    if not image.get("Id") or metadata.get("ImageID") != image["Id"]:
        raise ValueError("Scan image identity does not match built image")
    if image.get("Os") != "linux" or image.get("Architecture") != "amd64":
        raise ValueError("Unexpected release image platform")
    expected_version = expected_version or expected_debian_major
    name = str(os_info.get("Name", ""))
    if (expected_family not in {"debian", "ubuntu"} or os_info.get("Family") != expected_family
            or (name.split(".")[0] if expected_family == "debian" else name) != expected_version):
        raise ValueError("Unexpected scanned OS release")
    if not report.get("Results"):
        raise ValueError("Missing scan results")

    os_inventory = False
    python_packages = set()
    counts = dict.fromkeys(SEVERITIES, 0)
    by_class: dict[str, dict[str, int]] = {}
    blocking_findings = []
    for result in report["Results"]:
        kind = result.get("Class") or "unknown"
        packages = result.get("Packages") or []
        if kind == "os-pkgs" and result.get("Type") == expected_family and packages:
            os_inventory = True
        if kind == "lang-pkgs" and result.get("Type") == "python-pkg":
            python_packages.update(str(p.get("Name", "")).lower() for p in packages)

        group = by_class.setdefault(kind, dict.fromkeys(SEVERITIES, 0))
        for finding in result.get("Vulnerabilities") or []:
            severity = finding.get("Severity")
            if severity not in SEVERITIES:
                raise ValueError("Unrecognized scanner severity")
            counts[severity] += 1
            group[severity] += 1
            if severity in ("HIGH", "CRITICAL"):
                blocking_findings.append({
                    "id": finding.get("VulnerabilityID"),
                    "package": finding.get("PkgName"),
                    "installed": finding.get("InstalledVersion"),
                    "fixed": finding.get("FixedVersion") or None,
                    "status": finding.get("Status"),
                    "severity": severity,
                    "class": kind,
                })
    if not os_inventory or not {"numpy", "scipy", "pydantic"}.issubset(python_packages):
        raise ValueError("Incomplete OS or Python runtime inventory")

    blocking_findings.sort(
        key=lambda v: (v["severity"] != "CRITICAL", str(v["package"]), str(v["id"]))
    )
    return {
        "image_id": image["Id"],
        "platform": image["Os"] + "/" + image["Architecture"],
        "os": os_info,
        "severity_counts": counts,
        "severity_counts_by_class": by_class,
        "blocking_unique_ids": len({v["id"] for v in blocking_findings}),
        "blocking_findings_with_reported_fix": sum(bool(v["fixed"]) for v in blocking_findings),
        "blocking_findings_without_reported_fix": sum(not v["fixed"] for v in blocking_findings),
        "blocking_findings_by_package": dict(
            Counter(str(v["package"]) for v in blocking_findings).most_common()
        ),
        "blocking_findings": blocking_findings,
        "public_release_blocked": bool(blocking_findings),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--expected-debian-major", default="13")
    parser.add_argument("--expected-family", choices=("debian", "ubuntu"), default="debian")
    parser.add_argument("--expected-version")
    parser.add_argument("--require-clearance", action="store_true")
    args = parser.parse_args(argv)
    report = json.loads((args.evidence / "image-vulnerabilities.json").read_text())
    image = json.loads((args.evidence / "worker-image-inspect.json").read_text())[0]
    summary = summarize(report, image, args.expected_debian_major, expected_family=args.expected_family, expected_version=args.expected_version)
    (args.evidence / "image-scan-summary.json").write_text(
        json.dumps(summary, indent=2) + "\n"
    )
    overview = {k: v for k, v in summary.items() if k != "blocking_findings"}
    print(json.dumps(overview, indent=2))
    if path := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(path, "a") as stream:
            stream.write("## Worker image vulnerability review\n")
            stream.write("```json\n" + json.dumps(overview, indent=2) + "\n```\n")
            stream.write(
                "Review the full artifact. Candidate CI records findings; "
                "HIGH/CRITICAL findings block public version tags and external staging.\n"
            )
    return 1 if args.require_clearance and summary["public_release_blocked"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
