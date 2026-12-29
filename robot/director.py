"""director.py - decides what the robot does while it is on stage (its DANCE app is open).

Shows are asked for by voice or on the phone page and wait here. The robot can only dance in its DANCE app, because its
AI AGENT and Bluetooth cannot run together. As soon as the app opens, the waiting show starts. Without a show it says a
short hello the first time, and then it simply lives: it looks around, blinks and yawns until somebody plays with it.
After a show that was asked for by voice the Mac can bring the robot back to AI AGENT by itself (only with the USB cable).
"""
import asyncio
import collections
import logging
import time

import shows
import stage as body

log = logging.getLogger("director")
FRESH = 20 * 60                         # a show that waited longer than this is forgotten
RETURN = 25                             # seconds of doing nothing after a show, then back to talking


class CableRadio(body.Radio):
    """With the USB cable the Mac knows when the DANCE app opens. So it searches the air only then, not all day."""

    def __init__(self, nerve, stop):
        super().__init__()
        self.nerve, self.stop = nerve, stop

    async def look(self, seconds):
        n = self.nerve
        while n.attached and n.app not in ("", "DANCE") and not self.stop.is_set():
            await n.until(lambda: n.app in ("", "DANCE") or not n.attached or self.stop.is_set(), 10)
        return None if self.stop.is_set() else await super().look(seconds)


class Director:
    def __init__(self, store, room, radio=None):
        self.store, self.room, self.nerve, self.radio = store, room, room.nerve, radio
        self.settings = store.doc("settings", {})
        self.shows, self.playing, self.ending = collections.deque(maxlen=5), "", None
        self.stage = self.puppet = None
        self.again, self.greeted = asyncio.Event(), -1e9
        self.listeners = []                                    # told when something changes
        room.actor = self

    # ---------------------------------------------------------------- what others ask
    @property
    def state(self):
        return self.playing or ("here" if self.stage else "waiting")

    @property
    def on_stage(self):
        return bool(self.stage and self.stage.alive)

    def queued(self):
        while self.shows and time.monotonic() - self.shows[0][3] > FRESH:
            self.shows.popleft()
        return [s[0] for s in self.shows]

    def queue(self, name, person="", by="voice"):
        """Put a show on the list. Returns its real name."""
        key = shows.show_name(name) or "hello"
        if key not in self.queued():
            self.shows.append((key, person, by, time.monotonic()))
        self.again.set()
        self._tell()
        return key

    def end_show(self):
        """Stop the running show and forget the waiting ones. True if there was anything to stop."""
        had = bool(self.playing or self.shows)
        self.shows.clear()
        if self.ending:
            self.ending.set()
        self._tell()
        return had

    @property
    def can_talk(self):
        """True when the robot itself can say something now, with a moving mouth."""
        return self.on_stage and not self.playing

    async def say(self, text, style="beep"):
        await self.puppet.say(text, style)

    def _tell(self):
        for f in self.listeners:
            f()

    # ---------------------------------------------------------------- the visit
    async def run(self, stop):
        await body.watch(self._visit, stop, self.radio or CableRadio(self.nerve, stop))

    async def _visit(self, stage):
        self.stage, self.puppet = stage, shows.Puppet(stage)
        life = asyncio.ensure_future(self.puppet.idle_life())
        first = time.monotonic() - self.greeted > 3600
        self._tell()
        try:
            while stage.alive:
                self.again.clear()
                if self.queued():
                    key, person, by, _ = self.shows.popleft()
                elif first:
                    key, person, by = "hello", "", "opening"
                else:
                    await self._wait(stage)
                    continue
                first = False
                result = await self._perform(stage, key, person)
                self.greeted = time.monotonic()
                if by == "voice" and result in ("finished", "stopped") and not self.queued():
                    await self._back_to_talking(stage)
        finally:
            life.cancel()
            await asyncio.gather(life, return_exceptions=True)
            self.stage = self.puppet = None
            self.playing, self.ending = "", None
            self._tell()

    async def _wait(self, stage, seconds=3600):
        """Until somebody asks for a show or the robot leaves. True when it was a show."""
        waits = [asyncio.ensure_future(self.again.wait()), asyncio.ensure_future(stage.gone.wait())]
        await asyncio.wait(waits, timeout=seconds, return_when=asyncio.FIRST_COMPLETED)
        for w in waits:
            w.cancel()
        return self.again.is_set()

    async def _perform(self, stage, key, person):
        await self.room.stop_music()
        self.playing, self.ending = key, asyncio.Event()
        self._tell()
        log.info("show: %s", key)
        begin = time.monotonic()
        try:
            result = await shows.perform(stage, key, person, self.ending)
        finally:
            self.playing, self.ending = "", None
            self._tell()
        log.info("show %s %s after %d seconds", key, result, time.monotonic() - begin)
        if result == "finished":
            self.store.log("show", key, **({"who": person} if person else {}))
        return result

    async def _back_to_talking(self, stage):
        """Restart the robot over the cable, so that it opens AI AGENT again. Needs 'Start AI Agent on boot' on the robot."""
        if not self.settings.get("return_to_talk", True) or not self.nerve.can_restart:
            return
        touched = self.puppet.touched
        end = time.monotonic() + RETURN
        while time.monotonic() < end:
            if await self._wait(stage, 1) or not stage.alive or self.puppet.touched != touched or self.room.now:
                return                                          # somebody is playing with it: stay on stage
        await self.puppet.say("Back to my desk job. Call me when you need me.")
        await stage.close()
        if not await self.nerve.restart():
            return
        if await self.nerve.until(lambda: self.nerve.app == "AI.AGENT", 25):
            log.info("back in AI AGENT")
        elif self.nerve.attached:
            log.info("the robot did not open AI AGENT by itself, so it will not be restarted after shows. Turn on 'Start AI Agent on boot' on the robot, then set return_to_talk to true.")
            self.settings["return_to_talk"] = False
            self.store.save("settings")
