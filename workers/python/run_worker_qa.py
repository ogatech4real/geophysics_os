"""Run GeophysicsOS worker tests with isolated, non-production configuration.

Use a Python 3.10, 3.11 or 3.12 QA interpreter with the repository dependencies
already installed. The script never installs packages or starts a worker.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys


def qa_environment(worker_dir: Path, engine_dir: Path) -> dict[str, str]:
    """Build child-process settings without modifying the parent environment."""
    env = os.environ.copy()
    env.update(
        PYTHONPATH=os.pathsep.join((str(engine_dir), str(worker_dir))),
        SUPABASE_URL="http://127.0.0.1:9",
        SUPABASE_SERVICE_ROLE_KEY="local-test-only-not-a-real-key",
        OPENAI_API_KEY="",
        MPLBACKEND="Agg",
        NO_PROXY="127.0.0.1,localhost,::1",
        no_proxy="127.0.0.1,localhost,::1",
    )
    return env


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeat", type=int, choices=(1, 2, 3), default=1)
    parser.add_argument("--report-dir", type=Path, help="Optional directory for JUnit XML reports")
    args = parser.parse_args(argv)

    if sys.version_info[:2] not in ((3, 10), (3, 11), (3, 12)):
        print("Worker QA requires Python 3.10, 3.11 or 3.12. Use the dedicated QA interpreter.", file=sys.stderr)
        return 2

    worker_dir = Path(__file__).resolve().parent
    repo_dir = worker_dir.parent.parent
    engine_dir = repo_dir / "engine" / "kernel" / "python"
    if not (worker_dir / "tests").is_dir() or not (engine_dir / "geophos_engine").is_dir():
        print("Repository layout not found. Place this script in workers/python/.", file=sys.stderr)
        return 2

    env = qa_environment(worker_dir, engine_dir)
    report_dir = args.report_dir.resolve() if args.report_dir is not None else None
    if report_dir is not None:
        report_dir.mkdir(parents=True, exist_ok=True)

    print(f"QA interpreter: {sys.executable}", flush=True)
    print(f"Python: {sys.version.split()[0]}", flush=True)
    print("QA mode: loopback Supabase endpoint; dummy service key; OpenAI disabled.", flush=True)

    dependency_check = subprocess.run(
        [sys.executable, "-m", "pip", "check"], cwd=worker_dir, env=env,
    )
    if dependency_check.returncode != 0:
        return dependency_check.returncode or 1

    for attempt in range(1, args.repeat + 1):
        command = [sys.executable, "-m", "pytest", "tests", "-q", "--tb=short"]
        if report_dir is not None:
            command.extend(["--junitxml", str(report_dir / f"worker-results-run-{attempt}.xml")])
        print(f"Worker regression run {attempt}/{args.repeat}", flush=True)
        result = subprocess.run(command, cwd=worker_dir, env=env)
        if result.returncode != 0:
            print(f"Worker regression run {attempt} failed (exit {result.returncode}).", file=sys.stderr)
            return result.returncode or 1

    print(f"All {args.repeat} worker regression run(s) passed.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
