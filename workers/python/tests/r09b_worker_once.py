"""Process one real queued job in the disposable R09B integration environment."""
import os
from pathlib import Path
import sys
from uuid import UUID


def main():
    qa = Path(os.environ.get("QA_DIR", ".")).resolve()
    if not (
        os.environ.get("GITHUB_ACTIONS") == "true"
        and os.environ.get("GEO_R09B_QA") == "1"
        and os.environ.get("SUPABASE_URL") == "http://127.0.0.1:54321"
        and os.environ.get("NEXT_PUBLIC_SUPABASE_URL") == "http://127.0.0.1:54321"
        and qa.parent == Path(os.environ.get("RUNNER_TEMP", ".")).resolve()
        and qa.name.startswith("geophos-r09a.")
        and (qa / ".r09a-disposable").is_file()
        and not (qa / "supabase/.temp/project-ref").exists()
        and not os.environ.get("OPENAI_API_KEY")
    ):
        raise SystemExit("Refusing to process jobs outside disposable CI")
    expected = str(UUID(sys.argv[1]))
    expected_attempt = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    if expected_attempt not in (1, 2, 3):
        raise SystemExit("Invalid expected attempt")
    worker_dir = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(worker_dir), str(worker_dir.parents[1] / "engine/kernel/python")]
    from worker.main import rpc_lock_next_job, process_job
    from worker.errors import PermanentError, TransientError

    job = rpc_lock_next_job()
    if not job or job["run_id"] != expected:
        raise SystemExit("Unexpected job selected by real queue")
    if job["attempts"] != expected_attempt:
        raise SystemExit("Unexpected attempt count")
    try:
        process_job(job, job["attempts"])
    except PermanentError:
        # Negative fixtures may fail; the HTTP test must verify terminal state.
        pass
    except TransientError:
        raise SystemExit("Unexpected transient failure in disposable QA")
    print("Worker processed one locked fixture job", flush=True)


if __name__ == "__main__":
    main()
