"""shows.py - small shows while his DANCE app is open: this Mac plays, he moves to it.

  await perform(stage, "magic")                one show from start to end; it always ends calm
  await perform(stage, "birthday", "Grandma")  some shows take a name; stop=asyncio.Event() ends one early
  await speak(stage, "Hello!", "cute")         the Mac talks and the robot moves its mouth
  puppet = Puppet(stage)                       live control for a remote, and idle_life() for a robot that is just alive

With stage.FakeStage() everything runs without a robot, as sound only.
Try it on the robot: "shows.py hello", started through Beep Robot.app (app/make_app.sh says how). "shows.py list" lists them.
"""
import asyncio
import colorsys
import datetime as dt
import logging
import math
import os
import random
import sys
import uuid
import wave
from functools import lru_cache

import numpy as np

import audio
import words
from stage import HOME_PITCH, find
from store import ZONE

log = logging.getLogger("robot.shows")

# If the mouth moves too early or too late on the real robot, change this and nothing else.
# A sound is out after 0.04 s (measured), a message is at the robot after about 0.07 s (a guess until the first real show).
SYNC = float(os.environ.get("ROBOT_SYNC", -0.03))   # seconds from starting a sound until a move should be sent for it

ROBOT = "cute"                                      # the robot's own voice in the shows (a style from audio.py)
VOICE, EFFECT, CALM = 1.0, 0.6, 0.3                 # volumes, 0..1
LIPS = 10                                           # mouth positions a second

SHOWS = {
    "hello": "A quick hello: the robot shows its eyes, lights, feelings and moves.",
    "birthday": "A surprise with candles to blow out. The guests sing, the robot does the lights. Takes a name.",
    "love letter": "A small love letter to somebody special, read by a very small robot.",
    "new year": "A countdown from ten, and fireworks. On New Year's Eve it waits for the real midnight.",
    "good night": "The robot is not tired at all. It is asleep at the end.",
    "comedy": "A stand-up set from a comedian with no legs. New jokes each time.",
    "magic": "The robot reads your mind. It works every time.",
    "stretch": "One gentle minute of stretching together.",
    "story": "A tiny play with voices for every character.",
    "mood lamp": "Slow colours and a calm sound for ten minutes. Takes a sound: ocean, rain, night.",
}
ALIASES = {
    "introduction": "hello", "dance": "hello", "moves": "hello", "love": "love letter", "countdown": "new year", "midnight": "new year", "fireworks": "new year",
    "bedtime": "good night", "sleep": "good night", "lullaby": "good night", "jokes": "comedy", "stand up": "comedy", "magic trick": "magic", "mind reading": "magic",
    "workout": "stretch", "exercise": "stretch", "fairy tale": "story", "lamp": "mood lamp", "mood lights": "mood lamp", "calm lights": "mood lamp",
}


def show_name(word):
    """The show somebody means, or None."""
    found = words.closest(word, [*SHOWS, *ALIASES])
    return ALIASES.get(found, found)


# ---------------------------------------------------------------- small tools
def _clock():
    return asyncio.get_running_loop().time()


async def _until(moment):
    await asyncio.sleep(max(0.0, moment - _clock()))


def _voice_lock():
    """The lock that audio.speak uses, so a show and a spoken reminder never talk at the same time."""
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


# ---------------------------------------------------------------- what every show can use
class Act:
    """One robot, one clock, its own sounds, and lines that are prepared before they are needed."""

    def __init__(self, stage, name=""):
        self.stage, self.name = stage, words.spoken(name or "")[:40]
        self.sounds, self.loops, self.tasks, self.lines, self.files = set(), set(), set(), {}, []
        self.kitchen, self.asleep = asyncio.Semaphore(3), False

    wait, until = staticmethod(asyncio.sleep), staticmethod(_until)

    def also(self, work):
        """Do this at the same time as the rest of the show."""
        task = asyncio.ensure_future(work)
        self.tasks.add(task)
        task.add_done_callback(self._ended)
        return task

    def _ended(self, task):
        self.tasks.discard(task)
        if not task.cancelled() and task.exception():
            log.warning("Part of a show did not work: %r", task.exception())

    async def ring_out(self):
        """At the end of a show: let the applause finish, but not for long."""
        rest = [sound.task for sound in self.sounds - self.loops if not sound.task.done()]
        if rest:
            await asyncio.wait(rest, timeout=3)

    async def tidy(self):
        """Stop only what this show started."""
        for sound in self.sounds:
            sound.stop()
        tasks = [*self.tasks, *self.lines.values()]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        if self.sounds:
            await asyncio.wait([sound.task for sound in self.sounds], timeout=0.4)
        for path in self.files:
            path.unlink(missing_ok=True)

    # ---------------------------------------------------------------- voices
    def script(self, *lines, style=ROBOT):
        """Prepare lines in the background, first one first. Returns a function that gives them back one by one."""
        lines = [line if isinstance(line, tuple) else (line, style) for line in lines]
        for text, voice in lines:
            self._line(text, voice)
        rest = iter([text for text, _ in lines])
        return lambda: next(rest)

    def _line(self, text, style):
        key = (words.spoken(text), style)
        if key not in self.lines:
            self.lines[key] = asyncio.ensure_future(self._render(*key))
        return self.lines[key]

    async def _render(self, text, style):
        async with self.kitchen:                    # three voices at a time, so the Mac stays quick
            return await _voice(text, style)

    async def say(self, text, feel=None, style=ROBOT, volume=VOICE, gestures=True, lips=True):
        """The robot says a line. If the Mac cannot make the voice, the show goes on without that line."""
        if feel:
            await self.stage.feel(feel)
        try:
            await self._line(text, style)
        except Exception as problem:
            log.warning("No voice for a line: %s", problem)
            return await self.wait(1.0)
        await speak(self.stage, text, style, volume, gestures, lips)

    async def shout(self, text, style=ROBOT):
        """A short word that does not wait for its own end, for counting on the beat."""
        try:
            path = await self._line(text, style)
        except Exception as problem:
            return log.warning("No voice for a line: %s", problem)
        start = _clock() + SYNC
        self.start(path, VOICE)
        self.also(_lips(self.stage, path, start))

    async def announcer(self, text, style="narrator"):
        """A voice from off stage. The robot only listens."""
        await self.say(text, style=style, gestures=False, lips=False)

    # ---------------------------------------------------------------- sounds
    def start(self, path, volume):
        sound = audio.start(path, volume)
        self.sounds.add(sound)
        return sound

    async def _part(self, kind, name):
        import synth
        return await asyncio.to_thread(getattr(synth, kind), name)

    def fetch(self, *effects):
        """Prepare sound effects in the background."""
        for name in effects:
            self.also(self._part("effect", name))

    async def effect(self, name, volume=EFFECT, wait=False):
        try:
            path = await self._part("effect", name)
        except Exception as problem:
            return log.warning("No sound for %s: %s", name, problem)
        sound = self.start(path, volume)
        if wait:
            await sound.wait()

    async def background(self, name, volume=CALM, seconds=None):
        """A calm sound that goes on until the show ends, or that fades away after some seconds."""
        try:
            path = await self._part("ambient", name)
        except Exception as problem:
            return log.warning("No sound for %s: %s", name, problem)
        length = audio.seconds(path)

        end = _clock() + (seconds or 1e9)

        async def loop():
            while end - _clock() > length:
                self.loops.add(self.start(path, volume))
                await self.wait(max(1.0, length - 0.2))
            self.start(await asyncio.to_thread(self._piece, path, 0, end - _clock(), 5.0), volume)
        self.also(loop())

    def _piece(self, path, start, end, fade=0.01):
        """A part of a sound as a file of its own. It fades out at the end."""
        out = audio.CACHE / ("piece-%s.wav" % uuid.uuid4().hex[:12])
        self.files.append(out)
        with wave.open(str(path)) as source, wave.open(str(out), "wb") as target:
            rate, channels = source.getframerate(), source.getnchannels()
            source.setpos(min(source.getnframes(), int(start * rate)))
            data = np.frombuffer(source.readframes(int((end - start) * rate)), np.int16).reshape(-1, channels).astype(np.float32)
            edge = np.minimum(1, np.minimum(np.arange(len(data)) / (0.01 * rate), np.arange(len(data))[::-1] / (fade * rate)))
            target.setparams(source.getparams())
            target.writeframes((data * edge[:, None]).astype(np.int16).tobytes())
        return out

    # ---------------------------------------------------------------- moving
    async def wiggle(self, times=6, size=12, speed=600):
        yaw = self.stage.yaw
        for i in range(times):
            await self.stage.head(yaw + (size if i % 2 else -size), None, speed)
            await self.wait(0.18)
        await self.stage.head(yaw, None, 300)

    async def laugh(self, times=4):
        await self.stage.feel("laughing")
        for i in range(times * 2):
            await self.stage.head(None, 32 if i % 2 else 22, 550)
            await self.stage.mouth(75 if i % 2 else 30)
            await self.wait(0.15)
        await self.stage.mouth()
        await self.stage.head(None, 20, 250)

    async def bow(self):
        await self.stage.head(0, 5, 260)
        await self.wait(1.0)
        await self.stage.head(0, 28, 260)
        await self.wait(0.5)

    async def sparkle(self, seconds, *colours, every=0.36, fade=0.2):
        """Random colours, never faster than three a second."""
        end = _clock() + seconds
        while _clock() < end:
            pick = random.sample(colours, 2) if len(colours) > 1 else [colours[0], "off"] if colours else [hue(random.randrange(360)) for _ in range(2)]
            await self.stage.lights(*pick, fade)
            await self.wait(max(0.34, every))


# ---------------------------------------------------------------- the shows
async def _hello(act):
    s = act.stage
    line = act.script("Oh! Hi! I'm your robot!", "I can look left!", "And right!", "And way up. Wow, you are tall.",
                      "I have feelings.", "I have lights!", "And I have moves!", "So! What do you want to see?")
    act.fetch("beep boop", "ding", "buzzer", "magic", "tada")
    await s.feel("asleep")
    await s.head(0, 5, 300)
    await s.lights("navy", seconds=0.5)
    await act._line("Oh! Hi! I'm your robot!", ROBOT)
    await act.effect("beep boop")
    await s.head(0, 30, 450)
    await s.feel("surprised")
    await s.lights("cyan")
    await act.wait(0.6)
    await act.say(line(), "happy")
    for yaw, pitch, face in ((40, 18, "happy"), (-40, 18, "wink"), (0, 45, "surprised")):
        await s.head(yaw, pitch, 420)
        await act.say(line(), face, gestures=False)
    await s.head(0, 20, 350)
    await act.say(line(), "neutral")
    for face, light, sound in (("laughing", "gold", "ding"), ("sad", "blue", None), ("angry", "red", "buzzer"), ("scared", "violet", None), ("love", "pink", "magic")):
        await s.feel(face)
        await s.lights(light, seconds=0.12)
        if sound:
            await act.effect(sound, 0.3)
        await act.wait(0.6)
    act.also(act.sparkle(2.2))
    await act.say(line(), "happy")
    await act.wait(0.5)
    await act.say(line(), "wink")
    await s.feel("laughing")
    for k in range(9):                              # a few steps to the music in its head
        await s.head(18 if k % 2 else -18, 26 if k % 4 > 1 else 14, 560)
        await s.lights(hue(60 * k), hue(60 * k + 70), 0.25)
        await act.wait(0.42)
    await act.effect("tada")
    await s.head(0, 42, 500)
    await s.feel("laughing")
    await s.lights("gold")
    await act.wait(1.5)
    await s.head(0, 20, 250)
    await act.say(line(), "happy")


async def _birthday(act):
    s, who = act.stage, act.name
    line = act.script("Surprise!", "Happy birthday, %s!" % who if who else "Happy birthday to the best person in this room!",
                      "Everybody sing! I do the lights.", "That was beautiful. I would cry, but I rust.",
                      "Now make a wish. Then blow at my lights. Ready?", "Three!", "Two!", "One! Blow!",
                      "You got them all! I don't even breathe, and I'm impressed.",
                      "I won't tell anybody your wish. Mostly because I couldn't hear it.")
    act.fetch("party horn", "whoosh", "applause")
    await s.head(0, 5, 300)
    await s.lights("off")
    await act.wait(0.8)
    await act.effect("party horn")
    await s.head(0, 38, 600)
    act.also(act.sparkle(2.5))
    await act.say(line(), "surprised", gestures=False)
    await act.say(line(), "happy")
    await act.say(line(), "laughing")
    party = ("pink", "gold", "cyan", "lime", "violet", "orange")
    for k in range(13):                             # as long as people need for the whole song
        await s.head(22 if k % 2 else -22, 16 + 8 * (k % 3), 260)
        await s.lights(party[k % 6], party[(k + 1) % 6], 0.6)
        if k % 4 == 0:
            await s.feel(("happy", "love", "laughing")[k // 4 % 3])
        await act.wait(1.2)
    await act.effect("applause")
    await act.say(line(), "love")
    candles = act.also(_candles(act))
    await s.head(0, 15, 200)
    await act.say(line(), "happy")
    for face in ("neutral", "surprised", "scared"):
        await act.say(line(), face, gestures=False)
        await act.wait(0.25)
    await act.effect("whoosh")
    await s.head(0, 40, 450)                        # blown back by the wind
    await s.feel("asleep")
    candles.cancel()
    for side in (("candle", "off"), ("off", "off")):
        await s.lights(*side, seconds=0.25)
        await act.wait(0.5)
    await act.wait(1.0)
    await s.feel("surprised")
    await s.head(0, 22, 300)
    act.also(act.sparkle(6))
    await act.effect("applause")
    await act.wiggle()
    await act.say(line(), "laughing")
    await act.say(line(), "wink")


async def _candles(act):
    """Two small flames that flicker."""
    while True:
        await act.stage.lights(*("#%02x%02x00" % (r, r // 3) for r in (random.randint(70, 150), random.randint(70, 150))), 0.2)
        await act.wait(random.uniform(0.35, 0.6))


async def _love_letter(act):
    s = act.stage
    nice = random.sample(words.COMPLIMENTS, 2)
    line = act.script("Excuse me. Is this thing on?", "I have a letter for one very special person.",
                      "If you can hear me: hi. You look great. I can't even see you, and I'm sure.", *nice,
                      "This was a message from somebody who likes you very, very much. I only did the lights.")
    act.fetch("magic", "applause", "kiss")
    await s.lights("off")
    await s.head(0, 8, 200)
    await act.wait(0.6)
    await s.lights("warm", seconds=1.2)
    await s.head(0, 22, 200)
    await act.say(line(), "thinking")
    await act.say(line(), "happy")
    await s.lights("pink", "rose", 1.0)
    await act.say(line(), "love")
    await act.wait(0.5)
    await s.head(-14, 26, 160)
    await s.lights("gold", "pink", 1.2)
    await act.say(line(), "happy")
    await act.wait(0.5)
    await act.effect("magic")
    await s.head(0, 25, 200)
    await s.lights("pink", seconds=0.8)
    await act.say(line(), "love")
    await act.say(line(), "happy")
    await s.feel("wink")
    await act.effect("kiss")
    await act.wait(0.6)
    await act.effect("applause", 0.4)
    await act.wait(1.5)


def midnight_in():
    """Seconds until the new year if it is less than ten minutes away, else None."""
    now = dt.datetime.now(ZONE)
    left = (dt.datetime(now.year + 1, 1, 1, tzinfo=ZONE) - now).total_seconds()
    return left if left < 600 else None


async def _new_year(act):
    s, left = act.stage, midnight_in()
    count = ["Ten!", "Nine!", "Eight!", "Seven!", "Six!", "Five!", "Four!", "Three!", "Two!", "One!"]
    early = "We are early. Let's wait for the real midnight together."
    line = act.script("Everybody come close! It's time for the countdown.", *count, "Happy new year!", "My plan for this year is to get taller. Wish me luck.")
    act.fetch("fireworks", "party horn", "glasses", "applause")
    zero = _clock() + (left if left and left > 3 else 16)       # the real midnight, or a practice run
    marks = [mark for mark in ((300, "Five minutes to go!"), (120, "Two minutes to go! Who has the snacks?"), (60, "One minute to go!")) if zero - _clock() > mark[0] + 10]
    if zero - _clock() > 40:
        await act.say(early, "happy")
    while zero - _clock() > 22:                     # soft lights and small looks until it is time
        if marks and zero - _clock() <= marks[0][0]:
            await act.say(marks.pop(0)[1], "surprised")
            await s.feel("happy")
        await s.lights(hue(random.randrange(200, 330), 0.3), hue(random.randrange(200, 330), 0.3), 3)
        await s.head(random.uniform(-25, 25), random.uniform(10, 32), 150)
        await act.wait(min(4.0, zero - _clock() - 20))
        await s.blink()
    await s.lights("blue", seconds=1)
    await s.head(0, 20, 250)
    welcome = line()
    if zero - _clock() > 14:
        await act.say(welcome, "happy")
    for k in range(10, 0, -1):
        number = line()
        if _clock() > zero - k + 0.3:               # started late: jump in at the right number
            continue
        await act.until(zero - k - SYNC)
        colour, big = hue(230 + (10 - k) * 20), (10 - k) * 8
        await s.feel("neutral" if k > 3 else "surprised")
        await s.face({"size": big}, {"size": big})
        await s.lights(colour if k % 2 else "off", "off" if k % 2 else colour, 0.12)
        await s.head(0, 38 if k % 2 else 12, 450)
        await act.shout(number)
    await act.until(zero - SYNC)
    await act.effect("fireworks")
    act.also(act.sparkle(9))
    act.also(act.say(line(), "laughing", gestures=False))
    for _ in range(9):                              # look up at the fireworks
        await s.head(random.uniform(-38, 38), random.uniform(34, 45), 420)
        await act.wait(0.8)
    await act.effect("party horn", 0.4)
    await act.wait(1.2)
    await act.effect("glasses")
    await s.lights("gold", "warm", 1.0)
    await act.wait(0.8)
    await act.effect("applause", 0.5)
    await s.head(0, 22, 250)
    await act.say(line(), "wink")


async def _good_night(act):
    s = act.stage
    line = act.script("Shh. It's bedtime. Even for robots.", "I'm not tired. I'm only resting my eyes.", "Good night. Sleep tight. I'll guard the snacks.")
    act.fetch("snore")
    await s.lights("moon", seconds=2)
    await s.head(0, 18, 100)
    await act.background("rain", 0.2, seconds=34)
    await act.say(line(), "sleepy", volume=0.6)
    await act.wait(1.5)
    await s.lights("#203060", "#301860", 3)
    await s.head(12, 12, 60)
    await act.say(line(), "sleepy", volume=0.6, gestures=False)
    await act.wait(1.5)
    await s.head(0, 12, 60)
    await s.lights("#100818", seconds=3)
    await act.say(line(), "sleepy", volume=0.5, gestures=False)
    for _ in range(2):                              # fighting sleep, and losing
        await s.feel("asleep")
        await act.wait(1.1)
        await s.feel("sleepy")
        await act.wait(0.9)
    await s.feel("asleep")
    await s.head(0, 6, 40)
    await s.lights("off", seconds=4)
    await act.wait(2)
    await act.effect("snore", 0.25)
    for level, pitch in ((25, 10), (0, 6), (25, 10), (0, 6)):
        await s.mouth(level)
        await s.head(0, pitch, 40)
        await act.wait(1.25)
    act.asleep = True


async def _comedy(act):
    s = act.stage
    jokes = random.sample(words.JOKES, 4)
    opener = random.choice(["Good evening! I would do stand-up, but I have no legs. So this is sit-down.",
                            "Hello, everybody! I'm the only comedian here who runs on five volts.",
                            "Thank you! I came all the way from the box to be here tonight."])
    quiet = random.choice(["Tough crowd. Fine. That one was for the toaster.", "Is this thing on? Am I on?", "I will explain that one later. To the fridge."])
    closer = random.choice(["You were wonderful, and I was plugged in. Good night!", "Please don't forget to tip your robot. Not over. Never over. Good night!"])
    line = act.script(opener, *(part for joke in jokes for part in joke), quiet, closer)
    act.fetch("applause", "rimshot", "crickets", "mic drop")
    await s.lights("warm", seconds=0.8)
    await s.head(0, 20, 250)
    await act.effect("applause", 0.5)
    await act.wait(1.4)
    await act.say(line(), "happy")
    await act.wait(0.4)
    for n in range(4):
        await s.lights("warm", seconds=0.5)
        await s.head(random.choice((-18, 0, 18)), 20, 220)
        await act.say(line(), random.choice(("neutral", "thinking")))
        await act.wait(0.7)
        await act.say(line(), "silly" if n % 2 else "happy")
        if n == 2:                                  # one joke has to fail
            await act.effect("crickets", 0.5)
            await s.feel("neutral")
            for x in (-70, 70, 0):
                await s.look(x, 0)
                await act.wait(0.7)
            await act.say(quiet, "sad")
        else:
            await act.effect("rimshot")
            await s.lights("gold", "magenta", 0.12)
            await act.laugh()
        await act.wait(0.5)
    await s.head(0, 22, 250)
    await act.say(closer, "happy")
    await act.effect("mic drop")
    await s.head(0, 6, 500)
    await s.feel("wink")
    await act.wait(1.2)
    await act.effect("applause")
    await s.head(0, 30, 260)
    await act.wait(1.0)
    await act.bow()


async def _magic(act):
    s = act.stage
    line = act.script("Welcome. I am the great, the mysterious, the very small, Robotini!",
                      "I will now read your mind. Think of a number from one to ten. Don't tell me.",
                      "Double it.", "Add six.", "Now cut that in half.", "And take away the number you started with.",
                      "Hold that number in your head. I'm looking inside.", "I see a pizza. No, wait. That one is mine.",
                      "Your number is... three!", "And now, my greatest trick. Close your eyes.", "I have vanished!",
                      "Open them. I'm back! It was very dark in there.")
    act.fetch("magic", "drumroll", "tada", "whoosh")
    await s.lights("violet", "navy", 1.0)
    await s.head(0, 8, 150)
    await act.wait(0.8)
    await act.effect("magic")
    await s.head(0, 32, 300)
    await act.say(line(), "wink")
    glow = act.also(_simmer(act, "violet", "blue"))
    await act.say(line(), "thinking")
    await act.wait(4.0)                              # time to think, here and after each step
    for pause in (3.5, 3.0, 3.5, 4.0):
        await s.head(random.choice((-14, 14)), 18, 180)
        await act.say(line(), "neutral")
        await act.wait(pause)
    await s.head(0, 12, 120)
    await act.say(line(), "thinking")
    await act.effect("drumroll", 0.5)
    for x in (-60, 60, -60, 60, 0):
        await s.look(x, 10)
        await act.wait(0.45)
    await act.say(line(), "silly")
    await act.wait(0.4)
    glow.cancel()
    await s.lights("off", seconds=0.2)
    await act.say(line(), "surprised")
    await act.effect("tada")
    act.also(act.sparkle(3, "gold", "white", "violet"))
    await act.laugh()
    await act.wait(1.2)
    await act.say(line(), "wink")
    await act.wait(1.2)
    await act.effect("whoosh", 0.5)
    await s.lights("off", seconds=0.2)
    await s.feel("asleep")
    await s.head(0, 5, 300)
    await act.wait(1.0)
    await act.say(line(), gestures=False)
    await act.wait(1.0)
    await act.effect("magic")
    await s.lights("gold", "violet")
    await s.head(0, 36, 500)
    await act.say(line(), "surprised")
    await act.bow()


async def _simmer(act, *colours, every=1.6):
    """Slow, mysterious lights that go on until they are cancelled."""
    k = 0
    while True:
        await act.stage.lights(colours[k % len(colours)], colours[(k + 1) % len(colours)], every * 0.9)
        k += 1
        await act.wait(every)


async def _stretch(act):
    s = act.stage
    line = act.script("Time to stretch! Do it with me. Slowly.", "Look up at the ceiling. And hold.", "Now look at your toes. Say hi to them.",
                      "Turn your head to the left.", "And to the right.", "Shoulders up to your ears. And, drop.",
                      "Big breath in.", "And out.", "One more. In.", "And out.", "Now shake everything!",
                      "Done! You are a little bit taller now. Don't measure it.")
    act.fetch("boing", "tada")
    await act.background("ocean", 0.25)
    await s.lights("teal", seconds=1.5)
    await s.head(0, 20, 200)
    await act.say(line(), "happy")
    await s.head(0, 45, 120)
    await act.say(line(), "neutral", gestures=False)
    await act.wait(4.5)
    await s.head(0, 5, 110)
    await act.say(line(), gestures=False)
    await act.wait(4.5)
    await s.head(43, 18, 110)
    await act.say(line(), gestures=False)
    await act.wait(4.0)
    await s.head(-43, 18, 90)
    await act.say(line(), gestures=False)
    await act.wait(4.0)
    await s.head(0, 42, 140)
    await act.say(line(), "thinking", gestures=False)
    await s.head(0, 10, 600)
    await act.effect("boing", 0.4)
    await act.wait(1.2)
    for _ in range(2):
        await s.lights("cyan", seconds=3.5)
        await s.head(0, 36, 50)
        await act.say(line(), "neutral", gestures=False)
        await s.mouth(25)
        await act.wait(2.6)
        await s.lights("#001828", seconds=3.5)
        await s.head(0, 12, 50)
        await act.say(line(), "asleep", gestures=False)
        await s.mouth(10)
        await act.wait(2.6)
    await s.head(0, 20, 300)
    await act.say(line(), "laughing", gestures=False)
    act.also(act.sparkle(3))
    await act.wiggle(14, 14, 650)
    await act.effect("tada", 0.5)
    await act.say(line(), "wink")


# A story is a list of lines: (who, text) or (None, what happens). Every character has a voice, a side, a face and a colour.
CAST = {
    "teller": (ROBOT, 0, 20, "happy", "warm"), "giant": ("giant", -24, 8, "thinking", "violet"), "mouse": ("mouse", 24, 42, "surprised", "yellow"),
    "dragon": ("giant", -24, 14, "sad", "green"), "firefly": ("mouse", 24, 38, "happy", "gold"),
    "grandma": ("grandma", -24, 14, "neutral", "rose"), "crumbs": ("robot", 24, 38, "neutral", "cyan"),
}
STORIES = {
    "The Giant and the Mouse": [
        ("teller", "Once upon a time, a giant lived on a hill, all alone."),
        ("giant", "I smell... nothing. I hear... nothing. It is very quiet up here."),
        ("teller", "One night, the doorbell rang."), (None, "doorbell"),
        ("giant", "Who dares to ring my bell?"),
        ("mouse", "Down here! No, lower! Hi! I'm your new neighbor. Do you have any cheese?"),
        ("giant", "I have one cheese. It is the size of a bus."),
        ("mouse", "Perfect! I'll get my very small fork."),
        ("teller", "So they ate by the fire, and the mouse told jokes until the giant laughed the roof off."), (None, "boing"),
        ("giant", "Little mouse, will you come back tomorrow?"),
        ("mouse", "Come back? I have eaten one crumb. I live here now."),
        ("teller", "And the house on the hill was never quiet again. The end."), (None, "tada"),
    ],
    "The Dragon and the Dark": [
        ("teller", "Once there was a dragon who could breathe fire, and who was afraid of the dark."),
        ("dragon", "I'm not afraid. I just like the sun. A lot. All night."),
        ("teller", "One evening his fire went out, and everything turned black."), (None, "dark"),
        ("dragon", "Hello? Is anybody there? Please say no. No, wait. Please say yes."),
        ("firefly", "Yes! Hi! It's me, a firefly!"),
        ("dragon", "You are so small. How do you light up the whole night?"),
        ("firefly", "Oh, I don't. I only light up the next little bit."),
        ("teller", "So the dragon made one tiny flame. And it was just enough."), (None, "magic"),
        ("firefly", "Look! Now we are two lights. That's almost a city!"),
        ("teller", "And whenever it got dark after that, two small lights went for a walk. The end."), (None, "tada"),
    ],
    "Grandma and Crumbs": [
        ("teller", "Grandma bought a robot vacuum cleaner. She named it Crumbs."),
        ("grandma", "Crumbs, dear, you missed a spot."),
        ("crumbs", "Negative. I am saving that spot for later."),
        ("grandma", "You have been under the sofa since Tuesday."),
        ("crumbs", "It is nice under the sofa. I found one sock, four coins, and the remote control."),
        ("grandma", "The remote! We have been watching the fishing channel for two years!"), (None, "boing"),
        ("crumbs", "I thought you liked fish."),
        ("teller", "Grandma looked at Crumbs. Crumbs looked at Grandma. And then she dropped a cookie on the floor."),
        ("crumbs", "Oh no. You dropped your cookie."),
        ("grandma", "I know, dear. That's dinner."),
        ("teller", "And that is how you say I love you to a robot. The end."), (None, "tada"),
    ],
}


async def _story(act):
    s = act.stage
    title = words.closest(act.name, STORIES) or random.choice(list(STORIES))
    act.script("This story is called: %s." % title, *((text, CAST[who][0]) for who, text in STORIES[title] if who))
    act.fetch(*{text for who, text in STORIES[title] if who is None and text != "dark"})
    await s.lights("warm", seconds=1.0)
    await s.head(0, 20, 200)
    await act.say("This story is called: %s." % title, "happy")
    await act.wait(0.6)
    dark = False
    for who, text in STORIES[title]:
        if who is None:
            if text == "dark":
                dark = True
                await s.lights("off", seconds=0.3)
                await s.feel("scared")
                await act.wait(1.2)
            else:
                dark = dark and text != "magic"
                await act.effect(text, 0.5)
                await act.wait(0.9)
            continue
        style, yaw, pitch, face, light = CAST[who]
        await s.head(yaw, pitch, 260)
        await s.lights(*{False: (light, light), True: ("off", "gold") if who == "firefly" else ("off", "off")}[dark], 0.4)
        await act.say(text, face, style=style)
        await act.wait(0.35)
    await act.bow()


async def _mood_lamp(act, minutes=10):
    s = act.stage
    end = _clock() + minutes * 60
    await act.background(words.closest(act.name, ("ocean", "rain", "night", "fireplace", "wind", "birds")) or "ocean", seconds=minutes * 60 + 4)
    await s.feel("happy")
    k, start = 0, random.randrange(360)
    while _clock() < end:
        bright = 0.42 + 0.18 * math.sin(k * 1.1)    # slow breathing
        await s.lights(hue(start + 14 * k, bright), hue(start + 14 * k + 40, bright), 5.0)
        await s.head(9 * math.sin(k * 0.5), 18 + 5 * math.cos(k * 0.37), 40)
        await act.wait(2.6)
        if k % 3 == 1:
            await s.blink(0.35)
        if k % 12 == 6:
            await s.feel("sleepy" if s.mood == "happy" else "happy")
        await act.wait(2.6)
        k += 1
    await s.lights("off", seconds=5)
    await act.wait(4)


ACTS = {
    "hello": _hello, "birthday": _birthday, "love letter": _love_letter, "new year": _new_year, "good night": _good_night,
    "comedy": _comedy, "magic": _magic, "stretch": _stretch, "story": _story, "mood lamp": _mood_lamp,
}


# ---------------------------------------------------------------- running a show
async def perform(stage, show, name="", stop=None):
    """Run one show. Ends early when stop is set or the robot leaves. Returns "finished", "stopped", "left" or "failed".

    Whatever happens, only this show's sounds are stopped and the robot ends calm, with its lights off."""
    key = show_name(show)
    if key is None:
        raise ValueError("no show called %r" % (show,))
    act = Act(stage, name)

    async def whole_show():
        await ACTS[key](act)
        await act.ring_out()

    stage.busy += 1
    work = asyncio.ensure_future(whole_show())
    ends = [asyncio.ensure_future(stage.gone.wait())] + ([asyncio.ensure_future(stop.wait())] if stop else [])
    result = "stopped"
    try:
        await asyncio.wait([work, *ends], return_when=asyncio.FIRST_COMPLETED)
        if not stage.alive:
            result = "left"
        elif work.done() and not work.cancelled():
            result = "failed" if work.exception() else "finished"
            if work.exception():
                log.error("The %s show failed: %r", key, work.exception(), exc_info=work.exception())
    finally:
        for task in (work, *ends):
            task.cancel()
        await asyncio.gather(work, *ends, return_exceptions=True)
        await act.tidy()
        stage.busy -= 1
        await stage.home(asleep=act.asleep and result == "finished")
    return result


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
        After the good night show it lets the robot sleep, until somebody touches the remote or starts a show."""
        blink = light = 0.0
        while self.stage.alive:
            if not self.free or self.stage.mood == "asleep":
                await asyncio.sleep(0.2)
                continue
            now = _clock()
            if self.light:
                await self.stage.lights(*self.light, seconds=1.0)      # sent only if a show changed it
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
        """Back to the chosen face, unless a show has the robot now."""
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


async def _main(show, name):
    if show in ("", "list", "-h", "--help"):
        print("\n".join("%-13s %s" % item for item in SHOWS.items()))
        return 0
    print("Looking for the robot (30 seconds). Its DANCE app must be open. If the Mac asks about Bluetooth, click Allow.")
    stage = await find(30)
    if not stage:
        return print("Not found.") or 1
    try:
        print("Show time: %s. Press Control-C to stop." % show)
        print(await perform(stage, show, name))
    finally:
        await stage.close()
        await audio.Speaker.close()
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    sys.stdout.reconfigure(line_buffering=True)
    try:
        sys.exit(asyncio.run(_main((sys.argv[1:] or [""])[0], " ".join(sys.argv[2:]))))
    except KeyboardInterrupt:
        pass
