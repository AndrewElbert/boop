"""shows.py - Boop as a puppet, while his DANCE app is open: this Mac speaks, he moves his mouth and his head to it.

  await speak(stage, "Hello!", "cute")         the Mac talks and the robot moves its mouth
  puppet = Puppet(stage)                       live control for a remote, and idle_life() for a robot that is just alive

There are no shows in here any more: the owner took all ten out on 2026-12-30.
With stage.FakeStage() everything runs without a robot, as sound only.
"""
import asyncio
import colorsys
import math
import os
import random
import wave
from functools import lru_cache

import numpy as np

import audio
import words
from stage import HOME_PITCH

# If the mouth moves too early or too late on the real robot, change this and nothing else.
# A sound is out after 0.04 s (measured), a message is at the robot after about 0.07 s (a guess: nobody has measured it on the real robot).
SYNC = float(os.environ.get("ROBOT_SYNC", -0.03))   # seconds from starting a sound until a move should be sent for it

VOICE = 1.0                                         # volume, 0..1
LIPS = 10                                           # mouth positions a second


# ---------------------------------------------------------------- small tools
def _clock():
    return asyncio.get_running_loop().time()


async def _until(moment):
    await asyncio.sleep(max(0.0, moment - _clock()))


def _voice_lock():
    """The lock that audio.speak uses, so the puppet and a spoken reminder never talk at the same time."""
    loop = asyncio.get_running_loop()
    if audio._voice is None or audio._voice[0] is not loop:
        audio._voice = (loop, asyncio.Lock())
    return audio._voice[1]


def hue(degrees, bright=1.0):
    """A colour of the rainbow as "#rrggbb"."""
    return "#%02x%02x%02x" % tuple(int(255 * c) for c in colorsys.hsv_to_rgb((degrees % 360) / 360, 1.0, max(0.0, min(1.0, bright))))


@lru_cache(maxsize=64)
def _levels(path, changed):
    with wave.open(path) as w:
        rate, channels = w.getframerate(), w.getnchannels()
        data = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32)[::channels]
    size = max(1, rate // LIPS)
    count = math.ceil(len(data) / size)
    data = np.pad(data, (0, count * size - len(data)))
    loud = np.sqrt((data.reshape(count, size) ** 2).mean(axis=1)) if count else np.zeros(0)
    top = float(np.percentile(loud, 92)) if count else 0.0
    if top < 30:                                    # silence
        return [0] * count
    part = np.clip(loud / top, 0, 1)
    return [int(v) for v in np.where(part < 0.1, 0, 12 + 63 * part ** 0.8)]


def mouth_levels(path):
    """How far the mouth is open while this sound plays, LIPS times a second, 0..75."""
    return _levels(str(path), os.stat(path).st_mtime_ns)


# ---------------------------------------------------------------- talking
async def _voice(text, style):
    """The sound file of a line. When several voices are made at once, audio.py can trip while it tidies up its folder;
    the file is there then, so a second try is instant."""
    try:
        return await asyncio.to_thread(audio.render, text, style)
    except FileNotFoundError:
        return await asyncio.to_thread(audio.render, text, style)


async def _lips(stage, path, start):
    """Move the mouth to a voice that starts at this moment."""
    for i, level in enumerate(await asyncio.to_thread(mouth_levels, path)):
        await _until(start + i / LIPS)
        await stage.mouth(level)
    await stage.mouth()


async def speak(stage, text, style="beep", volume=VOICE, gestures=True, lips=True):
    """The Mac says a line and the robot looks like it is talking. With lips=False it only listens to the voice."""
    text = words.spoken(text)
    if not text:
        return
    path = await _voice(text, style)
    await asyncio.to_thread(mouth_levels, path)     # worked out before the sound starts
    async with _voice_lock():
        stage.busy += 1
        start, sound = _clock() + SYNC, audio.start(path, volume)
        body = [asyncio.ensure_future(_lips(stage, path, start))] if lips else []
        if gestures:
            body.append(asyncio.ensure_future(_gestures(stage, start, audio.seconds(path))))
        try:
            await sound.wait()
        finally:
            sound.stop()
            for part in body:
                part.cancel()
            await asyncio.gather(*body, return_exceptions=True)      # so nothing moves the head after this line
            stage.busy -= 1
            if lips:
                await stage.mouth()


async def _gestures(stage, start, seconds):
    """What a head does while it talks: small nods, a tilt, a glance, a blink. It ends where it began."""
    yaw, pitch = stage.yaw, stage.pitch
    try:
        await _until(start + 0.1)
        while _clock() < start + seconds - 0.5:
            what = random.random()
            if what < 0.4:
                await stage.head(yaw, pitch + random.uniform(5, 10), 330)
                await asyncio.sleep(0.28)
                await stage.head(yaw, pitch, 300)
            elif what < 0.7:
                await stage.head(yaw + random.choice((-1, 1)) * random.uniform(5, 11), pitch + random.uniform(-2, 5), 240)
            elif what < 0.85:
                await stage.blink()
            elif stage.mood in EASY:
                await stage.look(random.uniform(-35, 35), random.uniform(-25, 10))
            await asyncio.sleep(random.uniform(0.45, 1.1))
    finally:
        await stage.head(yaw, pitch, 220)
        if stage.mood in EASY:
            await stage.look()


EASY = ("neutral", "happy", "laughing", "love", "surprised")    # faces whose eyes may wander


# ---------------------------------------------------------------- live control
class Puppet:
    """Live control for a remote. While nobody touches it, idle_life() makes the robot look alive."""

    QUIET = 4.0                                     # seconds without a command before the idle life goes on

    def __init__(self, stage):
        self.stage, self.touched, self.base, self.light = stage, -1e9, "neutral", None     # light: what a person chose
        self.doing = None                           # what the idle life is in the middle of

    def taken(self):
        """Somebody has the remote now. The idle life stops at once: a look around that had begun could still turn the head away from where they had just put it."""
        self.touched = _clock()
        if self.doing:
            self.doing.cancel()

    @property
    def free(self):
        return self.stage.alive and not self.stage.busy and _clock() - self.touched > self.QUIET

    async def set(self, yaw=None, pitch=None, feel=None, light=None):
        """Degrees (yaw plus = to the left of whoever looks at the robot), a face name, and a colour, a pair of colours, or "auto"."""
        self.taken()
        if self.stage.mood == "asleep" and not self.stage.busy:
            await self.stage.feel(self.base)
        if yaw is not None or pitch is not None:
            await self.stage.head(yaw, pitch, 450)
        if feel:
            self.base = await self.stage.feel(feel) or self.base
        if light:
            self.light = None if light == "auto" else light if isinstance(light, (tuple, list)) and len(light) == 2 else (light, light)
            if self.light:
                await self.stage.lights(*self.light, seconds=0.25)

    async def say(self, text, style="beep"):
        self.taken()
        if self.stage.mood != self.base:            # not in the middle of a yawn
            await self.stage.feel(self.base)
        await speak(self.stage, text, style)
        self.touched = _clock()

    async def idle_life(self):
        """Look around, blink, feel something small, glow softly. Runs until it is cancelled or the robot leaves.
        A robot that was put to sleep stays asleep until somebody touches the remote."""
        blink = light = 0.0
        while self.stage.alive:
            if not self.free or self.stage.mood == "asleep":
                await asyncio.sleep(0.2)
                continue
            now = _clock()
            if self.light:
                await self.stage.lights(*self.light, seconds=1.0)      # sent only if something changed it
            elif now >= light:
                colour = random.randrange(360)
                await self.stage.lights(hue(colour, 0.16), hue(colour + 40, 0.16), 4.0)
                light = now + random.uniform(6, 12)
            if now >= blink:
                work, blink = self.stage.blink(), now + random.uniform(2.5, 6)
            else:
                kind = random.choices((self._look, self._ponder, self._mood, self._wiggle, self._yawn, self._sneeze), (60, 10, 14, 6, 5, 3))[0]
                work = kind()
            task = self.doing = asyncio.ensure_future(work)
            try:
                while not task.done():
                    await asyncio.wait([task], timeout=0.1)
                    if not self.free:
                        break
            finally:
                self.doing = None
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)

    async def _look(self):
        """The eyes go first, then the head, then the eyes come back to the middle."""
        yaw, pitch = max(-32, min(32, random.gauss(0, 17))), random.uniform(8, 32)
        if self.base in EASY:
            await self.stage.look(-1.8 * (yaw - self.stage.yaw), 1.5 * (self.stage.pitch - pitch))
            await asyncio.sleep(0.18)
        await self.stage.head(yaw, pitch, random.randint(120, 260))
        await asyncio.sleep(0.5)
        if self.base in EASY:
            await self.stage.look()
        await asyncio.sleep(random.uniform(1.5, 4.5))

    async def _feel_for(self, face, seconds):
        try:
            await self.stage.feel(face)
            await asyncio.sleep(seconds)
        finally:
            await self._back()

    async def _back(self):
        """Back to the chosen face, unless a voice has the robot now."""
        if not self.stage.busy:
            await self.stage.feel(self.base)

    async def _ponder(self):
        await self.stage.head(random.choice((-15, 15)), 34, 160)
        await self._feel_for("thinking", random.uniform(1.8, 3.0))

    async def _mood(self):
        await self._feel_for(random.choice(("happy", "happy", "love", "surprised", "wink")), random.uniform(1.2, 2.5))

    async def _wiggle(self):
        yaw = self.stage.yaw
        for i in range(4):
            await self.stage.head(yaw + (7 if i % 2 else -7), None, 450)
            await asyncio.sleep(0.2)
        await self.stage.head(yaw, None, 250)
        await self._feel_for("happy", 1.0)

    async def _yawn(self):
        try:
            await self.stage.feel("sleepy")
            await self.stage.head(None, 34, 90)
            for level in (20, 50, 80, 90, 90, 70, 30, 0):
                await self.stage.mouth(level)
                await asyncio.sleep(0.22)
        finally:
            await self._back()
        await self.stage.head(None, HOME_PITCH, 120)

    async def _sneeze(self):
        try:
            await self.stage.feel("scared")
            for pitch in (22, 30, 40):
                await self.stage.head(None, pitch, 200)
                await asyncio.sleep(0.45)
            await self.stage.feel("asleep")
            await self.stage.mouth(80)
            await self.stage.head(None, 6, 600)
            await asyncio.sleep(0.5)
            await self.stage.feel("surprised")
            await self.stage.head(None, HOME_PITCH, 200)
            await asyncio.sleep(1.0)
        finally:
            await self._back()
