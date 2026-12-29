"""audio.py - everything the Mac says or plays for the robot goes through here.

  render(text, style)   turn text into a WAV file with the Mac's own voices (no sound, nothing leaves the Mac)
  await speak(text)     render and play it; two voices never overlap
  await play(path)      play a sound file and wait for it
  start(path)           play in the background; returns a Sound with .stop() and .wait()

A line break in a text is a pause.

Set ROBOT_SILENT=1 to run without making any noise (tests do this). Timing stays the same.
"""
import asyncio
import hashlib
import logging
import os
import re
import subprocess
import threading
import time
import unicodedata
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
CACHE = Path(os.environ.get("ROBOT_DATA", HERE / "data")) / "audio"
KEEP_FILES = 300
SPEAKER = HERE / "app" / "speaker"      # built from app/speaker.swift
log = logging.getLogger("audio")

# style: (Mac voice, words per minute, pitch). Pitch above 1 plays the voice back faster and higher, which sounds cute;
# the words are spoken slower first, so the speed still sounds normal.
STYLES = {
    "beep": ("Samantha", 172, 1.17),
    "cute": ("Samantha", 170, 1.30),
    "call": ("Moira", 150, 1.00),         # the robot knows its name best in this voice (tried on 2026-12-27)
    "calm": ("Samantha", 112, 1.04),          # for words that need time: the quote and the goal of the day
    "narrator": ("Daniel", 172, 1.00),
    "grandma": ("Grandma (English (US))", 160, 1.05),
    "grandpa": ("Grandpa (English (US))", 160, 0.95),
    "giant": ("Daniel", 190, 0.74),
    "mouse": ("Karen", 165, 1.50),
    "robot": ("Zarvox", 180, 1.00),
    "whisper": ("Whisper", 150, 1.00),
}
LANGUAGES = {name: (voice, 155, 1.00) for name, voice in {                # native voices that come with macOS
    "russian": "Milena", "ukrainian": "Lesya", "spanish": "Paulina", "french": "Thomas", "german": "Anna", "italian": "Alice", "portuguese": "Luciana", "polish": "Zosia", "dutch": "Xander",
    "swedish": "Alva", "turkish": "Yelda", "greek": "Melina", "hebrew": "Carmit", "arabic": "Majed", "hindi": "Lekha", "japanese": "Kyoko", "korean": "Yuna", "chinese": "Tingting"}.items()}


def silent():
    return os.environ.get("ROBOT_SILENT") == "1"


def clean(text):
    """Plain speakable text: no Mac speech commands ([[...]]), emoji, links or markup."""
    text = re.sub(r"\[\[.*?\]\]", " ", str(text))
    text = re.sub(r"https?://\S+", " ", text)
    text = re.sub(r"[\[\]{}<>*_#`|\\~^]", " ", text)
    text = "".join(c for c in text if ord(c) < 0x2190 or unicodedata.category(c)[0] in "LMNP" and c not in "\ufe0f\u200d")
    return " ".join(text.split())[:1500]


def seconds(path):
    with wave.open(str(path)) as w:
        return w.getnframes() / w.getframerate()


MAKING = threading.Semaphore(2)        # too many voices at once overload the Mac's sound system
PAUSE = 0.8                            # seconds of silence for a line break


def render(text, style="beep"):
    """Return the path of a 16-bit mono WAV of the text. A line break is a pause. Cached, so the same line is instant the second time."""
    voice, rate, pitch = STYLES.get(style) or LANGUAGES.get(style) or STYLES["beep"]
    text = "\n".join(filter(None, map(clean, str(text).split("\n"))))[:1500] or "Beep."
    CACHE.mkdir(parents=True, exist_ok=True)
    name = "say-" + hashlib.sha256(repr((voice, rate, pitch, text)).encode()).hexdigest()[:20] + ".wav"
    out = CACHE / name
    if out.exists():
        out.touch()
        return out
    part = CACHE / ("part-%d-%d-%s" % (os.getpid(), threading.get_ident(), name))      # two voices may be made at the same time
    with MAKING:
        subprocess.run(["/usr/bin/say", "-v", voice, "-r", str(int(rate / pitch)), "-o", str(part),
                        "--file-format=WAVE", "--data-format=LEI16@22050", "-f", "-"],
                       input=text.replace("\n", " [[slnc %d]] " % round(1000 * PAUSE * pitch)).encode(), check=True, timeout=60,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if pitch != 1.0:
        with wave.open(str(part)) as w:
            params, frames = w.getparams(), w.readframes(w.getnframes())
        with wave.open(str(part), "wb") as w:
            w.setnchannels(params.nchannels)
            w.setsampwidth(params.sampwidth)
            w.setframerate(int(params.framerate * pitch))
            w.writeframes(frames)
    os.replace(part, out)
    tidy()
    return out


def tidy():
    """Forget the oldest spoken lines, so the folder stays small. Only files this module made."""
    files = []
    for p in [*CACHE.glob("say-*.wav"), *CACHE.glob("part-*.wav")]:
        try:
            age = p.stat().st_mtime
        except FileNotFoundError:                    # another voice was just being finished
            continue
        if p.name.startswith("say-"):
            files.append((age, p))
        elif time.time() - age > 3600:
            p.unlink(missing_ok=True)
    for _, p in sorted(files)[:-KEEP_FILES]:
        p.unlink(missing_ok=True)


class Speaker:
    """The small program app/speaker plays every sound. One lasting program starts sounds faster than a new one for each sound,
    and it spares the Mac's sound system: that fell far behind once, when many players came and went while the Mac was busy."""

    now = None                                       # the running one: (event loop, Speaker)

    def __init__(self):
        self.process, self.waiting, self.number = None, {}, 0

    @classmethod
    async def get(cls):
        loop = asyncio.get_running_loop()
        if cls.now is None or cls.now[0] is not loop or cls.now[1].gone:
            me = cls()
            cls.now = (loop, me)
            me.ready = asyncio.ensure_future(me._start())
        me = cls.now[1]
        await asyncio.shield(me.ready)
        return me

    @property
    def gone(self):
        return self.ready.done() and (self.ready.cancelled() or self.ready.exception() is not None or self.process.returncode is not None)

    @classmethod
    async def close(cls):
        """Before the brain ends: let the program finish politely."""
        if cls.now and cls.now[0] is asyncio.get_running_loop() and cls.now[1].ready.done() and not cls.now[1].gone:
            process, cls.now = cls.now[1].process, None
            process.stdin.close()
            try:
                await asyncio.wait_for(process.wait(), 6)
            except asyncio.TimeoutError:
                process.kill()

    async def _start(self):
        self.process = await asyncio.create_subprocess_exec(
            str(SPEAKER), stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
        self.reader = asyncio.ensure_future(self._listen())

    async def _listen(self):
        while line := await self.process.stdout.readline():
            word, _, number = line.decode("utf-8", "replace").strip().partition(" ")
            if word in ("done", "failed") and number in self.waiting:
                self._end(number, word)
        await self.process.wait()
        for number in list(self.waiting):
            self._end(number, "gone")

    def _end(self, number, word):
        ended = self.waiting.pop(number)
        if not ended.done():
            ended.set_result(word)

    def play(self, path, volume):
        """Returns (its number, a future that is done when the sound has ended)."""
        self.number += 1
        number, ended = str(self.number), asyncio.get_running_loop().create_future()
        self.waiting[number] = ended
        self._tell("play %s %.2f %s" % (number, volume, path))
        return number, ended

    def stop(self, number):
        self._tell("stop %s" % number)

    def _tell(self, line):
        try:
            self.process.stdin.write((line + "\n").encode())
        except (BrokenPipeError, ConnectionResetError, RuntimeError):
            pass


class Sound:
    """One playing sound."""

    def __init__(self, path, volume):
        self.path, self.volume = Path(path), max(0.0, min(1.0, float(volume)))
        self.process, self.speaker, self.number, self.task, self.stopped, self.starting = None, None, None, None, False, False

    async def _run(self):
        if silent():
            await asyncio.sleep(seconds(self.path))
            return
        self.starting = True                         # from here on, stop() waits for the program instead of cancelling
        if SPEAKER.exists():
            self.speaker = await Speaker.get()
            if self.stopped:
                return
            self.number, ended = self.speaker.play(self.path, self.volume)
            try:
                how = await asyncio.wait_for(ended, seconds(self.path) + 10)
            except asyncio.TimeoutError:             # the Mac's sound system hangs: start with a new program next time
                how = "stuck"
                self.speaker.process.kill()
            if how != "done":
                log.warning("sound %s: %s", self.path.name, how)
            return
        self.process = await asyncio.create_subprocess_exec(
            "/usr/bin/afplay", "-v", "%.2f" % self.volume, str(self.path),
            stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
        if self.stopped:
            self.process.kill()
        await self.process.wait()

    def stop(self):
        self.stopped = True
        if self.number:
            self.speaker.stop(self.number)
        elif self.process and self.process.returncode is None:
            try:
                self.process.kill()
            except ProcessLookupError:
                pass
        elif self.task and not self.task.done() and not self.starting:
            self.task.cancel()

    async def wait(self):
        try:
            await asyncio.shield(self.task)
        except asyncio.CancelledError:
            if not self.task.cancelled():       # whoever was waiting got cancelled, so stop the sound too
                self.stop()
                raise


PLAYING = set()


def start(path, volume=1.0):
    """Play in the background. Call from async code."""
    sound = Sound(path, volume)
    sound.task = asyncio.ensure_future(sound._run())
    PLAYING.add(sound)
    sound.task.add_done_callback(lambda _: PLAYING.discard(sound))
    return sound


async def play(path, volume=1.0):
    await start(path, volume).wait()


_voice = None


async def speak(text, style="beep", volume=1.0):
    """Say it out loud on the Mac and wait until it is finished."""
    global _voice
    loop = asyncio.get_running_loop()
    if _voice is None or _voice[0] is not loop:
        _voice = (loop, asyncio.Lock())
    path = await asyncio.to_thread(render, text, style)
    async with _voice[1]:
        await play(path, volume)


def stop_all():
    for sound in list(PLAYING):
        sound.stop()
