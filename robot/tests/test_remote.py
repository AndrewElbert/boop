"""Tests the phone page's server with a pretend phone. Silent. Run: .venv/bin/python tests/test_remote.py"""
import asyncio, datetime as dt, json, logging, os, re, shutil, socket, stat, subprocess, sys, tempfile, tidy, time, urllib.error, urllib.request
from pathlib import Path
HERE = Path(__file__).resolve().parent
os.environ.update(ROBOT_SILENT="1", ROBOT_DATA=tempfile.mkdtemp(prefix="robot-test-"), ROBOT_PORT="18%03d" % (os.getpid() % 1000))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import dashboard, health, mbta, outlook, panel, remote, stage, trials, web
from clock import Clock
from director import Director
from nerve import Nerve
from powers import Powers
from room import Room
from soul import Soul
from store import Store
from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed
NODE = shutil.which("node") or next((str(n) for n in sorted(Path.home().glob(".nvm/versions/node/*/bin/node"))[::-1]), "")
bad = 0


def check(name, ok, note=""):
    global bad
    bad += not ok
    print(("ok    " if ok else "WRONG ") + name + ((" -> " + str(note)[:400]) if not ok else ""))


class Phone:
    def __init__(self, ws):
        self.ws, self.got, self.all = ws, [], []

    async def listen(self):
        try:
            async for raw in self.ws: self.got.append(json.loads(raw)); self.all.append(self.got[-1])
        except ConnectionClosed: pass

    async def wait(self, test, seconds=10):                     # long enough for a very busy Mac. It goes on as soon as the answer is there
        end = time.time() + seconds
        while time.time() < end:
            for m in reversed(self.got):
                if test(m if "type" in m or "t" in m else {"type": ""}): return m
            await asyncio.sleep(0.02)
        return None

    async def press(self, **command):
        """Press a button and wait for the note about it."""
        self.got = [m for m in self.got if m.get("type") != "note"]
        await self.ws.send(json.dumps(command))
        return await self.wait(lambda m: m["type"] == "note") or {"text": "(no answer)", "good": None}

    async def state(self, test, seconds=10):
        return await self.wait(lambda m: m["type"] == "state" and test(m), seconds)


class Link: state = "on"


def has_words(m, words):
    return bool(m) and words in m["text"]


def key_in(body):
    return (Path(os.environ["ROBOT_DATA"]) / "remote.key").read_bytes() in body


def runs(page, messages, most):
    """The program of a page, played in Node with what the server really sent (run_page.mjs): it must not stumble, and it may only ask for what the server knows."""
    file = Path(tempfile.mkdtemp(prefix="robot-test-")) / "messages.json"
    file.write_text(json.dumps(messages, ensure_ascii=False), "utf-8")
    run = subprocess.run([NODE, str(HERE / "run_page.mjs"), str(HERE.parent / page), str(file)], capture_output=True, text=True, timeout=60)
    got = json.loads(run.stdout) if run.stdout.startswith("{") else {"wrong": [run.stdout[-300:] + run.stderr[-300:]], "sent": [], "clicks": 0}
    check("%s runs: %d messages, %d buttons and fields" % (page, len(messages), got["clicks"]), not got["wrong"] and got["clicks"] >= most, got["wrong"] or got["clicks"])
    check("%s asks only for what the server knows" % page, got["sent"][:1] and got["sent"][0]["key"] == "key" and all(hasattr(remote.Remote, "do_" + str(m.get("do"))) for m in got["sent"][1:]), got["sent"][:12])


def evening(phone):
    """The same phone page with everything on it: a song with its cover, evenings, the restaurant."""
    last = [m for m in phone.all if m.get("type") == "state"][-1]
    song = {"kind": "song", "name": "Clocks", "by": "Coldplay", "playing": True, "began": int(time.time()) - 60, "at": 0, "length": 307, "cover": "0123456789abcdef"}
    link = {"name": "a list", "link": "https://example.com/x"}
    full = dict(last, music=song, songs={"hint": "", "picks": ["Jazz", "Gym"], "own": [{"name": "gym", "title": "Leg Day"}]}, spot=dict(link, food="noodles", area="Allston", price="$", order="the soup", say="Tiny and loud.", tip="Cash only", open="until 11 PM", address="1 Main St, Boston", phone="+1 617 555 0100", way="Harvard Ave, 4 min"),
                events={"title": "This weekend", "asked": time.time(), "big": {"say": "Fireworks at 7 PM.", "link": link["link"]}, "from": [link], "rows": [dict(link, title="Late Laughs", at=time.time() + 9000, place="A basement", price="$10", ages="21+", kind="comedy")]},
                facts=[{"id": 1, "text": "The key is in the bowl.", "about": "", "at": "2026-12-27"}], mail=[{"id": "1", "to": "Robin", "from": "Sam", "text": "Hello!", "delivered": False}], lists={"shopping": ["milk"]}, chores=["trash"],
                words={"id": "1", "say": "Only that day dawns to which we are awake.", "by": "Henry David Thoreau", "note": "lived two years in the woods near Boston", "from": "Walden, Conclusion", "link": link["link"], "why": "Monday, a day to begin", "goal": "Do one ordinary thing wide awake.", "good": "good for you", "done": False, "stars": 3, "month": 2},
                alerts=[{"kind": "weather", "title": "Wind", "text": "Windy.", "bad": True}], ringing=[{"id": 3, "what": "pasta", "kind": "timer"}])
    return phone.all + [full, dict(full, words=dict(full["words"], done=True, stars=4)), dict(full, words=None), {"type": "cover", "id": song["cover"], "picture": "data:image/jpeg;base64,AAAA"}, dict(full, music=dict(song, playing=False, at=61, began=0)), dict(full, music={"kind": "calm", "name": "rain", "by": "", "playing": True, "began": 0, "at": 0, "length": 0, "cover": ""}, songs={"hint": "No app.", "picks": [], "own": []})]


async def quick(page, r, ws, powers, clock, here, key):
    """Boop's line is quick, and quiet while he speaks. r: what he got, ws: his line."""
    nerve, line = page.nerve, page.line_of_boop()
    felt = lambda kind, text="": ws.send(json.dumps({"do": "felt", "kind": kind, "text": text}))
    count = lambda *topics: [m["t"] for m in r.got if m.get("t") in topics]
    check("small messages leave at once (TCP_NODELAY)", line.transport.get_extra_info("socket").getsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY))
    async def tap(level):
        r.got = []; begin = time.monotonic(); await ws.send(json.dumps({"do": "volume", "level": level / 100}))
        return time.monotonic() - begin if await r.wait(lambda m: m.get("t") == "music" and m["volume"] == level) else 9
    took = []
    for level in (31, 32, 33, 34, 35): took.append(await tap(level)); await asyncio.sleep(.3)
    check("a finger on his screen has its answer at once", min(took) < .12, took)                     # the least: this Mac may be busy
    r.got = []; begin = time.monotonic()
    for level in range(40, 70): await ws.send(json.dumps({"do": "volume", "level": level / 100})); await asyncio.sleep(.01)
    await r.wait(lambda m: m.get("t") == "music" and m["volume"] == 69); check("but never more than five answers a second", len(count("music")) <= 2 + 5 * (time.monotonic() - begin), (len(count("music")), time.monotonic() - begin))

    # he speaks: what comes by itself waits
    paint, song = type(powers.spotify).picture, [None]; type(powers.spotify).picture = property(lambda self: song[0] and {"id": song[0], "small": b"\0" * 60, "page": b""})
    await felt("state", "speaking"); await asyncio.sleep(.2); page.asked, page.alerts_at, page.trains_at, r.got = -1e9, time.monotonic(), time.monotonic(), []
    for n in (1, 2, 3):
        page.alerts = [{"kind": "weather", "title": "Storm %d" % n, "text": "x", "bad": True}]; song[0] = "song %d" % n; await felt("said", "one more sentence"); await asyncio.sleep(.25)
    check("while he speaks, news and pictures wait", not count("notices", "cover"), r.got)
    item, _ = clock.add("eggs", "in 5 minutes", "", "timer"); page.changed.set()
    check("a timer does not wait", await r.wait(lambda m: m.get("t") == "timers" and "Eggs" in str(m), 3) and not count("notices", "cover"), r.got); clock.cancel([item])
    await felt("state", "listening"); await r.wait(lambda m: m.get("t") == "cover", 3)
    check("he has finished: the newest of everything, once", [(m.get("id") or m["rows"][0]["title"]) for m in r.got if m["t"] in ("notices", "cover")] in (["Storm 3", "song 3"], ["song 3", "Storm 3"]), r.got)
    await felt("state", "speaking"); await asyncio.sleep(.2); page.asked, r.got = -1e9, []; await ws.send(json.dumps({"do": "volume", "level": .5})); song[0] = "song 4"
    check("what a finger asks for comes while he speaks", await r.wait(lambda m: m.get("t") == "music" and m["volume"] == 50, 3), r.got)
    page.asked, r.got, page.alerts = -1e9, [], []; await powers.call("calculate", {"question": "2+2"})
    check("and what goes with the answer of a tool", await r.wait(lambda m: m.get("t") == "notices", 3), r.got); check("only the picture still waits", not count("cover"), r.got)
    page.asked = -1e9; nerve.since -= 46; page.changed.set()
    check("a turn that never ends holds nothing up for longer than 45 seconds", await r.wait(lambda m: m.get("t") == "cover", 3), r.got)
    await felt("state", "idle"); type(powers.spotify).picture = paint

    # nobody holds him up
    others = {c: role for c, role in page.open.items() if role != "robot"}; made, real = [], page.state; page.state = lambda: made.append(1) or real()
    for c in others: del page.open[c]
    page.changed.set(); await asyncio.sleep(.3); quiet = len(made); page.open.update(others); page.changed.set(); await asyncio.sleep(.3); page.state = real
    check("the news for the phone are put together only when a phone looks", quiet == 0 and made, (quiet, made))
    busy = [asyncio.ensure_future(asyncio.sleep(9)) for _ in range(30)]; page.jobs.update(busy); await felt("heard", "can you hear me"); await asyncio.sleep(.2)
    check("thirty wishes of a phone hang: his own words still get through", nerve.talk and nerve.talk[-1][2] == "can you hear me")
    for job in busy: job.cancel(); page.jobs.discard(job)
    slow, tries = remote.monitor.slow, page.tries; page.tries = tries or trials.Trials(health.Health(page.store.folder)); remote.monitor.slow = lambda tries: time.sleep(.6) or slow(tries); page.facts, page.facts_at = None, 0
    async with connect("ws://%s/live" % here) as a, connect("ws://%s/live" % here) as b:
        for w in (a, b): await w.send(json.dumps({"key": key, "role": "health"}))
        await asyncio.sleep(.25); page.changed.set()                         # something happens while the notebook is still being read
        first = [json.loads(await asyncio.wait_for(w.recv(), 9)) for w in (a, b)]
        check("two windows open while the notebook is slow: the first word to each has its headline", all(m["type"] == "now" and m["head"] for m in first), first)
        page.facts_at = 0; page.changed.set(); await asyncio.sleep(.1); took = await tap(71)
        check("his line does not wait for a slow notebook", page.asking.locked() and took < .45, took)
    remote.monitor.slow, page.tries = slow, tries


async def main():
    store = Store(); nerve = Nerve(); room = Room(store, nerve); clock = Clock(store, room); soul = Soul(store)
    fake = stage.FakeStage(); ready = asyncio.Event()
    class Air:
        async def look(self, seconds):
            if ready.is_set(): return fake if fake.alive else None
            try: await asyncio.wait_for(ready.wait(), 0.3)
            except asyncio.TimeoutError: return None
            return fake
        async def connect(self, device): return device
    director = Director(store, room, Air()); powers = Powers(store, room, clock, soul, director)
    page = remote.Remote(store, room, clock, soul, powers, Link(), director)
    page_, asked, soon = page, [], store.now() + dt.timedelta(minutes=5)                # made-up trains and storms: these tests need no internet
    async def wall(settings, now): asked.append("wall"); return [{"color": "#e5534f", "line": "Red Line", "route": "Red", "to": "Alewife", "stops": [{"name": "Davis", "at": [soon.timestamp()], "walk": 0}]}]
    async def warnings(place, now): asked.append("warnings"); return [{"event": "High Wind Warning", "from": now.replace(hour=10, minute=0) + dt.timedelta(days=1), "to": now.replace(hour=22, minute=0) + dt.timedelta(days=1), "severity": "Severe"}]
    async def alerts(routes, now): asked.append("alerts"); return [{"text": "Red Line: Shuttle buses replace trains.", "effect": "SHUTTLE", "now": True, "old": False, "ways": {"Red": {None}}}]
    async def sky(place): return None
    async def find(now, when, what, quiet=False): asked.append("outings"); return {"rows": [], "also": [], "names": [], "rest": "", "style": "", "hour": 0, "first": now.date(), "last": now.date(), "at": time.time()}
    mbta.wall, mbta.alerts, outlook.warnings, web.sky, web.forecast = wall, alerts, warnings, sky, sky
    panel.sky, powers.outings.find, powers.outings.page = lambda data, home: {"t": "sky", "now": 41}, find, lambda: None         # their own tests are in test_panel and test_outings
    powers.settings.update(home={"name": "Boston", "region": "MA", "country": "US", "lat": 42.36, "lon": -71.06, "zone": "America/New_York"}, stops=[{"station": "place-davis", "route": "Red", "way": 1}])
    stop = asyncio.Event(); jobs = [asyncio.ensure_future(page.run(stop)), asyncio.ensure_future(director.run(stop)), asyncio.ensure_future(clock.run(stop))]
    await asyncio.sleep(0.4)
    here = "127.0.0.1:%d" % remote.PORT

    def get(path):
        try:
            with urllib.request.urlopen("http://%s%s" % (here, path), timeout=4) as r: return r.status, dict(r.headers), r.read()
        except urllib.error.HTTPError as e: return e.code, dict(e.headers), b""
    for path, kind in (("/icon.svg", "image/svg+xml"), ("/manifest.webmanifest", "json")):
        code, headers, body = await asyncio.to_thread(get, path)
        check("GET %s" % path, code == 200 and kind in headers["Content-Type"] and len(body) > 50 and "default-src 'none'" in headers["Content-Security-Policy"], (code, headers))
    for path, kind in (("/boop", "text/html"), ("/boop.js", "text/javascript"), ("/boop-sample.js", "text/javascript"), ("/boop.wasm", "application/wasm")):
        code, headers, body = await asyncio.to_thread(get, path)
        check("GET %s, without a secret in it" % path, code == 200 and kind in headers["Content-Type"] and len(body) > 900 and not key_in(body) and "wasm-unsafe-eval" in headers["Content-Security-Policy"], (code, headers))
    code, headers, body = await asyncio.to_thread(get, "/personality")
    page = (await asyncio.to_thread(get, "/"))[2]; check("the phone page links to the personality", b'href="/personality"' in page)
    check("the personality page", code == 200 and b"tiny robot" in body and b"<textarea" in body and key_in(body) is False, code)
    for path in ("/../service.py", "/data/remote.key", "/remote.key", "/%2e%2e/STATE.md", "/app/player"):
        check("GET %s is refused" % path, (await asyncio.to_thread(get, path))[0] == 404)
    key = remote.key_of(store.folder)
    check("the key is long and private", len(key) >= 24 and stat.S_IMODE(os.stat(store.folder / "remote.key").st_mode) == 0o600)

    async def stranger(first):
        async with connect("ws://%s/live" % here) as ws:
            await ws.send(first)
            try:
                got = await asyncio.wait_for(ws.recv(), 4); check("no key, no answer: %s" % first[:12], False, got)
            except ConnectionClosed as e:
                check("no key, no answer: %s" % first[:12], ws.close_code == 4401, ws.close_code)
    await asyncio.gather(*map(stranger, ('{"key": "wrong"}', "{}", "[1]", "nonsense", '{"key": "%s"}' % key[:-1])))      # each waits a second on purpose, so all at once

    async with connect("ws://%s/live" % here) as ws, connect("ws://%s/live" % here) as ws2:
        p, screen = Phone(ws), Phone(ws2)
        jobs += [asyncio.ensure_future(p.listen()), asyncio.ensure_future(screen.listen())]
        await ws.send(json.dumps({"key": key, "role": "phone"})); await ws2.send(json.dumps({"key": key, "role": "screen"}))
        w = await p.wait(lambda m: m["type"] == "welcome")
        check("welcome has everything", w and all(len(w[k]) > 5 for k in ("shows", "faces", "colours", "styles", "effects", "calm")) and "call" not in w["styles"], w)
        s = await p.state(lambda m: True)
        check("the state arrives", s and s["cloud"] == "on" and s["stage"] == "waiting" and abs(s["now"] - time.time()) < 5, s)

        n = await p.press(do="remind", what="pasta", when="in 10 minutes", kind="timer")
        s = await p.state(lambda m: m["reminders"])
        check("a timer is set and shown", n["good"] and s and s["reminders"][0]["what"] == "pasta" and 590 < s["reminders"][0]["at"] - time.time() < 601, (n, s and s["reminders"]))
        n = await p.press(do="remind", what="x", when="at some time")
        check("a strange time gives a kind answer", n["good"] is False and "understand" in n["text"], n)
        n = await p.press(do="cancel", id=s["reminders"][0]["id"])
        check("and cancelled", n["good"] and await p.state(lambda m: not m["reminders"]), n)
        await p.press(do="remind", what="now", when="in 1 second", kind="timer")
        check("ringing is shown", await p.state(lambda m: m["ringing"] and m["ringing"][0]["what"] == "now"))
        p.got = []; n = await p.press(do="snooze", minutes=5)
        check("snooze", n["good"] and "5 minutes" in n["text"] and await p.state(lambda m: not m["ringing"] and m["reminders"]), n)

        await p.press(do="cancel", id=clock.waiting()[0]["id"])
        clock.watch("tell you when the rain stops", {"on": "wet"}, store.now() + dt.timedelta(hours=12)); clock.announce("Heads up."); powers.logbook_.every("take out the trash", 7); page_.changed.set()
        s = await p.state(lambda m: m["chores"] and [r["kind"] for r in m["reminders"]] == ["watch"])
        check("a watch and a chore are shown, an announcement is not a reminder", s and s["chores"] == ["take out the trash"] and [r["kind"] for r in s["reminders"]] == ["watch"] and s["reminders"][0]["label"] == "tell you when the rain stops", s and (s["chores"], s["reminders"]))
        n = await p.press(do="cancel", id=s["reminders"][0]["id"]); check("a watch can be cancelled", n["good"] and await p.state(lambda m: not m["reminders"]), n)
        await ws.send(json.dumps({"do": "heard"}))
        s = await p.state(lambda m: m["trains"] and m["alerts"])
        check("trains and warnings reach the page", s and s["trains"][0]["to"] == "Alewife" and [(a["kind"], a["title"], a["bad"]) for a in s["alerts"]] == [("weather", "High Wind Warning", True), ("trains", "Trains", True)] and "from 10 AM" in s["alerts"][0]["text"], s and (s["trains"], s["alerts"]))
        check("asked once, not with every change (and once more to choose the words for today)", sorted(asked) == ["alerts", "alerts", "wall", "warnings"], asked)

        n = await p.press(do="remember", text="Mom likes <b>tulips</b>")
        s = await p.state(lambda m: m["facts"])
        check("remember", n["good"] and s and "tulips" in s["facts"][0]["text"], n)
        n = await p.press(do="remember", text="the password is hunter2"); check("no passwords", n["good"] is False, n)
        n = await p.press(do="forget", id=s["facts"][0]["id"]); check("forget", n["good"] and await p.state(lambda m: not m["facts"]), n)
        n = await p.press(do="undo"); check("undo", n["good"] and await p.state(lambda m: m["facts"]), n)
        await p.press(do="remember", text="The gift for Sam is a red kite, it is a surprise"); quiet = page_.memory.facts[-1]; await p.press(do="forget", id=quiet["id"])
        n = await p.press(do="undo"); check("a secret comes back without being told", quiet.get("hush") and n["good"] and n["text"] == "It is back.", (quiet, n)); await p.press(do="forget", id=quiet["id"])
        n = await p.press(do="music", act="explode"); check("an unknown music button does nothing", n["good"] is False and "don't know" in n["text"], n)
        n = await p.press(do="message", to="Mom", text="Dinner at six", sender="Sam"); s = await p.state(lambda m: m["mail"])
        check("a message waits", n["good"] and s and s["mail"][0]["to"] == "Mom" and not s["mail"][0]["delivered"], n)
        n = await p.press(do="unsend", id=s["mail"][0]["id"]); check("and can be deleted", n["good"] and await p.state(lambda m: not m["mail"]), n)
        await ws.send(json.dumps({"do": "list", "add": "milk and eggs"})); s = await p.state(lambda m: m["lists"])
        check("shopping list", s and s["lists"]["shopping"] == ["milk", "eggs"], s and s["lists"])
        await ws.send(json.dumps({"do": "list", "remove": "milk"})); check("remove from it", await p.state(lambda m: m["lists"].get("shopping") == ["eggs"]))
        w = (await p.state(lambda m: m["words"]))["words"]
        check("the words for today are there, with their goal and their book", w["say"] and w["goal"] and w["link"].startswith("https://") and not w["done"] and not w["stars"], w)
        n = await p.press(do="words", act="did"); check("I did it: a star", n["text"] == "Star number 1. Well done." and await p.state(lambda m: m["words"]["done"] and m["words"]["stars"] == 1), n)
        n = await p.press(do="words", act="undo"); check("not yet: the star goes back", n["good"] and await p.state(lambda m: not m["words"]["done"] and not m["words"]["stars"]), n)
        n = await p.press(do="words", act="another"); check("other words", n["good"] and await p.state(lambda m: m["words"]["id"] != w["id"]), n)
        n = await p.press(do="words", act="dance"); check("an unknown act is refused", n["good"] is False, n)
        await ws.send(json.dumps({"do": "volume", "level": 0.8})); check("volume", await p.state(lambda m: m["volume"] == 0.8))
        n = await p.press(do="music", what="rain"); check("calm sounds", n["good"] and await p.state(lambda m: m["music"] and m["music"]["name"] == "rain"), n)
        n = await p.press(do="music", what="Stop"); check("the word stop stops it", n["text"] == "It is quiet now." and await p.state(lambda m: not m["music"]), n)
        await p.press(do="music", what="rain")
        await ws.send(json.dumps({"do": "say", "text": "Hello from the phone", "style": "grandma"}))
        check("typed words are said and shown on the big screen", await screen.wait(lambda m: m["type"] == "talk" and m["kind"] == "mac" and "from the phone" in m["text"]))
        for line in ("I (1) Application: >> what time is it", "I (1) Application: << It is late."): nerve.line(line)
        check("the big screen shows what the robot hears and says", await screen.wait(lambda m: m["type"] == "talk" and m["kind"] == "said" and m["text"] == "It is late."))

        # Boop's own screen: short messages, each only when it changed
        check("nobody looked up events so far", "outings" not in asked, asked)
        async with connect("ws://%s/live" % here) as ws3:
            b = Phone(ws3); jobs.append(asyncio.ensure_future(b.listen()))
            topic = lambda t, test=lambda m: True, seconds=4: b.wait(lambda m: m.get("t") == t and test(m), seconds)
            await ws3.send(json.dumps({"key": key, "role": "boop"}))
            check("Boop's screen gets every subject", all([await topic(t) for t in ("hello", "sky", "trains", "plans", "timers", "out", "music", "cover", "notices", "words", "mail", "ring")]), [m.get("t") for m in b.got])
            check("its trains have the sign of the line", (await topic("trains"))["rows"][0]["tag"] == "RL" and (await topic("trains"))["rows"][0]["to"] == "Alewife", await topic("trains"))
            check("and events, looked up once", "outings" in asked and asked.count("outings") == 1, asked)
            check("nothing for phones is sent there", not [m for m in b.got if "type" in m], b.got)
            await asyncio.sleep(0.5); b.got = []
            await asyncio.sleep(1.5); check("silence when nothing changes", not b.got, b.got)
            await ws3.send(json.dumps({"do": "remind", "kind": "timer", "what": "tea", "when": "5 minutes"}))
            await ws3.send(json.dumps({"do": "music", "what": "jazz"}))
            m = await topic("note"); check("a wish that does not work: it says why, in two lines", m and "Spotify app" in m["text"] and len(m["text"]) <= 72 and "good" not in m, m)
            m = await topic("timers", lambda m: m["rows"]); check("a timer set on the screen", m and m["rows"][0]["what"] == "Tea" and 290 < m["rows"][0]["at"] - time.time() <= 300, m)
            await ws3.send(json.dumps({"do": "cancel", "id": m["rows"][0]["id"]})); check("and stopped there", await topic("timers", lambda m: not m["rows"]))
            await ws.send(json.dumps({"do": "message", "to": "Mom", "text": "Dinner at six", "sender": "Sam"}))
            m = await topic("mail", lambda m: m["id"]); check("a message waits on the screen", m and m["to"] == "Mom" and m["from"] == "Sam", m)
            await ws3.send(json.dumps({"do": "read", "id": m["id"]})); check("read there: it counts as delivered", await topic("mail", lambda m: not m["id"]) and store.doc("messages")[-1]["delivered"] is True, store.doc("messages"))
            b.got = []; await powers.call("trains", {"line": "red"}) if hasattr(powers, "call") else page_._used("trains", {"line": "red"})
            m = await topic("show"); check("an answer brings its screen, with the train they asked about", m and m["page"] == "Trains" and m["to"] == "Alewife", m)
            b.got = []; n = await p.press(do="words", act="say")
            m = await topic("show"); check("said out loud: Boop's screen shows the sunrise to it", n["good"] and m and m["page"] == "Words" and (await topic("words"))["seen"] == 1, (n, m))
            await ws3.send(json.dumps({"do": "words", "act": "did"})); check("a star from the screen itself", await topic("words", lambda m: m["done"] == 1 and m["stars"] == 1))
            for line in ("I (1) Application: >> tell me a joke", "I (1) Application: << Haha, okay! Why did the robot nap?"): nerve.line(line)
            check("it hears, thinks and feels along", (await topic("heard"))["text"] == "tell me a joke" and (await topic("feel"))["name"] == "laughing" and has_words(await topic("says"), "Why did"), b.got)
            b.got = []; await ws3.send("nonsense"); m = await topic("note"); check("junk from a screen is answered calmly", m and "make sense" in m["text"] and not ws3.close_code, m)

        # the page about his health: it asks, and only it gets the answer
        async with connect("ws://%s/live" % here) as ws6:
            sick = Phone(ws6); jobs.append(asyncio.ensure_future(sick.listen())); await ws6.send(json.dumps({"key": key, "role": "health"})); await ws6.send(json.dumps({"do": "health"}))
            m = await sick.wait(lambda m: m["type"] == "note"); check("without a book about his health it says so", m and not m["good"] and "book" in m["text"], m)
            page_.tries = trials.Trials(health.Health(store.folder)); health_ = []; p.got, screen.got = [], []
            for hours in (24, 720, "a lot"):
                sick.got = []; await ws6.send(json.dumps({"do": "health", "hours": hours})); health_.append(await sick.wait(lambda m: m["type"] in ("health", "note")))
            check("it gets everything in one message, and nonsense a note", [m["type"] for m in health_] == ["health", "health", "note"] and health_[1]["hours"] == 720 and len(health_[0]["areas"]) == 6, [m["type"] for m in health_])
            await asyncio.sleep(.3); check("nobody else gets it, and it gets nothing else", not [m for m in p.got + screen.got if m["type"] in ("health", "now")] and {m["type"] for m in sick.got} <= {"note", "now"}, sick.got)
            first = next(m for m in sick.all if m["type"] == "now"); check("before it asks anything, it knows how things are right now", sick.all[0]["type"] == "now" and first["cloud"] is True and first["busy"] == "" and abs(first["now"] - time.time()) < 60, first)
            live = lambda f: sick.wait(lambda m: m["type"] == "now" and f(m), 3); nerve.wifi, was = True, nerve.wifi; nerve._touch(); steps = []
            for line, what in (("I (1) StateMachine: State: connecting -> listening", "listening"), ("I (1) Application: >> is my secret plan safe", "thinking"), ("I (1) StateMachine: State: listening -> speaking", "speaking"), ("I (1) StateMachine: State: speaking -> idle", "here")):
                nerve.line(line); begin = time.time(); m = await live(lambda m: m["what"] == what); steps.append((what, bool(m), round(time.time() - begin, 2)))
            check("it sees him listen, think, speak and rest, each within a second", all(ok and took < 1 for _, ok, took in steps), steps)
            sick.got = []; await powers.call("calculate", {"question": "2+2"}); m = await live(lambda m: m["did"] and m["did"]["name"] == "calculate"); check("and which tool worked for him, for how long", m and m["did"]["good"] and m["did"]["took"] < 5 and m["busy"] in ("", "calculate"), sick.got)
            sick.got = []; await page_.do_pulse({"build": "abc", "up": 900}); m = await live(lambda m: m["report"]); check("a new report shows at once, so the page knows when to ask", m and abs(m["report"] - time.time()) < 5, sick.got)
            sick.got = []; await asyncio.sleep(1.5); check("a quiet time costs nothing", not sick.got, sick.got); nerve.wifi = was; nerve._touch()
            alarms = []; page_.pulses.clear(); ear = logging.Handler(); ear.emit = lambda r: alarms.append(r.getMessage()); remote.log.addHandler(ear)
            for up, crashes in ((9000, 1), (9060, 1), (30, 2)): await page_.do_pulse({"build": "abc", "up": up, "crashes": crashes, "why": "stuck"}); alarms.append(up)
            page_.pulses.clear(); await page_.do_pulse({"build": "abc", "up": 40, "crashes": 1, "why": "crash"}); page_.pulses.clear()
            alarms.append(73); await page_.do_pulse({"build": "abd", "up": 73, "crashes": 1, "why": "cable"}); page_.pulses.clear(); remote.log.removeHandler(ear)              # a new program was put on, and the crash was in the morning
            check("the log cries only when he has just crashed, not when this brain starts and hears of an old crash", [a if isinstance(a, int) else a.split(": ")[-1] for a in alarms] == [9000, 9060, "stuck", 30, "crash", 73], alarms)
            check("how he is, in two words", m and m["head"] and m["head"]["two"] in ("Works fine", "All good", "One moment") and len(m["head"]["beside"]) == 2, m and m["head"])
            tale = []
            for ask in ({"do": "watch"}, {"do": "watch", "stretch": "week", "part": "touch"}, {"do": "watch", "stretch": 7, "part": ["x"]}): sick.got = []; await ws6.send(json.dumps(ask)); tale.append(await sick.wait(lambda m: m["type"] in ("story", "note")))
            check("the lower half of the window: when asked, for one part, and nonsense breaks nothing", [t["type"] for t in tale] == ["story"] * 3 and tale[1]["curve"]["name"] == tale[1]["chosen"] == "touch" and len(tale[0]["parts"]) == 6 and tale[2]["stretch"] == "day", [t.get("stretch") or t for t in tale])
            for word in ("off", "leave"): sick.got = []; await ws6.send(json.dumps({"do": word})); m = await sick.wait(lambda m: m["type"] == "note"); check("a button of the window: " + word, m and m["good"] and [e["name"] for e in page_.tries.h.events(time.time() - 60, None, "boop")].count(word) == 1, m)
            page_.pulses.clear(); check("never a word that somebody said", "secret plan" not in json.dumps([m for m in sick.all if m["type"] in ("now", "health")]))

        # the real Boop: a key of its own, and only the buttons that its screen has
        own = remote.key_of(store.folder, name="robot.key"); asks, sides = [], []
        check("the robot has a key of its own", own != key and len(own) >= 24 and stat.S_IMODE(os.stat(store.folder / "robot.key").st_mode) == 0o600)
        nerve.write = lambda text: asks.append(text) or True
        nerve.line("I (9) boop: looking for a home"); nerve.line("I (9) boop: looking for a home")
        check("it is told the way home, once in ten seconds", len(asks) == 1 and re.fullmatch(r"boop home [A-Za-z0-9-]+ %d %s [\d.]+" % (remote.PORT, re.escape(own)), asks[0]), len(asks))
        nerve.fd, nerve.attached, nerve.app, nerve.state = None, False, "", "unknown"
        async with connect("ws://%s/live" % here) as ws4, connect("ws://%s/live" % here) as ws5:
            r, second = Phone(ws4), Phone(ws5); jobs.extend(asyncio.ensure_future(x.listen()) for x in (r, second))
            topic = lambda t, test=lambda m: True, seconds=4: r.wait(lambda m: m.get("t") == t and test(m), seconds)
            await ws4.send(json.dumps({"key": own, "role": "phone"}))                 # whatever it says: with this key it is the robot
            check("the real one gets the same news as the preview", all([await topic(t) for t in ("hello", "trains", "plans", "timers", "music", "words", "ring")]) and not [m for m in r.got if "type" in m], [m.get("t") for m in r.got])
            check("and now the Mac feels it without a cable", nerve.attached and nerve.wifi)
            r.got = []; await ws4.send(json.dumps({"do": "felt", "kind": "state", "text": "listening"})); await ws4.send(json.dumps({"do": "felt", "kind": "heard", "text": "good evening"}))
            check("what it hears is on the big screen", await screen.wait(lambda m: m["type"] == "talk" and m["kind"] == "heard" and m["text"] == "good evening") and nerve.state == "listening", nerve.state)
            await ws4.send(json.dumps({"do": "felt", "kind": "restart", "text": "x"})); await ws4.send(json.dumps({"do": "say", "text": "the robot must not do this"})); await ws4.send(json.dumps({"do": "restart"})); await ws4.send(json.dumps({"do": "health"}))
            m = await topic("note"); check("only the buttons of its screen work for it", m and "don't know" in m["text"], m)
            await asyncio.sleep(.3); check("it does not get its own talk back", not [m for m in r.got if m.get("t") in ("heard", "says", "mode", "feel")] and not [m for m in screen.got if "must not do this" in str(m)], r.got)
            await ws4.send(json.dumps({"do": "pulse", "build": "1 abc", "up": 65, "crashes": 1, "why": "crash", "pictures": 1800, "seconds": 60, "work": 9000, "worst": 31000, "own": 12000, "thief": "stackchan", "took": 17400, "page": 2, "battery": 84, "plugged": False, "saves": 300, "stacks": [1, 2, 3], "load": [410, 230, 300, 350, 500], "secret": "no", "inside": {"a": 1}, "tired": 1, "tight": [1, 78, 2, 9, 6, 1, 0, 3],
                                       "way": "websocket", "voice": [2, 12600, 1, 180, 180, 300, 210, 0, 3, 2, 240, 120, 1300, 2150, 3400, 1, 930, 1, 4]}))
            for _ in range(100):
                if page_.pulses: break
                await asyncio.sleep(.02)
            m = page_.pulses[-1] if page_.pulses else {}; check("its pulse is kept, and only what belongs to it", m.get("pictures") == 1800 and m.get("page") == "Trains" and m.get("stacks") == [1, 2, 3] and m.get("load") == [410, 230, 300, 350, 500] and "secret" not in m and "inside" not in m and json.loads((store.folder / "pulse.json").read_text())[-1] == m, m)
            told = await asyncio.to_thread(subprocess.run, [sys.executable, str(HERE.parent / "boop/tools/pulse.py"), str(store.folder / "pulse.json")], capture_output=True, text=True)
            far, near = [await powers.remind("wake up", when, "", kind) for when, kind in (("tomorrow at 7 am", "alarm"), ("in 20 minutes", "timer"))]
            check("on battery, an alarm for tomorrow needs a plug", "plug you in" in far and "plug you in" not in near, (far, near)); clock.cancel([i for i in clock.waiting() if i["what"] == "wake up"])
            check("how he spoke has names, and they are in the order of his program", m.get("talk") == dict(answers=2, spoke=12600, holes=1, silent=180, longest=180, waited=300, pieces=210, missing=0, hidden=3, stretched=2, late=240, held=120, thought=1300, felt=2150, slowest=3400,
                                                                                                  opened=1, opening=930, closed=1, paused=4, way="websocket"), m.get("talk"))
            check("'robot pulse' shows that, too", re.search(r"websocket +2 +12 s +1 +\(180\) +0 +240 +120 +3\+2 +2\.1 +\(1\.3\) +930 +4", told.stdout), told.stdout[-700:])
            check("who had the tightest half second on the other half of the chip, and that he had to leave the heavy work out", re.search(r" 1% +1  microphone 78, Wi-Fi 9, net 6, listener 3, main 2, clock 1\n", told.stdout) and m.get("tight") == [1, 78, 2, 9, 6, 1, 0, 3], told.stdout[-900:])
            check("it also says who was in the way of his slowest picture", re.search(r"31\.0 Trains +own 12, body 17 ", told.stdout), told.stdout[-900:])
            check("and 'robot pulse' shows it", told.returncode == 0 and "30.0" in told.stdout and "Trains" in told.stdout and "41/23/30" in told.stdout and "started after: crash" in told.stdout, told.stdout[-300:] + told.stderr[-300:])
            await quick(page_, r, ws4, powers, clock, here, key)
            await ws5.send(json.dumps({"key": own, "role": "robot"}))
            check("it comes back after a crash: the new line counts, the old one is closed", await second.wait(lambda m: m.get("t") == "hello") and list(page_.open.values()).count("robot") == 1)
            await asyncio.sleep(.3); check("and it is still there for the Mac", ws4.close_code is not None and nerve.wifi and nerve.attached, (ws4.close_code, nerve.wifi))
        for _ in range(100):
            if not nerve.attached: break
            await asyncio.sleep(.02)
        check("when it hangs up, the Mac notices", not nerve.attached and not nerve.wifi and "robot" not in page_.open.values()); del nerve.write
        n = await p.press(do="show", name="magic"); check("a show waits for the stage", n["good"] and "DANCE" in n["text"] and await p.state(lambda m: m["queued"] == ["magic"]), n)
        ready.set()
        check("it starts by itself", await p.state(lambda m: m["stage"] == "magic", 8))
        n = await p.press(do="feel", name="happy"); check("hands off while a show runs", n["good"] is False and "show is running" in n["text"], n)
        n = await p.press(do="endshow"); check("it can be stopped", n["good"] and await p.state(lambda m: m["stage"] == "here", 6), n)
        for c in ({"do": "head", "yaw": 20, "pitch": 30}, {"do": "feel", "name": "love"}, {"do": "light", "left": "#ff0000", "right": "#0000ff"}): await ws.send(json.dumps(c))
        await asyncio.sleep(0.6)
        check("the puppet moves", abs(fake.yaw - 20) < 1 and fake.mood == "love" and fake.want["rgb"]["left"] == "#ff0000", (fake.yaw, fake.mood, fake.want["rgb"]))
        n = await p.press(do="ask", text="what time is it"); check("asking is explained on stage", n["good"] is False and "AI AGENT" in n["text"], n)
        await ws.send(json.dumps({"do": "say", "text": "I am on stage"})); await asyncio.sleep(0.5)
        check("on stage the robot says it itself", fake.busy or director.can_talk)
        n = await p.press(do="restart"); check("no restart without a cable", n["good"] is False, n)
        await ws.send(json.dumps({"do": "hush"})); check("hush", await p.state(lambda m: m["music"] is None and not m["ringing"]))
        fake.vanish(); check("the robot leaves", await p.state(lambda m: m["stage"] == "waiting", 6))
    os.environ["ROBOT_X"] = ""; card = remote.show_code(store.folder)
    check("the code page is private and has a code", stat.S_IMODE(os.stat(card).st_mode) == 0o600 and "<svg" in card.read_text() and key not in card.read_text())
    stop.set(); await asyncio.wait_for(asyncio.gather(*jobs, return_exceptions=True), 8)
    if NODE:
        from pretend_boop import FEW, World
        w = World(aaa={**FEW, "crash every": 90}, bbb={}); empty = dashboard.everything(w.trials); w.go(200); w.program("bbb", "least"); w.go(90); full = dashboard.everything(w.trials); w.trials.stop("a test")
        await asyncio.gather(*(asyncio.to_thread(runs, *a) for a in (("app/health.html", [empty, full, dashboard.everything(w.trials, 720), {"type": "note", "text": "x", "good": False}], 8), ("app/remote.html", evening(p), 40), ("app/screen.html", screen.all + evening(p)[-4:], 1), ("boop/web/preview.html", b.all, 40))))
    else:
        print("note  no Node on this computer: the pages were not played with")
    print("ALL GOOD" if not bad else "%d WRONG" % bad)
asyncio.run(main())
sys.exit(1 if bad else 0)
