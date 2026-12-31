"""remote.py - the robot's remote control: a page for the phone, and a big screen for this laptop.

    .venv/bin/python remote.py phone      shows a code on this Mac; scan it with the phone (same Wi-Fi)
    .venv/bin/python remote.py screen     opens the big screen in this Mac's browser
    .venv/bin/python remote.py preview    opens Boop's new face and screens in this Mac's browser (see boop/)
    .venv/bin/python remote.py newkey     makes a new key; all phones have to scan again (for a lost phone)

Who may use it: only a page that knows the secret key. The key stands behind the # of the link. Browsers never send that part,
so it is in no log; the page hands it over in its first message. The pages load nothing from the internet.
service.py runs the server part (port 8095; 8090 is kept for the TV hub). What the pages and the server say to each other is in class Remote.
"""
import asyncio
import base64
import collections
import datetime as dt
import hmac
import html
import json
import logging
import os
import re
import secrets
import socket
import subprocess
import sys
import time
from pathlib import Path

import dance
import health
import monitor
import outings
import panel
import spotify
import web
from enough import enough
from powers import order
from times import say_rule

HERE = Path(__file__).resolve().parent
PORT = int(os.environ.get("ROBOT_PORT", "8095"))
ANSWERS = 15                                                      # seconds: what he says so long after a "stop" or "bye" is still the answer to it
FILES = {"/": ("remote.html", "text/html; charset=utf-8"), "/screen": ("screen.html", "text/html; charset=utf-8"), "/health": ("health.html", "text/html; charset=utf-8"),
         "/monitor": ("monitor.html", "text/html; charset=utf-8"),
         "/manifest.webmanifest": ("manifest.webmanifest", "application/manifest+json"), "/icon.svg": ("icon.svg", "image/svg+xml"),
         "/boop": ("boop/web/preview.html", "text/html; charset=utf-8"), "/boop.js": ("boop/web/boop.js", "text/javascript; charset=utf-8"), "/boop-sample.js": ("boop/tools/sample.mjs", "text/javascript; charset=utf-8"),
         "/boop.wasm": ("boop/web/boop.wasm", "application/wasm")}
POLICY = ("default-src 'none'; style-src 'unsafe-inline'; script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval'; img-src data: 'self'; connect-src 'self' ws:; "
          "manifest-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
PULSE = {"build", "up", "why", "crashes", "seconds", "pictures", "work", "worst", "page", "touches", "answer", "slowest", "lost", "stuck", "inside", "lowest", "outside", "saves", "battery", "plugged", "wifi", "light", "dark",
         "block", "dma", "dma_low", "mode", "tuned", "cost", "channel", "own", "thief", "took", "tired"}
log = logging.getLogger("remote")


COPY = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Personality</title>
<style>body{{font:18px/1.5 system-ui,sans-serif;background:#12101c;color:#eee;margin:0;padding:20px;max-width:640px;margin:auto}}textarea{{width:100%;height:50vh;box-sizing:border-box;border-radius:16px;border:0;padding:14px;font:15px/1.45 system-ui;background:#221f33;color:#eee}}
button{{font:700 20px system-ui;width:100%;padding:18px;margin:14px 0;border:0;border-radius:18px;background:#7a5cff;color:#fff}}p{{color:#bbb}}</style>
<h2>The robot's personality</h2><p>Copy it. Then open the StackChan World app, go to your robot's Personality (Set agent character), delete the old text, paste this one and save.</p>
<button id="b">Copy the text</button><textarea id="t" readonly>{text}</textarea>
<script>b.onclick=()=>{{t.focus();t.select();t.setSelectionRange(0,t.value.length);b.textContent=document.execCommand("copy")?"Copied. Now paste it in the app.":"Hold a finger on the text, Select all, Copy";}}</script></html>"""


def small(message):
    """A message for Boop: every byte of it goes through his chip."""
    return json.dumps(message, ensure_ascii=False, separators=(",", ":"))


def on_foot(stop):
    """(Porter, 7) -> Porter, 7 min"""
    return "%s, %d\u00a0min" % stop if stop else ""


def key_of(folder, new=False, name="remote.key"):
    """The secret key of the phones, or Boop's own (robot.key); made on first use."""
    path = Path(folder) / name
    if new or not path.exists():
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(secrets.token_urlsafe(18))
        os.chmod(path, 0o600)
    return path.read_text().strip()


class Remote:
    """page -> server   first {"key", "role"}, then commands {"do": name, ...}: every method called do_<name> below is one
    server -> page   welcome (what there is to choose from), state (how things are now), talk (heard, said, tool, mac, woke),
                     note (the answer to a command), cover (the picture of the album that is on)
    A page with the role "boop" is the preview of Boop's own screen: it gets the short messages from panel.py instead.
    A page with the role "health" (app/health.html) hears what he does the moment it changes (now), and asks for all the rest with do_health. That answer goes only to the page that asked.
    The role "robot" is the real one. It has a key of its own, which only opens this door, and it may only send what stands in MAY."""
    MAY = {"cancel", "heard", "snooze", "message", "read", "remind", "music", "volume", "spot", "going", "words", "dreamed", "danced", "pulse", "felt"}

    def __init__(self, store, room, clock, soul, powers, link, director=None):
        self.store, self.room, self.clock, self.soul, self.powers, self.link, self.director = store, room, clock, soul, powers, link, director
        self.nerve, self.memory = room.nerve, powers.memory
        self.open, self.recent, self.changed, self.last = {}, collections.deque(maxlen=40), asyncio.Event(), ""
        self.sky, self.sky_at, self.jobs = None, -1e9, set()
        self.trains, self.trains_at, self.alerts, self.alerts_at = [], -1e9, [], -1e9
        self.view, self.shown, self.outings_at, self.words_at = None, {}, -1e9, -1e9                  # for Boop's own screen: the weather, what it knows already
        self.forecast, self.picks = None, None                                    # the whole forecast, and what is going on this weekend
        self.spotify, self.painted = powers.spotify, ""                           # the songs; the cover that the pages know
        self.spotify.listeners.append(self.changed.set)
        self.dancer = powers.dancer                               # he dances to a song (dance.py)
        self.dancer.show, self.dancer.screens = self._boop, self._boops
        self.dancer.listeners.append(self.changed.set)
        self.eyes = powers.eyes                                   # his camera (eyes.py)
        self.eyes.send = self.eyes.show = self.tune               # who is there, and a drawing of them: for the robot alone, not for a preview in a browser
        self.eyes.stop_wanted = lambda: self.nerve.state == "speaking" or any(not r["heard"].is_set() for r in self.clock.ringing.values())
        self.eyes.talks = lambda: self.nerve.awake
        self.eyes.lively = lambda: self.nerve.awake or bool((self.room.on() or {}).get("playing"))
        self.eyes.listeners.append(self._saw)
        self.enough, self.enough_at = "", -1e9                    # they have said "stop" or "bye", and when
        self.sunrise = -1e9                                       # when the words for today were said out loud for the last time
        self.pulses, self.paired_at = collections.deque(maxlen=200), -1e9          # how the robot feels from the inside; when it was told where this Mac lives
        self.health = self.tries = None                           # the notebook of all days (health.py) and what was tried (trials.py), when there is one
        self.did, self.report, self.told = None, 0.0, None        # the last tool that worked for him, his last report, and what the pages about his health were told
        self.gone, self.here = {"line": 0, "cloud": 0}, time.time()                 # since when a line is gone, 0 while it is there; since when his line is there
        self.facts, self.facts_at, self.asking = None, 0.0, asyncio.Lock()          # what the headline has to know from the notebook
        self.asked = -1e9                                         # when somebody has asked for something for the last time, with a word or a finger
        powers.morning.listeners.append(self._words)
        self.nerve.listeners.append(self._robot)
        room.listeners.append(lambda style, text: self._talk("mac", text))
        powers.listeners.append(lambda name, given, text, took: self._used(name, given, took))
        powers.listeners.append(lambda name, given, text, took: self._did(name, text, took))
        if director:
            director.listeners.append(self.changed.set)

    # ---------------------------------------------------------------- what the pages see
    def _robot(self, kind, text):
        if kind == "homeless":
            return self._pair()
        if kind in ("heard", "said", "woke"):
            self._talk(kind, text)
        self._enough(kind, text)
        previews = self._boops(real=False)                      # the real one has its talk first hand
        if previews:
            if kind == "heard":
                self._boop({"t": "heard", "text": panel.clip(text, 90)}, previews), self._boop({"t": "mode", "name": "thinking"}, previews)
            elif kind == "said":
                self._boop({"t": "feel", "name": panel.feeling(text)}, previews), self._boop({"t": "says", "text": panel.clip(text, 500)}, previews)
            else:
                self._boop({"t": "mode", "name": self.nerve.state if self.nerve.state in ("listening", "speaking") else "idle"}, previews)
        self.changed.set()

    def _enough(self, kind, text):
        """"Stop", "quiet", "bye" (enough.py): the cloud would answer that with one more speech. It says that he speaks before his first word is here, so he hangs up and nobody hears it."""
        if kind == "heard":
            self.enough, self.enough_at = enough(text), time.monotonic()
            if self.enough == "stop":
                self._still()
        elif kind == "woke" or (kind, text) == ("state", "idle"):                                        # somebody calls him again, or it has worked
            self.enough = ""
        if self.enough and self.nerve.state == "speaking" and time.monotonic() - self.enough_at < ANSWERS:
            self.tune({"t": "sign", "name": "palm"})             # for his chip that is an open hand: silent at once, and the talk is over
            if kind == "state":
                log.info("a word silences him, %.1f s after it was heard: %s", time.monotonic() - self.enough_at, self.enough)                # stop or bye, never what they said

    def _still(self):
        """An open hand, or the word for it: what rings is quiet now. If nothing rings, what plays."""
        self.asked = time.monotonic()
        if not self.clock.stop():
            self.keep(self.powers.quiet())
        self.changed.set()

    def _pair(self):
        """Boop's own program asks through the USB cable where this Mac lives. The answer takes the same way, so nobody else can hear the key."""
        if time.monotonic() - self.paired_at < 10:
            return
        self.paired_at = time.monotonic()
        try:
            home = "boop home %s %d %s %s" % (my_name(), PORT, self.robot_key, my_address())
        except (OSError, subprocess.SubprocessError) as e:
            return log.warning("no network here, so Boop cannot be told where to call: %s", type(e).__name__)
        log.info("Boop asked where this Mac lives. %s", "It knows now" if self.nerve.write(home) else "The cable did not take the answer")

    def _used(self, tool, given, took=0):
        self.asked = time.monotonic()
        self._talk("tool", tool)
        page = panel.page_for(tool, given, (self.powers.spots.screen(self.store.now()) or {}).get("name", ""))
        if page and self.sunrise < time.monotonic() - took - 0.1:                                # when this answer brought the words for today, too, the sunrise stays
            self._boop({"t": "show", "page": page, "to": panel.asked_for(given, self.shown.get("trains", {}).get("rows", [])) if tool == "trains" else ""})

    def _did(self, tool, text, took):
        self.did = {"name": tool, "took": round(took, 1), "good": not health.FAULTS.search(text), "at": round(time.time())}

    async def _facts(self):
        """What the two big words of the window about him have to know from the notebook. Every 20 seconds while such a page is open, and after each of his reports, also when nobody looks: that is when
        it is noted since when he is well. It runs beside the loop: with a month in the notebook it takes half a second, and Boop's own line must not wait for it."""
        async with self.asking:                                   # a page that has just come waits for the look that is on its way, instead of going without
            if self.tries and ("health" in self.open.values() and time.time() - self.facts_at > 20 or self.facts_at < self.report):
                self.facts_at = time.time()
                self.facts = await asyncio.to_thread(lambda: monitor.note(self.tries, monitor.slow(self.tries)))
                self.changed.set()

    def moment(self):
        """What he does right now, for the pages about his health, and the headline (monitor.py). Never what somebody said. It goes out only when it changes, so a quiet hour costs nothing."""
        n, now, facts = self.nerve, time.time(), self.facts
        there = n.wifi or n.attached and not n.own and not (facts and now - facts["heard"] < health.DAY)       # M5Stack's program has no line to this Mac, but the cable shows that he lives
        if there and self.gone["line"]:
            self.here = now
        for line, on in (("line", there), ("cloud", self.link.state == "on")):
            self.gone[line] = 0 if on else self.gone[line] or now
        what = n.state if n.awake and n.state != "connecting" else "here" if n.wifi else "away"
        if what == "listening" and n.talk and n.talk[-1][1] == "heard" and now - n.talk[-1][0] < 12:
            what = "thinking"
        did = self.did or facts and facts["did"]                  # after a restart of the brain the notebook still knows
        head = facts and monitor.headline(dict(facts, now=now, what=what, busy=self.powers.busy, last=did, here=self.here, **self.gone))
        return {"type": "now", "what": what, "busy": self.powers.busy, "cloud": not self.gone["cloud"], "report": round(self.report or facts and facts["heard"] or 0), "did": did or None, "head": head}

    def _saw(self, what, more):
        """He has seen something. His face answers by itself; here is only what this Mac has to do: an open hand stops whatever rings or plays. (While he talks he stops by himself: boop_robot.cc.)"""
        if (what, more) == ("sign", "palm"):
            self._still()

    def _words(self):
        """The words for today are being said out loud: Boop's screen shows the sunrise to them."""
        self.sunrise = time.monotonic()
        self._boop(panel.words(self.powers.morning, self.store.now())), self._boop({"t": "show", "page": "Words", "to": "aloud"})
        self.changed.set()

    def _boops(self, real=True):
        """Boop's own screens: the previews in a browser and, when real, the robot itself."""
        return [c for c, role in self.open.items() if role == "boop" or real and role == "robot"]

    def _boop(self, message, to=None):
        from websockets.asyncio.server import broadcast
        broadcast(self._boops() if to is None else to, small(message))

    def _waits(self, subject):
        """While he speaks his chip has the least time, and a message makes him draw the whole page again: what came by itself waits until he has finished, and then only the newest of it goes out.
        Never late: alarms and timers, and what somebody has just asked for (only the big picture of an album is). A turn that the cloud never ends holds nothing up for longer than 45 seconds."""
        n, now = self.nerve, time.monotonic()
        if self.dancer.now and subject not in ("ring", "timers", "hello"):      # he dances: half a minute in which every picture counts
            return True
        return n.state == "speaking" and now - n.since < 45 and subject not in ("ring", "timers", "hello") and (now - self.asked > 2 or subject == "cover")

    def line_of_boop(self):
        """The line to the real robot, or None. A new one means that he may have started again."""
        return next((c for c, role in self.open.items() if role == "robot"), None)

    def tune(self, message):
        """For the real robot alone: numbers that he can change while he runs (trials.py), or a drawing. False when he isn't there."""
        line = self.line_of_boop()
        if line is not None:
            self._boop(message, [line])
        return line is not None

    def _talk(self, kind, text):
        entry = {"kind": kind, "text": text, "at": round(time.time(), 1)}
        self.recent.append(entry)
        self._send(dict(entry, type="talk"))
        self.changed.set()

    def _send(self, message):
        pages = [c for c, role in self.open.items() if role not in ("boop", "robot", "health")]
        if pages:
            from websockets.asyncio.server import broadcast
            broadcast(pages, json.dumps(message, ensure_ascii=False))

    def welcome(self):
        import stage
        import synth
        from audio import LANGUAGES, STYLES
        return {"type": "welcome", "name": self.powers.settings.get("name", "Boop"), "faces": list(stage.FACES),
                "colours": {k: v for k, v in stage.COLOURS.items() if k != "black"}, "styles": [s for s in STYLES if s != "call"] + list(LANGUAGES), "effects": list(synth.EFFECTS), "calm": list(synth.AMBIENT),
                "dances": [{k: d[k] for k in ("id", "name", "steps")} for d in dance.DANCES], "talk": list(self.recent)}

    def state(self):
        from soul import level_of
        c, s, me, now = self.clock, self.store, self.soul.today(), self.store.now()
        level, need = level_of(me["points"])
        home = self.powers.settings.get("home")
        when = lambda text: dt.datetime.fromisoformat(text).timestamp()
        return {
            "type": "state", "cloud": self.link.state, "cable": self.nerve.attached, "restart": self.nerve.can_restart, "robot": self.nerve.state, "app": self.nerve.app,
            "stage": self.director.state if self.director else "off", "way": self.nerve.way(),
            "music": self.room.on(), "volume": self.room.volume, "dancing": self.dancer.now["id"] if self.dancer.now else "", "songs": {"hint": self.spotify.hint(), "picks": [name for _, name in self.spotify.picks(now)],
                                                                           "own": [{"name": k, "title": v["title"]} for k, v in self.spotify.book["names"].items()]},
            "reminders": [{"id": i["id"], "kind": i["kind"], "what": i["what"], "at": when(i["at"]), "made": when(i["made"]), "repeat": i["repeat"], "again": say_rule(i["repeat"]), "label": c.label(i, now)} for i in c.waiting()[:40] if i["kind"] != "news"],
            "ringing": [{"id": r["item"]["id"], "what": r["item"]["what"], "kind": r["item"]["kind"]} for r in c.ringing.values() if r["item"]["kind"] != "chat" and not r["heard"].is_set()],
            "facts": [{"id": f["id"], "text": "A secret. The robot keeps it to itself." if f.get("hush") else f["text"], "about": "" if f.get("hush") else f["about"], "at": f["at"][:10]} for f in sorted(self.memory.live(), key=lambda f: f["at"], reverse=True)[:300]],
            "people": list(self.memory.people), "lists": {k: v for k, v in s.doc("lists", {}).items() if v}, "eyes": {"may": self.eyes.may, "works": not self.eyes.missing},
            "mail": [{"id": m["at"], "to": m["to"], "from": m["from"], "text": m["text"], "delivered": bool(m.get("delivered"))} for m in s.doc("messages", [])[-30:]],
            "soul": {"mood": me["mood"], "why": me["why"], "level": level, "title": self.soul.title(level), "need": need, "streak": me["streak"]},
            "home": "%s, %s" % (home["name"], home["region"]) if home else "", "weather": self.sky,
            "trains": self.trains, "alerts": self.alerts, "chores": [text for _, text in self.powers.logbook_.due(now)][:5],
            "events": self.powers.outings.page(), "spot": self.powers.spots.page(s.now()), "words": self.powers.morning.page()}

    async def _weather(self):
        """The big screen shows the sky over the home town. Asked for at most every fifteen minutes, and only while somebody looks."""
        home = self.powers.settings.get("home")
        if not home or not self.open or time.monotonic() - self.sky_at < 900:
            return
        self.sky_at = time.monotonic()
        try:
            self.sky = await web.sky(home)
            self.forecast = await web.forecast(home) if self._boops() else None
            self.view = panel.sky(self.forecast, home) if self._boops() else None
        except web.Trouble:
            self.sky_at -= 600                                 # try again in five minutes
        self.changed.set()

    async def _trains(self):
        """The next trains at their own stops, twice a minute, and only while somebody looks. Times that are too old go away."""
        import mbta
        if not self.powers.settings.get("stops") or not self.open or time.monotonic() - self.trains_at < 30:
            return
        self.trains_at = time.monotonic()
        try:
            self.trains = await mbta.wall(self.powers.settings, self.store.now())
        except web.Trouble:
            self.trains = [r for r in self.trains if any(t > time.time() for s in r["stops"] for t in s["at"])]
            self.trains_at += 30
        self.changed.set()

    async def _alerts(self):
        """Weather warnings for the home town and trouble on their own lines."""
        import mbta
        import outlook
        home, own, now, out = self.powers.settings.get("home"), self.powers.settings.get("stops") or [], self.store.now(), []
        if not (home or own) or not self.open or time.monotonic() - self.alerts_at < 120:
            return
        self.alerts_at = time.monotonic()
        try:
            out += [{"kind": "weather", "title": w["event"], "text": outlook.span(w, now), "bad": w["severity"] in ("Extreme", "Severe")} for w in (await outlook.warnings(home, now))[:4]] if home else []
        except web.Trouble:
            out += [a for a in self.alerts if a["kind"] == "weather"]
        try:
            found = [a for a in await mbta.alerts(list(dict.fromkeys(e["route"] for e in own)), now) if a["now"] and not a["old"] and mbta.touches(a, own)] if own else []
            out += [{"kind": "trains", "title": "Trains", "text": web.clip(a["text"], 200), "bad": a["effect"] in mbta.CLOSED} for a in found[:3]]
        except web.Trouble:
            out += [a for a in self.alerts if a["kind"] == "trains"]
        self.alerts = out
        self.changed.set()

    async def _morning(self):
        """The words for the new day are chosen when somebody looks, or when the robot is asked."""
        if self.open and not self.powers.morning.have() and time.monotonic() - self.words_at > 60:
            self.words_at = time.monotonic()
            await self.powers.morning.today()
            self.changed.set()

    async def _outings(self):
        """Boop's screen shows what is going on this weekend. Looked up twice a day at most, and only while such a screen is open."""
        if not self._boops() or time.monotonic() - self.outings_at < (36000 if self.picks else 1800):
            return
        self.outings_at = time.monotonic()
        try:
            self.picks = await self.powers.outings.find(self.store.now(), "", "", quiet=True)
            await self.powers.spots.fresh(self.store.now())
            await self._ways(self.picks)
        except Exception as e:                                 # no list is no trouble
            log.info("no events for the screen: %s", type(e).__name__)
        self.changed.set()

    def keep(self, work):
        """Do it in the background. Python forgets a job that nobody holds on to."""
        job = asyncio.ensure_future(work)
        self.jobs.add(job)
        job.add_done_callback(self.jobs.discard)

    def _near(self, f):
        """How to get there: the T stop next to each of the picks whose place is known. Nobody has to be asked for these, so they are there from the first moment."""
        rows = f["rows"][:9] + f["also"]
        for r in rows:
            if r["at"] and "way" not in r:
                r["way"] = on_foot(outings.stop(r["at"]))
        return rows

    async def _ways(self, f):
        """The others have only an address. The map service wants no more than one question a second, so this takes a while.
        They go out all together: each change of this list is 4 kB for Boop, and just then he reads it out."""
        found = []
        for r in self._near(f):
            if "way" not in r:
                try:
                    found.append((r, on_foot(await self.powers.outings.stop_of(r))))
                except Exception:
                    found.append((r, ""))
                await asyncio.sleep(1.2)
        for r, way in found:
            r["way"] = way
        self.changed.set()

    def weekend(self, now):
        """The posters: what somebody has just asked for, otherwise the weekend."""
        last = self.powers.outings.last
        f = last if last and time.time() - last["at"] < 2700 else self.picks or last
        if f and self._boops():
            self._near(f)
        if f and f is last and self._boops() and any("way" not in r for r in f["rows"][:9]) and not f.get("walking"):
            f["walking"] = True                                 # look for the stops in the background, once
            self.keep(self._ways(f))
        going = {i["event"] for i in self.clock.book["items"] if i.get("event") and i["state"] != "cancelled"}        # also after the reminder has rung
        return panel.out(self.powers.outings, f, now, self.powers.spots.screen(now), going)

    # ---------------------------------------------------------------- the server
    async def run(self, stop):
        from websockets.asyncio.server import serve
        self.key, self.robot_key = key_of(self.store.folder), key_of(self.store.folder, name="robot.key")
        async with serve(self._visitor, "0.0.0.0", PORT, process_request=self._page, max_size=8000, max_queue=32, ping_interval=20, ping_timeout=25, server_header=None, compression=None):
            log.info("the phone page is on port %d", PORT)
            while not stop.is_set():
                self.changed.clear()
                begin = time.monotonic()
                for look in (self._weather, self._trains, self._alerts, self._outings, self._morning, self._facts):
                    self.keep(look())
                if any(role not in ("boop", "robot", "health") for role in self.open.values()):
                    state = self.state()
                    text = json.dumps(state, ensure_ascii=False, sort_keys=True)
                    if text != self.last:
                        self.last = text
                        self._send(dict(state, now=time.time()))
                    if self.spotify.picture and self.painted != self.spotify.picture["id"]:
                        self.painted = self.spotify.picture["id"]
                        self._send(self._cover())
                sick = [c for c, role in self.open.items() if role == "health"]
                told = self.moment()                            # also when nobody looks: it keeps the time when a line went away
                if sick and self.told != told and (self.facts or not self.tries):         # the first look into the notebook is still on its way: a page without a headline would only flicker
                    self.told = told
                    from websockets.asyncio.server import broadcast
                    broadcast(sick, json.dumps(dict(told, now=time.time())))
                if self._boops():
                    for m in panel.everything(self):
                        if self.shown.get(m["t"]) != m and not self._waits(m["t"]):
                            self.shown[m["t"]] = m
                            self._boop(m)
                waits = [asyncio.ensure_future(self.changed.wait()), asyncio.ensure_future(stop.wait())]
                await asyncio.wait(waits, timeout=1.0, return_when=asyncio.FIRST_COMPLETED)
                for w in waits:
                    w.cancel()
                await asyncio.sleep(max(0.02, begin + 0.2 - time.monotonic()))            # at most five times a second. But the first thing that happens goes out at once: a finger waits for it

    def _page(self, connection, request):
        from websockets.datastructures import Headers
        from websockets.http11 import Response
        path = request.path.partition("?")[0]
        if path == "/live":
            return None
        name, kind = FILES.get(path, ("", "text/plain"))
        try:
            status, reason, body = 200, "OK", (HERE / ("" if name.startswith("boop/") else "app") / name).read_bytes() if name else b""
            if path == "/personality":                         # not a secret, so it needs no key
                kind, body = "text/html; charset=utf-8", COPY.format(text=html.escape((HERE / "app" / "character.txt").read_text("utf-8").strip())).encode()
        except OSError:
            body = b""
        if not body:
            status, reason, kind, body = 404, "Not Found", "text/plain; charset=utf-8", b"Nothing here."
        return Response(status, reason, Headers({"Content-Type": kind, "Content-Length": str(len(body)), "Content-Security-Policy": POLICY, "X-Content-Type-Options": "nosniff",
                                                 "Referrer-Policy": "no-referrer", "Cache-Control": "no-cache", "Connection": "close"}), body)

    async def _visitor(self, connection):
        from websockets.exceptions import ConnectionClosed
        try:
            try:
                first = json.loads(await asyncio.wait_for(connection.recv(), 10))
                key = str(first.get("key", "")).encode()
                robot = hmac.compare_digest(key, self.robot_key.encode())
                good = robot or hmac.compare_digest(key, self.key.encode())
            except (ValueError, AttributeError, asyncio.TimeoutError):
                good = False
            if not good:
                log.warning("somebody without the right key was sent away")
                await asyncio.sleep(1)                         # guessing must be slow
                return await connection.close(4401, "wrong key")
            if robot:                                          # after a crash or a power cut its old line still looks alive for a while
                for old in [c for c, role in self.open.items() if role == "robot"]:
                    del self.open[old]
                    self.keep(old.close())
            elif len(self.open) >= 12:
                return await connection.close(4408, "too many pages")
            # asyncio wants small messages to leave at once (TCP_NODELAY), but on macOS it forgets the lines that come in: Python does not know their protocol there. Then the second of two
            # messages waits for the receipt of the first, and Boop's chip may take 250 ms to send one
            connection.transport.get_extra_info("socket").setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            self.open[connection] = role = "robot" if robot else first.get("role") if first.get("role") in ("screen", "boop", "health") else "phone"
            if robot:
                log.info("Boop's own screen is on the line")
                self.eyes.on_the_line(True)
                self.nerve.wifi = True
                self.nerve._touch()
            if role in ("boop", "robot"):
                self.sky_at, now = self.sky_at if self.view else -1e9, panel.everything(self)
                if len(self._boops()) == 1:
                    self.shown = {m["t"]: m for m in now}
                for m in now:
                    await connection.send(small(m))
                self.changed.set()
            elif role == "health":
                await self._facts()
                await connection.send(json.dumps(dict(self.moment(), now=time.time())))
            else:
                await connection.send(json.dumps(self.welcome(), ensure_ascii=False))
                await connection.send(json.dumps(dict(self.state(), now=time.time()), ensure_ascii=False))
                if self.spotify.picture:
                    await connection.send(json.dumps(self._cover()))
            async for raw in connection:
                if isinstance(raw, bytes):                     # a part of a picture. From nobody else than Boop himself
                    if robot:
                        self.eyes.piece(raw)
                    continue
                if robot or len(self.jobs) < 26:                # 20 wishes of the phone page, and the six looks around. Boop's own words get through even beside a phone page that hangs
                    self.keep(self._answer(connection, raw))
        except ConnectionClosed:
            pass
        finally:
            if self.open.pop(connection, None) == "robot":
                log.info("Boop's own screen has hung up")
                self.eyes.on_the_line(False)
                self.nerve.wifi = False
                self.nerve._touch()

    def _cover(self):
        """The cover travels on the same line as everything else: so only a page with the key sees what is on."""
        c = self.spotify.picture
        return {"type": "cover", "id": c["id"], "picture": "data:image/jpeg;base64," + base64.b64encode(c["page"]).decode()}

    async def _answer(self, connection, raw):
        from websockets.exceptions import ConnectionClosed
        text, good, role = "", True, self.open.get(connection)
        try:
            m = json.loads(raw)
            name = str(m.get("do", ""))
            work = getattr(self, "do_" + name, None) if re.fullmatch(r"[a-z]{2,12}", name) and (role != "robot" or name in self.MAY) else None
            text = await work(m) if work else "I don't know that button."
            good = bool(work)
            if name not in ("felt", "pulse"):                   # those two he sends by himself
                self.asked = time.monotonic()
        except Sorry as e:
            text, good = str(e), False
        except (ValueError, AttributeError, TypeError, KeyError) as e:
            log.info("a strange command: %s", type(e).__name__)
            text, good = "That did not make sense to me.", False
        except web.Trouble as e:
            text, good = str(e), False
        except Exception:
            log.exception("a button failed")
            text, good = "Something went wrong inside the laptop.", False
        self.changed.set()
        if isinstance(text, dict):                              # a whole message instead of a note
            try:
                return await connection.send(json.dumps(text, ensure_ascii=False))
            except ConnectionClosed:
                return
        boop = role in ("boop", "robot")
        if text and not (boop and good):                        # Boop's screen shows by itself what worked
            try:
                await connection.send(json.dumps({"t": "note", "text": panel.clip(text, 108)} if boop else {"type": "note", "text": text, "good": good}, ensure_ascii=False))
            except ConnectionClosed:
                pass

    # ---------------------------------------------------------------- from the robot itself
    async def do_felt(self, m):
        """What it hears, says and does. It sends the same as the USB cable tells, so it can stand anywhere in the house."""
        kind, text = _words(m, "kind", 10), _words(m, "text", 400)
        if kind in ("state", "heard", "said", "tool", "woke"):
            self.nerve.far(kind, text)

    async def do_pulse(self, m):
        """How it feels from the inside, once a minute: pictures, memory, battery, crashes. For 'robot status' and 'robot pulse'."""
        p = {k: v[:40] if isinstance(v, str) else v for k, v in m.items() if k in PULSE and isinstance(v, (int, float, str)) or k in ("stacks", "load", "tight") and isinstance(v, list) and len(v) < 9}
        if isinstance(v := m.get("voice"), list) and len(v) == len(health.TALK) and all(isinstance(x, int) and not isinstance(x, bool) for x in v):          # how he spoke: only in a minute in which somebody talked to him
            p["talk"] = dict(zip(health.TALK, v), way="websocket" if m.get("way") == "websocket" else "udp")
        before = self.pulses[-1] if self.pulses else {}
        if p.get("crashes", 0) > before.get("crashes", 0) and (before or p.get("up", 0) < 120 and p.get("why") in ("crash", "stuck", "weak")):            # the first report after a start of this brain also counts what was long ago
            log.warning("Boop's program has crashed and started again: %s", p.get("why"))
        if isinstance(m.get("steps"), list) and len(m["steps"]) < 12:               # how much memory was free at each stage of the start: only in the first report
            p["steps"] = [v for v in m["steps"] if isinstance(v, (int, float))]
        self.eyes.able = self.dancer.able = isinstance(e := m.get("eyes"), list)       # a program from before December 31, 2026 says nothing about its eyes, because it has none. And it knows only two dances
        if self.eyes.able and len(e) == 6 and all(isinstance(x, int) for x in e) and (e[0] or e[2]):
            self.eyes.felt = e                                    # how often he looked says when somebody was here, so that stands in no file. What went wrong does
            p["blind"], p["glance"], p["torn"], p["strip"] = e[2:]
        self.report = time.time()
        self.powers.pulse = dict(p, at=round(self.report), page=health.page(p))
        self.pulses.append(self.powers.pulse)
        if self.health:
            await asyncio.to_thread(self.health.pulse, self.powers.pulse)
        part = self.store.folder / "pulse.part"
        part.write_text(json.dumps(list(self.pulses)))
        os.replace(part, self.store.folder / "pulse.json")

    async def do_health(self, m):
        """Everything for the page about Boop's health: how he is, the curves of the last hours, what was tried."""
        if not self.tries:
            _sorry("Nobody keeps a book about Boop's health here.")
        import dashboard
        return await asyncio.to_thread(dashboard.everything, self.tries, _number(m, "hours", 3, 720, 24))

    async def do_watch(self, m):
        """The lower half of the window that is always open on this Mac: the day, what happened, the six parts, and the curve of one of them."""
        if not self.tries:
            _sorry("Nobody keeps a book about Boop's health here.")
        return await asyncio.to_thread(monitor.story, self.tries, str(m.get("stretch", "day")), m.get("part"))

    async def do_off(self, m):
        """The owner has switched him off, and says so in the window. No alarm until he is back."""
        return await self._said("off", "Good. No alarm until he is back.")

    async def do_leave(self, m):
        """Three tries have failed, and the owner leaves him as he is. The window stops asking. The brakes stay shut."""
        return await self._said("leave", "Good. He stays as he is.")

    async def _said(self, word, answer):
        if not self.tries:
            _sorry("Nobody keeps a book about Boop's health here.")
        await asyncio.to_thread(self.tries.h.note, "boop", word)
        self.facts_at = 0.0
        return answer

    # ---------------------------------------------------------------- the buttons
    async def do_say(self, m):
        from audio import LANGUAGES, STYLES
        text = _words(m, "text", 300) or _sorry("Type something first.")
        await self.room.say(text, m.get("style") if m.get("style") in STYLES or m.get("style") in LANGUAGES else "beep")

    async def do_ask(self, m):
        text = _words(m, "text", 300) or _sorry("Type a question first.")
        if self.director and self.director.on_stage:
            _sorry("It is on stage now and cannot listen. Open AI AGENT on the robot first.")
        if self.nerve.app == "LAUNCHER":
            _sorry("It is on its home screen and can't hear. Open AI AGENT on the robot first.")
        heard = await self.room.call_robot(text)
        if heard is False:
            _sorry("It did not wake up. Is AI AGENT open on the robot, and is it close to the laptop?")
        return "It heard you." if heard else "I asked it. Without the USB cable I can't see whether it heard."

    async def do_effect(self, m):
        import synth
        from words import closest
        await self.room.effect(closest(_words(m, "name", 40), synth.EFFECTS, 0.6) or _sorry("I don't have that sound."))

    async def do_music(self, m):
        """{"what": a wish} or {"act": pause, play, next, back or stop}"""
        what, act, number = _words(m, "what", 200), _words(m, "act", 10), 0
        if act and act not in ("play", "pause", "next", "back", "again", "stop", "louder", "quieter", "what"):
            _sorry("I don't know that button.")
        if not act:                                             # somebody typed "stop" or "louder" and not a wish
            act, number = order("play", what)
        if act in ("louder", "quieter", "volume"):
            return self.powers.turn(act, number)
        if act == "what":
            return "On now: %s." % self.room.on()["name"] if self.room.on() else "Nothing is playing."
        if act in ("next", "back", "again"):
            getattr(self.spotify, "before" if act == "back" and what else act)() or _sorry("No song is on.")
        elif act == "play" and self.room.song:
            problem, _ = await self.spotify.play()
            return "" if not problem else _sorry(_plain(problem))
        elif act == "pause" and self.spotify.playing:
            self.spotify.pause()
        elif act in ("stop", "pause"):
            return "It is quiet now." if await self.powers.quiet() else "Nothing was playing."
        else:
            problem, name = await self.powers.tune_in(what)
            return "Playing %s." % name if not problem else _sorry(_plain(problem))

    async def do_dance(self, m):
        """{"name": renegade, corvette or crank}, or {"act": "stop"}"""
        if _words(m, "act", 10) == "stop":
            self.dancer.over()
            return
        d = self.dancer.which(_words(m, "name", 20)) or _sorry("Boop doesn't know that dance.")
        problem = self.dancer.trouble(d)
        if problem:
            _sorry(_plain(problem))
        if self.nerve.awake:
            _sorry("Somebody talks to Boop right now.")
        soon = self.dancer.slowly() or "The song begins in a moment."
        self.keep(self.dancer.perform(d))
        return "%s, steps by %s. %s" % (d["name"], d["steps"], soon)

    async def do_danced(self, m):
        """Boop's own screen: somebody has touched him, or said his name. (all: he has danced to the end. Then the song ends by itself, and another screen may still dance.)"""
        if m.get("all"):
            self.dancer.finished()
        else:
            self.dancer.over()

    async def do_eyes(self, m):
        """{"open": true or false}: may he look? {"practice": seconds}: a drawn person instead of his camera, to measure what it costs"""
        if not self.eyes.able and m.get("open") is not False:
            _sorry("Boop's eyes come with his next program, and that one is not on him yet.")
        if "practice" in m:
            told = await self.eyes.rehearse(_number(m, "practice", 5, 600, 60)) or _sorry("Boop's screen has to be on the line for that, and nobody else may practice.")
            return {"type": "practice", **told, "chip": self.eyes.felt}
        if not isinstance(m.get("open"), bool):
            _sorry("Open or closed?")
        if m["open"] and self.eyes.missing:
            _sorry("The small program that looks at his pictures is missing on the laptop. Start him once with: robot again")
        self.eyes.let(m["open"])
        return "His eyes are open. A small green dot on his screen shows when he looks." if m["open"] else "His eyes are closed. His camera rests until somebody asks for a photo."

    async def do_playlist(self, m):
        """Keep a playlist under a name ({"name", "link"}), or forget it ({"drop"})."""
        gone = _words(m, "drop", 30)
        if gone:
            return "Forgotten: %s." % gone if self.spotify.drop(gone) else _sorry("That one is already gone.")
        problem, title = await self.spotify.save(_words(m, "name", 40), _words(m, "link", 300))
        return "Saved: %s. Now say: play %s." % (title, list(self.spotify.book["names"])[-1]) if not problem else _sorry(problem)

    async def do_volume(self, m):
        self.room.set_volume(_number(m, "level", 0.05, 1.0))

    def _puppet(self):
        if not (self.director and self.director.on_stage):
            _sorry("The robot is not on stage. On the robot: %s, then open DANCE." % self.nerve.way())
        return self.director.puppet

    async def do_head(self, m):
        await self._puppet().set(yaw=_number(m, "yaw", -45, 45), pitch=_number(m, "pitch", 5, 45))

    async def do_feel(self, m):
        await self._puppet().set(feel=_words(m, "name", 20))

    async def do_light(self, m):
        left, right = str(m.get("left", ""))[:20], str(m.get("right") or m.get("left", ""))[:20]
        await self._puppet().set(light="auto" if left == "auto" else (left, right))

    async def do_events(self, m):
        found = await self.powers.outings.find(self.store.now(), _words(m, "when", 40), _words(m, "what", 60))
        return "" if found["rows"] else _sorry("I found nothing. Try another day or another kind.")

    async def do_remind(self, m):
        kind = m.get("kind") if m.get("kind") in ("timer", "alarm", "reminder", "chat") else ""
        what, when = _words(m, "what", 140), _words(m, "when", 80)
        item, problem = self.clock.add(what or kind or "timer", when or what, _words(m, "repeat", 40), kind)
        return "Set: %s." % self.clock.label(item) if item else _sorry(problem.replace("Ask when, for", "For").replace("Ask for a new time.", ""))

    async def do_cancel(self, m):
        items = [i for i in self.clock.waiting() if str(i["id"]) == str(m.get("id"))] or _sorry("That one is already gone.")
        self.clock.cancel(items)
        return "Cancelled: %s." % items[0]["what"]

    async def do_heard(self, m):
        self.clock.stop()

    async def do_snooze(self, m):
        made = self.clock.snooze(int(_number(m, "minutes", 1, 180, 10)))
        return "It rings again %s." % self.clock.label(made[0]).replace(made[0]["what"], "", 1).strip() if made else _sorry("Nothing is ringing.")

    async def do_remember(self, m):
        state, _ = self.memory.add(_words(m, "text", 300))
        if state in ("secret", "empty"):
            _sorry("That looks like a password or a card number. I don't keep those." if state == "secret" else "Type what I should remember.")
        return "I knew that already." if state == "known" else "Saved."

    async def do_forget(self, m):
        return "Forgotten." if self.memory.drop(m.get("id")) else _sorry("That one is already gone.")

    async def do_undo(self, m):
        f = self.memory.undo() or _sorry("There is nothing to bring back.")
        return "It is back." if f.get("hush") else "It is back: %s" % f["text"]

    async def do_message(self, m):
        to, text = _words(m, "to", 30), _words(m, "text", 400)
        if not to or not text:
            _sorry("I need a name and a message.")
        await self.powers.message(to, text, _words(m, "sender", 30))
        return "I will tell %s." % to

    async def do_unsend(self, m):
        box = self.store.doc("messages", [])
        gone = [x for x in box if x["at"] == m.get("id")] or _sorry("That one is already gone.")
        box.remove(gone[0])
        self.store.save("messages")
        return "Message deleted."

    async def do_read(self, m):
        """Somebody read a message on Boop's own screen."""
        box = self.store.doc("messages", [])
        for x in box:
            if x["at"] == m.get("id"):
                x["delivered"] = True
        self.store.save("messages")

    async def do_going(self, m):
        """"I'm in" on Boop's own screen: a reminder an hour and a quarter before it starts, or no reminder any more."""
        title, now = _words(m, "title", 90), self.store.now()
        start = dt.datetime.fromtimestamp(_number(m, "at", 0, 4e9, 0), now.tzinfo)
        old = [i for i in self.clock.book["items"] if i.get("event") == title]
        self.clock.cancel([i for i in old if i["state"] == "waiting"])
        if not m.get("on"):
            for i in old:
                i.pop("event")
            self.store.save("reminders")
            return "No reminder any more."
        if not title or start < now + dt.timedelta(minutes=5):
            _sorry("That one is about to start. Go!")
        when = max(start - dt.timedelta(minutes=75), now + dt.timedelta(minutes=2))
        item, problem = self.clock.add("get ready for %s, it starts at %s" % (title, start.strftime("%I:%M %p").lstrip("0").replace(":00", "")), when.isoformat(timespec="seconds"), "", "reminder")
        if not item:
            _sorry(problem)
        item["event"] = title
        self.store.save("reminders")
        return "I'll remind you."

    async def do_spot(self, m):
        """Another restaurant, please."""
        p = await self.powers.spots.another(self.store.now())
        return "How about %s?" % p["name"] if p else _sorry("I have no other tip right now.")

    async def do_words(self, m):
        """The words for today. act: did, undo (the goal), another, say (out loud, through the Mac), seen (Boop's screen has shown them)"""
        act, morning = m.get("act"), self.powers.morning
        if act in ("did", "undo"):
            before = (morning.have() or _sorry("There is no goal yet."))["done"]
            n = morning.lived(act == "did")
            if act == "did" and not before:
                self.powers.done("goal", morning.have()["goal"])
            return "Star number %d. Well done." % n if act == "did" else "All right, not yet."
        if act == "another":
            await morning.another()
            return "Here are other words for today."
        if act == "seen":
            return morning.seen()
        if act == "say":
            now = await morning.today()
            self.keep(self.room.say(morning.alone(now)))
            return "Listen."
        _sorry("I don't know that button.")

    async def do_dreamed(self, m):
        """A dream has begun on Boop's own screen."""
        self.soul.saw(_words(m, "what", 20))

    async def do_list(self, m):
        name, add, remove = _words(m, "name", 30) or "shopping", _words(m, "add", 200), _words(m, "remove", 80)
        if add:
            await self.powers.lists("add", add, name)
        elif remove:
            await self.powers.lists("remove", remove, name)

    async def do_home(self, m):
        spot = await web.find_place(_words(m, "place", 60) or _sorry("Type the town and the state."))
        self.powers.settings["home"], self.sky_at = spot, -1e9
        self.store.save("settings")
        return "Home is %s, %s." % (spot["name"], spot["region"])

    async def do_hush(self, m):
        self.clock.stop()
        await self.dancer.leave()
        await self.room.hush()

    async def do_restart(self, m):
        return "The robot is restarting. It needs about ten seconds." if await self.nerve.restart() else _sorry("That only works with the USB cable, and not twice in a row.")


class Sorry(Exception):
    """Something to tell the person who pressed a button."""


def _sorry(text):
    raise Sorry(text)


def _plain(problem):
    """What the robot is told ("Tell them: ...") -> for somebody who reads it on a screen."""
    return "I can't find that on Spotify." if problem.startswith("You can't find") else spotify.BRIEF.get(problem, problem)


def _words(m, name, longest):
    return " ".join(str(m.get(name) or "").split())[:longest].strip()


def _number(m, name, low, high, default=None):
    value = m.get(name, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value:
        raise TypeError(name)
    return max(low, min(high, value))


# ---------------------------------------------------------------- for people at the Mac
def my_address():
    """This Mac's address on the home network. Nothing is sent."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.connect(("192.0.2.1", 9))
        return s.getsockname()[0]


def my_name():
    """The name that this Mac has in the home network: with '.local' behind it, others find it there."""
    name = subprocess.run(["/usr/sbin/scutil", "--get", "LocalHostName"], capture_output=True, text=True, timeout=5).stdout.strip()
    if not re.fullmatch(r"[A-Za-z0-9-]{1,63}", name):
        raise OSError("no name")
    return name


CARD = """<!doctype html><meta charset="utf-8"><title>Robot remote</title>
<style>body{{font:20px/1.5 -apple-system,sans-serif;background:#12101c;color:#eee;display:grid;place-items:center;min-height:95vh;margin:0}}
main{{max-width:900px;display:flex;gap:48px;align-items:center;padding:32px}}.c{{background:#fff;border-radius:24px;padding:20px}}.c svg{{display:block;width:340px;height:340px}}h1{{margin:0 0 12px}}li{{margin:10px 0}}small{{color:#aaa}}</style>
<main><div class="c">{code}</div><div><h1>The robot's remote</h1><ol><li>Connect the phone to the same Wi-Fi as this Mac.</li><li>Open the camera, point it at the code and tap the link.</li>
<li>In the browser's menu choose <b>Add to Home screen</b>.</li></ol><small>This code is a key to the robot. Don't post a photo of it.<br>If the page stops opening, run this command again: the Mac's address may have changed.</small></div></main>"""


def show_code(folder):
    import io
    import segno
    out = io.BytesIO()
    segno.make("http://%s:%d/#k=%s" % (my_address(), PORT, key_of(folder)), error="m").save(out, kind="svg", border=1, xmldecl=False, svgns=True, scale=10, omitsize=True)
    path = Path(folder) / "phone-code.html"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(CARD.format(code=out.getvalue().decode()))
    return path


def main(words=None):
    sys.path.insert(0, str(HERE))
    from store import Store
    folder, what = Store().folder, (words or sys.argv[1:] or [""])[0]
    if what == "phone":
        subprocess.run(["/usr/bin/open", str(show_code(folder))])
        print("The code is on this Mac's screen. Scan it with the phone.")
    elif what == "screen":
        subprocess.run(["/usr/bin/open", "http://127.0.0.1:%d/screen#k=%s" % (PORT, key_of(folder))])
        print("The big screen is open in the browser. Click it for full screen.")
    elif what == "preview":
        subprocess.run(["/usr/bin/open", "http://127.0.0.1:%d/boop#k=%s" % (PORT, key_of(folder))])
        print("Boop's new face is open in the browser. Your mouse is a finger.")
    elif what == "health":
        subprocess.run(["/usr/bin/open", "http://127.0.0.1:%d/health#k=%s" % (PORT, key_of(folder))])
        print("Boop's health is open in the browser.")
    elif what == "newkey":
        key_of(folder, new=True)
        print("Done. Restart the robot's brain, then scan the code again on every phone.")
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
