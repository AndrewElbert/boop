"""pocket.py - messages from the robot to your phone, with the free app "ntfy" (Android and iPhone, no account).

    robot phone-alerts          make a private channel and show how to connect the phone
    robot phone-alerts off      switch it off and forget the channel

The channel's name is the password: whoever knows it can read the messages. It is long and random and stands in
~/homelab/secrets/phone-alerts.txt. The messages go through the server ntfy.sh, which keeps them for 12 hours.
What is sent: what somebody asks the robot to send, reminders and warnings that nobody heard at home, and "ring my phone".
"""
import asyncio
import io
import json
import logging
import os
import secrets
import subprocess
import sys
import urllib.request
from pathlib import Path

import web

log = logging.getLogger("pocket")
FILE = Path("~/homelab/secrets/phone-alerts.txt").expanduser()
SERVER = "https://ntfy.sh"
LETTERS = "abcdefghjkmnpqrstuvwxyz23456789"                      # without the ones that look alike


class Pocket:
    def __init__(self, store=None, file=FILE):
        self.store, self.file = store, Path(file)

    @property
    def topic(self):
        try:
            return self.file.read_text().strip()
        except OSError:
            return ""

    @property
    def ready(self):
        return bool(self.topic)

    def _post(self, body):
        request = urllib.request.Request(SERVER, data=json.dumps(body).encode(), headers={"User-Agent": web.AGENT, "Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=6) as answer:
            return answer.status

    async def send(self, text, title="Boop", loud=3, link=""):
        """One message. The channel's name travels inside the message, never in the address, so it does not land in anybody's log."""
        if not self.ready:
            raise web.Trouble("The phone is not connected yet. On the laptop, open the Terminal and type: robot phone-alerts.")
        body = {"topic": self.topic, "title": title[:60], "message": str(text).strip()[:1500], "priority": max(1, min(5, loud)), "tags": ["robot"]}
        if link:
            body["click"] = link
        try:
            await asyncio.to_thread(self._post, body)
        except Exception as e:
            log.warning("no message to the phone: %s", type(e).__name__)
            raise web.Trouble("The message did not get out. The internet may be slow.") from None

    async def ring(self, times=6, pause=4.0):
        """Make noise, so somebody finds the phone."""
        for n in range(times):
            await self.send("Here I am! You were looking for your phone." if n == 0 else "Ring, ring! (%d)" % (n + 1), "Boop found your phone", 5)
            if n < times - 1:
                await asyncio.sleep(pause)

    async def missed(self, text):
        """Something rang at home and nobody was there."""
        if self.ready:
            try:
                await self.send(text, "Boop, from home", 4)
                return True
            except web.Trouble:
                pass
        return False


# ---------------------------------------------------------------- for people at the Mac
PAGE = """<!doctype html><meta charset="utf-8"><title>Phone alerts</title>
<style>body{{font:19px/1.5 -apple-system,sans-serif;background:#12101c;color:#eee;display:grid;place-items:center;min-height:95vh;margin:0}}
main{{max-width:980px;display:flex;gap:48px;align-items:center;padding:32px}}.c{{background:#fff;border-radius:24px;padding:20px}}.c svg{{display:block;width:320px;height:320px}}h1{{margin:0 0 12px}}li{{margin:10px 0}}
code{{font:600 21px ui-monospace,monospace;background:#2a2540;padding:3px 9px;border-radius:8px;user-select:all}}small{{color:#aaa}}</style>
<main><div class="c">{code}</div><div><h1>Messages from the robot on your phone</h1><ol><li>Install the free app <b>ntfy</b> (Play Store or App Store). No account needed.</li>
<li><b>Android:</b> point the camera at the code and open it with ntfy.<br><b>iPhone:</b> open ntfy, tap <b>+</b> and type this channel name:<br><code>{topic}</code></li>
<li>Allow notifications when the phone asks.</li><li>Go back to the Terminal and press Enter: a test message arrives.</li></ol>
<small>The channel name is a password: don't post a photo of this page.<br>The messages go through ntfy.sh, which keeps them for 12 hours.</small></div></main>"""


def main():
    import segno
    from store import Store
    what, me = (sys.argv[1:] or [""])[0], Pocket()
    if what == "off":
        FILE.unlink(missing_ok=True)
        print("Phone alerts are off, and the channel is forgotten.")
        return 0
    if what:
        print(__doc__)
        return 0
    if not me.ready:
        FILE.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with os.fdopen(os.open(FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
            f.write("robot-" + "-".join("".join(secrets.choice(LETTERS) for _ in range(5)) for _ in range(4)) + "\n")
    out, path = io.BytesIO(), Store().folder / "phone-alerts.html"
    segno.make("ntfy://ntfy.sh/%s?display=Boop" % me.topic, error="m").save(out, kind="svg", border=1, xmldecl=False, svgns=True, scale=10, omitsize=True)
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        f.write(PAGE.format(code=out.getvalue().decode(), topic=me.topic))
    subprocess.run(["/usr/bin/open", str(path)])
    print("The steps are on this Mac's screen.")
    try:
        input("When the phone shows the channel, press Enter for a test message: ")
        asyncio.run(me.send("It works! I can reach you now.", "Hello from Boop"))
        print("Sent. If nothing arrives, check that ntfy may show notifications.\nTry it: \"Hi, Stack Chan ... send my shopping list to my phone\" or \"... where is my phone?\"")
    except web.Trouble as e:
        print(e)
        return 1
    except (EOFError, KeyboardInterrupt):
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
