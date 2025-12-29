import os
import time
from supabase import create_client

SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_SERVICE_ROLE_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY")

def main():
    if not SUPABASE_URL or not SUPABASE_SERVICE_ROLE_KEY:
        raise SystemExit("Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY")

    sb = create_client(SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY)

    print("Worker started. Polling jobs (placeholder loop).")
    while True:
        # Placeholder: fetch queued jobs and process
        # In production: SELECT ... FOR UPDATE SKIP LOCKED semantics via RPC or pg function.
        time.sleep(5)

if __name__ == "__main__":
    main()
