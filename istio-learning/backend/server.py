"""Local teaching backend: deterministic delay and per-token failure injection."""
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

counts = {}
lock = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlsplit(self.path)
        query = parse_qs(url.query)
        status, attempt = 200, 1
        if url.path == "/delay":
            time.sleep(min(float(query.get("seconds", ["0.5"])[0]), 3))
        if url.path == "/flaky":
            key = query.get("id", ["default"])[0]
            with lock:
                counts[key] = counts.get(key, 0) + 1
                attempt = counts[key]
            if attempt <= min(int(query.get("fail", ["2"])[0]), 5):
                status = 503
        body = json.dumps({
            "version": os.getenv("APP_VERSION", "unknown"),
            "pod": os.getenv("HOSTNAME"),
            "path": url.path,
            "attempt": attempt,
            "request_id": self.headers.get("x-request-id"),
        }).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass  # Expected when the proxy times out.


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
