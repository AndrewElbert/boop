"""Shows every situation of the window about Boop, so that somebody can look at them: a new word, a new color or a new size has to look right in all of them.

  .venv/bin/python tests/monitor_states.py             then open http://127.0.0.1:8144/monitor#k=offline (or another name of STATES), and Ctrl+C at the end
  node tests/pictures.mjs DIR --states                 pictures of all of them, by day. With --night by night, --size 360x640 in another size, --click "[data-do=parts]" after a click

The words are the real ones from monitor.py, the days are from a pretend Boop. No robot, no brain, nothing real. In a Git worktree use the Python of the first copy."""
import asyncio
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
from pretend_boop import FEW, World
import monitor


def past(minutes, **be):
    return World(now=time.time() - 60 * minutes, **be)


def go(w, every=60):
    """Until now, however long the start of a new version has taken."""
    w.go(max(1, (time.time() - w.t) // 60), every)
    return w


def good():
    w = go(past(3 * 1440), 1440)
    w.h.ask("insert into helper(at, ended, note) values(?,?,'')", w.t - 3600, w.t - 3000)
    return w


def tired(more=0):
    """A day like the first real one: little memory, slow pictures, a new version that had to go, and somebody pulled the plug."""
    w = past(150, aaa=dict(FEW, worst=200000), bbb={"lowest": 38 * 1024, "worst": 400000})
    w.go(70, 60), w.program("bbb", "least"), w.go(20)
    w.on = False; w.go(2); w.on, w.up, w.why = True, 30, "power"
    return go(w)


def trial():
    w = past(500, aaa=FEW, bbb={"lowest": 33 * 1024})
    w.go(480, 60), w.program("bbb", "least")
    return go(w)


def crashing():
    return go(past(170, aaa={"crash every": 14}))


def stopped():
    w = go(past(600, aaa=FEW))
    w.trials.stop("three failed")
    return w


def played(minutes, before, **play):
    w = past(before)
    w.go(before - minutes, 60)
    w.play = play
    return go(w)


def lost(note=""):
    w = past(300)
    w.go(293, 60); w.on = False; go(w)
    if note:
        w.h.note("boop", note)
    return w


def rough():
    w = past(300, aaa={"worst": 600000})
    w.go(280, 60); w.play = {"touches": 4}
    return go(w)


def did(ago, name="weather", took=2.2, good=True):
    return {"name": name, "took": took, "good": good, "at": time.time() - ago}


STATES = {                                                  # name: (the day, what happens right now. line and cloud: gone since so many seconds)
    "good": (good, {"last": did(9000)}), "listening": (good, {"what": "listening"}), "fine": (tired, {"last": did(3500)}), "thinking": (tired, {"what": "thinking", "busy": "trains"}),
    "talking": (tired, {"what": "speaking", "last": did(5)}), "asleep": (lambda: played(300, 700, dark=True, mode="asleep"), {}), "trial": (trial, {"last": did(900, "remind")}),
    "moment": (trial, {"line": 30, "soon": "He is getting a new version."}), "wait": (lost, {"line": 40}), "offline": (lost, {"line": 420}), "off": (lambda: lost("off"), {"line": 420}), "silent": (lost, {}),
    "mute": (tired, {"cloud": 300}), "crashing": (crashing, {}), "battery": (lambda: played(1, 300, battery=14, plugged=False), {}), "call": (stopped, {}), "rough": (rough, {}),
}
MADE = {}


def make(name):
    if name not in MADE:
        day, live = STATES[name]
        w = day()
        w.h.now = lambda: w.t
        MADE[name] = w, monitor.note(w.trials, monitor.slow(w.trials)), live
    return MADE[name]


def now(name):
    w, facts, live = make(name)
    t = max(time.time(), w.t)
    f = dict(facts, line=0, cloud=0, here=t - 9999, what="here", busy="", last=None, now=t) | live
    for k in ("line", "cloud"):
        f[k] = f[k] and t - f[k]
    f["good"] = f["good"] and min(f["good"], t - 7200)
    return {"type": "now", "what": "away" if f["line"] else f["what"], "busy": f["busy"], "cloud": not f["cloud"], "report": round(w.h.last()["at"]), "did": f["last"], "head": monitor.headline(f), "now": t}


async def visitor(c):
    name = json.loads(await c.recv())["key"]
    name = name if name in STATES else "fine"
    await c.send(json.dumps(now(name)))
    async for raw in c:
        m = json.loads(raw)
        if m.get("do") == "watch":
            await c.send(json.dumps(monitor.story(make(name)[0].trials, m.get("stretch", "day"), m.get("part"))))


async def main():
    from websockets.asyncio.server import serve
    from websockets.datastructures import Headers
    from websockets.http11 import Response

    def page(c, r):
        if r.path != "/live":
            body = (HERE.parent / "app/monitor.html").read_bytes()
            return Response(200, "OK", Headers({"Content-Type": "text/html; charset=utf-8", "Content-Length": str(len(body)), "Connection": "close"}), body)
    async with serve(visitor, "127.0.0.1", 8144, process_request=page):
        for name in STATES:
            print("http://127.0.0.1:8144/monitor#k=" + name, flush=True)
        await asyncio.Future()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
