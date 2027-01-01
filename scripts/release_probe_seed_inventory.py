"""Read dormant seed-wheel metadata from the disposable probe; never install it."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import zipfile


def wheel_inventory(directory: Path):
    wheels = []
    for path in sorted(directory.glob("*.whl")):
        if not path.is_file() or path.is_symlink():
            raise ValueError("Invalid seed wheel file")
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
            if len(names) != len(set(names)):
                raise ValueError("Duplicate wheel archive members")

            def read_metadata(name):
                if name not in names:
                    return None
                info = archive.getinfo(name)
                if info.file_size > 2 * 1024 * 1024:
                    raise ValueError("Oversized seed metadata")
                return archive.read(info).decode("utf-8")

            manifest = read_metadata("pip/_vendor/vendor.txt")
            bom = read_metadata("pip/_vendor/bom.cdx.json")
            if path.name.startswith("pip-") and (not manifest or not bom):
                raise ValueError("Missing pip vendor manifest or BOM")
            parsed_bom = json.loads(bom) if bom else None
            if parsed_bom is not None and (
                    not isinstance(parsed_bom, dict) or not isinstance(parsed_bom.get("components"), list)
                    or not parsed_bom["components"]):
                raise ValueError("Invalid seed wheel BOM")
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        wheels.append({"name": path.name, "sha256": digest, "size_bytes": path.stat().st_size,
                       "vendor_manifest": manifest, "vendor_bom": parsed_bom})
    if not any(w["name"].startswith("pip-") for w in wheels):
        raise ValueError("Expected pip seed wheel missing")
    return wheels


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--directory", type=Path, default=Path("/usr/share/python-wheels"))
    p.add_argument("--revision", required=True)
    p.add_argument("--image-id", required=True)
    a = p.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", a.revision) or not re.fullmatch(r"sha256:[0-9a-f]{64}", a.image_id):
        p.error("Invalid source or image identity")
    print(json.dumps({"schema": "geophysics-os/probe-seed-wheel/v1", "source_revision": a.revision,
                      "probe_image_id": a.image_id, "wheels": wheel_inventory(a.directory),
                      "security_clearance": False}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
