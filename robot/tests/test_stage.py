"""test_stage.py - checks stage.py and shows.py without a robot, without Bluetooth and without a sound.

  .venv/bin/python tests/test_stage.py          every check, with quick stand-ins for voices and music
  .venv/bin/python tests/test_stage.py real     the shows once more, with the real voices and sounds

A clock that jumps over every pause plays an hour of shows in seconds. One line per check; exit code 1 if one fails.
"""
import asyncio
import hashlib
import inspect
import json
import logging
import os
import random
import re
import signal
import subprocess
import sys
import tempfile
import tidy
import time
import types
import wave
from pathlib import Path

os.environ["ROBOT_SILENT"] = "1"
os.environ.setdefault("ROBOT_DATA", tempfile.mkdtemp(prefix="robot-test-"))
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np

import audio
import shows
import stage as st

FAILED = []


def check(name, ok, detail=""):
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, "  (%s)" % detail if detail else ""), flush=True)
    if not ok:
        FAILED.append(name)


class FastLoop(asyncio.SelectorEventLoop):
    """Its clock jumps over pauses, but it waits for real work that is going on in threads."""

    def __init__(self):
        super().__init__()
        self.jump, self.threads = 0.0, 0

    def time(self):
        return super().time() + self.jump

    def run_in_executor(self, *args):
        future = super().run_in_executor(*args)
        self.threads += 1
        future.add_done_callback(lambda _: setattr(self, "threads", self.threads - 1))
        return future

    async def shutdown_default_executor(self, timeout=None):
        self.threads += 1                               # from here on the time is real again
        await super().shutdown_default_executor(timeout)

    def _run_once(self):
        if not self._ready and self._scheduled and not self.threads:
            self.jump += max(0.0, self._scheduled[0]._when - self.time())
        super()._run_once()


def fast(work):
    with asyncio.Runner(loop_factory=FastLoop) as runner:
        return runner.run(work)


class Lines(logging.Handler):
    """Collects what the code wants to tell people."""

    def __init__(self):
        super().__init__(logging.INFO)
        self.lines = []

    def emit(self, record):
        self.lines.append("%s %s" % (record.levelname, record.getMessage()))


LOG = Lines()
logging.getLogger("robot").addHandler(LOG)
logging.getLogger("robot").setLevel(logging.INFO)
logging.getLogger("robot").propagate = False

# ---------------------------------------------------------------- stand-ins for voices and music, and a list of what was played
PLAYED, real_start, real_render = [], audio.start, audio.render


def start(path, volume=1.0):
    PLAYED.append((asyncio.get_running_loop().time(), Path(path).name, volume, real_start(path, volume)))
    return PLAYED[-1][3]


audio.start = start


def noise(name, seconds, talk=False):
    out = audio.CACHE / (re.sub(r"[^a-z0-9]+", "-", name.lower())[:60] + ".wav")
    if not out.exists():
        out.parent.mkdir(parents=True, exist_ok=True)
        t = np.arange(int(seconds * 8000)) / 8000
        sound = np.sin(2 * np.pi * 200 * t) * (np.abs(np.sin(2 * np.pi * 2.3 * t)) if talk else 0.3)
        with wave.open(str(out), "wb") as w:
            w.setnchannels(1), w.setsampwidth(2), w.setframerate(8000)
            w.writeframes((sound * 12000).astype(np.int16).tobytes())
    return out


def quick_render(text, style="beep"):
    assert style in audio.STYLES, style
    return noise("say " + hashlib.md5((style + text).encode()).hexdigest(), 0.3 + 0.062 * len(text), talk=True)


def stand_ins():
    """Quick sounds under the real names, so a name that does not exist is still found out."""
    import synth as real
    synth = types.ModuleType("synth")
    synth.effect = lambda name: noise("effect " + name, 1.5) if name in real.EFFECTS else 1 / 0
    synth.ambient = lambda name: noise("ambient " + name, 20.0) if name in real.AMBIENT else 1 / 0
    sys.modules.update(synth=synth)


# ---------------------------------------------------------------- what a recorded show may look like
def problems(log):
    """Everything in these messages that the robot must never get."""
    bad, last, flips = [], {}, {}
    ranges = {"x": (-100, 100), "y": (-100, 100), "rotation": (0, 3600), "weight": (0, 100), "size": (-100, 100)}
    for when, channel, text in log:
        data = json.loads(text)
        if len(text.encode()) > 512 or not data:
            bad.append("size %d" % len(text))
        if channel in last and when - last[channel] < 0.9 / st.RATE[channel]:             # a tenth of slack: a busy computer holds a message back for a few ms, and the next one is on time
            bad.append("%s too fast: %.3f s" % (channel, when - last[channel]))
        last[channel] = when
        for part, fields in data.items():
            if channel == "motion":
                low, high, top = {"yawServo": (-450, 450, 700), "pitchServo": (50, 450, 700)}.get(part, (1, 0, 0))
                if set(fields) != {"angle", "speed"} or not low <= fields["angle"] <= high or not 0 <= fields["speed"] <= top or not all(type(v) is int for v in fields.values()):
                    bad.append("%s %s" % (part, fields))
            elif channel == "avatar":
                if part not in ("leftEye", "rightEye", "mouth") or ("x" in fields) != ("y" in fields):
                    bad.append("%s %s" % (part, fields))
                for key, value in fields.items():
                    if type(value) is not int or not ranges[key][0] <= value <= ranges[key][1]:
                        bad.append("%s %s=%r" % (part, key, value))
            elif part.endswith("Color"):
                r, g, b = bytes.fromhex(fields[1:])
                if not re.fullmatch(r"(left|right)RgbColor", part) or fields[0] != "#" or max(r, g, b) > 153 or r + g + b > 330:
                    bad.append("%s %s" % (part, fields))
                bright = max(r, g, b) > 60              # count changes between dark and bright on each side
                before = flips.setdefault(part, [None])
                if before[0] is not None and before[0] != bright:
                    before.append(when)
                before[0] = bright
            elif not re.fullmatch(r"(left|right)RgbDuration", part) or not 0.05 <= fields <= 20:
                bad.append("%s %s" % (part, fields))
    for times in flips.values():
        for i in range(1, len(times) - 6):
            if times[i + 6] - times[i] < 0.999:
                bad.append("flashes more than three times a second")
    return bad


def final(log):
    state = {}
    for _, _, text in log:
        for part, value in json.loads(text).items():
            state[part] = {**state.get(part, {}), **value} if isinstance(value, dict) else value
    return state


def calm(log, asleep=False):
    s = final(log)
    return (s["yawServo"]["angle"] == 0 and s["pitchServo"]["angle"] == (60 if asleep else 150) and s["mouth"]["weight"] == 0 and s["leftRgbColor"] == s["rightRgbColor"] == "#000000"
            and (s["leftEye"]["weight"] < 10) == asleep)


async def one_show(name, who="", stop_after=None, **stage_options):
    PLAYED.clear()
    LOG.lines.clear()
    stage, stop, loop = st.FakeStage(**stage_options), asyncio.Event(), asyncio.get_running_loop()
    begin = loop.time()
    if stop_after:
        loop.call_later(stop_after, stop.set)
    result = await shows.perform(stage, name, who, stop)
    seconds, log = loop.time() - begin, list(stage.log)
    await stage.close()
    stage.log = log                                     # how the show itself left the robot
    return stage, result, seconds, begin


# ---------------------------------------------------------------- 1. every show stays inside the limits
def test_shows(label):
    slow_ones = {"mood lamp": (560, 660)}
    for name in shows.SHOWS:
        before = time.time()
        stage, result, seconds, _ = fast(one_show(name, "Grandma" if name == "birthday" else ""))
        bad = problems(stage.log)
        heads = sum(c == "motion" for _, c, _ in stage.log)
        low, high = slow_ones.get(name, (18, 100))
        ok = result == "finished" and not bad and not LOG.lines and calm(stage.log, asleep=name == "good night") and low <= seconds <= high and not audio.PLAYING
        check("%s: %s" % (label, name), ok, "%.0f s long, %d messages, %d head moves, tested in %.1f s%s" % (
            seconds, len(stage.log), heads, time.time() - before, "; %s %s %s" % (result, bad[:3], LOG.lines[:3]) if not ok else ""))


async def test_midnight():
    keep, shows.midnight_in = shows.midnight_in, lambda: 400.0
    voices, audio.render = audio.render, lambda text, style: noise("number " + text, 1.4, talk=True) if len(text) < 7 else quick_render(text, style)
    try:
        stage, _, _, began = await one_show("new year")
    finally:
        shows.midnight_in, audio.render = keep, voices
    numbers = [t - began for t, name, _, _ in PLAYED if name.startswith("number")]
    exact = max(abs(t - (390 + i - shows.SYNC)) for i, t in enumerate(numbers))
    check("new year: ten numbers, one each second, even with slow voices", len(numbers) == 10 and exact < 0.1, "%d numbers, at most %.0f ms off" % (len(numbers), exact * 1000))
    boom = next(t for t, name, _, _ in PLAYED if "fireworks" in name) - began
    check("new year: fireworks at the real midnight", abs(boom - 400) < 0.3 and not problems(stage.log), "%.2f s off" % (boom - 400))
    check("midnight_in() is None far from midnight", keep() is None or keep() < 600)


def test_names():
    meant = {"Hello!": "hello", "dance": "hello", "love letter": "love letter", "love": "love letter", "new years": "new year", "midnight": "new year", "jokes": "comedy",
             "mood lights": "mood lamp", "workout": "stretch", "bedtime": "good night", "birthday": "birthday", "xyzzy": None}
    wrong = {word: shows.show_name(word) for word, name in meant.items() if shows.show_name(word) != name}
    check("shows are found by what people call them", not wrong and set(shows.ACTS) == set(shows.SHOWS), "%s" % (wrong or "%d words" % len(meant)))


# ---------------------------------------------------------------- 2. messages in pieces, joined exactly as the robot does it
class Assembler:
    """BleFragmentAssembler from the robot's hal_ble.cpp, line by line."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.on, self.length, self.total, self.next, self.text = False, 0, 0, 0, b""

    def consume(self, data):
        if not (len(data) > 10 and data[:4] == b"\xAA\x55\xC3\x01"):
            self.reset()
            return data
        index, total, length = (int.from_bytes(data[i:i + 2], "big") for i in (4, 6, 8))
        if total == 0 or length == 0 or length > 2048:
            return self.reset()
        if not self.on or index == 0:
            if index != 0:
                return None
            self.reset()
            self.on, self.length, self.total = True, length, total
        elif (index, total, length) != (self.next, self.total, self.length):
            return self.reset()
        part = data[10:]
        if len(self.text) + len(part) > self.length:
            return self.reset()
        self.text += part
        self.next += 1
        if self.next < self.total:
            return None if len(self.text) < self.length else self.reset()
        whole = self.text if len(self.text) == self.length else None
        self.reset()
        return whole


class FakeClient:
    def __init__(self, mtu, services=()):
        self.mtu_size, self.written, self.is_connected, self.services = mtu, [], True, services

    async def write_gatt_char(self, point, data, response):
        assert response is True and len(data) <= self.mtu_size - 3
        self.written.append((point, bytes(data)))

    async def disconnect(self):
        self.is_connected = False


async def test_pieces():
    rounds, wrong = 0, 0
    for size in (1, 9, 19, 20, 21, 182, 183, 360, 509, 1999, *random.sample(range(1, 2000), 40)):
        data = bytes(random.choices(b'{"leftEye":0123456789}', k=size))
        for room in (20, 33, 182, 244, 500):
            robot, got = Assembler(), []
            for packet in st.packets(data, room):
                assert len(packet) <= room
                got.append(robot.consume(packet))
            rounds, wrong = rounds + 1, wrong + (got[-1] != data or any(got[:-1]))
    check("pieces are joined exactly as the robot joins them", not wrong, "%d messages" % rounds)
    robot, long = Assembler(), b"x" * 300
    pieces = st.packets(long, 100)
    lost = [robot.consume(p) for p in pieces[:1] + pieces[2:]]
    check("after a lost piece the next message still arrives", not any(lost) and [robot.consume(p) for p in pieces][-1] == long)
    for mtu in (23, 185, 512):
        client, robots = FakeClient(mtu), {name: Assembler() for name in st.CHANNELS}
        stage, seen = st.BleStage(client, {name: name for name in st.CHANNELS}), {}
        await stage.feel("silly")
        await stage.head(-20, 33, 500)
        await stage.lights("pink", "cyan")
        await stage.flush()
        await stage.feel("happy")
        await stage.flush()
        for point, packet in client.written:
            whole = robots[point].consume(packet)
            if whole:
                for part, value in json.loads(whole).items():
                    seen[part] = {**seen.get(part, {}), **value} if isinstance(value, dict) else value
        ok = seen["yawServo"] == {"angle": -200, "speed": 500} and seen["pitchServo"]["angle"] == 330 and seen["leftEye"]["rotation"] == 1550 and seen["rightEye"]["rotation"] == 2050
        await stage.close()
        check("a robot with %d-byte packets understands everything" % (mtu - 3), ok and not client.is_connected and not stage.alive, "%d packets" % len(client.written))
    code = inspect.getsource(st)
    check("the Wi-Fi setup channel is never used", "e2e5e5e3-" not in code and "rotate" not in re.sub(r'""".*?"""', "", inspect.getsource(st.safe), flags=re.S))


# ---------------------------------------------------------------- 3. newest wish wins, nonsense does nothing
async def test_pacing():
    loop = asyncio.get_running_loop()
    stage = st.FakeStage(delay=0.3)
    begin = loop.time()
    for i in range(200):                               # a joystick that sends 100 positions a second
        await stage.head(-45 + i * 0.4, 20, 400)
        await stage.mouth(i % 100)
        await asyncio.sleep(0.01)
    wished = loop.time()
    await stage.flush(3)
    late = loop.time() - wished
    moves = [json.loads(t) for _, c, t in stage.log if c == "motion"]
    check("a slow link skips steps and never falls behind", len(moves) <= 9 and moves[-1]["yawServo"]["angle"] == 346 and late < 0.7,
          "%d of 200 positions sent, the last one %.2f s after the wish" % (len(moves), late))
    quick = st.FakeStage()
    begin = loop.time()
    for i in range(300):
        await quick.head(i % 40, None)
        await quick.lights("red" if i % 2 else "blue")
        await quick.mouth(i % 90)
        await asyncio.sleep(0.01)
    seconds = loop.time() - begin
    rates = {c: sum(x == c for _, x, _ in quick.log) / seconds for c in st.CHANNELS}
    check("never more than 12 messages a second per channel", rates["motion"] <= 12.4 and rates["avatar"] <= 12.4 and rates["rgb"] <= 6.4 and not problems(quick.log),
          ", ".join("%s %.1f" % r for r in rates.items()))
    await quick.flush()
    count = len(quick.log)
    for _ in range(5):
        await quick.head(quick.yaw, quick.pitch)
        await quick.lights(quick.want["rgb"]["left"])
        await quick.flush()
    check("the same wish is not sent twice", len(quick.log) == count)
    for wish in (quick.head(1e9, -1e9, 1e9), quick.head(float("nan"), None), quick.head("left", True), quick.lights("nonsense"), quick.lights("#12345"), quick.feel("zzzz"),
                 quick.face({"x": 9999, "rotate": 5, "weight": -70}, {"size": float("inf")}, {"weight": 1e6}), quick.lights("#ffffff", "#ff0000", -5), quick.mouth(1e9)):
        await wish
        await quick.flush()
    s = final(quick.log)
    check("wild wishes end inside the limits", not problems(quick.log) and s["yawServo"] == {"angle": 450, "speed": 700} and s["pitchServo"]["angle"] == 50 and s["rightRgbColor"] == "#990000", s["leftRgbColor"])
    await quick.feel("laugh")
    ok = quick.mood == "laughing"
    await quick.blink()
    await quick.flush()
    check("blink closes and opens the eyes again", ok and final(quick.log)["leftEye"]["weight"] == 45)
    quick.vanish()
    await quick.head(5, 5)
    await quick.home()
    await quick.close()
    check("a robot that left takes no more messages", not quick.alive)


# ---------------------------------------------------------------- 4. stopping, leaving, slow links
async def test_stopping():
    loop, worst = asyncio.get_running_loop(), 0.0
    foreign = audio.start(noise("someone else", 5000.0))
    for name in ("hello", "birthday", "story", "mood lamp", "stretch", "good night"):
        for after in (0.05, random.uniform(3, 15)):
            stage, result, seconds, _ = await one_show(name, stop_after=after)
            worst = max(worst, seconds - after)
            if result != "stopped" or not calm(stage.log) or problems(stage.log) or len(audio.PLAYING) != 1:
                check("stopping %s after %.1f s" % (name, after), False, "%s, %d sounds left" % (result, len(audio.PLAYING)))
    check("a stopped show ends calm within half a second", worst < 0.5, "slowest %.2f s" % worst)
    check("only its own sounds are stopped", foreign in audio.PLAYING and not foreign.stopped)
    left = list(audio.CACHE.glob("piece-*.wav"))
    check("no temporary files are left", not left, "%d" % len(left))
    foreign.stop()
    stage = st.FakeStage()
    loop.call_later(6, stage.vanish)
    begin = loop.time()
    result = await shows.perform(stage, "stretch")
    check("when the robot leaves, the sounds stop too", result == "left" and loop.time() - begin < 6.5 and not audio.PLAYING, "%.2f s later" % (loop.time() - begin - 6))
    stage, result, seconds, _ = await one_show("birthday", delay=0.25)
    check("a very slow link still gets through a whole show", result == "finished" and calm(stage.log) and not problems(stage.log), "%d messages in %.0f s" % (len(stage.log), seconds))
    async def broken(act):
        await act.stage.lights("red")
        raise RuntimeError("on purpose")

    keep, shows.ACTS["hello"] = shows.ACTS["hello"], broken
    try:
        stage, result, _, _ = await one_show("hello")
    finally:
        shows.ACTS["hello"] = keep
    check("a broken show ends calm and says so", result == "failed" and calm(stage.log) and any("failed" in line for line in LOG.lines))
    synth, no_sound = sys.modules["synth"], lambda name: 1 / 0
    keep, synth.effect, synth.ambient = (synth.effect, synth.ambient), no_sound, no_sound
    try:
        results = [(await one_show(name))[1] for name in ("hello", "birthday", "love letter", "good night", "comedy", "mood lamp")]
    finally:
        synth.effect, synth.ambient = keep
    check("without effects the shows go on", results == ["finished"] * 6)


# ---------------------------------------------------------------- 5. talking, with one real voice line
async def test_talking():
    keep, audio.render = audio.render, real_render
    try:
        stage, line = st.FakeStage(), "Hello! I am a robot. My mouth moves, when I talk, and it stops, when I stop."
        await stage.head(10, 20)
        PLAYED.clear()
        await shows.speak(stage, line, "cute")
        path = real_render(line, "cute")
    finally:
        audio.render = keep
    began = PLAYED[0][0] + shows.SYNC
    with wave.open(str(path)) as w:
        rate, data = w.getframerate(), np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(float)
    level, seen, loud = 0, [], []
    changes = [(t - began, json.loads(x)["mouth"].get("weight")) for t, c, x in stage.log if c == "avatar" and "weight" in json.loads(x).get("mouth", {})]
    for n in range(int(len(data) / rate / 0.05)):
        for t, w in changes:
            level = w if t <= n * 0.05 else level
        seen.append(level)
        loud.append(np.sqrt((data[int(max(0, n * 0.05 - 0.05) * rate):int((n * 0.05 + 0.05) * rate)] ** 2).mean()))
    fit = float(np.corrcoef(seen, loud)[0, 1])
    s = final(stage.log)
    check("the mouth follows a real voice line", fit > 0.75 and max(seen) >= 55 and min(seen) == 0, "match %.2f, %d mouth moves in %.1f s" % (fit, len(changes), len(data) / rate))
    for _ in range(5):                                  # the next move after a line is never undone by a late gesture
        await shows.speak(stage, "This is a line with a few words in it.")
        await stage.head(-40, 40)
        await asyncio.sleep(1)
        kept = stage.yaw == -40 and stage.pitch == 40
        await stage.head(10, 20)
        await stage.flush()
        if not kept:
            break
    check("a move right after a line stays", kept)
    s = final(stage.log)
    check("after talking the head and mouth are back", s["yawServo"]["angle"] == 100 and s["pitchServo"]["angle"] == 200 and s["mouth"]["weight"] == 0 and stage.busy == 0 and not problems(stage.log))
    await stage.close()


# ---------------------------------------------------------------- 6. live control and idle life
async def test_puppet():
    loop, stage = asyncio.get_running_loop(), st.FakeStage()
    puppet = shows.Puppet(stage)
    life = asyncio.ensure_future(puppet.idle_life())
    await asyncio.sleep(180)
    minute = [c for t, c, _ in stage.log]
    faces = len({json.dumps(json.loads(x).get("leftEye", {}).get("weight")) for _, c, x in stage.log if c == "avatar"})
    check("idle life looks around, blinks, feels and glows", minute.count("motion") > 40 and minute.count("rgb") > 12 and faces > 4 and not problems(stage.log),
          "3 minutes: %d head moves, %d face changes, %d lights" % (minute.count("motion"), minute.count("avatar"), minute.count("rgb")))
    await puppet.set(yaw=-40, pitch=40, feel="angry", light="red")
    await stage.flush()
    mark = len(stage.log)
    await asyncio.sleep(3.5)
    quiet, s = len(stage.log) == mark, final(stage.log)
    check("it holds still while somebody has the remote", quiet and s["yawServo"]["angle"] == -400 and s["leftRgbColor"] == "#990000" and s["leftEye"]["weight"] == 70)
    # he looks around: first the eyes, a moment later the head. Whoever takes the remote in between must win: he used to turn the head away again
    began, look, wrong = asyncio.Event(), stage.look, []
    async def seen(*where):
        if where: began.set()
        return await look(*where)
    stage.look = seen
    await puppet.set(feel="neutral")
    for n in range(12):
        began.clear(); await began.wait(); await asyncio.sleep(0.015 * n)
        await puppet.set(yaw=-40 if n % 2 else 40); await stage.flush(); await asyncio.sleep(1)
        if abs(final(stage.log)["yawServo"]["angle"]) != 400: wrong.append("%.3f" % (0.015 * n))
    stage.look = look
    await puppet.set(feel="angry")                                  # as before: the next checks count on it
    check("the remote wins, also in the middle of a look around", not wrong, "he turned away again when it came so many seconds after the eyes: %s" % ", ".join(wrong))
    mark = len(stage.log)
    await asyncio.sleep(30)
    s = final(stage.log)
    check("then it lives on, and keeps the chosen light", len(stage.log) > mark + 5 and s["leftRgbColor"] == "#990000")
    say = asyncio.ensure_future(puppet.say("I am talking now, so I do not look around by myself. " * 2, "giant"))
    await asyncio.sleep(1)
    busy = not puppet.free
    await say
    await shows.perform(stage, "hello")
    check("it pauses for voices and shows", busy and not problems(stage.log))
    await asyncio.sleep(12)
    s = final(stage.log)
    check("after a show the chosen light comes back", s["leftRgbColor"] == "#990000" and puppet.base == "angry")
    await shows.perform(stage, "good night")
    mark = len(stage.log)
    await asyncio.sleep(60)
    slept = len(stage.log) == mark
    await puppet.set(yaw=5)
    await asyncio.sleep(10)
    check("after the good night show it sleeps until somebody wants something", slept and stage.mood != "asleep" and len(stage.log) > mark + 3)
    stage.vanish()
    await asyncio.wait([life], timeout=2)
    check("idle life ends when the robot leaves", life.done() and not life.exception())


# ---------------------------------------------------------------- 7. finding the robot, with a pretend Bluetooth
class Point:
    def __init__(self, uuid):
        self.uuid = uuid


class Service:
    def __init__(self, uuid, points):
        self.uuid, self.points = uuid, points

    def get_characteristic(self, uuid):
        return self.points.get(uuid)


class Air:
    """What is in the air: change .robot and .trouble while the code runs."""
    robot, trouble, clients, scans = None, None, [], 0


def pretend_bleak():
    def everything(service=st.SERVICE, skip=None):
        return [Service(service, {u: Point(u) for n, u in st.CHANNELS.items() if n != skip}), Service("0000180f-0000-1000-8000-00805f9b34fb", {})]

    class BleakScanner:
        def __init__(self, callback, service_uuids):
            assert service_uuids == [st.SERVICE]
            self.callback = callback

        async def start(self):
            Air.scans += 1
            if Air.trouble:
                raise Air.trouble
            if Air.robot:
                asyncio.get_running_loop().call_later(0.2, lambda: Air.robot and self.callback(Air.robot, types.SimpleNamespace(service_uuids=Air.robot["advert"])))

        async def stop(self):
            pass

    class BleakClient(FakeClient):
        def __init__(self, device, disconnected_callback, timeout):
            super().__init__(185, everything(**device["services"]))
            self.gone = disconnected_callback
            Air.clients.append(self)

        async def connect(self):
            await asyncio.sleep(0.3)

        async def disconnect(self):
            await super().disconnect()
            self.gone(self)

    sys.modules["bleak"] = types.SimpleNamespace(BleakScanner=BleakScanner, BleakClient=BleakClient)
    return everything


class NoBluetooth(Exception):
    def __init__(self, name):
        super().__init__(name)
        self.reason = types.SimpleNamespace(name=name)


async def test_watch():
    pretend_bleak()
    robot = {"advert": [st.SERVICE.upper()], "services": {}}
    visits, stop = [], asyncio.Event()

    async def on_stage(stage):
        visits.append(stage)
        await stage.feel("happy")
        if len(visits) == 1:
            await shows.perform(stage, "mood lamp")
        # the second visit returns at once: watch() has to keep the robot, not call again and again

    LOG.lines.clear()
    task = asyncio.ensure_future(st.watch(on_stage, stop))
    await asyncio.sleep(120)
    check("watch() waits quietly while there is no robot", not visits and len(LOG.lines) == 1 and 10 <= Air.scans <= 20, "%d short scans in 2 minutes, %d log line" % (Air.scans, len(LOG.lines)))
    for reason in ("POWERED_OFF", "DENIED_BY_USER"):
        Air.trouble = NoBluetooth(reason)
        await asyncio.sleep(200)
    Air.trouble = None
    await asyncio.sleep(70)
    check("Bluetooth off and no permission: one clear line each", len(LOG.lines) == 4 and "off" in LOG.lines[1] and "Privacy" in LOG.lines[2], " / ".join(line[:60] for line in LOG.lines[1:3]))
    Air.robot = robot
    await asyncio.sleep(30)
    first = len(visits) == 1 and visits[0].alive and visits[0].busy == 1
    Air.robot = None
    Air.clients[-1].gone(None)
    await asyncio.sleep(20)
    lost = not visits[0].alive and not audio.PLAYING
    Air.robot = robot
    await asyncio.sleep(60)
    check("watch() finds the robot, loses it and finds it again", first and lost and len(visits) == 2 and visits[1].alive, "%d visits" % len(visits))
    stop.set()
    await asyncio.wait([task], timeout=3)
    check("watch() stops when asked and hangs up", task.done() and not Air.clients[-1].is_connected and not visits[1].alive)
    Air.robot = {"advert": [st.SERVICE, st.SETUP], "services": {}}
    setup_seen = await st.find(5)
    Air.robot = {"advert": [st.SERVICE], "services": {"service": st.SETUP}}
    setup_inside = await st.find(5)
    Air.robot = {"advert": [st.SERVICE], "services": {"skip": "rgb"}}
    half = await st.find(5)
    hung_up = not any(c.is_connected for c in Air.clients)
    check("phone-setup mode and strangers are left alone", setup_seen is None and setup_inside is None and half is None and hung_up and not any(c.written for c in Air.clients[2:]))
    Air.robot = robot
    found = await st.find(5)
    check("find() returns a robot that works", isinstance(found, st.Stage) and found.alive and found.room == 182)
    await found.close()
    Air.trouble = NoBluetooth("POWERED_OFF")
    LOG.lines.clear()
    check("find() without Bluetooth returns None and says why", await st.find(5) is None and "off" in LOG.lines[0])
    Air.trouble = None


# ---------------------------------------------------------------- 8. Beep Robot.app, with a small script in place of the robot's brain
BRAIN = """
import os, signal, sys, time
normal = signal.getsignal(signal.SIGTERM) == signal.getsignal(signal.SIGHUP) == signal.SIG_DFL
for number, code in ((signal.SIGTERM, 7), (signal.SIGINT, 8)):
    signal.signal(number, signal.SIG_IGN if "stubborn" in sys.argv else lambda *_, code=code: sys.exit(code))
print(os.getpid(), normal, os.path.exists("service.py"), *sys.argv[1:], flush=True)
if "five" in sys.argv:
    sys.exit(5)
time.sleep(60)
"""


class App:
    program = Path(shows.__file__).with_name("Beep Robot.app") / "Contents/MacOS/Beep Robot"

    def __init__(self, *words, python=sys.executable):
        script = Path(os.environ["ROBOT_DATA"]) / "brain.py"
        script.write_text(BRAIN)
        self.process = subprocess.Popen([self.program, *words], env={**os.environ, "ROBOT_PYTHON": python, "ROBOT_SCRIPT": str(script)},
                                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.said = self.process.stdout.readline().split()
        self.child = int(self.said[0]) if self.said else None

    def ends(self, code, seconds=5):
        """It ends with this code, and its child is gone too."""
        try:
            right = self.process.wait(seconds) == code
        except subprocess.TimeoutExpired:
            self.process.kill()
            return False
        try:
            os.kill(self.child, 0)
            return False
        except ProcessLookupError:
            return right


def test_app(stubborn):
    app = App("five")
    check("the app starts the brain in its folder, with normal signals, and returns its exit code", app.said[1:] == ["True", "True", "five"] and app.ends(5))
    good = []
    for number, code in ((signal.SIGTERM, 7), (signal.SIGINT, 8)):
        app = App()
        app.process.send_signal(number)
        good.append(app.ends(code))
    app = App()
    os.kill(app.child, signal.SIGKILL)
    good.append(app.ends(137))
    check("the app passes signals on and leaves nothing running", good == [True] * 3, "SIGTERM, SIGINT, brain killed: %s" % good)
    app = App(python="/no/such/python")
    check("the app says it when it cannot start the brain", app.process.wait(5) == 127 and "cannot start" in app.process.stderr.read())
    check("a brain that does not stop is ended after 15 seconds", stubborn.ends(137, 20), "%.0f s" % (time.time() - stubborn.asked))


def main():
    began = time.time()
    stubborn = App("stubborn") if App.program.exists() and sys.argv[1:] != ["real"] else None
    if stubborn:                                        # this one takes 15 seconds, so it runs next to the other checks
        stubborn.process.terminate()
        stubborn.asked = time.time()
    if sys.argv[1:] == ["real"]:
        test_shows("real sounds")
    else:
        audio.render = quick_render
        stand_ins()
        fast(test_pieces())
        fast(test_pacing())
        test_shows("inside the limits")
        test_names()
        fast(test_midnight())
        fast(test_stopping())
        fast(test_talking())
        fast(test_puppet())
        fast(test_watch())
        if stubborn:
            test_app(stubborn)
        else:
            print("SKIP  Beep Robot.app is not built (app/make_app.sh)")
    print("%s in %.0f seconds" % ("%d FAILED: %s" % (len(FAILED), "; ".join(FAILED)) if FAILED else "All checks passed", time.time() - began))
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
