#!/usr/bin/env python3
"""SignBridge Desk deployment proxy.

Serves index.html and forwards /api/* to https://api.sign-speak.com/v1/*
with the secret key from the SIGN_SPEAK_API_KEY environment variable.
The browser never sees the key. Stdlib only.

Run locally:  SIGN_SPEAK_API_KEY=<your-key> python3 proxy.py [port]
On a host (Render/Railway/etc.) set SIGN_SPEAK_API_KEY as a secret
environment variable and PORT is read automatically. The page detects
/healthz and connects live by itself; judges never see or type a key.
"""
import json, os, sys, time, urllib.error, urllib.request
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

KEY = os.environ.get("SIGN_SPEAK_API_KEY", "")
ROOT = Path(__file__).parent
ALLOWED_PREFIXES = ("/sign/translations", "/sign/generations", "/files",
                    "/audio/transcriptions", "/audio/speech", "/models")

class Handler(BaseHTTPRequestHandler):
    def _send(self, status, body, ctype="application/json", extra=None):
        try:
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    hits = deque()
    def _rate_ok(self):
        now = time.time()
        while self.hits and self.hits[0] < now - 60:
            self.hits.popleft()
        if len(self.hits) >= 120:
            return False
        self.hits.append(now)
        return True

    def do_GET(self):
        if self.path == "/healthz":
            return self._send(200, json.dumps(
                {"ok": True, "live": bool(KEY),
                 "app": "SignBridge Desk"}).encode())
        if self.path.startswith("/api/"):
            return self._proxy("GET")
        path = urlparse(self.path).path
        name = "index.html" if path in ("/", "/index.html") else path.lstrip("/")
        f = (ROOT / name).resolve()
        if ROOT not in f.parents and f != ROOT or not f.is_file():
            return self._send(404, b"not found", "text/plain")
        ctype = {".html": "text/html; charset=utf-8",
                 ".mp4": "video/mp4", ".js": "text/javascript",
                 ".css": "text/css"}.get(f.suffix, "application/octet-stream")
        data = f.read_bytes()
        rng = self.headers.get("Range", "")
        if rng.startswith("bytes="):
            try:
                a, _, b = rng[6:].partition("-")
                start = int(a) if a else 0
                end = int(b) if b else len(data) - 1
                end = min(end, len(data) - 1)
                return self._send(206, data[start:end + 1], ctype,
                    {"Content-Range": f"bytes {start}-{end}/{len(data)}",
                     "Accept-Ranges": "bytes"})
            except ValueError:
                pass
        self._send(200, data, ctype, {"Accept-Ranges": "bytes"})

    def do_POST(self):
        if self.path.startswith("/api/"):
            return self._proxy("POST")
        self._send(404, b"not found", "text/plain")

    def _proxy(self, method):
        if not self._rate_ok():
            return self._send(429, b'{"error":"rate limited, wait a minute"}')
        if not KEY:
            return self._send(500, b'{"error":"SIGN_SPEAK_API_KEY not set on server"}')
        upstream_path = self.path[len("/api"):]
        if not upstream_path.startswith(ALLOWED_PREFIXES):
            return self._send(403, b'{"error":"path not allowed"}')
        length = int(self.headers.get("Content-Length") or 0)
        if length > 25 * 1024 * 1024:
            return self._send(413, b'{"error":"clip too large (25 MB max)"}')
        body = self.rfile.read(length) if length else None
        req = urllib.request.Request(
            "https://api.sign-speak.com/v1" + upstream_path, data=body, method=method)
        req.add_header("Authorization", "Bearer " + KEY)
        for h in ("Content-Type", "Idempotency-Key"):
            if self.headers.get(h):
                req.add_header(h, self.headers[h])
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *args):
                raise RuntimeError("redirect refused")
        try:
            with urllib.request.build_opener(NoRedirect()).open(req, timeout=120) as r:
                self._send(r.status, r.read(), r.headers.get("Content-Type", "application/json"))
        except urllib.error.HTTPError as e:
            self._send(e.code, e.read(), e.headers.get("Content-Type", "application/json"))
        except Exception as e:  # network failure, never leak the key
            self._send(502, ('{"error":"upstream failed: %s"}' % type(e).__name__).encode())

    def log_message(self, *args):
        pass

if __name__ == "__main__":
    if not KEY:
        print("Set SIGN_SPEAK_API_KEY in the environment first.", file=sys.stderr)
    port = int(sys.argv[1]) if len(sys.argv) > 1 else int(os.environ.get("PORT", "8000"))
    print(f"SignBridge Desk on http://localhost:{port}")
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
