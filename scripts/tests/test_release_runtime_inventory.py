"""Portable release regressions for the pip-free runtime inventory."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "workers/python"))
from runtime_inventory import verify_runtime


def dist(name, version):
    return SimpleNamespace(metadata={"Name": name}, version=version)


class RuntimeInventoryTests(unittest.TestCase):
    def verify(self, lock=("Some_Pkg==1",), items=None, importable=()):
        return verify_runtime(lock, [dist("some-pkg", "1")] if items is None else items,
                              lambda name: object() if name in importable else None)

    def test_exact_normalized_runtime(self):
        self.assertEqual(self.verify(), {"some-pkg": "1"})

    def test_rejects_missing_extra_duplicate_or_wrong_version(self):
        for items in ([], [dist("some-pkg", "2")],
                      [dist("some-pkg", "1"), dist("extra", "1")],
                      [dist("some-pkg", "1"), dist("Some_Pkg", "1")]):
            with self.subTest(items=items), self.assertRaises(ValueError):
                self.verify(items=items)

    def test_build_tools_forbidden_even_when_locked_or_only_importable(self):
        for tool in ("pip", "setuptools", "wheel"):
            with self.subTest(tool=tool):
                with self.assertRaisesRegex(ValueError, "Build-only"):
                    self.verify(lock=("Some_Pkg==1", f"{tool}==1"),
                                items=[dist("some-pkg", "1"), dist(tool, "1")])
                with self.assertRaisesRegex(ValueError, "Build-only"):
                    self.verify(importable=(tool,))

    def test_invalid_or_duplicate_pin_rejected(self):
        for lock in (("some-pkg>=1",), ("some-pkg==1", "Some_Pkg==1"), ("some-pkg==",)):
            with self.subTest(lock=lock), self.assertRaises(ValueError):
                self.verify(lock=lock)


if __name__ == "__main__":
    unittest.main()
