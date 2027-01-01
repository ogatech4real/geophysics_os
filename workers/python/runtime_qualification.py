"""Probe the exact built worker, with no service access or credentials."""
import json
import os
from pathlib import Path
import platform
import sys
import tempfile


def probe():
    status = dict(line.split(":", 1) for line in Path("/proc/self/status").read_text().splitlines() if ":" in line)
    mounts = {fields[4]: (fields[5].split(","), fields[fields.index("-") + 1])
              for line in Path("/proc/self/mountinfo").read_text().splitlines()
              if (fields := line.split())}
    tmp = os.statvfs("/tmp")
    with tempfile.TemporaryDirectory(dir="/tmp") as directory:
        target = Path(directory) / "probe"
        target.write_bytes(b"geophos")
        writable_tmp = target.read_bytes() == b"geophos"
    return {
        "schema": "geophysics-os/runtime-qualification/v1",
        "source_revision": Path("/app/release-revision.txt").read_text().strip(),
        "os_id": platform.freedesktop_os_release()["ID"],
        "os_version": platform.freedesktop_os_release()["VERSION_ID"],
        "architecture": platform.machine(),
        "python": list(sys.version_info[:3]),
        "venv": sys.prefix,
        "uid": os.getuid(),
        "gid": os.getgid(),
        "root_read_only": "ro" in mounts["/"][0],
        "tmpfs": mounts["/tmp"][1] == "tmpfs",
        "tmp_mount_flags": sorted(set(mounts["/tmp"][0]) & {"rw", "noexec", "nosuid", "nodev"}),
        "tmp_writable": writable_tmp,
        "tmp_capacity_bytes": tmp.f_blocks * tmp.f_frsize,
        "cap_eff": int(status["CapEff"].strip(), 16),
        "cap_bnd": int(status["CapBnd"].strip(), 16),
        "no_new_privs": int(status["NoNewPrivs"].strip()),
        "seccomp": int(status["Seccomp"].strip()),
    }


if __name__ == "__main__":
    print(json.dumps(probe(), sort_keys=True))
