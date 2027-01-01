"""R10C3.5 alternate-package screening must never authorize a release."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from release_vendor_probe import (parse_apk_installed, upstream_at_least, reconcile_scan,
                                  assess_targets, build_report)


class VendorProbeTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(__file__).resolve().parents[2]
        self.rev = "a" * 40
        self.image = "sha256:" + "b" * 64
        self.base = "cgr.dev/chainguard/wolfi-base@sha256:" + "c" * 64
        self.base_packages = {"busybox": ("1.37.0-r1", "busybox")}
        self.packages = {**self.base_packages, "sqlite-libs": ("3.55.0-r0", "sqlite"),
                         "libacl1": ("2.4.0-r6", "acl"),
                         "libmount": ("2.42.4-r4", "util-linux"),
                         "python-3.12-base": ("3.12.16_git20261216-r0", "python-3.12"),
                         "py3-pip-wheel": ("26.3.1-r0", "py3-pip")}
        self.raw = {"Metadata": {"ImageID": self.image, "OS": {"Family": "wolfi"}},
                    "Results": [{"Class": "os-pkgs", "Type": "wolfi",
                                 "Packages": [{"Name": k, "Version": v, "SrcName": o, "SrcVersion": v}
                                              for k, (v, o) in self.packages.items()]}]}

    @staticmethod
    def apk(packages):
        return "\n\n".join(f"P:{k}\nV:{v}\no:{o}" for k, (v, o) in packages.items()) + "\n"

    def test_workflow_runner_context_only_after_runner_start(self):
        # Stdlib-only so the same regression runs under Windows Python 3.14.
        workflow = (self.root / ".github/workflows/r10c35-vendor-probe.yml").read_text(encoding="utf-8")
        job_header, steps = workflow.split("    steps:\n", 1)
        self.assertNotIn("runner.", job_header, "Runner context is unavailable at job env evaluation")
        first_step = steps.split("      - uses: actions/checkout@v4", 1)[0]
        self.assertIn('evidence="$RUNNER_TEMP/geophos-vendor-probe"', first_step)
        self.assertIn('mkdir -p "$evidence"', first_step)
        self.assertIn('printf \'EVIDENCE=%s\\n\' "$evidence" >> "$GITHUB_ENV"', first_step)
        self.assertIn('> "$evidence/probe-started.txt"', first_step)
        self.assertIn("${{ runner.temp }}/geophos-vendor-probe/*.json", steps)

    def test_apk_parser_exact_origins(self):
        self.assertEqual(parse_apk_installed(self.apk(self.packages)), self.packages)
        for bad in ("", "P:a\nV:1-r0", "P:a\nV:1-r0\no:a\n\nP:a\nV:1-r0\no:a"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                parse_apk_installed(bad)

    def test_version_minimum_not_prerelease(self):
        for v in ("3.55.0-r0", "3.55.1-r0", "3.55.0"):
            self.assertTrue(upstream_at_least(v, (3, 55, 0)))
        for v in ("3.54.99-r100", "3.55.0_rc1-r1", "3.55.0_git123-r0", "garbage"):
            self.assertFalse(upstream_at_least(v, (3, 55, 0)))

    def test_complete_scan_and_target_version_checks(self):
        counts, findings = reconcile_scan(self.raw, self.image, self.packages)
        self.assertEqual(sum(counts.values()), 0)
        self.assertTrue(all(x["target_passed"] for x in assess_targets(self.packages, findings)))
        older = dict(self.packages, **{"libmount": ("2.42.3-r9", "util-linux")})
        self.assertFalse(assess_targets(older, findings)[2]["target_passed"])
        # All members of an origin must meet the fixed upstream minimum.
        mixed = dict(self.packages, **{"some-old-lib": ("2.42.3-r9", "util-linux")})
        self.assertFalse(assess_targets(mixed, findings)[2]["target_passed"])

    def test_recurrent_target_finding_blocks_even_at_low(self):
        self.raw["Results"][0]["Vulnerabilities"] = [{
            "PkgName": "sqlite-libs", "InstalledVersion": "3.55.0-r0",
            "Severity": "LOW", "VulnerabilityID": "CVE-2026-159452"}]
        _, findings = reconcile_scan(self.raw, self.image, self.packages)
        self.assertFalse(assess_targets(self.packages, findings)[0]["target_passed"])

    def test_inventory_and_identity_mismatch(self):
        for mutation in (
            lambda r: r["Metadata"].update(ImageID="sha256:" + "0"*64),
            lambda r: r["Results"][0]["Packages"].pop(),
            lambda r: r["Results"][0]["Packages"].append(r["Results"][0]["Packages"][0]),
            lambda r: r["Results"][0]["Packages"][0].update(SrcName="wrong"),
            lambda r: r["Results"][0]["Packages"][0].update(SrcVersion="wrong"),
            lambda r: r["Results"][0]["Packages"][0].update(Version="2-r0"),
        ):
            raw = copy.deepcopy(self.raw)
            mutation(raw)
            with self.assertRaises(ValueError):
                reconcile_scan(raw, self.image, self.packages)

    def test_missing_or_substituted_target_origin(self):
        for bad in (dict(self.packages, **{"libacl1": ("2.4.0-r6", "wrong")}),
                    {k:v for k,v in self.packages.items() if k != "libacl1"}):
            with self.assertRaises(ValueError):
                assess_targets(bad, [])

    def test_full_probe_never_grants_release_authority(self):
        with tempfile.TemporaryDirectory() as tmp:
            e = Path(tmp)
            entries = {
                "base-image-digest.txt": self.base,
                "probe-image-archive.sha256": "d"*64,
                "base-apk-installed.txt": self.apk(self.base_packages),
                "probe-apk-installed.txt": self.apk(self.packages),
                "probe-os-release.txt": "ID=wolfi",
                "probe-repositories.txt": "https://packages.wolfi.dev/os",
                "probe-python.json": json.dumps({"python":[3,12,16], "sqlite":"3.55.0", "openssl":"OpenSSL 4.0"}),
                "probe-image-inspect.json": json.dumps([{"Id":self.image, "Os":"linux", "Architecture":"amd64",
                    "Config":{"Labels":{"org.opencontainers.image.revision":self.rev,
                                        "org.opencontainers.image.base.name":self.base,
                                        "org.geophos.runtime.profile":"wolfi-vendor-probe"}}}]),
                "probe-vulnerabilities.json": json.dumps(self.raw),
            }
            for k,v in entries.items():
                (e/k).write_text(v)
            report = build_report(e, self.rev, self.root)
            self.assertEqual(report["status"], "three_target_probe_passed")
            self.assertEqual(report["installer_related_os_packages"], ["py3-pip-wheel"])
            self.assertTrue(report["installer_seed_requires_resolution"])
            for key in ("complete_historical_vendor_review", "application_runtime_qualified",
                        "security_candidate_clear", "external_staging_authorized", "deployment_authorized"):
                self.assertIs(report[key], False)
            self.assertEqual(report["risk_exceptions_applied"], 0)
            self.assertEqual(len(report["source_sha256"]), 6)
            self.raw["Results"][0]["Vulnerabilities"] = [{
                "PkgName":"busybox", "InstalledVersion":"1.37.0-r1", "Severity":"UNKNOWN",
                "VulnerabilityID":"CVE-example"}]
            (e/"probe-vulnerabilities.json").write_text(json.dumps(self.raw))
            self.assertEqual(build_report(e, self.rev, self.root)["status"], "blocked")


if __name__ == "__main__":
    unittest.main()
