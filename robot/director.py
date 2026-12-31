"""director.py - looks after the robot while it is on stage (its DANCE app is open).

The Mac can move the robot's head, face and lights only in its DANCE app, because its AI AGENT and Bluetooth cannot run
together. As soon as the app opens, the robot simply lives: it looks around, blinks and yawns until somebody plays with it
on the phone page. It says and shows nothing by itself.
"""
import asyncio

import shows
import stage as body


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
        self.stage = self.puppet = None
        self.listeners = []                                    # told when something changes
        room.actor = self

    # ---------------------------------------------------------------- what others ask
    @property
    def state(self):
        return "here" if self.stage else "waiting"

    @property
    def on_stage(self):
        """True when it can be moved, and when it can say something itself, with a moving mouth."""
        return bool(self.stage and self.stage.alive)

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
        self._tell()
        try:
            await stage.gone.wait()
        finally:
            life.cancel()
            await asyncio.gather(life, return_exceptions=True)
            self.stage = self.puppet = None
            self._tell()
