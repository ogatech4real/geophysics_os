"""Bounded queue consumption without a provider-specific SDK."""
import time
from threading import Event


def run_batch(max_jobs: int, claim_window_seconds: int, *, validate, ready, claim, process, stopped=None, clock=time.monotonic) -> int:
    """Process at most max_jobs due claims; return the number claimed.

    A claim window bounds *new claims*, not active computation. The hosted
    platform's task timeout is the hard wall-clock limit. The DB owns retries,
    lease renewal, expiry and fencing; do not replay an ambiguous claim here.
    """
    if type(max_jobs) is not int or not 1 <= max_jobs <= 100:
        raise ValueError("Batch claim limit must be 1–100")
    if type(claim_window_seconds) is not int or not 1 <= claim_window_seconds <= 3600:
        raise ValueError("Batch claim window must be 1–3600 seconds")
    stopped = stopped if stopped is not None else Event()
    deadline = clock() + claim_window_seconds
    validate()
    if not ready():
        raise RuntimeError("Batch dependencies not ready")
    claimed = 0
    while not stopped.is_set() and claimed < max_jobs and clock() < deadline:
        job = claim()
        if job is None:
            break
        claimed += 1
        # If a stop arrived during the claim, leave the committed lease for
        # expiry instead of starting new computation or mutating it manually.
        if stopped.is_set():
            raise RuntimeError("Batch interrupted after claim")
        process(job, job["attempts"])
    if stopped.is_set():
        raise RuntimeError("Batch interrupted")
    return claimed
