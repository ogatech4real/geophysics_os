"""Do not mistake a green three-target probe for a security-clear runtime."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from release_runtime_eligibility import (REVIEW, build_eligibility, historical_assessments,
                                         seed_assessment)
from release_security import baseline_findings
from release_vendor_probe import build_report, PUBLIC_WOLFI_REPOSITORY


class RuntimeEligibilityTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(__file__).resolve().parents[2]
        self.baseline = baseline_findings(self.root)
        self.review = json.loads((self.root / REVIEW).read_text())
        self.revision = "a" * 40
        self.image = "sha256:" + "b" * 64
        self.base = "cgr.dev/chainguard/wolfi-base@sha256:" + "c" * 64
        self.packages = {
            "busybox": ("1.38.0-r4", "busybox"),
            "sqlite-libs": ("3.55.0-r0", "sqlite"),
            "libacl1": ("2.4.0-r6", "acl"),
            "libmount": ("2.42.4-r4", "util-linux"),
            "libblkid": ("2.42.4-r4", "util-linux"),
            "ncurses": ("6.6.20261226-r0", "ncurses"),
            "glibc-2.44": ("2.44-r43", "glibc-2.44"),
            "python-3.12-base": ("3.12.16_git20270101-r0", "python-3.12"),
            "py3-pip-wheel": ("26.3.1-r0", "py3-pip"),
        }
        self.seed = {"schema": "geophysics-os/probe-seed-wheel/v1", "source_revision": self.revision,
                     "probe_image_id": self.image, "security_clearance": False,
                     "wheels": [{"name": "pip-26.3.1-py3-none-any.whl", "sha256": "e" * 64,
                                 "size_bytes": 1024, "vendor_manifest": "setuptools==70.3.0\n  idna==3.20\n",
                                 "vendor_bom": {"components": [{"name": "pip"},
                                     {"name": "setuptools", "version":"70.3.0"},
                                     {"name": "idna", "version":"3.20"}]}}]}
        self.identity = {"source_revision": self.revision, "probe_image_id": self.image}

    def assessment(self, packages=None, findings=None, review=None):
        return historical_assessments(review or self.review, self.baseline,
                                      packages if packages is not None else self.packages,
                                      findings or [])

    def test_all_17_with_three_holds_and_no_historical_carryover(self):
        rows = self.assessment()
        self.assertEqual(len(rows), 17)
        self.assertEqual({a["id"] for a in rows if a["result"].startswith("blocked_")},
                         {"CVE-2026-146838","CVE-2026-154739","CVE-2026-154740"})
        self.assertEqual(sum(a["result"] == "source_origin_absent" for a in rows), 3)
        self.assertEqual(sum(a["result"] == "fixed_upstream_version_verified" for a in rows), 11)

    def test_no_clearance_from_scanner_omission_bumped_version_or_missing_origin(self):
        changed = dict(self.packages, **{"sqlite-libs": ("3.56.0-r999","sqlite"),
                                        "glibc-2.45": ("2.45-r99","glibc-2.45")})
        del changed["glibc-2.44"]
        rows = {a["id"]:a for a in self.assessment(changed)}
        self.assertEqual(rows["CVE-2026-154739"]["result"], "blocked_no_verified_fixed_package")
        self.assertEqual(rows["CVE-2026-146838"]["result"], "blocked_unverified_vendor_patch")
        del changed["libacl1"]
        rows = {a["id"]:a for a in self.assessment(changed)}
        self.assertEqual(rows["CVE-2026-54369"]["result"], "blocked_missing_or_below_minimum")

    def test_any_historical_recurrence_or_source_presence_blocks(self):
        changed = dict(self.packages, **{"perl-base": ("5.40.0-r0","perl-5.40")})
        rows = {a["id"]:a for a in self.assessment(changed,
                [{"id":"CVE-2026-159452","severity":"LOW"}])}
        self.assertEqual(rows["CVE-2026-159452"]["result"], "blocked_historical_recurrence")
        self.assertEqual(rows["CVE-2026-9538"]["result"], "blocked_unreviewed_source_present")

    def test_review_rejects_missing_duplicate_and_wrong_source(self):
        for edit in (lambda x: x["advisories"].pop(), lambda x: x["advisories"].append(x["advisories"][0]),
                     lambda x: x["advisories"][0].update(historical_source="perl")):
            review = copy.deepcopy(self.review)
            edit(review)
            with self.assertRaises(ValueError):
                self.assessment(review=review)

    def test_seed_metadata_comparison_and_no_clearance(self):
        result = seed_assessment(self.seed, self.identity, self.review, self.packages)
        self.assertTrue(result["manifest_bom_equal"])
        self.assertTrue(all(a["metadata_below_upstream_minimum"] for a in result["targeted_advisories"]))
        self.assertFalse(result["seed_security_cleared"])
        self.assertTrue(result["runtime_installer_absence_required"])

    def test_seed_rejects_mismatch_duplicate_and_wrong_package_version(self):
        for edit in (
            lambda x: x["wheels"][0].update(vendor_manifest="setuptools==84.1.0"),
            lambda x: x["wheels"][0]["vendor_bom"]["components"].append({"name":"setuptools","version":"70.3.0"}),
            lambda x: x["wheels"][0].update(name="pip-26.3.2-py3-none-any.whl"),
            lambda x: x.update(probe_image_id="sha256:"+"f"*64)):
            seed = copy.deepcopy(self.seed)
            edit(seed)
            with self.assertRaises(ValueError):
                seed_assessment(seed, self.identity, self.review, self.packages)

    def test_full_replay_zero_scan_still_blocks_and_never_qualifies_worker(self):
        with tempfile.TemporaryDirectory() as tmp:
            e = Path(tmp)
            apk = lambda ps: "\n\n".join(f"P:{n}\nV:{v}\no:{o}" for n,(v,o) in ps.items())+"\n"
            raw = {"Metadata": {"ImageID": self.image,"OS":{"Family":"wolfi"}},
                   "Results": [{"Class":"os-pkgs","Type":"wolfi","Packages":[
                       {"Name":n,"Version":v,"SrcName":o,"SrcVersion":v} for n,(v,o) in self.packages.items()],
                                "Vulnerabilities":[]}]}
            data = {"base-image-digest.txt": self.base, "probe-image-archive.sha256":"d"*64,
                    "base-apk-installed.txt":apk({"busybox":self.packages["busybox"]}),
                    "probe-apk-installed.txt":apk(self.packages), "probe-os-release.txt":"ID=wolfi",
                    "probe-repositories.txt":PUBLIC_WOLFI_REPOSITORY,
                    "base-probe-repositories.txt":PUBLIC_WOLFI_REPOSITORY,
                    "probe-python.json":json.dumps({"python":[3,12,16],"sqlite":"3.55.0","openssl":"OpenSSL 4.0.5"}),
                    "probe-image-inspect.json":json.dumps([{"Id":self.image,"Os":"linux","Architecture":"amd64",
                        "Config":{"Labels":{"org.opencontainers.image.revision":self.revision,
                        "org.opencontainers.image.base.name":self.base,"org.geophos.runtime.profile":"wolfi-vendor-probe"}}}]),
                    "probe-vulnerabilities.json":json.dumps(raw), "probe-seed-inventory.json":json.dumps(self.seed)}
            for name, value in data.items():
                (e/name).write_text(value)
            archived = build_report(e,self.revision,self.root,require_seed_inventory=True)
            path = e/"vendor-probe-disposition.json"
            path.write_text(json.dumps(archived))
            result = build_eligibility(e,self.revision,self.root)
            self.assertEqual(result["status"],"blocked_vendor_review")
            self.assertEqual(result["raw_probe_status"],"three_target_probe_passed")
            self.assertEqual(result["historical_hold_count"],3)
            for key in ("package_historical_gate_clear","worker_migration_eligible","security_candidate_clear",
                        "deployment_authorized","external_staging_authorized"):
                self.assertIs(result[key],False)
            archived["source_sha256"]["scripts/release_vendor_probe.py"] = "0"*64
            path.write_text(json.dumps(archived))
            with self.assertRaises(ValueError):
                build_eligibility(e,self.revision,self.root)
            replay = build_eligibility(e,self.revision,self.root,historical_replay=True)
            self.assertFalse(replay["probe_source_matches_current_checkout"])
            archived["probe_image_id"] = "sha256:"+"0"*64
            path.write_text(json.dumps(archived))
            with self.assertRaises(ValueError):
                build_eligibility(e,self.revision,self.root,historical_replay=True)


if __name__ == "__main__":
    unittest.main()
