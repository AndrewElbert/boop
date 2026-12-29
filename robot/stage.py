"""stage.py - the robot's body: head, face and lights, live over Bluetooth while its DANCE app is open.

  stage = await find(10)              look for the robot for ten seconds; None if its Dance app is not open
  await stage.head(yaw=30, pitch=20)  degrees. Yaw plus = to YOUR left when you face the robot. Pitch plus = up.
  await stage.feel("happy")           a face by name (see FACES)
  await stage.lights("pink", "cyan")  left side, right side; a name from COLOURS or "#rrggbb"
  await stage.mouth(60)               0 closed, 100 wide open
  await stage.home()                  calm: looks straight ahead, lights off
  await watch(on_stage, stop)         keeps looking, and calls on_stage(stage) each time the Dance app opens

A call only changes what the robot SHOULD look like. One sender per channel passes on the newest wish, at most twelve
times a second. A slow link therefore never falls behind: it skips the steps in between.

Facts from the robot's own source (firmware 1.6.2, hal_ble.cpp, json_helper.cpp, servo.cpp, eyes.cpp, mouth.cpp):
whole numbers only, x and y always together, angles in tenths of a degree, the "left" eye is the one on your left.
Try it on the real robot: "stage.py check", started through Beep Robot.app (app/make_app.sh says how).
"""
import asyncio
import difflib
import json
import logging
import math
import struct
import sys

log = logging.getLogger("robot.stage")

# ---------------------------------------------------------------- what the robot listens to
SERVICE = "e2e5e5e0-1234-5678-1234-56789abcdef0"      # its Dance app
SETUP = "e2e5e5ff-1234-5678-1234-56789abcdef0"        # its phone-setup mode: hands off
CHANNELS = {
    "motion": "e2e5e5e1-1234-5678-1234-56789abcdef0",
    "avatar": "e2e5e5e2-1234-5678-1234-56789abcdef0",
    "rgb": "e2e5e5e4-1234-5678-1234-56789abcdef0",
}                                                     # e2e5e5e3 changes its Wi-Fi, so it is not in this file on purpose

# ---------------------------------------------------------------- the limits: applied in safe(), and nowhere else
YAW, PITCH = (-45, 45), (5, 45)                       # degrees; the robot itself would go to +-128 and 3..87
YAW_SPEED, PITCH_SPEED = 700, 600                     # of 1000; the neck lifts the head, so it gets a little less
GLOW, GLOW_SUM = 153, 330                             # of 255: one colour at 60 %; white uses three, so less of each
FADE = (0.08, 20.0)                                   # seconds
RATE = {"motion": 12, "avatar": 12, "rgb": 6}         # messages a second; 6 keeps the lights under 3 flashes a second
BIGGEST = 2000                                        # bytes; the robot's own limit is 2048

# The robot keeps the last message in a text buffer that moves in memory when it has to grow. A first message with
# spaces at the end makes it big enough for good, so a later one can never pull it away while the robot is reading.
WIDE = 360

HOME_PITCH, SLEEP_PITCH = 15, 6                       # a desk robot looks up at people a little; asleep, its head hangs

COLOURS = {                                           # picked for LEDs, where green looks brighter than on a screen
    "off": "#000000", "black": "#000000", "red": "#ff0000", "orange": "#ff4000", "gold": "#ff7800", "yellow": "#ff9a00",
    "lime": "#80ff00", "green": "#00ff20", "teal": "#00ff80", "cyan": "#00c8ff", "blue": "#0020ff", "navy": "#000860",
    "purple": "#7000ff", "violet": "#a000ff", "magenta": "#ff00c0", "pink": "#ff2070", "rose": "#ff3040",
    "white": "#ffd8b0", "warm": "#ff7830", "candle": "#ff5008", "moon": "#4060a0",
}


def rgb(colour):
    """(red, green, blue) for a name or "#rrggbb", or None if it is neither."""
    if isinstance(colour, (tuple, list)) and len(colour) == 3:
        return tuple(int(min(255, max(0, c))) for c in colour)
    text = str(colour).strip().lower()
    text = COLOURS.get(text, text).lstrip("#")
    if len(text) == 3:
        text = "".join(c * 2 for c in text)
    try:
        return tuple(bytes.fromhex(text)) if len(text) == 6 else None
    except ValueError:
        return None


# ---------------------------------------------------------------- faces
def _eye(weight=100, rotation=0, x=0, y=0, size=0):
    return {"x": x, "y": y, "rotation": rotation, "weight": weight, "size": size}


def _pair(weight=100, rotation=0, x=0, y=0, size=0):
    """Two eyes, one the mirror image of the other. Weight is how open they are; rotation turns the eyelid."""
    return _eye(weight, rotation, x, y, size), _eye(weight, -rotation, x, y, size)


def _face(eyes, weight=0, x=0, y=0, rotation=0):
    return {"leftEye": eyes[0], "rightEye": eyes[1], "mouth": _eye(weight, rotation, x, y)}


FACES = {
    "neutral": _face(_pair()),
    "happy": _face(_pair(72, 1550, size=10), 12),                       # the robot's own happy eyes
    "laughing": _face(_pair(45, 1720, y=-10, size=20), 65, y=5),
    "sad": _face(_pair(70, -400, y=20), 0, y=25),
    "angry": _face(_pair(70, 450, y=10), 6, y=5),
    "sleepy": _face(_pair(35, -50, y=15), 0, y=10),
    "asleep": _face(_pair(6, 0, y=25), 0, y=10),
    "surprised": _face(_pair(100, size=65), 55, y=15),
    "love": _face(_pair(80, 1600, y=-10, size=55), 16),
    "wink": _face((_eye(100, size=15), _eye(14, 1750, y=5, size=10)), 18, x=15, rotation=60),
    "thinking": _face((_eye(100, x=45, y=-60), _eye(72, x=45, y=-60)), 0, x=35, rotation=-70),
    "silly": _face((_eye(100, x=45, size=60), _eye(100, x=-45, size=-45)), 40, x=20, rotation=130),
    "scared": _face(_pair(100, size=-40), 30, y=20),
}
ALIASES = {
    "calm": "neutral", "normal": "neutral", "joy": "happy", "glad": "happy", "smile": "happy", "laugh": "laughing", "excited": "laughing",
    "crying": "sad", "mad": "angry", "grumpy": "angry", "tired": "sleepy", "sleeping": "asleep", "shocked": "surprised", "wow": "surprised",
    "hearts": "love", "cute": "love", "winking": "wink", "curious": "thinking", "doubtful": "thinking", "confused": "silly", "dizzy": "silly", "afraid": "scared",
}


def face_name(word):
    """The face somebody means, or None."""
    word = str(word).strip().lower()
    word = ALIASES.get(word, word)
    if word in FACES:
        return word
    near = difflib.get_close_matches(word, list(FACES) + list(ALIASES), n=1, cutoff=0.75)
    return ALIASES.get(near[0], near[0]) if near else None


# ---------------------------------------------------------------- the one door to the robot
def _whole(value, low, high):
    return int(round(min(high, max(low, float(value)))))


def safe(channel, wish):
    """Everything that is sent goes through here: only the fields we know, as whole numbers, inside the limits."""
    if channel == "motion":
        return {
            "yawServo": {"angle": _whole(wish["yaw"] * 10, YAW[0] * 10, YAW[1] * 10), "speed": _whole(wish["yaw_speed"], 0, YAW_SPEED)},
            "pitchServo": {"angle": _whole(wish["pitch"] * 10, PITCH[0] * 10, PITCH[1] * 10), "speed": _whole(wish["pitch_speed"], 0, PITCH_SPEED)},
        }
    if channel == "avatar":
        return {part: {
            "x": _whole(f["x"], -100, 100), "y": _whole(f["y"], -100, 100), "rotation": _whole(f["rotation"], -36000, 36000) % 3600,
            "weight": _whole(f["weight"], 0, 100), "size": _whole(f["size"], -100, 100),
        } for part, f in wish.items() if part in ("leftEye", "rightEye", "mouth")}
    out = {}
    for side in ("left", "right"):
        colour = rgb(wish[side]) or (0, 0, 0)
        dim = min(1.0, GLOW / max(1, max(colour)), GLOW_SUM / max(1, sum(colour)))
        out[side + "RgbColor"] = "#%02X%02X%02X" % tuple(int(c * dim) for c in colour)
        out[side + "RgbDuration"] = round(min(FADE[1], max(FADE[0], float(wish["seconds"]))), 2)
    return out


def news(channel, now, before):
    """What to send to get the robot from one state to the next: only what changed."""
    out = {}
    if channel == "rgb":
        for side in ("left", "right"):
            if now[side + "RgbColor"] != before.get(side + "RgbColor"):
                out.update({side + "RgbColor": now[side + "RgbColor"], side + "RgbDuration": now[side + "RgbDuration"]})
        return out
    for part, fields in now.items():
        old = before.get(part, {})
        if channel == "motion":
            if fields["angle"] != old.get("angle"):
                out[part] = fields
            continue
        changed = {k: v for k, v in fields.items() if v != old.get(k)}
        if "x" in changed or "y" in changed:
            changed.update(x=fields["x"], y=fields["y"])      # the robot ignores one without the other
        if changed:
            out[part] = changed
    return out


def packets(data, room):
    """A message as the robot wants it: in one piece if it fits, else in numbered pieces with a ten-byte header."""
    if len(data) > BIGGEST:
        raise ValueError("message too long for the robot")
    if len(data) <= room:
        return [data]
    size = room - 10
    if size < 1:
        raise ValueError("Bluetooth packets are too small")
    parts = [data[i:i + size] for i in range(0, len(data), size)]
    return [b"\xAA\x55\xC3\x01" + struct.pack(">HHH", i, len(parts), len(data)) + part for i, part in enumerate(parts)]


# ---------------------------------------------------------------- the robot on stage
class Stage:
    """A robot whose Dance app is open. After it leaves, every call quietly does nothing and alive is False."""

    def __init__(self):
        neutral = FACES["neutral"]
        self.want = {
            "motion": {"yaw": 0, "pitch": HOME_PITCH, "yaw_speed": 200, "pitch_speed": 200},
            "avatar": {part: dict(fields) for part, fields in neutral.items()},
            "rgb": {"left": "off", "right": "off", "seconds": 0.5},
        }
        self.sent = {channel: {} for channel in CHANNELS}
        self.mood, self.busy = "neutral", 0                    # busy: how many shows or voices are using the robot now
        self.gone, self.closed = asyncio.Event(), False
        self._wake = {channel: asyncio.Event() for channel in CHANNELS}
        self._writing, self._pumps = set(), {}

    @property
    def alive(self):
        return not self.closed and not self.gone.is_set()

    @property
    def yaw(self):
        return self.want["motion"]["yaw"]

    @property
    def pitch(self):
        return self.want["motion"]["pitch"]

    # ---------------------------------------------------------------- what you can ask for
    async def head(self, yaw=None, pitch=None, speed=None):
        """Turn the head. Degrees: yaw -45..45 (plus = your left), pitch 5..45 (plus = up). Speed 0..700, 250 is natural."""
        wish = self.want["motion"]
        speed = 250 if not _number(speed) else speed
        if _number(yaw):
            wish.update(yaw=float(yaw), yaw_speed=speed)
        if _number(pitch):
            wish.update(pitch=float(pitch), pitch_speed=speed)
        self._changed("motion")

    async def face(self, left=None, right=None, mouth=None):
        """Change parts of the face: dicts with x, y (-100..100), rotation (0..3600), weight (0 shut..100 open), size (-100..100)."""
        for part, fields in (("leftEye", left), ("rightEye", right), ("mouth", mouth)):
            for key, value in (fields or {}).items():
                if key in self.want["avatar"][part] and _number(value):
                    self.want["avatar"][part][key] = value
        self._changed("avatar")

    async def feel(self, name):
        """Put on a face by name. Returns the name it used, or None if it does not know that one."""
        name = face_name(name)
        if name:
            self.mood = name
            self.want["avatar"] = {part: dict(fields) for part, fields in FACES[name].items()}
            self._changed("avatar")
        return name

    async def look(self, x=0, y=0):
        """Move only the eyes. x plus = your right, y plus = down, -100..100."""
        await self.face({"x": x, "y": y}, {"x": x, "y": y})

    async def mouth(self, level=None):
        """Open the mouth, 0..100. Without a number it goes back to how the current face has it."""
        await self.face(mouth={"weight": FACES[self.mood]["mouth"]["weight"] if level is None else level})

    async def blink(self, seconds=0.13):
        mood = self.mood
        await self.face({"weight": 6}, {"weight": 6})
        try:
            await asyncio.sleep(seconds)
        finally:
            if self.mood == mood:                              # nobody changed the face in the meantime
                face = FACES[mood]
                await self.face({"weight": face["leftEye"]["weight"]}, {"weight": face["rightEye"]["weight"]})

    async def lights(self, left, right=None, seconds=0.3):
        """Fade the lights to a colour, or to one colour on each side."""
        right = left if right is None else right
        wish = self.want["rgb"]
        wish.update(left=wish["left"] if rgb(left) is None else left, right=wish["right"] if rgb(right) is None else right)
        wish["seconds"] = seconds if _number(seconds) else 0.3
        self._changed("rgb")

    async def home(self, asleep=False):
        """Calm down: straight ahead, mouth closed, lights off. Sent in full, in case an earlier message got lost."""
        await self.feel("asleep" if asleep else "neutral")
        await self.head(0, SLEEP_PITCH if asleep else HOME_PITCH, 180)
        await self.lights("off", seconds=0.6)
        self.sent = {channel: {} for channel in CHANNELS}
        await self.flush(0.6)

    async def flush(self, seconds=1.0):
        """Wait until the newest wishes are on their way to the robot, but not longer than this."""
        loop = asyncio.get_running_loop()
        end = loop.time() + seconds
        while self.alive and loop.time() < end and (self._writing or any(w.is_set() for w in self._wake.values())):
            await asyncio.sleep(0.02)

    async def close(self):
        """Leave the robot calm and hang up."""
        if self.closed:
            return
        if self.alive:
            await self.home()
        self.closed = True
        for pump in self._pumps.values():
            pump.cancel()
        await asyncio.gather(*self._pumps.values(), return_exceptions=True)
        await self._hang_up()
        self.gone.set()

    # ---------------------------------------------------------------- one sender per channel, newest wish wins
    def _changed(self, channel):
        if not self.alive:
            return
        self._wake[channel].set()
        if channel not in self._pumps:
            self._pumps[channel] = asyncio.ensure_future(self._pump(channel))

    async def _pump(self, channel):
        loop, free = asyncio.get_running_loop(), 0.0
        while self.alive:
            await self._wake[channel].wait()
            if loop.time() < free:
                await asyncio.sleep(free - loop.time())
            if not self.alive:
                return
            self._wake[channel].clear()
            now = safe(channel, self.want[channel])
            message = news(channel, now, self.sent[channel])
            if not message:
                continue
            text = json.dumps(message, separators=(",", ":"))
            if not self.sent[channel]:
                text = text.ljust(WIDE)
            self.sent[channel], free = now, loop.time() + 1 / RATE[channel]
            self._writing.add(channel)
            try:
                await self._send(channel, text)
            except Exception as problem:                       # link lost, or a write that nobody answered
                self._lost(problem)
                return
            finally:
                self._writing.discard(channel)

    def _lost(self, problem=None):
        if not self.gone.is_set():
            log.debug("link to the robot ended: %s", problem)
            self.gone.set()
            for wake in self._wake.values():                   # let the senders notice it
                wake.set()

    async def _send(self, channel, text):
        raise NotImplementedError

    async def _hang_up(self):
        pass


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


class FakeStage(Stage):
    """The same limits and pacing without a robot. log is a list of (time, channel, json text). delay = a slow link."""

    def __init__(self, delay=0.0):
        super().__init__()
        self.delay, self.log = delay, []

    async def _send(self, channel, text):
        self.log.append((asyncio.get_running_loop().time(), channel, text))
        if self.delay:
            await asyncio.sleep(self.delay)

    def vanish(self):
        """Pretend that somebody closed the Dance app."""
        self._lost("the test took the robot away")


# ---------------------------------------------------------------- the real robot, over Bluetooth
class BleStage(Stage):
    ANSWER = 4.0                                               # seconds to wait for the robot's "got it"

    def __init__(self, client, points):
        super().__init__()
        self.client, self.points = client, points

    @property
    def room(self):
        """How many bytes fit in one Bluetooth packet right now."""
        return max(20, min(int(self.client.mtu_size) - 3, 500))

    async def _send(self, channel, text):
        for packet in packets(text.encode(), self.room):
            await asyncio.wait_for(self.client.write_gatt_char(self.points[channel], packet, response=True), self.ANSWER)

    async def _hang_up(self):
        try:
            await asyncio.wait_for(self.client.disconnect(), 5)
        except Exception as problem:
            log.debug("hanging up: %s", problem)


class Radio:
    """This Mac's Bluetooth. The first use makes macOS ask for permission, once."""

    PERMISSION = 60                                            # seconds to wait for somebody to answer macOS's question

    def __init__(self):
        self.scanner = None

    async def look(self, seconds):
        """Listen for a robot whose Dance app is open. Returns it as soon as it is heard, else None."""
        from bleak import BleakScanner
        heard = asyncio.get_running_loop().create_future()

        def on_device(device, advert):
            uuids = [u.lower() for u in advert.service_uuids]
            if SERVICE in uuids and SETUP not in uuids and not self.heard.done():
                self.heard.set_result(device)

        self.heard = heard
        if self.scanner is None:
            self.scanner = BleakScanner(on_device, service_uuids=[SERVICE])
        try:
            await asyncio.wait_for(self.scanner.start(), self.PERMISSION)
        except Exception as problem:
            if explain(problem)[0] == "denied":
                self.scanner = None                            # next time macOS looks again whether it is allowed now
            raise
        try:
            return await asyncio.wait_for(asyncio.shield(heard), seconds)
        except asyncio.TimeoutError:
            return None
        finally:
            heard.cancel()
            await self.scanner.stop()

    async def connect(self, device):
        """A Stage, or None if this is not a robot in its Dance app."""
        from bleak import BleakClient
        stage = None
        client = BleakClient(device, disconnected_callback=lambda _: stage and stage._lost("disconnected"), timeout=10)
        await client.connect()
        found = {s.uuid.lower(): s for s in client.services}
        points = {name: found[SERVICE].get_characteristic(uuid) for name, uuid in CHANNELS.items()} if SERVICE in found else {}
        if SETUP in found or not points or not all(points.values()):
            await client.disconnect()
            return None
        stage = BleStage(client, points)
        return stage


def explain(problem):
    """(short key, a sentence for people, seconds to rest) for something that went wrong with Bluetooth."""
    reason = getattr(getattr(problem, "reason", None), "name", "")
    if reason.startswith("DENIED"):
        return "denied", "macOS does not let this program use Bluetooth. Allow it in System Settings, Privacy & Security, Bluetooth. If that is not enough, start this program again.", 60
    if reason == "POWERED_OFF":
        return "off", "Bluetooth is off on this Mac. The robot's shows need it.", 20
    if isinstance(problem, asyncio.TimeoutError):
        return "waiting", "Bluetooth did not answer yet. If the Mac shows a question about Bluetooth, click Allow.", 5
    return "trouble", "Bluetooth trouble, trying again: %s" % (str(problem) or type(problem).__name__)[:120], 10


async def find(timeout=10, radio=None):
    """Look for the robot once. Returns a Stage, or None (the log says why if Bluetooth itself is the problem)."""
    radio = radio or Radio()
    try:
        device = await radio.look(timeout)
        return await radio.connect(device) if device else None
    except Exception as problem:
        log.warning(explain(problem)[1])
        return None


SCAN, REST = 3.0, 5.0                                          # seconds: a short listen, then a pause


async def watch(on_stage, stop, radio=None):
    """Until stop is set: wait for the Dance app, connect, run on_stage(stage), and start over when the robot leaves.

    on_stage runs once per visit. If it returns early the robot stays connected and calm until it leaves."""
    radio, said = radio or Radio(), None

    def say(level, key, text):
        nonlocal said
        if key != said:                                        # one line when something changes, not one per try
            said = key
            log.log(level, text)

    while not stop.is_set():
        rest = REST
        try:
            device = await radio.look(SCAN)
            if said != "left":
                say(logging.INFO, "looking", "Bluetooth is ready. Waiting for the robot's Dance app.")
            stage = await radio.connect(device) if device else None
            if stage:
                say(logging.INFO, "here", "The robot is on stage.")
                await _visit(stage, on_stage, stop)
                say(logging.INFO, "left", "The robot left the stage. Waiting for its Dance app.")
                rest = 1.0
        except Exception as problem:
            key, text, rest = explain(problem)
            say(logging.WARNING, key, text)
        try:
            await asyncio.wait_for(stop.wait(), rest)
        except asyncio.TimeoutError:
            pass


async def _visit(stage, on_stage, stop):
    work = asyncio.ensure_future(on_stage(stage))
    ends = [asyncio.ensure_future(stage.gone.wait()), asyncio.ensure_future(stop.wait())]
    try:
        await asyncio.wait([work, *ends], return_when=asyncio.FIRST_COMPLETED)
        if work.done() and not work.cancelled() and work.exception():
            log.error("The show code failed: %r", work.exception(), exc_info=work.exception())
        if stage.alive and not stop.is_set():                  # finished early: keep the robot until it leaves
            await asyncio.wait(ends, return_when=asyncio.FIRST_COMPLETED)
        if not work.done():
            await asyncio.wait([work], timeout=0 if stop.is_set() else 1.5)
    finally:
        for task in (work, *ends):
            task.cancel()
        await asyncio.gather(work, *ends, return_exceptions=True)
        await stage.close()


# ---------------------------------------------------------------- a check for people: does the real robot do as it is told?
async def check():
    clock = asyncio.get_running_loop().time
    print("Looking for the robot (30 seconds). Its DANCE app must be open. If the Mac asks about Bluetooth, click Allow.")
    stage = await find(30)
    if not stage:
        return print("Not found.") or 1
    print("Connected. One packet holds %d bytes." % stage.room)
    try:
        await stage.home()
        times = []
        for i in range(21):
            start = clock()
            await stage._send("avatar", '{"mouth":{"weight":%d}}' % (40 * (i % 2)))
            times.append((clock() - start) * 1000)
            await asyncio.sleep(0.06)
        print("The robot answers in %.0f ms (slowest %.0f ms)." % (sorted(times)[10], max(times)))

        async def step(text, seconds=3.0):
            print("  " + text)
            await stage.flush()
            await asyncio.sleep(seconds)
        await stage.lights("red", "off")
        await step("LEFT light red. Which side is it, seen from the front?")
        await stage.lights("off", "blue")
        await step("RIGHT light blue.")
        await stage.lights("off")
        await stage.head(35, None, 250)
        await step("Head +35: it should turn to YOUR left.", 2.5)
        await stage.head(-35, None, 250)
        await step("Head -35: to YOUR right.", 2.5)
        await stage.head(0, 45, 250)
        await step("Head up.", 2)
        await stage.head(0, 5, 250)
        await step("Head down.", 2)
        await stage.head(0, HOME_PITCH, 250)
        for name in FACES:
            await stage.feel(name)
            await step("Face: " + name, 1.6)
        for _ in range(8):
            await stage.head(20 if stage.yaw <= 0 else -20, None, 600)
            await asyncio.sleep(0.25)
        await step("A fast wiggle, four moves a second. Did it keep up without stopping?", 0.5)
    finally:
        await stage.close()
    print("Done.")
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    sys.stdout.reconfigure(line_buffering=True)
    if sys.argv[1:] == ["check"]:
        sys.exit(asyncio.run(check()))
    print(__doc__)
