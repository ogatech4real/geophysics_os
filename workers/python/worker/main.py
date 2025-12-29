import os
import time
import json
import uuid
import requests

SUPABASE_URL = os.environ["SUPABASE_URL"]
SERVICE_ROLE_KEY = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
WORKER_ID = os.environ.get("WORKER_ID", f"worker-{uuid.uuid4()}")

REST = f"{SUPABASE_URL}/rest/v1"
RPC = f"{SUPABASE_URL}/rest/v1/rpc"

HEADERS = {
    "apikey": SERVICE_ROLE_KEY,
    "Authorization": f"Bearer {SERVICE_ROLE_KEY}",
    "Content-Type": "application/json",
    "Prefer": "return=representation",
}

def rpc_lock_next_job():
    r = requests.post(f"{RPC}/lock_next_job", headers=HEADERS, data=json.dumps({"worker_id": WORKER_ID}), timeout=30)
    r.raise_for_status()
    rows = r.json()
    return rows[0] if rows else None

def patch(table, match, payload):
    # match: dict of column->value
    params = "&".join([f"{k}=eq.{v}" for k, v in match.items()])
    r = requests.patch(f"{REST}/{table}?{params}", headers=HEADERS, data=json.dumps(payload), timeout=30)
    r.raise_for_status()
    return r.json()

def insert(table, payload):
    r = requests.post(f"{REST}/{table}", headers=HEADERS, data=json.dumps(payload), timeout=30)
    r.raise_for_status()
    return r.json()

def main():
    print(f"[{WORKER_ID}] starting worker loop")
    while True:
        job = None
        try:
            job = rpc_lock_next_job()
        except Exception as e:
            print("lock_next_job error:", str(e))
            time.sleep(3)
            continue

        if not job:
            time.sleep(2)
            continue

        job_id = job["id"]
        run_id = job["run_id"]
        payload = job.get("payload") or {}

        try:
            # mark run running
            patch("runs", {"id": run_id}, {"status": "running", "started_at": "now()"})

            # ---- DO WORK (placeholder) ----
            # create a stub artifact record (URI can be refined to Supabase Storage later)
            artifact = insert("artifacts", {
                "run_id": run_id,
                "type": "qc_summary",
                "uri": f"inline://qc_summary/{run_id}.json",
                "metadata": {
                    "note": "placeholder artifact from worker",
                    "payload_preview": payload,
                }
            })[0]

            # mark job + run succeeded
            patch("jobs", {"id": job_id}, {"status": "succeeded", "last_error": None})
            patch("runs", {"id": run_id}, {"status": "succeeded", "finished_at": "now()"})

            print(f"[{WORKER_ID}] completed job={job_id} run={run_id} artifact={artifact.get('id')}")

        except Exception as e:
            err = str(e)
            print(f"[{WORKER_ID}] job failed job={job_id} run={run_id} err={err}")
            try:
                patch("jobs", {"id": job_id}, {"status": "failed", "last_error": err})
                patch("runs", {"id": run_id}, {"status": "failed", "finished_at": "now()"})
            except Exception as e2:
                print("failed to persist failure status:", str(e2))

        time.sleep(1)

if __name__ == "__main__":
    main()
