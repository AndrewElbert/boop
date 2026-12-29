#!/usr/bin/env python3
"""receive_address.py - a one-time page for moving the robot's access point address
from a phone to this Mac over the home Wi-Fi.

  - the page exists only at /<one-time code>, for a few minutes, on the Wi-Fi address
  - it saves one valid address into ~/homelab/secrets/mcp-endpoint.txt, then shuts down
  - it never prints, logs or shows the address
  - it is plain http, so use it only on a home Wi-Fi you trust, never a public one

Run: python3.12 receive_address.py --ip MAC_IP --code CODE
"""
import argparse
import hmac
import os
import re
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

PAGE = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Robot address</title>
<style>body{font:18px system-ui;max-width:32rem;margin:2rem auto;padding:0 1rem}
textarea,button{font:inherit;width:100%%;box-sizing:border-box;padding:.7rem;border-radius:.6rem}
textarea{height:9rem;font-size:16px}button{margin-top:1rem;border:0;background:#1d5fd1;color:#fff}</style>
<h1>%s</h1><p>%s</p>%s</html>"""
FORM = """<form method="post"><textarea name="a" autocomplete="off" autocapitalize="off"
autocorrect="off" spellcheck="false" aria-label="Access point address" placeholder="wss://..."></textarea>
<button>Save on the Mac</button></form>"""


def problem_with(text):
    if not text:
        return "The box was empty."
    if re.search(r"\s", text):
        return "There is a space or a line break in it. Copy only the address."
    parts = urlsplit(text)
    if parts.scheme != "wss" or not parts.hostname:
        return "It should start with wss://"
    if "token=" not in parts.query:
        return "The token part is missing. Copy the whole address."
    return None


def save(text, path):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent)   # created readable by this user only
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text + "\n")
    os.replace(tmp, path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ip", required=True)
    ap.add_argument("--port", type=int, default=8099)
    ap.add_argument("--code", required=True)
    ap.add_argument("--minutes", type=float, default=20)
    ap.add_argument("--file", type=Path, default=Path.home() / "homelab/secrets/mcp-endpoint.txt")
    args = ap.parse_args()
    state = {"wrong": 0, "saved": False}

    class Handler(BaseHTTPRequestHandler):
        timeout = 15

        def log_message(self, *a):
            pass

        def reply(self, status, title, text, extra=""):
            body = (PAGE % (title, text, extra)).encode()
            self.send_response(status)
            for k, v in (("Content-Type", "text/html; charset=utf-8"), ("Content-Length", str(len(body))),
                         ("Cache-Control", "no-store"), ("Referrer-Policy", "no-referrer")):
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def code_ok(self):
            if hmac.compare_digest(self.path.strip("/").encode(), args.code.encode()):
                return True
            if self.path != "/favicon.ico" and not self.path.startswith("/apple-touch-icon"):
                state["wrong"] += 1
            self.reply(404, "Nothing here", "Check the link.")
            if state["wrong"] >= 20:
                print("STOPPED: too many wrong links.", flush=True)
                stop()
            return False

        def do_GET(self):
            if self.code_ok():
                print("The page was opened.", flush=True)
                self.reply(200, "Robot address", "Paste the access point address, then tap Save.", FORM)

        def do_POST(self):
            if not self.code_ok():
                return
            size = int(self.headers.get("Content-Length") or 0)
            if size > 16384:
                return self.reply(413, "Too long", "That is not the address.", FORM)
            text = parse_qs(self.rfile.read(size).decode("utf-8", "replace")).get("a", [""])[0].strip()
            bad = problem_with(text)
            if bad:
                print("Not saved: " + bad, flush=True)
                return self.reply(400, "Not saved", bad, FORM)
            save(text, args.file)
            state["saved"] = True
            print("SAVED: %d characters, host %s" % (len(text), urlsplit(text).hostname), flush=True)
            self.reply(200, "Saved", "It is on the Mac. You can close this page.")
            stop()

    server = HTTPServer((args.ip, args.port), Handler)

    def stop():
        threading.Thread(target=server.shutdown, daemon=True).start()

    timer = threading.Timer(args.minutes * 60, stop)
    timer.daemon = True
    timer.start()
    print("Waiting on port %d." % args.port, flush=True)
    server.serve_forever()
    server.server_close()
    print("Page closed." if state["saved"] else "Page closed, nothing saved.", flush=True)


if __name__ == "__main__":
    main()
