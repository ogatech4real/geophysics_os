"""Focused scanner coverage, package/version reconciliation and no-waiver tests."""
import copy
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from release_security import (audit_counts, baseline_findings, debian_version, package_map, normalized,
                              reconcile_inventory, compare_debian_versions, vendor_assessments,
                              VENDOR_REVIEW_FILE, remediation_assessment)


class SecurityTests(unittest.TestCase):
    def setUp(self):
        self.raw = {"Results": [
            {"Class": "os-pkgs", "Type": "debian", "Packages": [
                {"Name": "libsqlite3-0", "Version": "3.46", "Release": "2+deb13u1", "Epoch": 1,
                 "SrcName": "sqlite3"},
                {"Name": "apt", "Version": "3.0.4"},
            ], "Vulnerabilities": [{"PkgName": "libsqlite3-0", "InstalledVersion": "1:3.46-2+deb13u1",
                                    "VulnerabilityID": "CVE-2026-119373", "Severity": "HIGH"}]},
            {"Class": "lang-pkgs", "Type": "python-pkg",
             "Packages": [{"Name": "NumPy", "Version": "2.0.1"}, {"Name": "requests", "Version": "2.34.2"}]},
        ]}
        self.base = {"libsqlite3-0": "1:3.46-1", "apt": "3.0.4"}
        self.installed = {"libsqlite3-0": "1:3.46-2+deb13u1", "apt": "3.0.4"}
        self.frozen = {"numpy": "2.0.1", "requests": "2.34.2"}
        self.lock = dict(self.frozen)

    def check(self):
        return reconcile_inventory(self.raw, self.base, self.installed, self.frozen, self.lock)

    def test_debian_epoch_and_release(self):
        self.assertEqual(debian_version(self.raw["Results"][0]["Packages"][0]), "1:3.46-2+deb13u1")
        self.assertEqual(debian_version(self.raw["Results"][0]["Packages"][1]), "3.0.4")

    def test_inventory_reconciles_real_version_change(self):
        sources, report = self.check()
        self.assertEqual(sources["libsqlite3-0"], "sqlite3")
        self.assertEqual(report["changed_os_packages"], [
            {"package": "libsqlite3-0", "before": "1:3.46-1", "after": "1:3.46-2+deb13u1"}])
        self.assertEqual(report["removed_base_os_packages"], 0)
        self.assertEqual(report["scanned_python_packages"], 2)
        self.assertEqual(report["python_runtime_packages"], 2)

    def test_os_package_removal_rejected_even_if_scan_agrees(self):
        del self.installed["apt"]
        self.raw["Results"][0]["Packages"].pop()
        with self.assertRaisesRegex(ValueError, "base OS package was removed"):
            self.check()

    def test_omitted_or_mismatched_inventory_rejected(self):
        original = copy.deepcopy(self.raw)
        for mutate in (
            lambda d: d["Results"][0]["Packages"].pop(),
            lambda d: d["Results"][0]["Packages"][1].update(Version="changed"),
            lambda d: d["Results"][1]["Packages"].pop(0),
            lambda d: d["Results"][1]["Packages"].pop(),
            lambda d: d["Results"][1]["Packages"][0].update(Version="changed"),
            lambda d: d["Results"][0]["Vulnerabilities"][0].update(InstalledVersion="wrong"),
            lambda d: d["Results"].append({"Class": "unknown", "Type": "unknown", "Packages": []}),
        ):
            self.raw = copy.deepcopy(original)
            mutate(self.raw)
            with self.assertRaises(ValueError):
                self.check()

    def test_runtime_lock_drift_rejected(self):
        self.lock["numpy"] = "wrong"
        with self.assertRaisesRegex(ValueError, "exact Python pins"):
            self.check()

    def test_bundled_duplicate_or_extra_scanned_package_rejected(self):
        original = copy.deepcopy(self.raw)
        for name, version in (("requests", "2.33.0"), ("Requests", "2.34.2"), ("vendored-component", "1")):
            self.raw = copy.deepcopy(original)
            self.raw["Results"][1]["Packages"].append({"Name": name, "Version": version, "AnalyzedBy": "sbom"})
            with self.assertRaises(ValueError):
                self.check()

    def test_build_tools_rejected_even_when_all_inventories_agree(self):
        for name in ("pip", "setuptools", "wheel"):
            with self.subTest(name=name):
                self.frozen[name] = self.lock[name] = "1"
                self.raw["Results"][1]["Packages"].append({"Name": name, "Version": "1"})
                with self.assertRaisesRegex(ValueError, "Build-only Python"):
                    self.check()
                del self.frozen[name], self.lock[name]
                self.raw["Results"][1]["Packages"].pop()

    def test_package_map_rejects_duplicate_or_vague_pins(self):
        self.assertEqual(package_map(["Some_Pkg==1"], "==", normalized), {"some-pkg": "1"})
        for lines in (["Foo==1", "foo==2"], ["foo>=1"], ["foo=="], [""]):
            with self.assertRaises(ValueError):
                package_map(lines, "==", normalized)

    def test_web_audit_reconciles_all_severities(self):
        counts = dict.fromkeys(("info", "low", "moderate", "high", "critical", "total"), 0)
        report = {"auditReportVersion": 2, "vulnerabilities": {},
                  "metadata": {"vulnerabilities": counts}}
        self.assertEqual(audit_counts(report)["total"], 0)
        report["vulnerabilities"]["example"] = {"severity": "low"}
        with self.assertRaisesRegex(ValueError, "disagrees"):
            audit_counts(report)
        counts.update(low=1, total=1)
        self.assertEqual(audit_counts(report)["total"], 1)
        counts["total"] = 0
        with self.assertRaises(ValueError):
            audit_counts(report)

    def test_debian_source_version_order(self):
        pairs = [
            ("3.45.1-1ubuntu2.9", "3.45.1-1ubuntu2.12", -1),
            ("3.45.1-1ubuntu2.15", "3.45.1-1ubuntu2.12", 1),
            ("6.4+20240113-1ubuntu2.2", "6.4+20240113-1ubuntu2.1", 1),
            ("1:1.0-1", "2.0-1", 1), ("1.0~rc1", "1.0", -1),
            ("1.0-0", "1.0", 0), ("1.0-01", "1.0-1", 0),
            ("1.0a", "1.0+", -1), ("1.0~~", "1.0~", -1),
            ("0:1.0", "1.0", 0), ("2:0.1", "1:9999", 1),
            ("1.0-1ubuntu2.15", "1.0-1ubuntu2.15", 0),
        ]
        for a, b, expected in pairs:
            with self.subTest(a=a, b=b):
                self.assertEqual(compare_debian_versions(a, b), expected)
                self.assertEqual(compare_debian_versions(b, a), -expected)
                if shutil.which("dpkg"):
                    # Native reference is optional; Windows requires no external dpkg.
                    op = {-1: "lt", 0: "eq", 1: "gt"}[expected]
                    self.assertEqual(subprocess.run(["dpkg", "--compare-versions", a, op, b],
                                                    check=False).returncode, 0)
        for bad in ("", "abc", "1.0-", "x:1", "1.0-1_2", "1.0 1", "-1:1"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                compare_debian_versions(bad, "1.0")

    def test_ci30_source_versions_reconcile_all_historical_advisories(self):
        root = Path(__file__).resolve().parents[2]
        baseline = baseline_findings(root)
        # Captured CI #30 scanner source versions, used as offline regression input;
        # these are not a replacement for the independent dpkg evidence in future CI.
        versions = {"ncurses": "6.4+20240113-1ubuntu2.2", "sqlite3": "3.45.1-1ubuntu2.15",
                    "glibc": "2.39-0ubuntu8.14", "systemd": "255.4-1ubuntu8.19",
                    "acl": "2.3.2-1build1.1", "util-linux": "2.39.3-9ubuntu6.7",
                    "dpkg": "1.22.6ubuntu6.7", "perl": "5.38.2-3.2ubuntu0.9"}
        sources = {k: {"source_package": k, "source_version": v} for k, v in versions.items()}
        results = vendor_assessments(root, baseline, sources)
        self.assertEqual(len(results), 17)
        counts = [a["result"] for a in results]
        self.assertEqual(counts.count("fixed_version_verified"), 11)
        self.assertEqual(counts.count("not_affected_vendor"), 3)
        self.assertEqual({a["id"] for a in results if a["result"].startswith("blocked_")},
                         {"CVE-2026-159452", "CVE-2026-54369", "CVE-2026-78410"})
        sources["sqlite3"]["source_version"] = "3.45.1-1ubuntu2.9"
        results = vendor_assessments(root, baseline, sources)
        self.assertEqual(sum(a["result"] == "blocked_below_fixed_version" for a in results), 5)

    def test_vendor_review_missing_or_duplicate_historical_entry_rejected(self):
        actual = Path(__file__).resolve().parents[2]
        baseline = baseline_findings(actual)
        review = json.loads((actual / VENDOR_REVIEW_FILE).read_text())
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / VENDOR_REVIEW_FILE
            path.parent.mkdir(parents=True)
            for entries in (review["advisories"][:-1], review["advisories"][:-1]+review["advisories"][:1]):
                path.write_text(json.dumps({**review, "advisories": entries}))
                with self.assertRaisesRegex(ValueError, "every historical advisory"):
                    vendor_assessments(root, baseline, {})

    def test_runtime_remediation_rejects_seed_packages_and_pin_drift(self):
        frozen = {"requests": "2.34.2"}
        clear = remediation_assessment(self.raw, self.installed, frozen)
        self.assertTrue(clear["remediation_gate_clear"])
        self.assertEqual(clear["targeted_python_advisory_count"], 11)
        self.assertEqual(clear["build_only_python_packages_absent"], ["pip", "setuptools", "wheel"])
        for pkg in ("python3.12-venv", "python3-pip-whl", "python3-setuptools-whl"):
            report = remediation_assessment(self.raw, {**self.installed, pkg: "1"}, frozen)
            self.assertFalse(report["remediation_gate_clear"])
            self.assertEqual(report["build_only_os_packages_present"], [pkg])
        for pkg in frozen:
            with self.assertRaisesRegex(ValueError, "Remediated Python pins"):
                remediation_assessment(self.raw, self.installed, {**frozen, pkg: "1"})

    def test_real_baseline_retains_all_blockers_without_waivers(self):
        b = baseline_findings(Path(__file__).resolve().parents[2])
        self.assertEqual(b["severity_counts"]["HIGH"], 54)
        self.assertEqual(len(b["blocking_findings"]), 54)
        self.assertEqual(len({f["id"] for f in b["blocking_findings"]}), 17)
        self.assertTrue(all(f["fixed"] is None for f in b["blocking_findings"]))


if __name__ == "__main__":
    unittest.main()
