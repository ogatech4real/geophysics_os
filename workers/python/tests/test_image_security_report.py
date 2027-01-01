"""Verify complete scan evidence and unchanged release security policy."""

import copy
import json

import pytest

from image_security_report import main, summarize


@pytest.fixture
def image():
    return {"Id": "sha256:fixture", "Os": "linux", "Architecture": "amd64"}


@pytest.fixture
def report(image):
    return {
        "Metadata": {
            "ImageID": image["Id"],
            "OS": {"Family": "debian", "Name": "13.8"},
        },
        "Results": [
            {
                "Class": "os-pkgs", "Type": "debian",
                "Packages": [{"Name": "libsqlite3-0"}],
                "Vulnerabilities": [],
            },
            {
                "Class": "lang-pkgs", "Type": "python-pkg",
                "Packages": [{"Name": p} for p in ["numpy", "scipy", "pydantic"]],
            },
        ],
    }


def test_complete_clean_scan(report, image):
    summary = summarize(report, image)
    assert not summary["public_release_blocked"]
    assert sum(summary["severity_counts"].values()) == 0


def test_retains_all_high_critical_findings_and_counts_unique_ids(report, image):
    report["Results"][0]["Vulnerabilities"] = [
        {"VulnerabilityID": "CVE-A", "PkgName": "lib-a", "Severity": "HIGH"},
        {"VulnerabilityID": "CVE-A", "PkgName": "lib-b", "Severity": "HIGH"},
        {"VulnerabilityID": "CVE-B", "PkgName": "lib-c", "Severity": "CRITICAL",
         "FixedVersion": "2.0"},
    ]
    report["Results"][1]["Vulnerabilities"] = [
        {"VulnerabilityID": "CVE-C", "PkgName": "pydantic", "Severity": "MEDIUM"},
    ]
    summary = summarize(report, image)
    assert summary["public_release_blocked"]
    assert summary["severity_counts"]["HIGH"] == 2
    assert summary["severity_counts"]["CRITICAL"] == 1
    assert summary["severity_counts"]["MEDIUM"] == 1
    assert summary["blocking_unique_ids"] == 2
    assert summary["blocking_findings_with_reported_fix"] == 1
    assert summary["blocking_findings_without_reported_fix"] == 2
    assert len(summary["blocking_findings"]) == 3
    assert summary["severity_counts_by_class"]["lang-pkgs"]["MEDIUM"] == 1


@pytest.mark.parametrize("variant", ["wrong_image", "wrong_arch", "old_os",
                                     "missing_os_packages", "missing_python",
                                     "wrong_severity"])
def test_fail_closed_on_incomplete_or_wrong_scan(report, image, variant):
    report = copy.deepcopy(report)
    image = copy.deepcopy(image)
    if variant == "wrong_image":
        report["Metadata"]["ImageID"] = "sha256:different"
    elif variant == "wrong_arch":
        image["Architecture"] = "arm64"
    elif variant == "old_os":
        report["Metadata"]["OS"]["Name"] = "12.15"
    elif variant == "missing_os_packages":
        report["Results"][0]["Packages"] = []
    elif variant == "missing_python":
        report["Results"][1]["Packages"] = [{"Name": "numpy"}]
    else:
        report["Results"][0]["Vulnerabilities"] = [{"Severity": "UNRECOGNIZED"}]
    with pytest.raises(ValueError):
        summarize(report, image)


def test_candidate_and_public_release_gate_are_distinct(report, image, tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    report["Results"][0]["Vulnerabilities"] = [
        {"VulnerabilityID": "CVE-A", "PkgName": "lib-a", "Severity": "HIGH"},
    ]
    (tmp_path / "image-vulnerabilities.json").write_text(json.dumps(report))
    (tmp_path / "worker-image-inspect.json").write_text(json.dumps([image]))
    assert main([str(tmp_path)]) == 0
    assert main([str(tmp_path), "--require-clearance"]) == 1
    summary = json.loads((tmp_path / "image-scan-summary.json").read_text())
    assert summary["public_release_blocked"]


def test_ubuntu_candidate_requires_exact_vendor_release(report, image):
    report["Metadata"]["OS"] = {"Family": "ubuntu", "Name": "24.04"}
    report["Results"][0]["Type"] = "ubuntu"
    assert not summarize(report, image, expected_family="ubuntu",
                         expected_version="24.04")["public_release_blocked"]
    for version in ("22.04", "26.04", "24"):
        with pytest.raises(ValueError):
            summarize(report, image, expected_family="ubuntu", expected_version=version)
    with pytest.raises(ValueError):
        summarize(report, image)
    report["Results"][0]["Type"] = "debian"
    with pytest.raises(ValueError):
        summarize(report, image, expected_family="ubuntu", expected_version="24.04")
