"""Focused scanner coverage, package/version reconciliation and no-waiver tests."""
import copy
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from release_security import audit_counts, baseline_findings, debian_version, package_map, normalized, reconcile_inventory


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
             "Packages": [{"Name": "NumPy", "Version": "2.0.1"}, {"Name": "pip", "Version": "25.0.1"}]},
        ]}
        self.base = {"libsqlite3-0": "1:3.46-1", "apt": "3.0.4"}
        self.installed = {"libsqlite3-0": "1:3.46-2+deb13u1", "apt": "3.0.4"}
        self.frozen = {"numpy": "2.0.1", "pip": "25.0.1"}
        self.lock = {"numpy": "2.0.1"}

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

    def test_real_baseline_retains_all_blockers_without_waivers(self):
        b = baseline_findings(Path(__file__).resolve().parents[2])
        self.assertEqual(b["severity_counts"]["HIGH"], 54)
        self.assertEqual(len(b["blocking_findings"]), 54)
        self.assertEqual(len({f["id"] for f in b["blocking_findings"]}), 17)
        self.assertTrue(all(f["fixed"] is None for f in b["blocking_findings"]))


if __name__ == "__main__":
    unittest.main()
