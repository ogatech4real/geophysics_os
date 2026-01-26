"""
Health check HTTP server for worker monitoring.

Runs a simple HTTP server on port 8080 to serve health check endpoints.
Used by Fly.io and other platforms to verify worker is running.
"""

import http.server
import socketserver
import threading
import json
from datetime import datetime, timezone
from typing import Optional


class HealthCheckHandler(http.server.SimpleHTTPRequestHandler):
    """HTTP handler for health check endpoints."""
    
    def do_GET(self):
        """Handle GET requests."""
        if self.path == "/" or self.path == "/health":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            
            response = {
                "status": "healthy",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "service": "geophysics-os-worker",
            }
            
            self.wfile.write(json.dumps(response).encode())
        elif self.path == "/ready":
            # Readiness check - worker is ready to process jobs
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            
            response = {
                "status": "ready",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "service": "geophysics-os-worker",
            }
            
            self.wfile.write(json.dumps(response).encode())
        else:
            self.send_response(404)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            error_response = {
                "error": "Not Found",
                "path": self.path,
                "available_endpoints": ["/", "/health", "/ready"],
            }
            self.wfile.write(json.dumps(error_response).encode())
    
    def log_message(self, format, *args):
        """Suppress default logging (we use structured logging)."""
        pass


def start_health_server(port: int = 8080) -> threading.Thread:
    """Start health check HTTP server in background thread.
    
    Args:
        port: Port to listen on (default: 8080)
        
    Returns:
        Thread running the health server
    """
    def run_server():
        with socketserver.TCPServer(("", port), HealthCheckHandler) as httpd:
            httpd.serve_forever()
    
    thread = threading.Thread(target=run_server, daemon=True)
    thread.start()
    return thread
