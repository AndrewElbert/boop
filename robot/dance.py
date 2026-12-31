"""dance.py - Boop dances to a song from Spotify: three dances that people made up and everybody copied, as well as somebody can do them who has a neck, twelve lights and a screen.

  d = Dancer(room, nerve)                  remote.py tells it how to reach Boop's screens: d.show, d.screens
  d.which("the renegade")                  -> its entry in content/dances.json, or None
  d.trouble(entry)                         -> why there can be no dance right now, or not this one, or ""
  d.slowly()                               -> a sentence for people when the song can't come at once, or ""
  await d.perform(entry)                   -> what went wrong, or "". He finishes his sentence, the song begins a few seconds before the steps, and at the end it goes away softly.
                                              What was on before goes on
  d.over()                                 he has stopped, or somebody wants him to
  await d.leave()                          somebody wants to hear something else, or nothing: he stops, and nothing from before comes back. Then the loudspeaker is free
  d.finished()                             he has danced to the end. The log then says how far his clock and the song were apart

The steps are in boop/src/steps.h, each one with its count in the music. What his screen needs from here is only the second at which the song is. So the helper of Spotify (app/spotify.swift)
starts it at one exact second and then looks again and again where it is. The screen has a clock of its own, and it follows softly.
Without the brain he does not dance, because without the brain there is no song.
"""
import asyncio
import json
import logging
import os
import time
from pathlib import Path

from words import closest

log = logging.getLogger("dance")
DANCES = json.loads((Path(__file__).resolve().parent / "content" / "dances.json").read_text("utf-8"))["items"]

# A message is on his glass after about 0.05 s: the Wi-Fi, the next picture, the cable of the display. That is why he gets to know everything a little early.
# Is he behind the music on the real robot? More. Ahead of it? Less. Nothing else has to change.
EARLY = float(os.environ.get("ROBOT_DANCE_EARLY", 0.05))
WAITS = -60                                         # for his screen: he is on stage, and the song is not there yet. Longer than Spotify ever gets


class Dancer:
    def __init__(self, room, nerve):
        self.room, self.nerve, self.spotify = room, nerve, room.spotify
        self.show, self.screens = lambda message: None, lambda: ["nobody has said yet"]
        self.now = None                             # the entry of the dance that is on
        self.able = True                            # his own program knows all of them. An older one knows only the first two (remote.py)
        self.ended, self.free = asyncio.Event(), asyncio.Event()                     # somebody wants him to stop; all is as it was, also the music from before
        self.free.set()
        self.on_stage = self.instead = False        # from his first pose until all is as it was; the music from before shall not come back
        self.listeners = []                         # told when a dance begins or ends

    @staticmethod
    def which(said):
        """Which of the three do they mean? None: another one, or nobody said it."""
        names, calls = {name: d for d in DANCES for name in [d["name"].lower(), *d["also"]]}, {call: d for d in DANCES for call in d.get("calls", [])}
        said = " ".join(w for w in str(said).lower().replace(",", " ").split() if w not in ("the", "a", "dance", "tiktok", "please", "do", "to", "from", "on"))
        return names.get(closest(said, names, 0.7)) or calls.get(closest(said, calls, 0.7)) if said else None          # "hit em with the renegade" means the renegade

    @property
    def busy(self):
        return not self.free.is_set()

    def knows(self, d):
        return self.able or d["id"] != "crank"

    def trouble(self, d=None):
        """A text for the robot. The phone page takes it, too."""
        if self.busy:
            return "You are dancing already."
        if not self.screens():
            return "You can't dance now, because your screen has no line to the laptop."
        if d and not self.knows(d):
            return "That dance comes with the next program for the robot, and that one is not on it yet."
        hint = self.spotify.hint()
        return "You need the song from Spotify for that. %s" % hint if hint else ""

    def slowly(self):
        return "Spotify is closed and opens first, so the song needs about ten seconds." if self.spotify.app == "closed" else ""

    def over(self):
        if self.now:                                # his screen may say it late, when the music from before is already on its way back
            self.ended.set()

    async def leave(self):
        """-> whether there was something to stop. A dance that he has only just promised is still to come: the cloud likes to ask for a dance and for its song in one breath."""
        was = self.busy and self.on_stage
        if was:
            self.instead = True
            self.ended.set()
            await self.free.wait()
        return was

    def finished(self):
        at = self.spotify.exact()
        if self.now and at is not None:                                              # 0 is best. His word needs about as long to get here as a picture to get onto his glass, so this is what people see
            log.info("he has danced to the end: his clock was %.2f s behind the song", at - self.now["first"] - self.now["long"])

    async def perform(self, d):
        """The whole dance. It never raises: whoever called has gone on long ago."""
        if self.busy:
            return "He dances already."
        self.now, self.instead = d, False
        self.free.clear()
        self.ended.clear()
        self._tell()
        s, before, sound, stays = self.spotify, None, None, False
        began, patience = time.time(), 45 if self.slowly() else 15
        try:
            s.open()                                                                 # a closed app needs some seconds, and he has to finish his sentence anyway
            await self._unless_over(self._last_words())
            if self.ended.is_set():
                return ""
            before, self.on_stage = dict(s.now, at=s.at(), list=s.list) if s.playing else None, True
            self.show({"t": "dance", "name": d["id"], "at": WAITS})                  # he goes on stage. If he was still listening, he hangs up
            sound = await self.room.stop_noise()
            self._loud(0.3)
            if not await self._unless_over(s.dance(d["song"], max(0, d["first"] - d["before"]), seconds=patience)):
                return "" if self.ended.is_set() else self._no("the song did not start")
            log.info("%s: the song is there, %.1f s after the wish", d["name"], time.time() - began)
            song, louder = s.now["id"], asyncio.ensure_future(self._turn(0.55, 0.8, 1.0))           # its number is not always the one in the list: a country can have its own copy
            for n in range(1000):
                at = s.exact()
                if at is None or s.now["id"] != song or self.ended.is_set() or at > d["first"] + d["long"]:
                    break
                self.show({"t": "dance", "name": d["id"], "at": round(at - d["first"] + EARLY, 3)})
                s.where()
                await self._sleep(0.3 if n < 8 else 1)                               # two clocks: at the beginning they have to find each other
            louder.cancel()
            if not s.playing and not self.ended.is_set():
                before = sound = None                                                # somebody has pressed "pause": they want it quiet, and nothing comes back
            elif s.playing and s.now["id"] == song:
                await self._sleep(0.5)                                               # his own clock ends it, with his last pose
            stays = s.playing and (s.now["id"] != song or before is not None and before["id"] == song)          # somebody has chosen another song, or this one was on already: it plays on
            return ""
        except Exception as e:                                                       # a dance must never take the brain with it
            log.warning("the dance ended early: %s", type(e).__name__)
            return self._no("something went wrong")
        finally:
            self.now = None
            self._tell()
            if self.on_stage:
                self.show({"t": "dance", "name": "", "at": 0})                       # whoever still dances ends now, too
                await self._as_before(before, sound, stays)
            self.on_stage = False
            self.free.set()

    async def _last_words(self):
        """In a talk he says first that he dances now. The cloud needs a moment until he begins to speak."""
        n = self.nerve
        if not n.attached or n.state == "unknown":
            await asyncio.sleep(1)
        elif n.awake:
            await n.until(lambda: n.state == "speaking" or not n.awake, 6)
            await n.until(lambda: n.state != "speaking", 12)

    async def _as_before(self, before, sound, stays):
        """The song from before goes on where it was, in its list, or the calm sound. Otherwise it is quiet, and the volume is what it was."""
        s = self.spotify
        try:
            if not stays or self.instead:
                if s.playing and not self.instead:
                    await self._turn(0.7, 0.45, 0.25, 0.1)
                if before and not self.instead and str(before["id"]).startswith(("spotify:track:", "spotify:episode:")):
                    self.ended.clear()                                               # who sets it now means leave()
                    if await self._unless_over(s.dance(before["id"], before["at"], before["list"])):
                        await self._turn(0.3, 0.55, 0.8)
                else:
                    s.pause()
                    await s.until(lambda: not s.playing, 1)
                if sound and not self.instead:
                    await self.room.again(sound)
        except Exception as e:
            log.warning("the music from before did not come back: %s", type(e).__name__)
        self._loud(1.0)

    async def _unless_over(self, work):
        """Wait for this, but not longer than somebody lets him dance. -> what it gave, or None"""
        work, over = asyncio.ensure_future(work), asyncio.ensure_future(self.ended.wait())
        try:
            await asyncio.wait((work, over), return_when=asyncio.FIRST_COMPLETED)
            return work.result() if work.done() else None
        finally:
            work.cancel()
            over.cancel()

    def _loud(self, part):
        self.room.dim = part
        self.room.tune()

    async def _turn(self, *parts):
        """Softly to these parts of the volume."""
        for part in parts:
            self._loud(part)
            await asyncio.sleep(0.25)

    async def _sleep(self, seconds):
        try:
            await asyncio.wait_for(self.ended.wait(), seconds)
        except asyncio.TimeoutError:
            pass

    def _tell(self):
        for f in self.listeners:
            f()

    def _no(self, why):
        log.info("no dance: %s", why)
        return why
