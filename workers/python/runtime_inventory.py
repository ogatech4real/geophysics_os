"""Inventory the final application environment without shipping an installer."""
from __future__ import annotations

from importlib import metadata, util
from pathlib import Path
import re
import sys

BUILD_ONLY = frozenset({"pip", "setuptools", "wheel"})


def package_name(name):
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_.+-]+", name):
        raise ValueError("Invalid runtime distribution name")
    return re.sub(r"[-_.]+", "-", name).lower()


def inventory(entries):
    result = {}
    for name, version in entries:
        name = package_name(name)
        if not isinstance(version, str) or not version or not re.fullmatch(r"[A-Za-z0-9_.+-]+", version):
            raise ValueError("Invalid runtime distribution version")
        if name in result:
            raise ValueError("Duplicate runtime distribution")
        result[name] = version
    if not result:
        raise ValueError("Empty runtime inventory")
    return result


def verify_runtime(lock_lines, distributions, find_spec=util.find_spec):
    expected = inventory(line.strip().split("==", 1) for line in lock_lines
                         if line.strip() and not line.lstrip().startswith("#"))
    actual = inventory((dist.metadata["Name"], dist.version) for dist in distributions)
    if BUILD_ONLY & (expected.keys() | actual.keys()) or any(find_spec(name) is not None for name in BUILD_ONLY):
        raise ValueError("Build-only Python package present in final runtime")
    if actual != expected:
        raise ValueError("Installed runtime differs from exact dependency lock")
    return actual


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print("Usage: runtime_inventory.py LOCK", file=sys.stderr)
        return 2
    try:
        packages = verify_runtime(Path(argv[0]).read_text(encoding="utf-8").splitlines(), metadata.distributions())
    except (ValueError, OSError, TypeError, KeyError):
        # No package names, versions or arbitrary exception data are emitted on failure.
        print("Runtime inventory rejected: invalid, unexpected or build-only package", file=sys.stderr)
        return 1
    for name, version in sorted(packages.items()):
        print(f"{name}=={version}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
