"""eyes.py - what Boop sees, and what he makes of it

  his camera ── a small gray picture, a few times a second ──> remote.py ──> Eyes.piece() ──> app/eyes: Apple's Vision, on this Mac
        ^                                                                                              │  a few numbers: a face is here, a hand is there
        └── {"t": "sees", "yaw": 12, "pitch": 18, "next": 400, ...}: look there, and look again then <─┘

  eyes = Eyes(store, send)      send(message) goes to Boop himself
  eyes.let(True)                he may look. Until somebody has said so his camera rests, and a picture that comes anyway is thrown away unseen
  eyes.piece(raw)               a part of a picture came over the line
  await eyes.look("color")      one good look for a question: color, or draw. -> what he saw, or None: he can't see right now
  eyes.listeners                told what happens: ("came", {...}), ("left", None), ("sign", name), ("smile", None)
  await eyes.rehearse(60)       a minute with a drawn person instead of his camera (practice.py). -> what it cost

What is kept: that he may look, how far a picture moves when he turns by a degree, and in which direction somebody usually sits. No picture is ever saved, and none leaves this home. As soon as
Vision has answered, the picture is gone from the memory, too.
Directions are in degrees as his neck counts them: right (as you see him) and up are more.

Two helpers, because one is light and one is heavy. Faces need 70 to 110 MB of this Mac, so that one may stay. Hands need 500 to 700 MB: that one only lives while a hand may say something,
and not at all while this Mac is short of memory. Measured on 2026-12-30: 10 to 26 ms of a processor for a face, 5 to 11 to find no hand, 20 to 50 for one or two of them.

What other people learned about such robots decided how he behaves (docs/eyes.md): people love to be noticed, and nothing else that a camera can do comes near that. So he looks at somebody for some
seconds, looks away and comes back; he says hello once when they return, and not again and again; he never takes a picture that nobody asked for; and nobody can watch the room through him."""
import asyncio
import collections
import colorsys
import ctypes
import json
import logging
import math
import os
import re
import struct
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
HELPER = HERE / "app" / "eyes"
log = logging.getLogger("eyes")

WIDE, SHARP, FULL, COLOR, TALL = range(5)                    # how he looks: all of it, small | a window of it, sharp | all of it, large | the same with colors | a window for a face that is near
W, H = 320, 240                                              # what the camera has. WIDE makes one point out of four, SHARP takes a window of 160 x 120 out of it, and TALL one of 120 x 160
SIZES = {WIDE: (160, 120), SHARP: (160, 120), FULL: (W, H), COLOR: (W, H), TALL: (120, 160)}
HEAD = struct.Struct("<BBHHHIhhHHHBB")                       # in front of each part: mark, how, number, width, height, where this part begins, yaw and pitch of his head (tenths of a degree),
MARK = 0x45                                                  # the corner of the window, how old (ms), how bright (0-255), how much has changed since the last one he sent (0-255)
SCALE = (3.2, 3.2)                                           # so many points of a WIDE picture is one degree of his head, sideways and up. A guess, until he has turned it and knows:
                                                             # M5Stack says of the same camera in another device that it sees 57.6 degrees from corner to corner, and that is 47 x 36
NEXT = {"moves": 150, "still": 600, "nobody": 1000, "hands": 100}         # milliseconds until he should look again
MOUTH = 75                                                     # so many points wide a face has to be, or he does not look at its mouth: 80 to 90 cm. From farther away only a laugh is large enough
GONE, LONG_AGO = 6.0, 8 * 60                                 # seconds without a face: they left | and whoever comes then is greeted


# ---------------------------------------------------------------- may he open his eyes?
OPENS = re.compile("|".join((                                # what somebody says who wants him to look
    r"\b(?:open|use|turn|switch|start|wake)\b.*\b(?:eyes?|camera)\b", r"\bopen (?:up )?your (?:\w+ )?ice\b", r"\beyes? (?:open|on|up)\b", r"\bcamera on\b",               # the cloud sometimes writes "ice"
    r"\b(?:look|watch) (?:at )?(?:me|us)\b", r"\blook at (?:her|him|them|everybody|everyone)\b", r"\b(?:look at|watch) (?:this|that)$", r"\blook (?:here|around|over (?:here|there))\b",
    r"\b(?:start|you (?:may|can)) (?:look|watch)(?:ing)?\b", r"\bsee (?:me|us|her|him|them|anything|anyone|anybody|somebody|someone)\b", r"\bsee (?:this|that|it)$", r"\byou (?:\w+ )?see(?: here)?$")))
YES = re.compile(r"^(?:(?:um|uh|oh|well|hey|boop|so|and) )*(?:yes|yeah|yep|yup|sure|ok|okay|of course|absolutely|certainly|definitely|do it|go ahead|go for it|please do)\b|\b(?:you (?:may|can)|go ahead|open)\b")
NO = re.compile(r"\b(?:don't|dont|do not|never|not|no|nope|off|closed?|shut|stop)\b")
ABOUT = re.compile(r"\b(?:eyes?|look|looking|see|watch|peek|camera)\b")


def asked(talk, now):
    """Has somebody just asked him to look? talk: what was heard and said, as nerve.py keeps it. The cloud's word is not enough to open his eyes, because it makes mistakes.
    A yes counts only when he had asked about his eyes right before. In doubt he asks once more: that costs one sentence, and a picture that nobody wanted costs their trust."""
    lines = []
    for at, kind, text in talk:
        if now - at < 90 and kind in ("heard", "said"):
            low = " ".join(re.sub(r"[^\w' ]+", " ", text.lower().replace("\u2019", "'").replace("-", " ")).split())
            low = re.sub(r"\bwhy (?:not|don't you)\b", "yes", low)
            lines.append((kind, re.sub(r"(?: (?:please|now|again|then|boop|buddy|stack ?chan|thanks|thank you|ok|okay))+$", "", low)))
    heard = [i for i, (kind, _) in enumerate(lines) if kind == "heard"]
    if not heard or NO.search(lines[heard[-1]][1]):
        return False
    text, before = lines[heard[-1]][1], lines[heard[-2] + 1 if len(heard) > 1 else 0:heard[-1]]
    return bool(OPENS.search(text) or YES.search(text) and ABOUT.search(" ".join(t for _, t in before)))


# ---------------------------------------------------------------- the helper programs
def tight():
    """Is this Mac short of memory? Then there is no room for guests."""
    try:
        level, size = ctypes.c_int(1), ctypes.c_size_t(4)
        return ctypes.CDLL(None).sysctlbyname(b"kern.memorystatus_vm_pressure_level", ctypes.byref(level), ctypes.byref(size), None, ctypes.c_size_t(0)) == 0 and level.value > 1
    except (OSError, AttributeError):
        return False


class Helper:
    """app/eyes. It starts with the first question, and ends when nobody has asked for so many seconds. When it fails again and again, he leaves it alone for longer and longer, up to a minute."""
    def __init__(self, rest, command=None):
        self.rest, self.command = rest, command or [str(HELPER)]
        self.process, self.busy, self.asked, self.goes, self.questions, self.ms = None, asyncio.Lock(), 0.0, None, 0, collections.deque(maxlen=60)
        self.fails, self.again, self.closed = 0, 0.0, 0      # so many times in a row; not before that time; and so many times somebody has closed it

    @property
    def warm(self):
        return bool(self.process and self.process.returncode is None and self.ms)

    async def ask(self, raw, w, h, want, color=False, patience=20.0):
        """-> its answer, or {} when there is none. The first one takes a second or two: it loads what it needs."""
        async with self.busy:
            self.asked, closed = time.monotonic(), self.closed
            if self.asked < self.again:
                return {}
            try:
                if not self.process or self.process.returncode is not None:
                    self.process = await asyncio.create_subprocess_exec(*self.command, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL, limit=1 << 20)
                    if closed != self.closed:                # meanwhile somebody has said: close your eyes
                        self.close()
                        return {}
                    self.ms.clear()
                    self.goes = asyncio.ensure_future(self._goes(self.process))
                self.questions += 1
                q = {"n": self.questions, "w": w, "h": h, "color": color, "want": list(want), "bytes": len(raw)}
                self.process.stdin.write((json.dumps(q) + "\n").encode() + bytes(raw))
                await self.process.stdin.drain()
                out, a = self.process.stdout, {"n": 0}
                async with asyncio.timeout(patience):
                    while a.get("n", self.questions) < self.questions:                       # somebody has given up on an older question: its answer comes first
                        a = json.loads(await out.readline() or "{}")
                if a.get("n") != self.questions or a.get("failed"):
                    raise ValueError("no answer, or Apple's Vision could not look")
                self.ms.append(float(a.get("ms", 0)))
                self.fails = 0
                return a
            except (OSError, ValueError, asyncio.TimeoutError) as e:
                if closed == self.closed:                    # nobody wanted it to end
                    self.fails += 1
                    self.again = time.monotonic() + min(60, 2 ** self.fails)
                    log.warning("the eyes' helper gave no answer (%s), %d times in a row", type(e).__name__, self.fails)
                self.close()
                return {}

    async def _goes(self, process):
        while process.returncode is None and time.monotonic() - self.asked < self.rest:
            await asyncio.sleep(min(5, self.rest))
        if process is self.process and not self.busy.locked():
            self.close()

    def close(self):
        p, self.process, self.closed = self.process, None, self.closed + 1
        if p and p.returncode is None:
            try:
                p.stdin.close()                              # it ends by itself then
                asyncio.get_running_loop().call_later(3, lambda: p.returncode is None and p.kill())
            except (OSError, RuntimeError):
                p.kill()


# ---------------------------------------------------------------- hands
def _far(a, b):
    return math.hypot((a[0] - b[0]) * 4 / 3, a[1] - b[1])   # a picture is wider than high


def _bend(a, b, c):
    """The angle at b, in degrees: 180 is straight."""
    u, v = ((a[0] - b[0]) * 4 / 3, a[1] - b[1]), ((c[0] - b[0]) * 4 / 3, c[1] - b[1])
    n = math.hypot(*u) * math.hypot(*v)
    return math.degrees(math.acos(max(-1.0, min(1.0, (u[0] * v[0] + u[1] * v[1]) / n)))) if n else 0.0


def _size(h):
    return max(_far(h[0], h[9]), 1.5 * _far(h[5], h[17]))    # the palm: from the wrist to the middle finger, or as wide as it is


def _finger(h, i, size):
    """Finger 1 to 4 (index to little): "straight", "folded", or "" for something in between. In between is most of what hands do all day, and it says nothing."""
    wrist, root, joint, tip = h[0], h[1 + 4 * i], h[2 + 4 * i], h[4 + 4 * i]
    bend = _bend(root, joint, tip)
    if bend >= 140 and _far(wrist, tip) >= 1.18 * _far(wrist, joint) and _far(root, tip) >= size * (0.44 if i == 4 else 0.55):
        return "straight"
    if _far(wrist, root) >= 0.6 * size:
        return "folded" if _far(wrist, tip) <= 1.1 * _far(wrist, root) else ""
    return "folded" if bend <= 70 and _far(root, tip) <= 0.6 * size else ""              # the arm points at him


def sign(h):
    """What a hand says: palm, flat (a palm with closed fingers), up, down, victory, rock, or "" for anything else. h: 21 of [x, y, how sure], the wrist first, then four for each finger from its root to its tip.
    The limits were tried with 3000 computed hands for each sign, turned and shaken: none was ever taken for another one. A fist is not in here, because a hand that holds a cup looks the same."""
    if h[0][2] < 0.3 or sum(p[2] >= 0.3 for p in h) < 18:
        return ""
    size, wrist = _size(h), h[0]
    is_ = [_finger(h, i, size) for i in range(1, 5)]
    tips = [h[4 + 4 * i] for i in range(1, 5)]
    def up(*which):                                          # above the wrist, by as much as the palm is high
        return all(wrist[1] - tips[i][1] >= size for i in which)
    if is_ == ["straight"] * 4:
        flat = _far(wrist, h[9]) / max(1e-6, 1.5 * _far(h[5], h[17]))                     # neither its edge, nor pointing at him
        wide = _far(tips[0], tips[3]) / size
        return "" if not 0.7 <= flat <= 1.6 or not up(0, 1, 2, 3) else "palm" if wide >= 0.8 else "flat" if wide >= 0.45 else ""
    if is_ == ["folded"] * 4:                                # and the thumb?
        others, thumb, root = [p[1] for p in h[5:]] + [wrist[1]], h[4], h[2]
        dx, dy = abs(thumb[0] - root[0]) * 4 / 3, root[1] - thumb[1]
        if _bend(h[2], h[3], h[4]) < 135 or math.degrees(math.atan2(dx, abs(dy))) > 35:
            return ""
        return "up" if min(others) - thumb[1] >= 0.3 * size and dy > 0 else "down" if thumb[1] - max(others) >= 0.3 * size and dy < 0 else ""
    if is_ == ["straight", "straight", "folded", "folded"]:
        return "victory" if _far(tips[0], tips[1]) >= 0.4 * size and up(0, 1) else ""
    if is_ == ["straight", "folded", "folded", "straight"]:
        return "rock" if up(0, 3) else ""
    return ""


def heart(a, b):
    """Two hands make a heart: the tips of the thumbs touch at the bottom, the tips of the index fingers at the top."""
    size = max(_far(a[0], a[9]), _far(b[0], b[9]))
    thumbs, tips = _far(a[4], b[4]), _far(a[8], b[8])
    return size > 0.05 and thumbs < size * 0.6 and tips < size * 0.6 and (a[4][1] + b[4][1]) - (a[8][1] + b[8][1]) > size * 0.5 and min(p[2] for h in (a, b) for p in (h[4], h[8])) > 0.3


class Hands:
    """A sign is believed when three of four looks say the same. An open hand that stands still is a palm, one that goes back and forth waves. Then he waits until the hand is gone."""
    REST = 3.0                                               # seconds from one sign to the next

    def __init__(self):
        self.seen, self.told, self.held = collections.deque(maxlen=8), -99.0, -99.0
        self.what, self.there, self.came, self.empty = "", -99.0, -99.0, True                # the last sign; when a hand was there; since when it has been there; and whether he has looked in vain since

    def saw(self, now, hands, faces=(), least=0.08):
        """hands: lists of 21 points. faces: (x, y, w, h) of the faces, because a hand at a face does not talk to him. least: a palm smaller than that is only guessed. -> a new sign, or "" """
        name, x, size, is_open = "", 0.0, 0.1, False
        if hands:
            if now - self.there > (1 if self.empty else 5):                                 # 5: nobody has looked for so long
                self.came = now
            self.there = now
        self.empty = not hands
        if len(hands) == 2 and heart(*hands):
            name = "heart"
        for h in hands:
            if name:
                break
            size, x = _size(h), h[9][0]
            if size < least or any(self._touches(h, f) for f in faces):
                continue
            name = sign(h)
            is_open = sum(_finger(h, i, size) == "straight" for i in range(1, 5)) >= 3 and h[9][1] < h[0][1]
        self.seen.append((now, name, x, size, is_open))
        waves = self._waves(now)
        if name or waves:
            quiet, self.held = now - self.held > 1.0, now    # it has to be gone for a second before it can say something new
            if not quiet and self.told > self.began:
                return ""
            if quiet:
                self.began = now
        if now - self.told < self.REST:
            return ""
        last = [s for s in self.seen if now - s[0] < 2.6][-4:]
        if waves:
            found = "wave"
        else:
            say = [("palm" if s[1] == "flat" else s[1]) for s in last]
            found = name and say[-1] if name and say.count(say[-1]) >= 3 else ""
            if found == "palm":
                still = [s for s in last if s[1] in ("palm", "flat")]
                if (max(s[2] for s in still) - min(s[2] for s in still)) * 4 / 3 > 0.4 * size or (len(still) < 4 and name == "flat"):
                    found = ""
        if found == self.what and self.came < self.told:     # it was there all the time, and he only could not read it for a moment. A palm that stops an alarm must not stop the music, too
            return ""
        if found:
            self.told, self.what = now, found
        return found

    began = -99.0

    @staticmethod
    def _touches(h, f):
        x, y, w, high = f
        if abs(h[9][0] - x - w / 2) < w * 0.65 and abs(h[9][1] - y - high / 2) < high * 0.65:
            return True
        return any(x < h[i][0] < x + w and y < h[i][1] < y + high for i in (4, 8, 12, 16, 20))

    def _waves(self, now):
        s = [s for s in self.seen if now - s[0] < 2.2 and s[4]]
        if len(s) < 4 or s[-1][0] != now:
            return False
        size, steps = s[-1][3], [(b[2] - a[2]) * 4 / 3 for a, b in zip(s, s[1:])]
        way = sum(map(abs, steps))
        turns = sum(a * b < 0 and min(abs(a), abs(b)) >= 0.15 * size for a, b in zip(steps, steps[1:]))
        return way >= (1.2 + 0.06 * len(s)) * size and abs(sum(steps)) <= way / 2 and turns >= 2


# ---------------------------------------------------------------- faces
def grin(points):
    """How much a mouth smiles: so far its corners lie above its middle, as a part of the distance of the eyes. None: can't tell, or it is wide open. points: of the lips and around the eyes.
    With the real helper a mouth at rest has about -0.01, and a smile +0.07 from 70 cm away. Its width says much less: a smile adds 5 % there, and two looks at the same face differ by as much.
    The upper lip counts three times as much as the lower one, or everybody who talks would smile."""
    lips, left, right = points.get("lips") or [], points.get("left") or [], points.get("right") or []
    if len(lips) < 6 or not left or not right:
        return None
    a, b = ([sum(p[0] for p in r) / len(r), sum(p[1] for p in r) / len(r)] for r in (left, right))
    apart = _far(a, b)
    if apart < 0.02:
        return None
    dx, dy = (b[0] - a[0]) * 4 / 3 / apart, (b[1] - a[1]) / apart                          # along the eyes, however the head leans
    along = [p[0] * 4 / 3 * dx + p[1] * dy for p in lips]
    across = [p[1] * dx - p[0] * 4 / 3 * dy for p in lips]                                 # grows downwards
    wide, middle = max(along) - min(along), (max(along) + min(along)) / 2
    inner = [c for c, q in zip(across, along) if abs(q - middle) < wide / 4]
    mean = sum(inner) / max(1, len(inner))
    up, low = [c for c in inner if c <= mean], [c for c in inner if c > mean]
    if not up or not low or max(across) - min(across) >= wide:
        return None
    corners = (across[along.index(min(along))] + across[along.index(max(along))]) / 2
    return (0.75 * sum(up) / len(up) + 0.25 * sum(low) / len(low) - corners) / apart


class Smile:
    """Everybody's mouth is different, so he compares it with what it usually is. A smile lifts its corners, but so does a head that nods, by 0.045 for 15 degrees. So less than STEP does not count: he would rather miss a smile
    than make one up. Whose corners lie high from the first look on smiles already."""
    ENOUGH, HIGH, STEP = 8, 0.03, 0.055                      # after so many looks he knows a mouth | corners at rest are not higher than that | so much higher than usual they are in a smile

    def __init__(self):
        self.all, self.last, self.on, self.since, self.free = collections.deque(maxlen=240), collections.deque(maxlen=4), False, 0.0, False

    @property
    def maybe(self):
        """It looks like one, but he has not seen enough of it."""
        return not self.on and bool(self.last) and self.last[-1] == 1

    @property
    def new(self):
        """He does not know yet what this mouth usually is."""
        return len(self.all) < self.ENOUGH

    def saw(self, points, now=0.0):
        """-> True when a smile has just begun."""
        g = grin(points)
        if g is None:
            return False
        usual, step = self.HIGH, self.STEP
        if not self.new:
            s = sorted(self.all)
            usual = s[len(s) // 2] if self.free else min(s[len(s) // 2], self.HIGH)
            step = min(0.09, max(step, 1.25 * (s[int(len(s) * 0.84)] - s[int(len(s) * 0.16)])))          # a mouth that is always busy has to do more
        like = 0 if self.new and self.free else 1 if g - usual >= step else -1 if g - usual <= 0.02 else 0
        self.last.append(like)
        if not self.on and like != 1:                        # a smile does not count for what is usual
            self.all.append(g)
        if not self.on and self.last.count(1) >= 3:
            self.on, self.since = True, now
            return True
        if self.on and self.last.count(-1) >= 3:
            self.on = False
        if self.on and now - self.since > 20:                # nobody smiles that long. This is how the face is
            self.on, self.free = False, True
            self.all.clear(), self.last.clear()
        return False


class Person:
    """Somebody he sees."""
    def __init__(self, now):
        self.since = self.last = now
        self.yaw = self.pitch = self.size = 0.0              # where they are. size: how much of the height of all that he sees their face takes
        self.facing = True                                   # they look at him
        self.missed, self.lost = None, False                 # since when he looks for them in vain. lost: he has turned meanwhile and does not know how far, so the next face is them
        self.times, self.smile, self.greets = 0, Smile(), 0  # greets: they were away for so many seconds, and he says hello as soon as he is sure

    @property
    def new(self):
        """He does not know their mouth yet. So he looks quickly, for ten seconds at most, or their first smile would be over before he does."""
        return self.times < 24 and self.smile.new


# ---------------------------------------------------------------- how a picture moves when he turns his head
def moved(a, b, w, h):
    """How far picture b has moved against picture a, in points (right and down are more), and how sure that is (0 to 1). Both are gray bytes."""
    import numpy as np
    window = np.outer(np.hanning(h), np.hanning(w))
    fa, fb = (np.fft.rfft2((np.frombuffer(p, np.uint8).reshape(h, w).astype(np.float32) - 128) * window) for p in (a, b))
    cross = np.conj(fa) * fb
    c = np.fft.irfft2(cross / (np.abs(cross) + 1e-3 * np.abs(cross).max() + 1e-9), s=(h, w))
    y, x = divmod(int(np.argmax(c)), w)
    top = float(c[y, x])
    c[np.ix_([(y + i) % h for i in range(-3, 4)], [(x + i) % w for i in range(-3, 4)])] = 0
    return (x - w if x > w // 2 else x), (y - h if y > h // 2 else y), max(0.0, 1 - float(c.max()) / top) if top > 0 else 0.0


class Picture:
    def __init__(self, now, how, number, w, h, yaw, pitch, x0, y0, age, light, change):
        self.how, self.number, self.w, self.h, self.yaw, self.pitch, self.x0, self.y0 = how, number, w, h, yaw / 10, pitch / 10, x0, y0
        self.light, self.change, self.at, self.begun = light, change, now - age / 1000, now
        self.raw, self.have = bytearray(w * h * (2 if how == COLOR else 1)), 0

    def shows(self, x, y):
        """Is that place in here? In a window he only sees a part."""
        return self.x0 + 12 < x * W < self.x0 + self.share[0] * W - 12 and self.y0 + 10 < y * H < self.y0 + self.share[1] * H - 10

    def whole(self, x, y):
        """A place in this picture -> the same place in all that he sees, 0 to 1."""
        return ((self.x0 + x * self.w) / W, (self.y0 + y * self.h) / H) if self.how in (SHARP, TALL) else (x, y)

    @property
    def share(self):
        """How much of all that he sees is in this picture, from side to side and from top to bottom."""
        return (self.w / W, self.h / H) if self.how in (SHARP, TALL) else (1.0, 1.0)

    @property
    def fine(self):
        """So many points of this picture would be all that he sees, from top to bottom."""
        return H / 2 if self.how == WIDE else H


class Eyes:
    def __init__(self, store, send=None, light=None, heavy=None, clock=time.monotonic):
        self.store, self.send, self.clock = store, send or (lambda m: None), clock
        self.show = lambda m: False                          # the same for the robot alone, and it says whether he is there: a drawing of somebody is for nobody else
        silent = bool(os.environ.get("ROBOT_SILENT")) and not light
        self.light, self.heavy = light or Helper(180), heavy or Helper(100)
        self.missing = silent or (not light and not HELPER.exists())
        self.able = True                                     # his own program has eyes. An older one says nothing about them in its report (remote.py)
        self.listeners, self.people, self.hands = [], [], Hands()
        self.part = self.last = self.before = None           # the picture that is just coming; of the last one only when it was and how bright; and while he still learns how they move, the one before
        self.wish, self.practice, self.watching = None, None, False
        self.seen_at = self.left_at = -1e9                   # when he saw a face for the last time; when the last one had gone
        self.turning = []                                    # where he has to look to find out how his pictures move
        self.looks, self.found, self.jobs = 0, 0, set()
        self.stop_wanted = lambda: False                     # does something ring, or does he talk? Then an open hand says stop, and he looks for it as often as he can
        self.talks = lambda: False                           # somebody talks with him: then his voice needs the line
        self.lively = lambda: False                          # somebody talks with him, or music is on: a hand may say something, too
        self.felt, self.ways = None, collections.deque(maxlen=600)                          # what his chip says about his looks; how long pictures were on their way, in ms
        self.came_at = self.smiled_at = -1e9
        self.kept = None                                     # the seat as it stands on the disk

    @property
    def book(self):
        return self.store.doc("eyes", {"may": False})

    @property
    def may(self):
        return bool(self.book.get("may"))

    @property
    def on(self):
        return (self.may or bool(self.practice)) and not self.missing

    @property
    def scale(self):
        s = [self.practice["scale"]] * 2 if self.practice else self.book.get("scale")
        return tuple(s) if isinstance(s, list) and len(s) == 2 else SCALE

    @property
    def seat(self):
        """Where people usually are, as he sees it."""
        s = self.book.get("seat")
        return [round(s[0], 1), round(s[1], 1)] if isinstance(s, list) and len(s) == 2 else [0, 6]

    @property
    def knows(self):
        """Has he turned his head often enough to know how his pictures move?"""
        return bool(self.book.get("scale") or self.practice)

    @property
    def sees(self):
        """Pictures come right now."""
        return bool(self.last) and self.clock() - self.last[0] < 12

    # ---------------------------------------------------------------- he may look, or not
    def let(self, may):
        """Somebody says that he may look, or that he may not."""
        if may != self.may:
            self.book["may"] = bool(may)
            self.store.save("eyes")
            log.info("he may %slook", "" if may else "not ")
        if not may:
            self.forget()
            self.light.close(), self.heavy.close()
        self.tell()

    def tell(self):
        """The rules for Boop himself. He gets them with every new line, and he forgets them with the line: without this Mac he never looks."""
        self.send(self.rules())

    def rules(self):
        return {"t": "eyes", "on": int(self.on), "bars": int(bool(self.practice)), "all": int(bool(self.practice))}

    def on_the_line(self, there):
        """Boop is there, or he has gone. Then nobody knows what happens in front of him."""
        self.watching = there
        if not there:
            self.forget()

    def forget(self):
        self.people, self.part, self.last, self.before, self.turning = [], None, None, None, []
        self.hands = Hands()
        if self.wish and not self.wish[1].done():
            self.wish[1].set_result(None)

    def _say(self, what, more=None):
        for tell in self.listeners:
            try:
                tell(what, more)
            except Exception:
                log.exception("somebody did not like what he saw")

    # ---------------------------------------------------------------- a picture comes in
    def piece(self, raw):
        """A part of a picture. The last part starts the look at it."""
        if len(raw) < HEAD.size:
            return
        mark, how, number, w, h, at, *rest = HEAD.unpack_from(raw)
        size = w * h * (2 if how == COLOR else 1)
        body = memoryview(raw)[HEAD.size:]
        if mark != MARK or SIZES.get(how) != (w, h) or at + len(body) > size:
            return
        if not self.on:                                      # nobody has allowed that. He is told once more
            return self.tell() if at == 0 else None
        if at == 0:
            self.part = Picture(self.clock(), how, number, w, h, *rest)
        p = self.part
        if not p or p.number != number or p.have != at or len(p.raw) != size:
            self.part = None                                 # something got lost: the next picture is soon there
            return
        p.raw[at:at + len(body)] = body
        p.have += len(body)
        if p.have == size:
            self.part = None
            self.ways.append((self.clock() - p.begun) * 1000)
            job = asyncio.ensure_future(self._take(p))
            self.jobs.add(job)
            job.add_done_callback(self.jobs.discard)

    async def _take(self, p):
        try:
            self.looks += 1
            if self.practice:
                if not painted(p):                           # his camera has to paint its test picture now. Whatever this is, nobody looks at it
                    if self.clock() - self.practice["from"] < 2:
                        return self._next(100)               # it was on its way already
                    log.warning("that was no test picture, so the practice ends")
                    self.practice = None
                    return self.tell()
                p.raw = await asyncio.to_thread(self.practice["draw"], p)
                if not self.practice:
                    return
            if self.wish and self.wish[0] == p.how and not self.wish[1].done():
                self.wish[1].set_result(p)
                self.last = p.at, p.light
                return self._next(NEXT["still"])
            if p.how == COLOR:                               # nobody waits for that one any more
                return self._next(NEXT["still"])
            await self._watch(p)
        except Exception:
            log.exception("a look went wrong")
            self._next(2000)

    def _where(self, p, x, y):
        """A place in picture p -> its direction."""
        kx, ky = self.scale
        return p.yaw + (0.5 - x) * 160 / kx, p.pitch + (0.5 - y) * 120 / ky

    def _place(self, p, q):
        """Somebody's direction -> his place in a picture, with the head as it was for picture p."""
        kx, ky = self.scale
        return 0.5 - (q.yaw - p.yaw) * kx / 160, 0.5 - (q.pitch - p.pitch) * ky / 120

    def _part(self, p, main, hands):
        """How he looks next: at everything, or only around that person and twice as sharp. Both cost the same. Every fifth look is for all the rest."""
        maybe = main is not None and main.smile.maybe
        if not p or not main or main.missed or self.turning:                    # whom he has just lost may be anywhere
            how = WIDE
        elif main.size >= 0.4:                               # nearer than 70 cm a face hardly fits into any window, and too small in the small picture to see it smile. So every other look is a large one, which costs four times as much. Never in a talk
            how = FULL if (maybe or self.looks % 2 == 0) and not hands and not self.talks() else WIDE
        elif self.looks % 5 == 0 and not maybe:
            how = WIDE
        elif main.size < 0.34:
            how = SHARP
        else:
            how = WIDE if hands else TALL                    # somebody who is near holds his hand outside of any window
        if how == WIDE:
            return [WIDE, 0, 0]
        (x, y), (w, h) = self._place(p, main), SIZES[how]
        return [how, int(max(0, min(W - w, x * W - w / 2))) & ~1, int(max(0, min(H - h, y * H - h * (0.4 if how == SHARP else 0.5))))]

    def _next(self, ms, p=None, hands=False):
        """The answer to a picture: when he should look again, and how. Without one he waits for some seconds."""
        main = self.people[0] if self.people else None
        want = self._part(p, main, hands)
        if self.wish and not self.wish[1].done():
            want, ms = [self.wish[0], 0, 0], 0
        m = {"t": "sees", "n": len(self.people), "next": int(ms), "want": want}
        if self.turning:
            m.update(yaw=self.turning[0][0], pitch=self.turning[0][1], n=max(1, m["n"]), next=250)
        elif main and self.knows:
            m.update(yaw=round(main.yaw, 1), pitch=round(main.pitch, 1), near=round(main.size, 2))
        elif not main and self.knows and self.clock() - max(self.left_at, self.seen_at) > 10:       # they went out by the door. He does not stare at the door for ever: he turns to where people usually are
            m.update(yaw=self.seat[0], pitch=self.seat[1])
        self.send(m)

    async def _watch(self, p):
        if self.light.busy.locked():                         # it is still busy with a drawing, or it hangs: this picture would be old when its turn comes
            return self._next(NEXT["still"])
        now = self.clock()
        smile = bool(self.people) and self.people[0].size * p.fine >= MOUTH                 # in a smaller face nobody has to look for the mouth
        a = await self.light.ask(p.raw, p.w, p.h, ["faces", "smile"] if smile else ["faces"])
        if not self.on or "faces" not in a:
            return self._next(max(2000, (getattr(self.light, "again", 0) - time.monotonic()) * 1000))
        before = [(q.yaw, q.pitch) for q in self.people[:1]]
        if self.turning or not self.knows:
            self._learn(p)
        else:
            self.before = None
        if self.turning:                                     # he only wants to know how his pictures move, and nobody gets lost meanwhile
            for q in self.people:
                q.last, q.lost = now, True
        else:
            self._people(p, a["faces"], now)
        self.last = p.at, p.light
        main = self.people[0] if self.people else None
        far = abs(main.yaw - before[0][0]) + abs(main.pitch - before[0][1]) > 3 if main and before else bool(main)
        # Hands are the expensive part, so he only looks for them when they may say something: something can be stopped, somebody talks with him, or they have just come. And only when something moves
        near = main is not None and main.size > 0.13
        only = near and (now - self.hands_at < 4 and now - self.hands_from < 8 or p.change > 10 and self.stop_wanted())             # a hand that says nothing for so long holds a cup, or a chin
        hands = only or near and p.change > 10 and main.facing and (self.lively() or now - self.came_at < 120)              # whoever looks somewhere else does not talk to him with a hand
        maybe = bool(main and main.smile.maybe)              # he looks twice more before he believes a smile
        new = main is not None and main.new and main.size * H >= MOUTH
        self._next(NEXT["nobody"] if not main else NEXT["hands"] if only and self.heavy.warm else NEXT["moves"] if far or maybe or new else NEXT["still"], p, only or hands and self.looks % 2 and not maybe)              # one for the hands, one for the face
        if hands and p.how != TALL and not self.heavy.busy.locked():
            await self._hands(p, now, [(*p.whole(f["x"], f["y"]), f["w"] * p.share[0], f["h"] * p.share[1]) for f in a["faces"]])

    hands_at = hands_from = pressed_at = -1e9                # when a hand was there for the last time; since when it may want something; when this Mac was asked how much room it has
    short = said = False                                     # this Mac has no room; the hand said something in the last look

    async def _hands(self, p, now, faces):
        if now - self.pressed_at > 30:
            self.pressed_at, self.short = now, tight()
        if self.short:
            return self.heavy.close()
        a = await self.heavy.ask(p.raw, p.w, p.h, ["hands"])
        found = [[[*p.whole(x, y), sure] for x, y, sure in h["points"]] for h in a.get("hands", [])]
        name = self.hands.saw(now, found, faces, 17 / p.fine)                               # a palm of less than 17 points: its fingers would be guessed
        says = bool(self.hands.seen[-1][1])
        if says and not self.said or found and now - self.hands_at > 4:                     # it begins to say something, or it has just come
            self.hands_from = now
        self.said, self.hands_at = says, now if found else self.hands_at
        if name and self.on:
            self.send({"t": "sign", "name": name})
            self._say("sign", name)

    # ---------------------------------------------------------------- who is there
    def _people(self, p, faces, now):
        """Which face belongs to whom, who came, who left, and whom he looks at: people[0]. By their directions, because their places in the picture change with every turn of his head."""
        if self.people and now - max(q.last for q in self.people) > 60:                     # he has slept, or it was dark. Who left meanwhile, and who came? So whoever is there now has just come
            for q in list(self.people):
                self._leaves(q)
        for f in faces:
            if p.how in (SHARP, TALL) and self.people and f["h"] * p.share[1] < 0.75 * self.people[0].size and (min(f["x"], f["y"]) < 0.02 or max(f["x"] + f["w"], f["y"] + f["h"]) > 0.98):
                continue                                     # half a face at the edge of a window, because his head has turned meanwhile. It says neither where they are nor how large they are
            x, y = p.whole(f["x"] + f["w"] / 2, f["y"] + f["h"] / 2)
            size = f["h"] * p.share[1]
            if size < 0.05:
                continue
            yaw, pitch = self._where(p, x, y)
            far = lambda q: -1 if q.lost else abs(q.yaw - yaw) + abs(q.pitch - pitch)
            one = min((q for q in self.people if q.last < now), key=far, default=None)
            if one is None or far(one) > 12 + (now - one.last) * 8:
                one = Person(now)
                self.people.append(one)
                self._new(one, now)
            one.last, one.missed, one.lost, one.times = now, None, False, one.times + 1
            one.size, one.facing = size if one.times == 1 else one.size * 0.6 + size * 0.4, max(abs(f.get("yaw", 0)), abs(f.get("pitch", 0))) <= 28
            one.yaw, one.pitch = max(-60.0, min(60.0, yaw)), max(-10.0, min(60.0, pitch))
            if one.greets and one.times == 3:                # seen three times: that is no curtain
                self.came_at, away, one.greets = now, one.greets, 0
                self.send({"t": "sign", "name": "hello"})
                self._say("came", {"away": away})
            if one.facing and f.get("points") and f["w"] * p.w >= MOUTH and one.smile.saw({k: [p.whole(*xy) for xy in v] for k, v in f["points"].items()}, now) and one is self.people[0] and now - self.smiled_at > 60:
                self.smiled_at = now                         # back at most once a minute: more would be a machine
                self.send({"t": "sign", "name": "smile"})
                self._say("smile")
        for q in [q for q in self.people if q.last < now]:
            if p.shows(*self._place(p, q)) or q.lost:
                q.missed = q.missed or now
            if now - (q.missed or now) < (GONE if q.times > 2 else 1.5) and now - q.last < 60:      # he turned away, or a hand is before the face: that is not gone yet. And nobody knows about somebody he can't see from here
                continue
            self._leaves(q)
        # he stays with one person, unless somebody else is much nearer
        if len(self.people) > 1:
            best = max(self.people, key=lambda q: q.size * (1.4 if q is self.people[0] else 1))
            self.people.remove(best)
            self.people.insert(0, best)
        if self.people:
            self.found += 1
            q = self.people[0]
            if q.times > 2:
                self.seen_at = now
                if self.knows and not self.practice and q.size > 0.12 and now - q.since > 20:       # whoever only walks by does not sit there
                    s = self.book.get("seat") or [q.yaw, q.pitch]
                    self.kept = self.kept or self.book.get("seat")
                    self.book["seat"] = s = [round(a + max(-0.08, min(0.08, b - a)), 2) for a, b in zip(s, (q.yaw, q.pitch))]            # small steps: so the way to the door counts for nearly nothing
                    if not self.kept or max(abs(a - b) for a, b in zip(s, self.kept)) > 3:                    # seldom: otherwise the time of the file would tell when somebody was here
                        self.kept = s
                        self.store.save("eyes")

    def _leaves(self, q):
        self.people.remove(q)
        if q.times > 2 and not self.people:
            self.left_at = q.last
            self._say("left")

    def _new(self, one, now):
        away = now - max(self.left_at, self.seen_at)
        one.greets = away if len(self.people) == 1 and away > LONG_AGO else 0
        if not self.knows and not self.turning and not self.practice:
            self._find_out()

    # ---------------------------------------------------------------- his head turns, and the picture moves: so he learns which way is which, and how wide he sees
    def _find_out(self):
        """The first time with open eyes: he looks around once, on purpose."""
        self.turning = [[a, b, 0] for a, b in ((10, 8), (0, 0), (-10, 8), (0, 16), (10, 8), (0, 0))]                       # far enough, so that his neck does not take it for a trifle, and near enough, so that both pictures show the same things

    def _learn(self, p):
        if p.how != WIDE:
            return
        if self.turning and abs(self.turning[0][0] - p.yaw) < 4.5 and abs(self.turning[0][1] - p.pitch) < 4.5:
            self.turning.pop(0)
        elif self.turning:
            self.turning[0][2] += 1
            if self.turning[0][2] > 40:                      # his head does not go there. Another time, then
                self.turning = []
        b, self.before = self.before, p
        if not b:
            return
        dyaw, dpitch = p.yaw - b.yaw, p.pitch - b.pitch
        if max(abs(dyaw), abs(dpitch)) < 5 or p.at - b.at > 6:
            return
        x, y, sure = moved(b.raw, p.raw, p.w, p.h)
        samples = self.book.setdefault("turns", [])
        if sure < 0.25:
            return
        samples.append([round(dyaw, 1), round(dpitch, 1), x, y])
        del samples[:-24]
        scale = []
        for i in (0, 1):
            pairs = [(s[i], s[i + 2]) for s in samples if abs(s[i]) >= 5]
            ks = sorted(m / d for d, m in pairs)
            k = ks[len(ks) // 2] if ks else 0
            if len(ks) < (3 if i == 0 else 2) or not 1 < abs(k) < 6 or sum(abs(v - k) < 0.35 * abs(k) for v in ks) < 0.7 * len(ks):
                break
            scale.append(round(k, 2))
        if len(scale) == 2:
            self.book["scale"], self.before = scale, None
            self.book.pop("turns", None)
            log.info("now he knows how his pictures move: %s points for a degree", scale)
        self.store.save("eyes")

    # ---------------------------------------------------------------- in words
    def far(self, q):
        """About how many meters somebody is away: the frame that Vision puts around a face is about 19 cm high."""
        return 0.19 / math.tan(math.radians(max(2.0, q.size * 120 / abs(self.scale[1]))))

    def who(self):
        """Who is there, for the AI: only what he really sees."""
        if not self.sees:
            return "No picture comes from your camera right now, so you see nothing."
        if not self.people:
            return "It is too dark for you to see anybody." if self.last[1] < 18 else "You see nobody right now."
        q, n = self.people[0], len(self.people)
        away = self.far(q)
        return "You see %s. %s about %s away%s." % ("one person" if n == 1 else "%d people" % n, "They are" if n == 1 else "The nearest one is", "%d centimeters" % (round(away * 10) * 10) if away < 1.2 else "%.1f meters" % away,
                                                    " and look at you" if q.facing and n == 1 else "")

    # ---------------------------------------------------------------- a rehearsal
    async def rehearse(self, seconds=60.0):
        """A while with a drawn person, to see on the real robot how he moves and what it costs. His camera paints its test card meanwhile, so nothing of this home is in any picture. -> what it cost"""
        import practice
        if self.practice or not self.watching or self.missing:
            return None
        walk, began, told = practice.Walk(), self.clock(), []
        note = lambda what, more: told.append("%s at %d s" % (more if what == "sign" else what, self.clock() - began))
        looks, asked = self.looks, self.light.questions + self.heavy.questions
        self.forget(), self.ways.clear()
        before, self.seen_at, self.left_at = (self.seen_at, self.left_at), -1e9, -1e9
        self.practice = {"from": began, "scale": practice.scale(160), "draw": lambda p: practice.seen(p, walk.at(p.at - began))}
        self.listeners.append(note)
        self.tell()
        try:
            while self.practice and self.watching and self.clock() - began < seconds:
                await asyncio.sleep(0.2)
            stopped = not self.practice
        finally:
            self.listeners.remove(note)
            self.practice = None
            self.forget()
            self.seen_at, self.left_at = before
            self.tell()
        ways, ms = sorted(self.ways), sorted(self.light.ms)
        middle = lambda v: round(v[len(v) // 2], 1) if v else None
        return {"seconds": round(self.clock() - began), "stopped": stopped, "looks": self.looks - looks, "questions": self.light.questions + self.heavy.questions - asked, "way_ms": middle(ways), "way_worst_ms": round(ways[-1], 1) if ways else None,
                "mac_ms": middle(ms), "saw": told}

    # ---------------------------------------------------------------- one good look for a question
    async def look(self, want, patience=0):
        """want: color, or draw (a face with all its points, and the outline of the person: portrait.py). -> what he saw with the picture in "picture", or None: he can't see right now.
        The answer has to be there after 9 seconds (powers.py), and the first drawing of the day needs 3 of them. A picture comes in less than one, or not at all: in the dark, or while he dances."""
        if not self.on or not self.watching or self.practice:
            return None
        if self.wish and not self.wish[1].done():
            self.wish[1].set_result(None)
        how = COLOR if want == "color" else FULL
        mine = self.wish = (how, asyncio.get_running_loop().create_future())
        self.send({"t": "sees", "n": len(self.people), "next": 0, "want": [how, 0, 0]})
        try:
            p = await asyncio.wait_for(asyncio.shield(mine[1]), patience or (5 if self.sees else 3))
        except asyncio.TimeoutError:
            p = None
        finally:
            if self.wish is mine:                            # somebody else may have asked meanwhile
                self.wish = None
        if not p:
            return None
        if want == "color":
            return {"picture": p, "color": color(p)}
        a = await self.light.ask(p.raw, p.w, p.h, ["faces", "face", "body"])
        self.light.close()                                   # drawing needs more room than looking, and it does not give it back by itself
        return dict(a, picture=p, mirrored=self.scale[0] < 0) if a else None


def painted(p):
    """Is this the test picture of the camera? It is a card with blocks, lines and ramps of gray, so many of its rows change from left to right and are still the same as the one above, to a third of a
    step of gray. In a real picture that never happens: the noise alone is more than that."""
    import numpy as np
    v = np.frombuffer(bytes(p.raw), np.uint8).reshape(p.h, -1).astype(np.float32)
    return float(((np.abs(v[1:] - v[:-1]).mean(axis=1) < 0.3) & (v[1:].std(axis=1) > 5)).mean()) > 0.3


def color_name(rgb):
    """(200, 40, 30) -> red. In words that people use."""
    h, s, v = colorsys.rgb_to_hsv(*(c / 255 for c in rgb))
    h *= 360
    if v < 0.16:
        return "black"
    if s < 0.13:
        return "white" if v > 0.8 else "light gray" if v > 0.6 else "gray" if v > 0.35 else "dark gray"
    if h < 16 or h >= 345:
        name = "pink" if s < 0.5 and v > 0.65 else "red"
    elif h < 42:
        name = "brown" if v < 0.55 else "beige" if s < 0.42 else "orange"
    elif h < 68:
        name = "olive green" if v < 0.45 else "beige" if s < 0.3 else "yellow"
    else:
        name = next(n for upto, n in ((165, "green"), (195, "turquoise"), (250, "blue"), (290, "purple"), (360, "pink")) if h < upto)
    if name in ("red", "green", "turquoise", "blue", "purple"):
        return "dark " + name if v < 0.4 else "light " + name if s < 0.42 and v > 0.6 else name
    return name


def color(p, part=0.3):
    """The color in the middle of a picture with colors: (red, green, blue). What is most often there counts, so a finger at the edge does not matter."""
    import numpy as np
    v = np.frombuffer(bytes(p.raw), np.uint8).reshape(p.h, p.w // 2, 4).astype(np.float32)                         # U Y V Y
    h, w = v.shape[:2]
    v = v[int(h * (0.5 - part / 2)):int(h * (0.5 + part / 2)), int(w * (0.5 - part / 2)):int(w * (0.5 + part / 2))].reshape(-1, 4)
    y, u, t = np.median((v[:, 1] + v[:, 3]) / 2), np.median(v[:, 0]) - 128, np.median(v[:, 2]) - 128
    return tuple(int(max(0, min(255, c))) for c in (y + 1.402 * t, y - 0.344 * u - 0.714 * t, y + 1.772 * u))


# ---------------------------------------------------------------- for people at the Mac: robot eyes
async def ask(words):
    """The running brain has his eyes. So this asks it, over the same line as the phone page."""
    from websockets.asyncio.client import connect
    from remote import PORT, key_of
    from store import Store
    wish = {"open": {"open": True}, "close": {"open": False}, "practice": {"practice": float(words[1]) if len(words) > 1 else 60}}.get(words[0] if words else "")
    async with connect("ws://127.0.0.1:%d/live" % PORT, max_size=None, compression=None) as line:
        await line.send(json.dumps({"key": key_of(Store().folder), "role": "phone"}))
        while (m := json.loads(await line.recv())).get("type") != "state":
            pass
        if not wish:
            return print("His eyes are %s." % ("not there: app/eyes is missing (robot again builds it)" if not m["eyes"]["works"] else "open" if m["eyes"]["may"] else "closed. To open them: robot eyes open, the switch on the phone page, or say it to him"))
        await line.send(json.dumps(dict(wish, do="eyes")))
        while (m := json.loads(await line.recv())).get("type") not in ("note", "practice"):
            pass
    if m["type"] == "note":
        return print(m["text"])
    if m["stopped"]:
        print("He stopped: what came was not the test picture of his camera, so nobody has looked at it.")
    print("%d seconds with a drawn person: %d looks, %.1f a second." % (m["seconds"], m["looks"], m["looks"] / max(1, m["seconds"])))
    print("A picture is on its way for %s ms, at the most %s. This Mac needs %s ms for it." % (m["way_ms"], m["way_worst_ms"], m["mac_ms"]))
    print("What he saw: %s." % (", ".join(m["saw"]) or "nobody"))
    if m["chip"]:
        print("His chip, in the last minute: %d looks, %d sent, %d failed, the slowest picture took %d ms. Strips of a picture that he read too late: %d, and the slowest one took him %d microseconds." % tuple(m["chip"]))


if __name__ == "__main__":
    import sys
    try:
        asyncio.run(ask(sys.argv[1:]))
    except (OSError, ValueError) as e:
        print("The brain does not answer (%s). Is it running? robot status" % type(e).__name__)
