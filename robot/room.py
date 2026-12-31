"""room.py - the sounds this Mac makes in the room for the robot: voices, effects, calm noises, and songs from the Spotify app.

One place decides who may be loud: noises and songs get quieter while somebody talks, and only one voice talks at a time.
"""
import asyncio
import logging
import time
from pathlib import Path

import audio
from nerve import Nerve

PLAYER = Path(__file__).resolve().parent / "app" / "player"
log = logging.getLogger("room")
LONGEST = 3 * 3600                # a calm noise stops by itself after three hours
FADE = 20.0                       # so many seconds before bedtime it begins to get quieter


class Room:
    def __init__(self, store, nerve=None):
        self.store, self.nerve = store, nerve or Nerve()
        self.nerve.listeners.append(self._robot)
        self.settings = store.doc("settings", {})
        self.process, self.reader, self.now, self.quiet_until, self.fade, self.leaving = None, None, None, 0.0, None, None
        self.gain, self.bed, self.dim = None, None, 1.0          # a growing volume for an alarm; the job that ends it all at bedtime, and how far it is
        self.spotify = None                                      # set by powers: the songs
        self.actor = None                                        # the director, when there is a stage: then the robot can say it itself
        self.listeners = []                                      # told what the laptop says: (style, text)

    # ---------------------------------------------------------------- volume
    @property
    def level(self):
        return float(self.settings.get("music_volume", 0.35))

    def set_level(self, value):
        self.settings["music_volume"] = round(max(0.05, min(1.0, float(value))), 2)
        self.store.save("settings")
        self._send("volume %.2f" % self.level_now())
        return self.level

    @property
    def song(self):
        """The song that Spotify has on, also while it is paused. A calm noise that is on comes before a paused song."""
        s = self.spotify
        return s.now if s and s.now and (s.playing or not self.now) else None

    @property
    def playing(self):
        return bool(self.now or self.spotify and self.spotify.playing)

    def on(self):
        """What is on, for all the screens. None when it is quiet. began: when a song that plays would have started; at: where a paused one waits."""
        song = self.song
        if song:
            s, runs = self.spotify, song["playing"]
            return {"kind": "song", "name": song["title"], "by": song["artist"], "playing": runs, "began": round(s.since - song["at"]) if runs else 0, "at": 0 if runs else round(s.at()),
                    "length": round(song["length"]), "cover": s.picture["id"] if s.picture else ""}
        return {"kind": "calm", "name": self.now["name"], "by": "", "playing": True} if self.now else None

    @property
    def volume(self):
        """How loud the thing is that is on, 0 to 1: the volume in the Spotify app, or the one of the calm noises."""
        return self.spotify.volume / 100 if self.song and self.spotify.volume is not None else self.level

    def set_volume(self, value):
        return self.spotify.set_volume(value * 100) / 100 if self.song else self.set_level(value)

    def part(self):
        """The robot must be able to hear: everything else whispers while it listens and steps back while anybody talks."""
        part = 0.25 if time.monotonic() < self.quiet_until else 1.0
        if self.nerve.awake:
            part = min(part, 0.3 if self.nerve.state == "speaking" else 0.12)
        if self.gain:
            begin, seconds = self.gain
            passed = time.monotonic() - begin
            if passed >= seconds or (passed > 20 and not self.playing):
                self.gain = None
            part *= 0.15 + 0.85 * min(1.0, passed / seconds)
        return part * self.dim

    def level_now(self):
        return self.level * self.part()

    def tune(self):
        """Tell the noise and Spotify how loud they may be right now."""
        part = self.part()
        self._send("volume %.2f" % (self.level * part))
        if self.spotify:
            self.spotify.set_part(part)

    def grow(self, seconds):
        """Start very quietly and get to the normal volume in this many seconds. Call it before the music starts."""
        async def job():
            while self.gain:
                self.tune()
                await asyncio.sleep(0.5)
            self.tune()
        self.gain = (time.monotonic(), seconds)
        self.growing = asyncio.ensure_future(job())

    def bedtime(self, minutes):
        """End everything by itself after so many minutes, getting quieter in the last twenty seconds."""
        if self.bed:
            self.bed.cancel()
        self.bed, self.dim = None, 1.0
        if minutes <= 0 or not self.playing:
            return

        async def job():
            await asyncio.sleep(max(FADE / 20, minutes * 60 - FADE))
            for step in range(20):
                if not self.playing:
                    break
                self.dim = 1 - step / 20
                self.tune()
                await asyncio.sleep(FADE / 20)
            await self.stop_music()
            self.dim = 1.0
            self.tune()
        self.bed = asyncio.ensure_future(job())

    def _robot(self, kind, text):
        if self.playing and kind in ("woke", "state", "cable"):
            self.tune()

    def duck(self, seconds):
        """Make noises and songs quiet for a moment, so people and the robot can hear each other."""
        self.quiet_until = max(self.quiet_until, time.monotonic() + seconds)
        if self.playing and (self.fade is None or self.fade.done()):
            self.fade = asyncio.ensure_future(self._fade())

    async def _fade(self):
        self.tune()
        while time.monotonic() < self.quiet_until:
            await asyncio.sleep(0.2)
        self.tune()

    def _send(self, line):
        if self.process and self.process.returncode is None and self.process.stdin:
            try:
                self.process.stdin.write((line + "\n").encode())
            except (BrokenPipeError, ConnectionResetError, RuntimeError):
                pass

    # ---------------------------------------------------------------- voices and effects
    async def say(self, text, style="", volume=1.0):
        """Say it out loud and wait until it is finished. On stage the robot says it, with its own mouth.
        A text with line breaks, which are pauses, is meant to be told slowly: it gets the calm voice."""
        style = style or ("calm" if "\n" in text else "beep")
        for tell in self.listeners:
            tell(style, text)
        if self.actor and self.actor.on_stage:
            return await self.actor.say(text, style)
        path = await asyncio.to_thread(audio.render, text, style)
        self.duck(audio.seconds(path) + 1.0)
        await audio.speak(text, style, volume)

    async def effect(self, name, volume=0.8, wait=False):
        import synth
        path = await asyncio.to_thread(synth.effect, name)
        self.duck(min(audio.seconds(path), 6))
        sound = audio.start(path, volume)
        if wait:
            await sound.wait()
        return audio.seconds(path)

    async def call_robot(self, request):
        """Wake the robot the way a person does: say its name out loud, wait until it listens, then ask.
        True when the robot heard it, False when it did not, None when nobody can know (no USB cable)."""
        robot = self.nerve
        if not robot.attached:
            self.duck(12)
            await self.say("Hi, Stack Chan!", "call")
            await asyncio.sleep(7)                               # its own greeting takes a few seconds
            await self.say(request, "call")
            return None
        if robot.app and robot.app != "AI.AGENT":
            return False
        if robot.awake:                                          # never burst into a talk: wait for a pause
            await robot.until(lambda: robot.silence() > 12, 90)
        for _ in range(3):
            if not await self._wake_robot():
                return False
            begin = time.time()
            await self.say(request, "call")
            if await robot.until(lambda: robot.heard_like(request, begin), 9):
                return True
            await robot.until(lambda: robot.state == "idle", 12)  # its cloud was just hanging up: start again
        return False

    def excuse(self):
        """Why the robot could not be woken, in the Mac's own words."""
        if self.nerve.app == "LAUNCHER":
            return "my little brother is on his home screen and can't hear me. Please tap A I agent on his screen"
        return "my little brother is fast asleep"

    async def _wake_robot(self):
        robot = self.nerve
        self.duck(12)
        if not robot.awake:
            for _ in range(4):
                await self.say("Hi, Stack Chan!", "call")
                if await robot.until(lambda: robot.awake, 2.5):
                    break
            else:
                return False
            await robot.until(lambda: robot.state == "speaking", 3.5)    # it often says a short hello first
        await robot.until(lambda: robot.state == "listening", 15)
        await asyncio.sleep(0.4)
        return robot.awake

    # ---------------------------------------------------------------- calm noises and songs
    async def sing(self, what):
        """A song, a singer, a style or a mood from Spotify. Returns (what went wrong or "", its name)."""
        if not self.gain:
            self.quiet_until = time.monotonic() + (3 if self.nerve.attached else 7)  # let the robot finish its sentence first
        self.tune()
        problem, name = await self.spotify.play(what)
        if not problem:
            await self.stop_noise()
            self.fade = asyncio.ensure_future(self._fade())
        return problem, name

    async def play(self, path, name):
        """Play this sound file again and again. Returns "" or what went wrong."""
        await self.stop_music()
        self.quiet_until = time.monotonic() + (3 if self.nerve.attached else 7)      # let the robot finish its sentence first
        self.now = {"name": name, "since": time.time(), "path": path}
        if audio.silent():
            return ""
        self.process = await asyncio.create_subprocess_exec(
            str(PLAYER), str(path), "%.2f" % self.level_now(),
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
        started = asyncio.get_running_loop().create_future()
        self.reader = asyncio.ensure_future(self._listen(self.process, started))
        try:
            problem = await asyncio.wait_for(asyncio.shield(started), 6)
        except asyncio.TimeoutError:
            return ""                                            # a very busy Mac: it may still start
        if problem:
            self.now = None
            return problem
        self.fade = asyncio.ensure_future(self._fade())
        return ""

    async def again(self, sound):
        """A calm sound that had to stop for a moment: what stop_noise() gave."""
        await self.play(sound["path"], sound["name"])

    async def _listen(self, process, started):
        try:
            async for raw in process.stdout:
                word, _, rest = raw.decode("utf-8", "replace").strip().partition(" ")
                if word == "playing" and not started.done():
                    started.set_result("")
                elif word == "failed":
                    log.warning("the noise stopped: %s", rest)
                    if not started.done():
                        started.set_result(rest or "no sound")
        finally:
            if not started.done():
                started.set_result("the player stopped")
            if self.process is process:
                self.process = self.now = None

    async def stop_music(self):
        """Noises and songs. Returns whether something was on."""
        paused = bool(self.spotify and self.spotify.pause())
        if paused:
            await self.spotify.until(lambda: not self.spotify.playing, 1.5)
        return bool(await self.stop_noise()) or paused

    async def stop_noise(self):
        process, self.process, was, self.now = self.process, None, self.now, None
        if process and process.returncode is None:
            try:
                process.stdin.write(b"stop\n")
            except (BrokenPipeError, ConnectionResetError, RuntimeError):
                pass
            self.leaving = asyncio.ensure_future(self._goodbye(process))
            await asyncio.sleep(0.5)                                 # it fades out, then it leaves by itself
        return was

    async def _goodbye(self, process):
        try:
            await asyncio.wait_for(process.wait(), 9)
        except asyncio.TimeoutError:
            process.kill()

    async def rescue(self, stop, every=2.0):
        """When the robot is stuck in its talk, its name brings it back. It happened once, after a turn without any words."""
        tries = 0
        while not stop.is_set():
            if not self.nerve.stuck():
                tries = 0 if self.nerve.state != "speaking" else tries
            elif tries < 3:
                tries += 1
                log.warning("the robot was stuck in its talk, calling its name")
                await self.say("Hi, Stack Chan!", "call")
                self.nerve.moved = time.monotonic() - 20             # look again after ten seconds
            try:
                await asyncio.wait_for(stop.wait(), every)
            except asyncio.TimeoutError:
                pass

    async def watch(self, stop):
        """Stop a noise that has been forgotten."""
        while not stop.is_set():
            if self.now and time.time() - self.now["since"] > LONGEST:
                log.info("the noise stopped by itself after three hours")
                await self.stop_noise()
            try:
                await asyncio.wait_for(stop.wait(), 60)
            except asyncio.TimeoutError:
                pass

    async def hush(self):
        """Everything quiet, now."""
        audio.stop_all()
        return await self.stop_music()
