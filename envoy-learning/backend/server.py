"""Deliberately controllable teaching backend; never use in production."""
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

INSTANCE = os.environ.get("INSTANCE", "backend")
VERSION = os.environ.get("VERSION", "v1")
LOCK = threading.Lock()
STATE = {"healthy": True, "failure": False, "calls": 0, "flaky": {}}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def reply(self, status, data):
        body = json.dumps(data).encode()
        try:
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Backend-Instance", INSTANCE)
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            # Expected when Envoy times out before this teaching server finishes.
            pass

    def do_GET(self):
        url = urlsplit(self.path)
        query = parse_qs(url.query)
        with LOCK:
            healthy = STATE["healthy"]
            failure = STATE["failure"]
            if url.path != "/health":
                STATE["calls"] += 1
            calls = STATE["calls"]
        if url.path == "/health":
            return self.reply(200 if healthy else 503, {"healthy": healthy})
        if url.path == "/state":
            return self.reply(200, {"instance": INSTANCE, "healthy": healthy,
                                    "failure": failure, "calls": calls})
        status = 503 if failure else 200
        attempt = 1
        if url.path == "/slow":
            delay = min(5000, max(0, int(query.get("ms", ["1000"])[0])))
            time.sleep(delay / 1000)
        if url.path == "/flaky":
            key = self.headers.get("X-Test-Id", "manual")
            with LOCK:
                attempt = STATE["flaky"].get(key, 0) + 1
                STATE["flaky"][key] = attempt
            if attempt <= int(query.get("fail_first", ["1"])[0]):
                status = 503
        if url.path.startswith("/status/"):
            status = int(url.path.rsplit("/", 1)[1])
        self.reply(status, {"instance": INSTANCE, "version": VERSION,
                            "path": self.path, "host": self.headers.get("Host"),
                            "request_id": self.headers.get("X-Request-Id"),
                            "attempt": attempt,
                            "envoy_attempt": self.headers.get("X-Envoy-Attempt-Count"),
                            "calls": calls})

    def do_POST(self):
        if self.path != "/control":
            return self.reply(404, {"error": "unknown control endpoint"})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 <= size <= 4096:
                return self.reply(413, {"error": "control payload too large"})
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                raise ValueError("expected object")
        except (ValueError, TypeError):
            return self.reply(400, {"error": "expected JSON object"})
        with LOCK:
            if data.get("reset"):
                STATE.update(healthy=True, failure=False, calls=0, flaky={})
            for key in ("healthy", "failure"):
                if key in data:
                    STATE[key] = bool(data[key])
        self.reply(200, {"ok": True, "instance": INSTANCE})


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
    server.daemon_threads = True
    print(json.dumps({"listening": 8080, "instance": INSTANCE}), flush=True)
    server.serve_forever()
