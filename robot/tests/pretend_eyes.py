"""A pretend pair of eyes for the tests: Sight stands in for app/eyes, Robot for Boop with his camera and his neck, hand() makes the points of a hand. No camera and no real picture."""
import asyncio, math, tempfile
import numpy as np
from pretend import store
import eyes, practice


class Sight:
    """In the place of app/eyes: it knows where the people of the practice picture are, so it says what Apple's Vision would say, only at once. missing: every n-th look finds nobody, as in real life."""
    def __init__(self):
        self.robot, self.asked, self.missing, self.hand, self.warm, self.busy, self.grin = None, [], 0, None, True, asyncio.Lock(), None
        self.sees = 0.045                                    # a face smaller than this part of the picture is not found
        self.questions, self.ms = 0, []                      # as the real one counts them

    async def ask(self, raw, w, h, want, color=False, patience=0):
        self.asked.append(tuple(want)), self.ms.append(1.0)
        self.questions += 1
        a, r = {"n": 1, "ms": 1.0}, self.robot
        if "faces" in want:
            a["faces"] = []
            for p in r.people if not self.missing or len(self.asked) % self.missing else []:
                x, y, high = practice.place(p, r.shot, 320, 240)
                if r.mirrored:
                    x = 320 - x
                (w_, h_), (x0, y0) = ((w, h), r.window) if r.how in (eyes.SHARP, eyes.TALL) else ((320, 240), (0, 0))
                x, y, wide, high = (x - x0) / w_, (y - y0) / h_, high * 0.83 / w_, high * 0.83 / h_            # Vision's box is a square, and smaller than a face: 88 points for one of 106. Measured with the real helper
                if 0.02 < x < 0.98 and 0.05 < y < 0.95 and high * h > 20 and wide < 0.95:                       # a face that is cut off at its sides is not found: at 1.05 only 4 of 10, at 1.15 nearly none
                    f = {"x": x - wide / 2, "y": y - high / 2, "w": wide, "h": high, "sure": 0.8, "roll": p.roll, "yaw": 0, "pitch": 0}
                    shown = min(1, x + wide / 2) - max(0, x - wide / 2)
                    if shown < 0.7 * wide:                   # the edge goes through the face: then the real one takes what is left for a small face that looks away
                        f.update(x=max(0, x - wide / 2), w=shown, h=high * shown / wide, yaw=38)
                    if "smile" in want:
                        f["points"] = mouth(x, y, wide, high, p.smile, p.talk, p.nod)
                    a["faces"].append(f)
        if "hands" in want:
            a["hands"] = [{"points": h_, "sure": 0.9} for h_ in ([self.hand] if self.hand else [])]
        return a

    def close(self):
        self.asked.append("closed")


def mouth(x, y, wide, high, smile, talk=0.0, nod=0.0):
    """The points of a mouth, as the real helper gives them for a drawn face at 70 cm. The eyes are 0.4 of the box apart, and all the numbers here are parts of that distance."""
    half, up, low = 0.42 + 0.02 * smile - 0.05 * talk, 0.07 * smile - 0.09 - 0.05 * talk + 0.003 * nod, 0.22 + 0.13 * smile + 0.14 * talk + 0.003 * nod           # how wide, and how far the lips are below the corners
    lips = [[x + 0.4 * wide * half * a, y + high * (0.28 + 0.4 * b)] for a, b in ((-1, 0), (-0.4, up), (0, up), (0.4, up), (1, 0), (0.4, low), (0, low), (-0.4, low))]
    return {"lips": lips, "left": [[x - wide * 0.2, y - high * 0.06]], "right": [[x + wide * 0.2, y - high * 0.06]]}


def card(how, window=(0, 0)):
    """The test picture of his camera, as the real one paints it: two rows of blocks, and three ramps of gray below. A window only shows a part of it."""
    y, x = np.mgrid[0:240, 0:320]
    ramp, block = (x / 320) ** 0.6, x // 64
    v = np.select([y < 36, y < 100, y < 164, y < 228], [np.array([120, 168, 112, 192, 128])[block], np.array([12, 255, 228, 128, 192])[block], 240 * ramp, 108 * ramp], 160 * ramp).astype(np.uint8)
    (w, h), (x0, y0) = eyes.SIZES[how], window
    return (v[y0:y0 + h, x0:x0 + w] if how in (eyes.SHARP, eyes.TALL) else v[::2, ::2] if how == eyes.WIDE else v).tobytes()


class Robot:
    """Boop's end: he takes a picture when he should, sends it in pieces, and turns his head to where the brain tells him, 12 degrees a second."""
    def __init__(self, sight, people=lambda t: [], mirrored=False, real=False):
        self.t, self.yaw, self.pitch, self.mirrored, self.real = 1000.0, 0.0, 0.0, mirrored, real
        self.who, self.people, self.sight, sight.robot = people, [], sight, self
        self.said, self.number, self.how, self.window, self.shot, self.next, self.on = [], 0, eyes.WIDE, (0, 0), (0, 0), 0, False
        self.goal, self.change, self.began, self.gap, self.bars, self.broken = None, 30, self.t, 0.12, False, False
        self.eyes = eyes.Eyes(store.Store(tempfile.mkdtemp(prefix="robot-test-")), self.hears, light=sight, heavy=sight, clock=lambda: self.t)
        self.eyes.watching = True

    def hears(self, m):
        self.said.append((round(self.t - self.began, 2), m))
        if m["t"] == "eyes":
            self.on, self.bars, self.next = bool(m["on"]), bool(m["bars"]), self.t
        if m["t"] == "sees":
            (self.how, *self.window), self.next = m["want"], self.t + m["next"] / 1000
            self.goal = (m["yaw"], m["pitch"]) if "yaw" in m else self.goal if m["n"] else None         # nobody there: he stays where he is

    def signs(self):
        return [m["name"] for _, m in self.said if m["t"] == "sign"]

    async def look(self):
        self.people, self.shot = self.who(self.t - self.began), (self.yaw, self.pitch)
        w, h = eyes.SIZES[self.how]
        raw = practice.picture(w, h, self.people, self.shot, seed=self.number) if self.real else bytes(w * h)
        if self.real and self.mirrored:
            raw = b"".join(raw[i:i + w][::-1] for i in range(0, w * h, w))
        if self.bars:                                        # the test picture that his camera paints itself. broken: a camera that shows the room all the same
            raw = practice.picture(w, h, self.people, self.shot, seed=self.number) if self.broken else card(self.how, self.window)
        if self.how == eyes.COLOR:
            raw = bytes((90, 120, 200, 120)) * (w * h // 2)
        self.number = (self.number + 1) % 65536
        for at in range(0, len(raw), 7680):
            self.eyes.piece(eyes.HEAD.pack(eyes.MARK, self.how, self.number, w, h, at, round(self.yaw * 10), round(self.pitch * 10), *(self.window if self.how in (eyes.SHARP, eyes.TALL) else (0, 0)), 0, 100, self.change)
                            + raw[at:at + 7680])
        self.next = self.t + 4
        await asyncio.gather(*self.eyes.jobs)

    async def lives(self, seconds):
        end = self.t + seconds
        while self.t < end:
            self.t += 0.05
            if self.goal:                                    # the head goes after the eyes, but not for a trifle
                for name, want in zip(("yaw", "pitch"), self.goal):
                    d = want - getattr(self, name)
                    if abs(d) > (0.3 if self.moves else 4):
                        setattr(self, name, getattr(self, name) + max(-0.6, min(0.6, d)))
                self.moves = max(abs(self.goal[0] - self.yaw), abs(self.goal[1] - self.pitch)) > 0.3 and (self.moves or max(abs(self.goal[0] - self.yaw), abs(self.goal[1] - self.pitch)) > 4)
            if self.on and self.t >= self.next and not (self.goal and self.moves):
                self.t += self.gap                           # a picture, and the way to the Mac and back
                await self.look()

    moves = False


def hand(shape, x=0.6, y=0.5, size=0.2):
    """21 points of a made-up hand. shape: which fingers are stretched ("TIMRL"), and where it points: up, side or down."""
    fingers, way = shape.split("-")
    turn = {"up": 0, "side": math.pi / 2, "down": math.pi}[way]
    def at(a, b):                                            # a: to the side, b: up, in hands
        a, b = a * math.cos(turn) + b * math.sin(turn), b * math.cos(turn) - a * math.sin(turn)
        return [x + a * size * 3 / 4, y - b * size, 0.9]
    points = [at(0, 0)]
    thumb = "T" in fingers
    if fingers == "T":                                       # a thumb alone: the hand lies, the thumb stands
        points += [at(0.25, 0.25), at(0.3, 0.55), at(0.3, 0.85), at(0.3, 1.15)]
        for i in range(4):
            root = at(0.75, 0.2 - 0.17 * i)
            points += [root, at(1.0, 0.2 - 0.17 * i), at(0.85, 0.12 - 0.17 * i), at(0.65, 0.1 - 0.17 * i)]
        points[9] = at(1.0, 0.03)
        return points
    points += [at(-0.25, 0.25), at(-0.45, 0.5), at(-0.65, 0.7), at(-0.85, 0.85)] if thumb else [at(-0.2, 0.25), at(-0.28, 0.5), at(-0.1, 0.65), at(0.05, 0.62)]
    spread = {"IM": 0.2, "TIMRL": 0.09, "IMRL": 0.09}.get(fingers, 0)
    for i, name in enumerate("IMRL"):
        a = -0.3 + 0.2 * i
        lean = (i - 1.5) * spread
        if name in fingers:
            points += [at(a, 1), at(a + lean, 1.45), at(a + 1.6 * lean, 1.7), at(a + 2.2 * lean, 1.95)]
        else:
            points += [at(a, 1), at(a, 1.25), at(a * 0.9, 1.0), at(a * 0.8, 0.75)]
    return points
