"""Recovery is CI-only; hosted deployments need separate authorization."""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]


class RecoveryDeploymentGuardTests(unittest.TestCase):
    def test_disable_only_recovery_git_deployments_at_both_roots(self):
        for path in ("vercel.json", "apps/web/nextjs-app/vercel.json"):
            with self.subTest(path=path):
                config = json.loads((ROOT / path).read_text(encoding="utf-8"))
                self.assertEqual(config["framework"], "nextjs")
                self.assertEqual(config["git"]["deploymentEnabled"], {"recovery/**": False})
