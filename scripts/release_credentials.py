"""Offline tracked-source credential hygiene. Never print matched values.

Redaction only edits the named historical reports in the local checkout.
It does not revoke keys, touch Git history, contact services or stage changes.
"""
from __future__ import annotations

import argparse
import base64
import json
from pathlib import Path
import re
import subprocess
import sys

LEGACY_DOCS = (
    "FLYIO_CONNECTION_ERROR_DIAGNOSIS.md",
    "FLYIO_DEPLOYMENT_DIAGNOSIS.md",
    "FLYIO_MERGE_DECISION.md",
)
JWT = re.compile(rb"eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]{25,}")
SECRET = re.compile(rb"sb_secret_[A-Za-z0-9_-]{25,}")
REDACTED = b"[REDACTED_LEGACY_CREDENTIAL]"


def legacy_role(token: bytes):
    try:
        body = token.split(b".")[1]
        data = json.loads(base64.urlsafe_b64decode(body + b"=" * (-len(body) % 4)))
        return data.get("role") if isinstance(data, dict) else None
    except (ValueError, UnicodeError, IndexError):
        return None


def redact(data: bytes) -> bytes:
    return SECRET.sub(REDACTED, JWT.sub(
        lambda match: REDACTED if legacy_role(match.group()) == "service_role" else match.group(), data))


def finding_paths(root: Path, paths: list[str]) -> list[str]:
    """Detect likely Supabase privileged credentials, not every secret type."""
    findings = []
    for name in paths:
        p = root / name
        if p.is_symlink() or not p.is_file():
            raise ValueError("Tracked source is not an ordinary file")
        data = p.read_bytes()
        if redact(data) != data:
            findings.append(name)
    return findings


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("check", "redact-legacy-docs"))
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args(argv)
    root = args.root.resolve()
    try:
        paths = subprocess.check_output(["git", "-C", str(root), "ls-files", "-z"],
                                        stderr=subprocess.DEVNULL).decode("utf-8").rstrip("\0").split("\0")
        if args.command == "redact-legacy-docs":
            if not set(LEGACY_DOCS) <= set(paths):
                raise ValueError("Expected historical reports are missing")
            for name in LEGACY_DOCS:
                path = root / name
                if path.is_symlink():
                    raise ValueError("Historical report is not an ordinary file")
                old = path.read_bytes()
                new = redact(old)
                if new != old:
                    path.write_bytes(new)
                    print("Redacted local report:", name)
        findings = finding_paths(root, paths)
        if findings:
            print("Potential privileged credential in tracked path(s): " + ", ".join(findings), file=sys.stderr)
            return 1
        print("Tracked-source Supabase credential pattern check passed; rotation/history review remain required.")
        return 0
    except (OSError, ValueError, subprocess.CalledProcessError):
        print("Credential hygiene check could not complete safely.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
