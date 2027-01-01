"""Liveness and cached dependency readiness for the operational worker."""

from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from threading import Lock, Thread
from time import monotonic, sleep
from typing import Callable

import requests
from .supabase_headers import service_headers


class Readiness:
    """Fail closed at startup, on probe failure, or when a probe goes stale."""

    def __init__(self, max_age: float = 30.0):
        self._lock = Lock()
        self._last_ok: float | None = None
        self._max_age = max_age

    def record(self, ok: bool) -> None:
        with self._lock:
            self._last_ok = monotonic() if ok else None

    def ready(self) -> bool:
        with self._lock:
            return self._last_ok is not None and monotonic() - self._last_ok <= self._max_age


def check_dependencies(url: str, key: str) -> bool:
    """Read-only service probes. No keys, response bodies or URLs returned to clients."""
    headers = service_headers(key)
    endpoints = (
        "/rest/v1/jobs?select=id&limit=1",
        "/storage/v1/bucket/datasets-input",
        "/storage/v1/bucket/datasets-norm",
        "/storage/v1/bucket/artifacts",
    )
    try:
        for endpoint in endpoints:
            with requests.get(url + endpoint, headers=headers, timeout=(2, 3), allow_redirects=False) as response:
                if response.status_code not in (200, 206):
                    return False
        return True
    except requests.RequestException:
        return False


def start_health_server(port: int, probe: Callable[[], bool]) -> Thread:
    """Bind synchronously so failed startup cannot silently run unmonitored."""
    readiness = Readiness()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path in ("/", "/health"):
                code, status = 200, "healthy"
            elif self.path == "/ready":
                code, status = (200, "ready") if readiness.ready() else (503, "not_ready")
            else:
                code, status = 404, "not_found"
            response = json.dumps({
                "status": status,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "service": "geophysics-os-worker",
            }).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(response)))
            self.end_headers()
            self.wfile.write(response)

        def log_message(self, format, *args):
            pass

    server = ThreadingHTTPServer(("", port), Handler)
    worker = Thread(target=server.serve_forever, daemon=True)
    worker.start()

    def monitor():
        while True:
            try:
                readiness.record(probe())
            except Exception:
                readiness.record(False)
            sleep(5)

    Thread(target=monitor, daemon=True).start()
    return worker
