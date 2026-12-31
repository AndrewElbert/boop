"""practice_server.py - the robot's phone server with a pretend robot behind it: for building and testing a phone app without Boop.

    ~/homelab/robot/.venv/bin/python ~/homelab/robot/android/practice_server.py          an ordinary day, everything filled in
    ... practice_server.py empty          a brand-new robot: no home town, no USB cable, no Spotify, nothing saved
    ... practice_server.py stage          the robot stands on its stage: the head, the faces and the lights work
    ... practice_server.py --port 9000    another port than 8097

The answers come from the real class Remote (remote.py), so what works here works at home. Everything behind it is made up. It makes no
sound, asks nobody on the internet, listens only on this computer, and forgets everything when it ends (Ctrl+C).
The key below is no secret. README.md next to this file explains the messages.
"""
import argparse
import asyncio
import atexit
import base64
import datetime as dt
import json
import os
import random
import shutil
import signal
import sys
import tempfile
import time
import wave
from pathlib import Path

ROBOT = Path(__file__).resolve().parent.parent
tempfile.tempdir = tempfile.mkdtemp(prefix="robot-practice-")      # everything that is written lands in here
atexit.register(shutil.rmtree, tempfile.tempdir, ignore_errors=True)
sys.path.insert(0, str(ROBOT / "tests"))
import pretend                                                  # comes first: from here on nobody finds the real data, the loudspeaker or the internet
import audio
import health
import mbta
import remote
import soul
import stage
import trials
from director import Director

KEY, PORT = "practice-only-not-secret", 8097
EVENTS = (("Stand-up at the Corner", 19, "Corner Comedy", "comedy", "$20"), ("Brass Band Evening", 20, "Old Mill Hall", "music", "$12"), ("Rooftop Dance Night (21+)", 22, "The Blue Door", "clubbing", "$15"),
          ("Trivia at the Library Bar", 21, "Library Bar", "gaming", "Free"), ("Winter Market", 11, "Harbor Square", "markets", "Free"))
SPOTS = [{"name": "Corner Noodles", "area": "Harbor", "address": "1 Example Street, Boston", "food": "Noodle bar", "dish": "noodles", "price": "$$", "order": "Hand-pulled noodles, dumplings", "why": "Twelve seats, and the cook knows everybody.",
          "tip": "Cash only.", "hours": "Mo-Sa 16:00-01:30; Su 16:00-23:00", "station": "Maple Square", "walk": 4, "phone": "(617) 555-0100"},
         {"name": "The Tin Grill", "area": "Old Mill", "address": "2 Example Street, Boston", "food": "Charcoal grill", "dish": "grill", "price": "$", "order": "Lamb skewers", "why": "Six stools around one fire.",
          "hours": "Mo-Su 17:00-23:00", "station": "Hilltop", "walk": 9}]
COVER = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAIAAAD91JpzAAAAFklEQVR42mOoivn/vyeKQUMu4NelCgAvBwaV5+lcEQAAAABJRU5ErkJggg==")       # four colors


class OnlyHere(asyncio.SelectorEventLoop):
    """The real server listens in the whole home network. Whatever wants to listen in this program, listens only on this computer."""
    async def create_server(self, factory, host=None, port=None, **more):
        ready = await super().create_server(factory, "127.0.0.1", port, **more)
        print("The practice robot is ready: ws://127.0.0.1:%d/live  key %s\nThe phone page: http://127.0.0.1:%d/#k=%s\nStop it with Ctrl+C." % (port, KEY, port, KEY), flush=True)
        return ready


class Link:
    state = "on"                                                # the robot's cloud


class OnStage:
    """Instead of Bluetooth: a robot whose DANCE app is always open."""
    async def look(self, seconds): return stage.FakeStage()
    async def connect(self, device): return device


# ---------------------------------------------------------------- a pretend world
async def wall(settings, now):
    """Two directions at a stop that does not exist, a train every eight minutes."""
    first = now.timestamp() // 480 * 480
    return [{"color": "#e5534f", "line": "Red Line", "route": "Red", "to": to, "stops": [{"name": "Maple Square", "at": [first + shift + 480 * n for n in (1, 2, 3)], "walk": 6}]} for to, shift in (("Harbor End", 0), ("Hilltop", 200))] if settings.get("stops") else []


async def alerts(routes, now):
    return [{"text": "Red Line: Trains come every 12 minutes after 9 PM. Workers repair the tracks.", "effect": "SERVICE_CHANGE", "now": True, "old": False, "ways": {"Red": {None}}}]


def events(question):
    """The event list, for any days: the evenings take turns."""
    ask = question["params"]["arguments"]
    first, last = dt.date.fromisoformat(ask["start_date"]), dt.date.fromisoformat(ask["end_date"])
    found = []
    for n, (title, hour, venue, kind, price) in enumerate(EVENTS):
        start = dt.datetime.combine(first + dt.timedelta(days=n % ((last - first).days + 1)), dt.time(hour), pretend.store.ZONE)
        if ask.get("category", kind) == kind and ask.get("query", "").lower() in title.lower() and (price == "Free" or not ask.get("free_only")):
            found.append({"id": title, "title": title, "start": start.isoformat(), "venue": venue, "category": kind, "price": price, "free": price == "Free", "url": "https://example.com/events/%d" % n, "neighborhood": "Harbor", "address": "%d Example Street, Boston" % (n + 1)})
    return {"result": {"structuredContent": {"events": found, "total": len(found)}}}


def town(question):
    """Every town exists, except Nowhere."""
    return {"results": [] if question["name"].lower() == "nowhere" else [{"name": question["name"].title(), "admin1": "Massachusetts", "country_code": "US", "latitude": 42.4, "longitude": -71.1, "timezone": "America/New_York"}]}


def world(p):
    """What the brain gets when it asks the internet. A song: only Espresso is known, and all the styles, such as jazz."""
    clock, espresso = p.store.now, {"trackName": "Espresso", "artistName": "Sabrina Carpenter", "collectionName": "Short n' Sweet"}
    pretend.NET.update({"/v1/forecast": lambda ask: pretend.sky(clock(), temp=42, rain=[(3, 6)]), "/v1/search": town, "api.weather.gov": lambda ask: {"features": [pretend.warning(clock(), "High Wind Warning", 4, 14)]},
                        "mcp.nycfunevents.com": events, "open.spotify.com/oembed": {"title": "Leg Day"}, "i.scdn.co": COVER, "listenbrainz.org": [{"spotify_track_ids": ["Espresso00000000000001"]}],
                        "itunes.apple.com": lambda ask: {"results": [espresso] if "espresso" in ask["term"].lower() else []}})
    mbta.wall, mbta.alerts, soul.OLLAMA = wall, alerts, "http://127.0.0.1:9/"          # and nobody asks the small model on this Mac
    p.spots.places = SPOTS                                      # "Call them" in a half-finished app must not ring at a real restaurant
    quiet = Path(tempfile.tempdir) / "quiet.wav"
    with wave.open(str(quiet), "wb") as w:
        w.setparams((1, 2, 22050, 0, "NONE", ""))
        w.writeframes(bytes(4 * 22050))
    audio.render = lambda text, style="beep": quiet             # two seconds of nothing: even a voice that only goes into a file keeps the Mac's sound system busy


def cable(p, app):
    """A robot on a pretend USB cable. It writes the same lines as the real one, so nerve.py reads them as always."""
    nerve = p.room.nerve

    async def says(*lines):
        for seconds, line in lines:
            await asyncio.sleep(seconds)
            nerve.line(line)

    async def answer(question):
        await p.call("weather", {})                             # so that the app sees a tool at work, too
        await says((1, "Application: << You asked: %s" % question), (1.5, "Application: << I am only the practice robot, but I heard you."), (3, "State: speaking -> idle"))

    async def call_robot(question):
        await says((.4, "Wake word detected"), (.1, "State: idle -> listening"), (1.2, "Application: >> " + question), (.1, "State: listening -> speaking"))
        nerve.answer = asyncio.ensure_future(answer(question))
        return True

    async def restart():
        nerve.app, nerve.state = "", "unknown"
        nerve.tell("app", "restart")
        asyncio.get_running_loop().call_later(6, nerve.line, "[AI.AGENT] on open")
        return True
    nerve.attached, nerve.fd, p.room.call_robot, nerve.restart = True, -1, call_robot, restart            # -1: a cable that nobody can read
    nerve.line("[%s] on open" % app)


async def fill(p):
    """An ordinary day in a made-up home, saved in the same way as the robot does it."""
    now = p.store.now()
    p.settings["stops"] = [{"station": "place-example", "route": "Red", "way": 1}]
    for fact in ("The spare key is in the blue bowl", "Sam is allergic to peanuts", "The surprise party for Robin is on Friday"):       # the last one is a secret
        p.memory.add(fact)
    for name in ("Sam", "Robin"):
        p.memory.meet(name)
    for what, when, repeat, kind in (("pasta", "in 12 minutes", "", "timer"), ("water the plants", "in 3 hours", "", "reminder"), ("wake up", "tomorrow at 7:30 am", "weekdays", "alarm"), ("tell us one good thing about today", "tomorrow at 8 am", "daily", "chat")):
        p.clock.add(what, when, repeat, kind)
    p.clock.watch("tell you when the rain stops", {"on": "wet"}, now + dt.timedelta(hours=12))
    p.logbook_.every("take out the trash", 7)
    await p.lists("add", "milk, eggs and bread", "shopping")
    await p.lists("add", "warm socks", "packing")
    await p.message("Robin", "Dinner is at six.", "Sam")
    await p.spotify.save("gym", "https://open.spotify.com/playlist/7legday0000000000000AB")
    await p.outings.find(now, "this weekend", "")
    p.outings.last["big"] = {"text": "The harbor fireworks are on Saturday at 9 PM, free, seen best from the pier", "from": ["https://example.com/fireworks"]}      # only a few days a year have such a note


def book(tries, days=3):
    """Made-up days in Boop's health book: little memory and two crashes at first, then a better program, then a setting that did not help."""
    h, r, now, up, crashes = tries.h, random.Random(7), time.time(), 0, 0
    better, tuned, old, new = now - 20 * 3600, (now - 5 * 3600, now - 3 * 3600), "1 a1b2c3d", "1 e4f5a6b"
    h.ask("begin")
    for i in range(days * 1440, 0, -1):
        at, hour = now - 60 * i, time.localtime(now - 60 * i).tm_hour
        good, asleep, busy, up = at > better, not 8 <= hour < 23, 17 <= hour < 22 and r.random() < .12, up + 60
        if i in (2900, 2300) or abs(at - better) <= 30:
            up, crashes = 20, 0 if abs(at - better) <= 30 else crashes + 1
        slow = 1.35 if tuned[0] < at < tuned[1] else 1
        if not 900 < i < 911:                                   # ten minutes without Wi-Fi
            h.pulse({"at": at, "build": new if good else old, "up": up, "crashes": crashes, "why": "crash" if crashes else "cable", "seconds": 60, "mode": "asleep" if asleep else "awake", "dark": asleep, "page": 5 if busy else 0,
                     "pictures": round(60 * (r.gauss(10, .5) if asleep else r.gauss(19, 1.5)) * (1.25 if good else 1) / slow), "work": round((56000 if asleep else 22000) * slow * (.7 if good else 1) * r.gauss(1, .03)),
                     "worst": round(abs(r.gauss(95 if good else 150, 25)) * 1000 * slow), "touches": r.randint(1, 9) if busy else 0, "answer": round(r.gauss(92 if good else 143, 9) * 1000) if busy else 0,
                     "slowest": round(r.gauss(170 if good else 330, 20) * 1000) if busy else 0, "lost": 0, "stuck": 0, "inside": 62000 if good else 17000, "lowest": 44000 if good else max(9200, 17000 - up // 9), "outside": 7_170_000,
                     "block": 26000 if good else 9000, "stacks": [3300, 3900, 2200], "saves": 253, "battery": 100, "plugged": True, "wifi": round(r.gauss(-47, 2)), "light": 9 if asleep else 380, "tuned": tuned[0] < at < tuned[1]})
        note = lambda *a: h.ask("insert into event values(?,?,?,?,?)", at, *a)
        if i % 5 == 0:
            for name, value in (("size", 92), ("cpu", r.uniform(.4, 1.6)), ("late", r.uniform(0, .06)), ("disk", 88.4)):
                note("brain", name, value, 1)
        if not asleep and r.random() < .03:
            note("tool", r.choice(("weather", "trains", "timers", "news")), abs(r.gauss(.8, .5)), int(r.random() > .02))
        if i in (905, 3100):
            note("cloud", "off", None, 0)
    before = {"begin": better - 86400, "end": better, "build": old}
    for at, ended, kind, goal, what, why, back, state, verdict, note in (
            (better, better + 2800, "program", "least", new, "28 kB of code moved out of the fast memory", old, "kept", "better", "least free fast memory: 9 kB -> 43 kB"),
            (tuned[0], tuned[1], "setting", "worst", "share=70,45,85", "More time for pictures could smooth out the slow ones", "", "undone", "worse", "the slow pictures: 121 ms -> 164 ms; work for a picture, awake: 15.4 ms -> 20.9 ms"),
            (now - 1500, None, "setting", "slowest", "step=30,15,40", "A quicker rhythm while a finger is on the glass", "", "open", None, None)):
        h.ask("insert into trial(at, kind, goal, what, why, back, before, state, begun, ended, verdict, note) values(?,?,?,?,?,?,?,?,?,?,?,?)", at, kind, goal, what, why, back, json.dumps(before), state, at, ended, verdict, note)
    h.ask("insert into helper(at, ended, note) values(?,?,?)", now - 1800, now - 1400, "the slow answers are the weakest number now, so I try a quicker rhythm")
    h.ask("commit")


async def main(kind, port):
    stop, p = asyncio.Event(), pretend.brain([dt.datetime.now(pretend.store.ZONE)], None if kind == "empty" else pretend.HOME)
    p.store.now = lambda: dt.datetime.now(pretend.store.ZONE)
    (p.store.folder / "remote.key").write_text(KEY)
    world(p)
    remote.PORT = port
    director = Director(p.store, p.room, OnStage())
    page, jobs = remote.Remote(p.store, p.room, p.clock, p.soul, p, Link(), director), [p.clock.run(stop)]
    page.tries = trials.Trials(health.Health(p.store.folder))
    p.dancer.screens = lambda: ["his own"]                   # he can dance, although nobody sees it
    if kind != "empty":
        p.eyes.missing = False                               # his eyes work and are closed, as at home on the first day. No picture ever comes here
        book(page.tries)
        p.spotify.helper = [sys.executable, "-I", str(ROBOT / "tests" / "pretend_spotify.py"), os.devnull, "open"]
        jobs.append(p.spotify.run(stop))
        await fill(p)
        cable(p, "DANCE" if kind == "stage" else "AI.AGENT")
    if kind == "stage":
        jobs.append(director.run(stop))
    for name in (signal.SIGINT, signal.SIGTERM):
        asyncio.get_running_loop().add_signal_handler(name, stop.set)
    jobs = [asyncio.ensure_future(j) for j in jobs]
    try:
        await page.run(stop)
    except OSError:
        sys.exit("Port %d is busy. Does another practice robot run? Or take another one: --port 9000" % port)
    finally:
        stop.set()
        await asyncio.wait(jobs, timeout=3)


if __name__ == "__main__":
    words = argparse.ArgumentParser(description="The robot's phone server with a pretend robot, for building an app.")
    words.add_argument("kind", nargs="?", default="full", choices=("full", "empty", "stage"))
    words.add_argument("--port", type=int, default=PORT)
    given = words.parse_args()
    if given.port == 8095:
        sys.exit("Port 8095 belongs to the real robot. Take another one.")
    asyncio.run(main(given.kind, given.port), loop_factory=OnlyHere)
