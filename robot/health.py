"""health.py - how Boop and his brain on this Mac feel, over days. It only watches: it changes nothing, and it asks no model.

  h = Health(folder)               the notebook data/health.db. Only numbers and names of parts, never a word that somebody said
  h.pulse(p)                       a report of Boop's own program, once a minute
  h.note(kind, name, value, good)  something happened: a tool was used, a line dropped, a crash
  measure(pulses, events)          {name of a number: (value, how many minutes, taps, calls or seconds of speech stand behind it)}
  judge(values)                    the areas (alive, memory, pictures, touch, line, brain): good, watch, bad or unknown
  compare(before, after)           which numbers got better and which got worse, more than they wobble by themselves
  alike(pulses, pulses)            the numbers that depend on what he does, compared only where he did the same, and which of the differences may be luck
  watch(...)                       the part of service.py that writes down what the brain itself does

Command line: robot health [hours]        what is good, what is not, and where to look
              robot health page           the same as a page with curves, in the browser
              robot health crash          the last crashes, with the lines of the program where they happened
              robot health 24 --json      for programs

It costs Boop one short message a minute, which he sends anyway, and this Mac one line in a file. Changes are the business of trials.py.
"""
import asyncio
import gzip
import json
import logging
import os
import random
import re
import resource
import shutil
import sqlite3
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import NamedTuple

HERE = Path(__file__).resolve().parent
DAY = 86400
KEEP = 30 * DAY                                             # so long the notebook remembers every minute. The numbers of each day stay for ever
QUIET = 300                                                 # nothing heard for so long: "unknown", and that is never the same as "good"
LOOK = 300                                                  # so often the brain writes down how it is itself
NAME = re.compile(r"[^a-z0-9 _.:+-]")
FIRST_ORDER = ("Face", "Glance", "Trains", "Weather", "Today", "Timers", "Weekend", "Music", "Words")          # of the screens, until December 28


class Number(NamedTuple):
    area: str
    words: str
    unit: str
    more: bool                                              # True: more is better
    good: float                                             # from here on it is good. What people feel or what the chip needs, not what Boop happens to reach
    bad: float                                              # from here on it is bad
    noise: float                                            # so much it wobbles by itself
    need: int                                               # with fewer minutes, taps or calls behind it, it says nothing
    where: str                                              # where somebody who wants to make it better begins to read


NUMBERS = {
    "crashes": Number("alive", "crashes", "", False, 0, 2, .5, 10, "docs/health.md, After a crash"),
    "silence": Number("alive", "minutes without a report", "%", False, 5, 40, 5, 30, "robot status, robot log: was it the Wi-Fi, this Mac or Boop?"),
    "least": Number("memory", "least free fast memory", "kB", True, 25, 10, 2, 10, "boop/firmware/README.md, the table about memory"),
    "block": Number("memory", "largest free piece of it", "kB", True, 12, 4, 2, 10, "the same table"),
    "wire": Number("memory", "least free memory for Wi-Fi and display", "kB", True, 17, 5, 2, 10, "the same table: 8 kB of the fast memory are too slow for a wire"),
    "leak": Number("memory", "memory lost", "kB an hour", False, 4, 40, 4, 180, "what is made again and again and never given back: boop/src, components/boop"),
    "stack": Number("memory", "least room left in a task", "bytes", True, 1000, 400, 300, 10, "xTaskCreate in components/boop and hal/board, task_stack in stackchan_display.cc"),
    "voice": Number("memory", "least room left in a task of the voice", "bytes", True, 500, 200, 150, 10, "M5Stack's own sizes, in their audio_service.cc and application.cc"),
    "saves": Number("memory", "room for settings", "entries", True, 60, 30, 10, 10, "who writes settings too often: Settings in boop/firmware/robot"),
    "asleep": Number("pictures", "work for a picture, asleep", "ms", False, 40, 90, 5, 10, "docs/tried.md: on the real chip the strips count. Then boop/src/face.cpp, life.cpp"),
    "awake": Number("pictures", "work for a picture, awake", "ms", False, 25, 60, 3, 10, "boop/src/face.cpp, scene.cpp"),
    "worst": Number("pictures", "the slow pictures", "ms", False, 100, 300, 25, 10, "robot pulse: on which page, how much of it was his own work, and who had the chip meanwhile"),
    "touch": Number("touch", "a finger's answer", "ms", False, 100, 250, 15, 10, "Device::round in components/boop/device.cpp"),
    "slowest": Number("touch", "the slow answers", "ms", False, 200, 500, 50, 10, "the page it happened on: robot pulse"),
    "lost": Number("touch", "messages lost inside", "an hour", False, 1, 20, 2, 30, "the queue in components/boop/device.cpp"),
    "wifi": Number("line", "Wi-Fi", "dBm", True, -67, -82, 4, 10, "where Boop stands. A program can't help"),
    "drops": Number("line", "drops of Boop's line", "a day", False, 6, 40, 5, 60, "components/boop/line.cpp, remote.py"),
    "cloud": Number("line", "drops of the cloud", "a day", False, 12, 80, 8, 60, "link.py, robot log. Often it is the cloud itself"),
    "holes": Number("line", "holes in his voice", "a minute", False, .5, 5, .5, 60, "robot pulse: which way do his words come, and how late? Then boop/firmware/robot/voice.h"),
    "reply": Number("line", "until he answers", "s", False, 2.5, 6, .4, 5, "robot pulse: is it the line, the cloud or a tool? docs/tried.md"),
    "call": Number("line", "until his line to the cloud is open", "s", False, 1.5, 4, .3, 3, "OpenLine in M5Stack's application.cc, boop/firmware/robot/quick_line.cc"),
    "faults": Number("brain", "tools that failed", "%", False, 3, 20, 3, 10, "robot log: which tool, and why"),
    "slow": Number("brain", "the slow tools", "s", False, 5, 12, 1, 10, "robot log, web.py: how long it waits for others"),
    "errors": Number("brain", "errors in the log", "a day", False, 2, 20, 4, 60, "robot log"),
    "ram": Number("brain", "memory of the brain", "MB", False, 300, 900, 50, 3, "what service.py keeps for ever"),
    "cpu": Number("brain", "the brain's share of a processor", "%", False, 10, 50, 4, 3, "what runs too often: a loop in service.py, remote.py or watch.py"),
    "lag": Number("brain", "the brain was late", "s", False, .5, 3, .3, 3, "something blocks its loop: asyncio.to_thread"),
    "disk": Number("brain", "room on this Mac", "GB", True, 20, 5, 1, 1, "the owner decides what may go"),
}
AREAS = tuple(dict.fromkeys(n.area for n in NUMBERS.values()))


def level(key, value):
    """good, watch or bad, and 100 to 0 points."""
    n = NUMBERS[key]
    part = (value - n.bad) / (n.good - n.bad)
    return ("good" if part >= 1 else "bad" if part <= 0 else "watch"), round(100 * min(1, max(0, part)))


def amount(key, value):
    n = NUMBERS[key]
    return "%s%s" % (("%.1f" % value).rstrip("0").rstrip(".") if abs(value) < 100 else "%d" % value, "%" if n.unit == "%" else " " + n.unit if n.unit else "")


def say(key, value):
    return "%s %s" % (NUMBERS[key].words, amount(key, value))


def top(values, part=.9):
    """The value that so many of them don't pass."""
    s = sorted(values)
    return s[min(len(s) - 1, int(part * len(s)))]


def slope(points):
    """How much y grows for one x: the middle of many pairs, so one odd point does not count (Theil and Sen)."""
    some = points[::max(1, len(points) // 60)]
    pairs = [(b[1] - a[1]) / (b[0] - a[0]) for i, a in enumerate(some) for b in some[i + 1:] if b[0] > a[0]]
    return statistics.median(pairs) if pairs else 0.0


CALM = 100                                                  # seconds: the first minute after a start is always slow
TALK = ("answers", "spoke", "holes", "silent", "longest",                          # what his program tells about his voice, in this order: how many answers, and how long he spoke (ms). Holes: how many, all together, the longest (ms)
        "waited", "pieces", "missing", "hidden", "stretched", "late", "held",       # between sentences the cloud left him waiting (ms). Pieces of sound: came, never came. Holes that he bridged, pauses made longer. The latest piece came so late, the first one waited so long (ms)
        "thought", "felt", "slowest",                                               # until his first sound: since the cloud knew the words, and since somebody fell silent, on average and the longest (ms, -1: not known)
        "opened", "opening", "closed",                                              # his line to the cloud: so often it opened, in so many ms, and so often it closed. boop/firmware/robot/voice.h counts most of it
        "paused")                                                                   # so often somebody went on although he believed already that they had finished: "patience" in trials.py


def talked(p, key):
    """One of these numbers, or 0 when there was nothing to measure."""
    return max(0, p.get("talk", {}).get(key, 0))


MIDDLE, TENTH = (lambda some: statistics.median(v for v, _ in some)), (lambda some: top([v for v, _ in some]))
MEAN = lambda some: sum(v * n for v, n in some) / sum(n for _, n in some)
ALIKE = {                                                   # the numbers that depend on what he does: what one minute says about them (a value, and how often it was measured), and how the minutes are put together
    "asleep": (lambda p: (p["work"] / 1000, 1) if p["mode"] == "asleep" and p.get("pictures", 0) > 20 and p.get("up", 0) > CALM else None, MIDDLE),
    "awake": (lambda p: (p["work"] / 1000, 1) if p["mode"] == "awake" and p.get("pictures", 0) > 20 and p.get("up", 0) > CALM else None, MIDDLE),
    "worst": (lambda p: (p["worst"] / 1000, 1) if p.get("worst") and p.get("up", 0) > CALM else None, TENTH),
    "touch": (lambda p: (p["answer"] / 1000, p["touches"]) if p.get("touches") else None, MEAN),
    "slowest": (lambda p: (p["slowest"] / 1000, p["touches"]) if p.get("touches") else None, TENTH),
    "holes": (lambda p: (talked(p, "holes") * 60000 / talked(p, "spoke"), talked(p, "spoke") // 1000) if talked(p, "spoke") >= 1000 else None, MEAN),          # a second of speech counts as one measurement
    "reply": (lambda p: (talked(p, "felt") / 1000, talked(p, "answers")) if talked(p, "felt") and talked(p, "answers") else None, MEAN),
    "call": (lambda p: (talked(p, "opening") / 1000, talked(p, "opened")) if talked(p, "opening") and talked(p, "opened") else None, MEAN),
}
LUCK, DEALS = .01, 200                                      # a difference counts only when chance alone makes one that big in fewer than 1 of 100 cases


def mode(p):
    """What Boop did in that minute. Older programs don't say it, so it is guessed."""
    return p.get("mode") or ("awake" if p.get("touches") or not p.get("dark") else "asleep")


def page(p):
    """The screen that was slowest in that minute. Programs up to December 28 told its number, and since then the order is another one."""
    n = p.get("page", "?")
    return n if isinstance(n, str) else FIRST_ORDER[n] if n in range(len(FIRST_ORDER)) else "?"


class Health:
    def __init__(self, folder=None, now=time.time):
        folder = Path(folder or os.environ.get("ROBOT_DATA") or HERE / "data")
        folder.mkdir(parents=True, exist_ok=True)
        self.path, self.now, self.lock, self.known = folder / "health.db", now, threading.RLock(), {}
        try:
            self._open()
        except sqlite3.DatabaseError as e:
            if isinstance(e, sqlite3.OperationalError):     # busy or no room: that is not the notebook's fault
                raise
            os.replace(self.path, self.path.with_suffix(".damaged"))
            for rest in ("-wal", "-shm"):
                Path(str(self.path) + rest).unlink(missing_ok=True)
            self._open()                                    # an empty one has forgotten all failures, so nobody goes on without a person
            self.ask("insert or replace into stopped values(1, ?, ?)", now(), "the notebook was damaged, and what was tried before is forgotten (health.damaged)")

    def _open(self):
        self.db = sqlite3.connect(self.path, timeout=10, check_same_thread=False, isolation_level=None)
        os.chmod(self.path, 0o600)
        for sql in ("pragma journal_mode=wal", "pragma synchronous=normal",
                    "create table if not exists pulse(at real primary key, build text, mode text, data text) without rowid",
                    "create table if not exists event(at real, kind text, name text, value real, good integer)",
                    "create index if not exists event_at on event(at)", "create index if not exists event_kind on event(kind, at)",
                    "create table if not exists day(day text, key text, value real, behind integer, primary key(day, key)) without rowid",
                    "create table if not exists stopped(id integer primary key check(id = 1), at real, why text)"):
            self.db.execute(sql)

    def ask(self, sql, *given):
        with self.lock:
            return self.db.execute(sql, given).fetchall()

    # ---------------------------------------------------------------- what comes in
    def pulse(self, p):
        p = {k: v for k, v in p.items() if v is not None}
        at = float(p.get("at") or self.now())
        with self.lock:
            self.known.pop(at, None)
            self.ask("insert or replace into pulse values(?,?,?,?)", at, str(p.get("build", ""))[:40], mode(p), json.dumps(p, separators=(",", ":")))

    def note(self, kind, name="", value=None, good=True):
        """name is the name of a part or a tool, never a text: whatever looks different is taken out."""
        self.ask("insert into event values(?,?,?,?,?)", self.now(), kind, NAME.sub("", str(name).lower())[:120], value, int(bool(good)))

    def clean(self):
        """Once a day: the numbers of the days that are over, and away with what is too old."""
        today = int(time.mktime(time.localtime(self.now())[:3] + (0, 0, 0, 0, 0, -1)))
        have = {d for d, in self.ask("select distinct day from day")}
        for back in range(1, 8):
            begin = int(time.mktime(time.localtime(today - back * DAY + DAY // 2)[:3] + (0, 0, 0, 0, 0, -1)))
            name = time.strftime("%Y-%m-%d", time.localtime(begin))
            if name not in have:
                for key, (value, behind) in self.measure(begin, begin + DAY).items():
                    self.ask("insert or replace into day values(?,?,?,?)", name, key, value, behind)
        for table in ("pulse", "event"):
            self.ask("delete from %s where at < ?" % table, self.now() - KEEP)

    # ---------------------------------------------------------------- what is in there
    def pulses(self, begin, end=None, build=None):
        """The minutes in order. A written one never changes, so each is unpacked only once: a verdict looks at two days of them."""
        begin, end = float(begin), float(end or self.now() + 1)
        with self.lock:
            if len(self.known) > 5000:
                self.known.clear()
            keys = [r[0] for r in (self.ask("select at from pulse where at >= ? and at < ? order by at", begin, end) if build is None else
                                   self.ask("select at from pulse where at >= ? and at < ? and build = ? order by at", begin, end, build))]
            if missing := [k for k in keys if k not in self.known]:
                for at, b, m, d in self.ask("select at, build, mode, data from pulse where at >= ? and at <= ?", missing[0], missing[-1]):
                    p = json.loads(d)
                    self.known.setdefault(at, dict(p, at=at, build=b, mode=m, page=page(p)))
            return [self.known[k] for k in keys]

    def events(self, begin, end=None, kind=None):
        rows = self.ask("select at, kind, name, value, good from event where at >= ? and at < ?%s order by at, rowid" % ("" if kind is None else " and kind = ?"), begin, end or self.now() + 1, *([] if kind is None else [kind]))
        return [dict(zip(("at", "kind", "name", "value", "good"), r)) for r in rows]

    def last(self):
        rows = self.ask("select at from pulse order by at desc limit 1")
        return self.pulses(rows[0][0], rows[0][0] + .001)[0] if rows else None

    def brain(self):
        """(the commit that the brain runs with, since when), or None"""
        rows = self.ask("select name, at from event where kind = 'brain' and name like 'start %' order by at desc, rowid desc limit 1")
        return (rows[0][0].split(" ")[1], rows[0][1]) if rows else None

    def measure(self, begin, end=None, build=None):
        return measure(self.pulses(begin, end, build), self.events(begin, end))


def gap(a, b, events):
    """Minutes without a report between two reports. It is not Boop's fault when somebody switched him off, when the brain was off, or when the house had no internet."""
    seconds = b["at"] - a["at"]
    if seconds < 90 or b.get("up", 0) < seconds and b.get("why") in ("power", "button", "restart", "cable"):
        return 0
    if seconds > 900 and not any(a["at"] < e["at"] < b["at"] for e in events if e["kind"] == "brain"):
        return 0
    if any(a["at"] - 60 < e["at"] < b["at"] + 60 for e in events if e["kind"] == "cloud" and not e["good"]):
        return 0
    return seconds / 60 - 1


def runs(pulses):
    """The minutes from one start of Boop to the next."""
    out = []
    for p in pulses:
        if not out or p.get("up", 0) < out[-1][-1].get("up", 0) or p["build"] != out[-1][-1]["build"]:
            out.append([])
        out[-1].append(p)
    return out


def crashes(pulses):
    """How often he crashed between the first and the last of these minutes. He counts it himself."""
    every = runs(pulses)
    grown = [r[-1].get("crashes", 0) - r[0].get("crashes", 0) for r in every] + [b[0].get("crashes", 0) - a[-1].get("crashes", 0) for a, b in zip(every, every[1:])]
    return sum(max(0, g) for g in grown)


def measure(pulses, events):
    out = {}

    def put(key, value, n):
        if n >= NUMBERS[key].need:
            out[key] = (round(float(value), 2), n)
    if pulses:
        put("crashes", crashes(pulses), len(pulses))
        minutes = max(1, (pulses[-1]["at"] - pulses[0]["at"]) / 60 + 1)
        put("silence", 100 * min(1, sum(gap(a, b, events) for a, b in zip(pulses, pulses[1:]) if b["at"] - a["at"] >= 90) / minutes), int(minutes))
        for key, field, scale in (("least", "lowest", 1024), ("wire", "dma_low", 1024), ("block", "block", 1024), ("saves", "saves", 1)):
            some = [p[field] / scale for p in pulses if isinstance(p.get(field), (int, float))]
            put(key, min(some or [0]), len(some))
        for key, part in (("stack", slice(3)), ("voice", slice(3, None))):      # first our three tasks, then M5Stack's. 0: that task is not there yet
            some = [min(s) for s in ((p.get("stacks") or [])[part] for p in pulses) if s and min(s) > 0]
            put(key, min(some or [0]), len(some))
        points = [(p["up"] / 3600, (p.get("inside", 0) + p.get("outside", 0)) / 1024) for p in max(runs(pulses), key=len) if p.get("up", 0) > 600]
        put("leak", max(0, -slope(points)) if len(points) > 2 else 0, len(points))
        for key, (pick, how) in ALIKE.items():
            some = [x for x in map(pick, pulses) if x]
            put(key, how(some) if some else 0, sum(n for _, n in some))
        put("lost", sum(p.get("lost", 0) + p.get("stuck", 0) for p in pulses) * 60 / len(pulses), len(pulses))
        some = [p["wifi"] for p in pulses if p.get("wifi", 0) < 0]
        put("wifi", statistics.median(some or [0]), len(some))
    kinds, own = {}, {}
    for e in events:
        kinds.setdefault(e["kind"], []).append(e)
        if e["kind"] == "brain" and e["value"] is not None:
            own.setdefault(e["name"], []).append(e["value"])
    awake = len(own.get("size", ())) * LOOK // 60           # so many minutes the brain was there to see something
    for key, kind in (("drops", "line"), ("cloud", "cloud"), ("errors", "error")):
        put(key, sum(not e["good"] for e in kinds.get(kind, ())) / max(.25, awake / 1440), awake)
    for key, name in (("ram", "size"), ("cpu", "cpu"), ("lag", "late")):
        put(key, top(own.get(name) or [0]), len(own.get(name, ())))
    put("disk", (own.get("disk") or [0])[-1], len(own.get("disk", ())))
    if tools := kinds.get("tool"):
        put("faults", 100 * sum(not e["good"] for e in tools) / len(tools), len(tools))
        put("slow", top([e["value"] or 0 for e in tools]), len(tools))
    return out


def judge(values, silent=False):
    """[(area, level, points, [(key, value, level, points)])], the worst first. An area is as good as its worst number: an average would hide it."""
    out = []
    for area in AREAS:
        rows = sorted(((k, v[0], *level(k, v[0])) for k, v in values.items() if NUMBERS[k].area == area), key=lambda r: r[3])
        out.append((area, "unknown", None, rows) if silent and area == "alive" or not rows else (area, rows[0][2], rows[0][3], rows))
    order = {"bad": 0, "watch": 1, "unknown": 2, "good": 3}
    return sorted(out, key=lambda a: (order[a[1]], a[2] if a[2] is not None else 50))


def whole(areas):
    """All of him in one word and one number: as good as his worst part. "good" takes more than half of the parts: right after a start nearly nothing is known."""
    known = [a for a in areas if a[2] is not None]
    if not known or known[0][1] == "good" and len(known) <= len(areas) / 2:
        return "too early to say", None
    return known[0][1], known[0][2]


def compare(before, after):
    """{key: +1 better, 0 the same, -1 worse}, only for numbers that both have. Worse counts only while the number is not good anyway."""
    out = {}
    for key in before.keys() & after.keys():
        n, a, b = NUMBERS[key], before[key][0], after[key][0]
        gain = (b - a) if n.more else (a - b)
        real = max(n.noise, abs(a) * .1)
        out[key] = 1 if gain > real else -1 if gain < -real and level(key, b)[0] != "good" else 0
    return out


def alike(before, after):
    """(numbers before, numbers after, the keys whose difference may be luck) for everything in ALIKE. Minutes are compared only with minutes in which he did the same: asleep with asleep, a touched Weekend
    with a touched Weekend. And each of these pairs counts on both sides the same. In one pot, a program looks slow only because somebody played with it more: that happened on its very first day.
    Luck: the minutes of each pair are dealt out again, as if nothing had changed. When that often makes a difference as big, it proves nothing."""
    pairs, a, b, lucky = {}, {}, {}, set()
    for side, pulses in enumerate((before, after)):
        for p in pulses:
            pairs.setdefault((p["mode"], p.get("page", 0), bool(p.get("touches"))), ([], []))[side].append(p)
    for key, (pick, how) in ALIKE.items():
        some = [[[x for x in map(pick, side) if x] for side in two] for two in pairs.values()]
        some = [(x, y, min(sum(n for _, n in x), sum(n for _, n in y))) for x, y in some if min(len(x), len(y)) > 1]
        behind = sum(n for *_, n in some)
        if behind < NUMBERS[key].need:
            continue
        both = lambda some: [sum(how(two[side]) * two[2] for two in some) / behind for side in (0, 1)]
        old, new = both(some)
        a[key], b[key] = (round(old, 2), behind), (round(new, 2), behind)
        if compare({key: a[key]}, {key: b[key]})[key]:
            deal, hits = random.Random(1), 0
            for _ in range(DEALS):
                dealt = []
                for x, y, n in some:
                    every = x + y
                    deal.shuffle(every)
                    dealt.append((every[:len(x)], every[len(x):], n))
                x, y = both(dealt)
                hits += (y - x if new > old else x - y) >= abs(new - old)
                if hits > LUCK * DEALS:
                    lucky.add(key)
                    break
    return a, b, lucky


# ---------------------------------------------------------------- the part of service.py
def soon(f, *given):
    """Writes in a thread of its own, so the brain never waits for the disk. A full disk must not stop the brain either, and an error here must not be counted as an error: that would never end."""
    def quietly():
        try:
            f(*given)
        except Exception:
            pass
    try:
        asyncio.get_running_loop().run_in_executor(None, quietly)
    except RuntimeError:
        quietly()


class Count(logging.Handler):
    """Counts errors in the log, without their words."""

    def __init__(self, tracker):
        super().__init__(logging.ERROR)
        self.tracker = tracker

    def emit(self, record):
        soon(self.tracker.note, "error", record.name, None, False)


FAULTS = re.compile(r"The laptop was too slow this time|Something went wrong inside the laptop")
BACKTRACE = re.compile(r"Backtrace:((?: ?0x[0-9a-f]{8}(?::0x[0-9a-f]{8})?)+)")


def follow(tracker, powers, nerve=None):
    """Everybody who tells something: the tools, the log, and the robot's cable."""
    powers.listeners.append(lambda name, given, text, took: soon(tracker.note, "tool", name, round(took, 2), not FAULTS.search(text)))
    handler = Count(tracker)
    logging.getLogger().addHandler(handler)
    if nerve:
        def crash(kind, text):
            m = BACKTRACE.search(text) if kind == "trouble" else None
            if m:                                           # only the addresses: what they mean is in the program's own file
                soon(tracker.note, "crash", " ".join(re.findall(r"(?<![:\w])0x[0-9a-f]{8}", m[1]))[:120], None, False)
        nerve.listeners.append(crash)
    return handler


def commit():
    """What this brain is made of: the last commit, with a + when something of it was not in Git."""
    try:
        git = lambda *words: subprocess.run(["git", "-C", str(HERE), *words], capture_output=True, text=True, timeout=20).stdout.strip()
        return git("rev-parse", "--short", "HEAD") + ("+" if git("status", "--porcelain", "--untracked-files=no", "--", ".", ":!boop/firmware", ":!docs") else "")
    except (OSError, subprocess.SubprocessError):
        return "unknown"


async def watch(tracker, stop, link=None, nerve=None, step=None, every=5.0):
    """Looks every few seconds if a line has dropped, and every five minutes how the brain itself is. step() is called once a minute (the trials)."""
    was, slow, minute, late, used, day = {}, 0, 0, 0.0, time.process_time(), ""
    await asyncio.to_thread(tracker.note, "brain", "start " + await asyncio.to_thread(commit))
    while not stop.is_set():
        now = {"cloud": link.state == "on" if link else None, "line": nerve.wifi if nerve else None}
        for kind, on in now.items():
            if on is not None and kind in was and on != was[kind]:
                await asyncio.to_thread(tracker.note, kind, "on" if on else "off", None, on)
        was = now
        if time.monotonic() > slow:
            begin, own = time.monotonic(), {"size": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1 << 20 if sys.platform == "darwin" else 1 << 10),
                                            "disk": shutil.disk_usage(tracker.path.parent).free / 1e9}
            if slow:                                        # not in the first minutes: a start is always busy
                own |= {"late": late, "cpu": 100 * (time.process_time() - used) / (begin - slow + LOOK)}
            for name, value in own.items():
                await asyncio.to_thread(tracker.note, "brain", name, round(value, 2))
            slow, late, used = begin + LOOK, 0.0, time.process_time()
            if day != time.strftime("%d"):
                day = time.strftime("%d")
                await asyncio.to_thread(tracker.clean)
        if step and time.monotonic() > minute:
            minute = time.monotonic() + 60
            await step()
        begin = time.monotonic()
        try:
            await asyncio.wait_for(stop.wait(), every)
        except asyncio.TimeoutError:
            late = max(late, time.monotonic() - begin - every)
    tracker.note("brain", "stop")


# ---------------------------------------------------------------- the command
def clock(at):
    return time.strftime("%I:%M %p", time.localtime(at)).lstrip("0")


def report(tracker, tries, hours=24):
    now, last, brain = tracker.now(), tracker.last(), tracker.brain()
    silent = not last or now - last["at"] > QUIET
    values = tries.present(hours * 3600)
    areas, lines = judge(values, silent), []
    if not last:
        lines.append("Boop has told nothing yet. Only his own program reports, once a minute.")
    else:
        how, points = whole(areas)
        lines.append("Boop %s: %s. Last report: %s." % (last["build"], "SILENT since " + clock(last["at"]) if silent else how if points is None else "%s, %d of 100 points" % (how, points), clock(last["at"])))
    for area, lev, points, rows in areas:
        lines.append("  %-8s  %-7s  %s" % (area, lev, "; ".join(say(k, v) + ("" if l == "good" else " (%s)" % l) for k, v, l, _ in rows) or "no numbers yet"))
    todo = sorted(((k, v, p) for _, _, _, rows in areas for k, v, l, p in rows if l != "good"), key=lambda r: r[2])
    if todo:
        lines.append("To make better, the worst first (robot trial says what may be tried now):")
        lines += ["  %-8s  %s, good is %s. Look at: %s" % (k, say(k, v), amount(k, NUMBERS[k].good), NUMBERS[k].where) for k, v, p in todo[:6]]
    if not brain or not tracker.ask("select 1 from event where kind = 'brain' and at > ? limit 1", now - 2 * LOOK - 60):
        lines.append("The brain has written nothing for more than ten minutes: robot status")
    return "\n".join(lines + [tries.short()])


def where(tracker, shelf, tool=None, days=30):
    """The last crashes as people can read them. Boop tells the addresses through the USB cable; the lines stand in the debugging file that trials.py keeps next to each program."""
    tool = tool or next(iter(sorted((Path.home() / "homelab/tools/robot/espressif/tools/xtensa-esp-elf").glob("*/*/bin/xtensa-esp32s3-elf-addr2line"))), None)
    out = []
    for e in tracker.events(tracker.now() - days * DAY, None, "crash")[-3:]:
        build = (tracker.ask("select build from pulse where at <= ? order by at desc limit 1", e["at"]) or [("nothing",)])[0][0]
        kept, places = Path(shelf) / (build.split(" ")[-1] + ".elf.gz"), re.findall(r"0x[0-9a-f]{8}", e["name"])
        out.append("%s  program %s, the innermost place first" % (time.strftime("%a %b %d, %H:%M:%S", time.localtime(e["at"])), build))
        if not kept.exists() or not tool:
            out.append("  %s\n  (%s)" % (" ".join(places), "%s is not there, so nobody can say which lines these are" % (kept if tool else "addr2line")))
            continue
        with tempfile.NamedTemporaryFile(suffix=".elf") as f:
            with gzip.open(kept) as g:
                shutil.copyfileobj(g, f)
            f.flush()
            said = subprocess.run([str(tool), "-pfiaC", "-e", f.name, *places], capture_output=True, text=True, timeout=60).stdout
        out += ["  " + re.sub(r"\S*/(boop-src|robot/boop|esp-idf)/", r"\1/", line) for line in said.splitlines()]
    return "\n".join(out) or "No crash in the last %d days that told where it happened. (Only the USB cable hears that.)" % days


def main(words):
    import trials
    tracker = Health()
    tries = trials.Trials(tracker)
    hours = next((float(w) for w in words if re.fullmatch(r"\d+(\.\d+)?", w)), 24.0)
    if "crash" in words:
        print(where(tracker, trials.SHELF))
    elif "--json" in words:
        print(json.dumps({"last": tracker.last(), "brain": tracker.brain(), "numbers": {k: {"value": v, "behind it": n, "level": level(k, v)[0]} for k, (v, n) in tries.present(hours * 3600).items()},
                          "stopped": tries.stopped(), "trials": tries.table()}))
    elif "page" in words:
        import remote
        remote.main(["health"])
    else:
        print(report(tracker, tries, hours))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
