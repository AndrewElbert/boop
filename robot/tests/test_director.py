"""Tests what happens on stage, with a pretend robot. Silent, no Bluetooth. Run: .venv/bin/python tests/test_director.py"""
import asyncio, os, sys, tempfile, tidy, time
from pathlib import Path
os.environ.update(ROBOT_SILENT="1", ROBOT_DATA=tempfile.mkdtemp(prefix="robot-test-"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import audio, director, stage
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


async def main():
    nerve = Nerve(); store = Store(tempfile.mkdtemp(prefix="robot-test-")); room = Room(store, nerve); restarts, robots, told, sounds = [], [], [], []
    class Air:
        async def look(self, seconds):
            await asyncio.sleep(0.05)
            return robots[-1] if robots and robots[-1].alive and nerve.app == "DANCE" else None
        async def connect(self, robot): return robot
    async def restart(): restarts.append(time.time()); return True
    start = audio.start
    def listen(path, volume=1.0): sounds.append(str(path)); return start(path, volume)
    audio.start = listen
    nerve.restart = restart; nerve.attached, nerve.fd = True, 1; nerve.app = "AI.AGENT"
    d = director.Director(store, room, Air()); d.listeners.append(lambda: told.append(d.state))
    def dance(): robots.append(stage.FakeStage()); nerve.app = "DANCE"; nerve.tell("app", "DANCE open")
    stop = asyncio.Event(); job = asyncio.ensure_future(d.run(stop))
    await asyncio.sleep(0.3); check("he waits for the DANCE app", d.state == "waiting" and not d.on_stage and d.puppet is None)
    dance(); check("DANCE opens: he is on stage, and the pages hear it", await until(lambda: d.state == "here" and d.on_stage) and told[-1:] == ["here"], told)
    check("he lives by himself", await until(lambda: len(robots[-1].log) > 3, 12), len(robots[-1].log))
    await asyncio.sleep(1.5); check("but he starts no show and says no hello", not sounds and d.on_stage and not hasattr(d, "queue"), sounds)
    await d.puppet.set(yaw=20, pitch=30, feel="love", light="red"); check("the remote moves him", (robots[-1].yaw, robots[-1].pitch, robots[-1].mood) == (20, 30, "love"))
    await room.say("I am on stage."); check("he says it himself, with his own mouth", sounds and any('"mouth"' in text for _, channel, text in robots[-1].log if channel == "avatar"), sounds)
    robots[-1].vanish(); check("leaving is noticed", await until(lambda: d.state == "waiting") and d.puppet is None and told[-1] == "waiting", told)
    dance(); check("he can come back", await until(lambda: d.on_stage))
    check("nobody restarts him for it", not restarts, restarts)
    stop.set(); await asyncio.wait_for(job, 5); check("the brain can stop while he is on stage", d.state == "waiting" and not robots[-1].alive)
    print("ALL GOOD" if not bad else "%d WRONG" % bad)
asyncio.run(main())
sys.exit(1 if bad else 0)
