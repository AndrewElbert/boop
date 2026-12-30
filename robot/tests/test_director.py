"""Tests what happens around the shows, with a pretend robot. Silent, no Bluetooth. Run: .venv/bin/python tests/test_director.py"""
import asyncio, os, sys, tempfile, tidy, time
from pathlib import Path
os.environ.update(ROBOT_SILENT="1", ROBOT_DATA=tempfile.mkdtemp(prefix="robot-test-"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import director, shows, stage
from nerve import Nerve
from room import Room
from store import Store
bad = 0


def check(name, ok, note=""):
    global bad
    bad += not ok
    print(("ok    " if ok else "WRONG ") + name + ((" -> " + str(note)[:300]) if not ok else ""))


async def until(test, seconds=6):
    end = time.time() + seconds
    while time.time() < end:
        if test(): return True
        await asyncio.sleep(0.02)
    return False


def world(auto=True):
    """A robot, its cable and its stage. A restart brings it back to AI AGENT, or only to its menu."""
    nerve = Nerve(); store = Store(tempfile.mkdtemp(prefix="robot-test-")); room = Room(store, nerve); played, restarts, robots = [], [], []
    class Air:
        async def look(self, seconds):
            await asyncio.sleep(0.05)
            return robots[-1] if robots and robots[-1].alive and nerve.app == "DANCE" else None
        async def connect(self, robot): return robot
    d = director.Director(store, room, Air())
    async def perform(st, show, name="", stop=None):
        played.append((show, name))
        for _ in range(20):
            if stop.is_set(): return "stopped"
            if not st.alive: return "left"
            await asyncio.sleep(0.02)
        return "finished"
    async def restart():
        restarts.append(time.time()); nerve.app = ""
        async def back():
            await asyncio.sleep(0.2); nerve.app = "AI.AGENT" if auto else "LAUNCHER"; nerve.tell("app", "")
        asyncio.ensure_future(back()); return True
    nerve.restart = restart; nerve.attached, nerve.fd = True, 1; nerve.app = "AI.AGENT"
    def dance():
        robots.append(stage.FakeStage()); nerve.app = "DANCE"; nerve.tell("app", "DANCE open")
    return d, nerve, played, restarts, robots, dance, perform


async def main():
    director.RETURN = 0.6
    # asked by voice: plays once, says goodbye, comes back to talking
    d, nerve, played, restarts, robots, dance, shows.perform = world()
    stop = asyncio.Event(); job = asyncio.ensure_future(d.run(stop))
    check("names are understood", d.queue("the magic show please", "Mom") == "magic" and d.queued() == ["magic"] and d.state == "waiting", d.queued())
    dance()
    check("the show starts when DANCE opens", await until(lambda: played == [("magic", "Mom")]), played)
    check("and the robot goes back to talking by itself", await until(lambda: restarts and nerve.app == "AI.AGENT", 12), (restarts, nerve.app))
    check("once", len(played) == 1 and len(restarts) == 1 and d.settings.get("return_to_talk") is not False, played)
    # opened without a show: hello, then it stays
    d.greeted = -1e9; dance()
    check("without a show it says hello", await until(lambda: played[-1][0] == "hello"), played)
    await asyncio.sleep(1.4)
    check("and stays on stage", d.on_stage and len(restarts) == 1 and d.state == "here", (d.state, restarts))
    # asked on the phone: no restart; the next one follows; a running one can be stopped
    d.queue("comedy", by="phone"); check("a second show", await until(lambda: played[-1][0] == "comedy"), played)
    check("can be stopped", d.end_show() and await until(lambda: d.state == "here"))
    await asyncio.sleep(1.0); check("no restart while the phone plays", len(restarts) == 1)
    # by voice, but somebody plays with the puppet afterwards
    d.queue("magic"); await until(lambda: played[-1][0] == "magic" and d.state == "here"); await d.puppet.set(yaw=10)
    await asyncio.sleep(1.2); check("no restart while somebody plays with it", len(restarts) == 1 and d.on_stage)
    robots[-1].vanish(); check("leaving is noticed", await until(lambda: d.state == "waiting"))
    d.shows.append(("magic", "", "voice", time.monotonic() - director.FRESH - 1)); check("an old wish is forgotten", d.queued() == [])
    stop.set(); await asyncio.wait_for(job, 5)
    # the robot is not set to open AI AGENT by itself: restart once, never again
    d, nerve, played, restarts, robots, dance, shows.perform = world(auto=False)
    stop = asyncio.Event(); job = asyncio.ensure_future(d.run(stop)); real = nerve.until
    nerve.until = lambda test, seconds: real(test, min(seconds, 1.0))
    d.queue("magic"); dance()
    check("a robot that stays in its menu is not restarted again", await until(lambda: d.settings.get("return_to_talk") is False, 12) and len(restarts) == 1, restarts)
    stop.set(); await asyncio.wait_for(job, 5)
    print("ALL GOOD" if not bad else "%d WRONG" % bad)
asyncio.run(main())
sys.exit(1 if bad else 0)
