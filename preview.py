#!/usr/bin/env python3
"""preview.py - Boop's face and screens in the browser, with made-up examples. No robot and no packages needed. Ctrl+C ends it."""
import http.server
from pathlib import Path

BOOP = Path(__file__).resolve().parent / "robot/boop"
FILES = {"/": ("web/preview.html", "text/html; charset=utf-8"), "/boop.js": ("web/boop.js", "text/javascript"), "/boop-sample.js": ("tools/sample.mjs", "text/javascript"),
         "/boop.wasm": ("web/boop.wasm", "application/wasm"), "/icon.svg": ("../app/icon.svg", "image/svg+xml")}


class Page(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        name, kind = FILES.get(self.path.split("?")[0], (None, None))
        if not name:
            return self.send_error(404)
        body = (BOOP / name).read_bytes()
        self.send_response(200); self.send_header("Content-Type", kind); self.send_header("Content-Length", str(len(body))); self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


print("Open http://localhost:8000 in your browser. The mouse is a finger.")
http.server.ThreadingHTTPServer(("127.0.0.1", 8000), Page).serve_forever()
