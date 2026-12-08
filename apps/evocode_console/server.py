#!/usr/bin/env python3
"""EvoCode V4 zero-cost unified console.

Loopback-only static console + sanitized read-only JSON APIs. It never calls a
model and never exposes provider/master keys.
"""
from __future__ import annotations

import argparse
import json
import mimetypes
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

APP = Path(__file__).resolve().parent
STATIC = APP / "static"
sys.path.insert(0, str(APP))

import data  # noqa: E402

SECTIONS = {"overview", "coding", "workflows", "evolution", "evaluation"}
PAGES = {"overview", "coding", "workflows", "evolution", "evaluation"}


class Handler(BaseHTTPRequestHandler):
    server_version = "EvoCodeConsole/1.0"

    def log_message(self, fmt, *args):
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def _send(self, code: int, body: bytes, content_type: str, cache: str = "no-store"):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, payload):
        self._send(200, json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                   "application/json; charset=utf-8")

    def _static(self, name: str):
        target = (STATIC / name).resolve()
        if not str(target).startswith(str(STATIC.resolve())) or not target.is_file():
            self._send(404, b"not found", "text/plain; charset=utf-8")
            return
        ctype = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
        self._send(200, target.read_bytes(), ctype)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        try:
            if path == "/health":
                self._json({"ok": True, "service": "evocode-console", "model_calls": 0,
                            "version": "v4-p0"})
                return
            if path == "/api/all":
                self._json(data.all_data())
                return
            if path == "/api/run/plan":
                self._json(data.run_plan())
                return
            if path.startswith("/api/evidence/"):
                payload = data.evidence(unquote(path.split("/api/evidence/", 1)[1]))
                if isinstance(payload, dict) and payload.get("error"):
                    self._send(404, json.dumps(payload).encode("utf-8"), "application/json; charset=utf-8")
                else:
                    self._json(payload)
                return
            if path.startswith("/api/"):
                section = path.split("/api/", 1)[1].strip("/")
                if section in SECTIONS:
                    if not (Path(__file__).resolve().parents[2] / "artifacts").exists() and data.SNAPSHOT.exists():
                        self._json(data.snapshot_section(section))
                    else:
                        self._json(getattr(data, section)())
                    return
                self._send(404, json.dumps({"error": "unknown section"}).encode("utf-8"),
                           "application/json; charset=utf-8")
                return
            if path in ("/", "/index.html"):
                self._static("index.html")
                return
            if path.strip("/") in PAGES:
                self._static("index.html")
                return
            if path.startswith("/assets/"):
                self._static(path.lstrip("/"))
                return
            self._send(404, b"not found", "text/plain; charset=utf-8")
        except Exception as e:
            self.log_message("error: %s", e)
            self._send(500, json.dumps({"error": str(e)[:200]}).encode(), "application/json")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8010)
    args = ap.parse_args()
    httpd = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"EvoCode console: http://{args.host}:{args.port}/", flush=True)
    httpd.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
