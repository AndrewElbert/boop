"""practice.py - a person made of numbers. So his eyes can be tried without looking at anybody, and without a picture of this home.

    picture(160, 120, [Person(yaw=10, pitch=5, near=0.8)], look=(0, 0))      gray bytes, as his camera would see it with its head turned to look=(yaw, pitch)
    seen(part, people)                                                       the same for a picture he has just sent, also when it is only a window (eyes.py)
    Walk()                                                                   somebody who comes, sits down, moves about, smiles and leaves again. at(seconds) -> the people

Directions are in degrees as his neck counts them: right (as you see him) and up are more. near: meters. WIDE: so many degrees his camera sees from side to side. Nobody has measured that on this robot:
M5Stack's word for the same camera in another device makes it 47, somebody who built one of these robots says 66. So the tests try both."""
import math

import numpy as np

WIDE = 47.0
FACE = 0.23                                                                     # meters from the chin to the top of the forehead


class Person:
    def __init__(self, yaw=0.0, pitch=0.0, near=0.8, roll=0.0, smile=0.0, skin=196, hair=44, talk=0.0, nod=0.0):
        """talk: how far the mouth is open, 0 to 1. nod: how far the chin goes to the chest, in degrees"""
        self.yaw, self.pitch, self.near, self.roll, self.smile, self.skin, self.hair, self.talk, self.nod = yaw, pitch, near, roll, smile, skin, hair, talk, nod

    def __eq__(self, other):
        return isinstance(other, Person) and self.__dict__ == other.__dict__


def scale(w):
    """How many points of the picture are one degree of his head, in the middle."""
    return w / 2 / math.tan(math.radians(WIDE / 2)) * math.pi / 180


def place(person, look, w, h):
    """Where in the picture the middle of this face is, and how high the face is there: all in points."""
    k = w / 2 / math.tan(math.radians(WIDE / 2))
    x = w / 2 - k * math.tan(math.radians(max(-80, min(80, person.yaw - look[0]))))              # whoever stands to the right, as you see him, is on his left. So that is the left side of what he sees
    y = h / 2 - k * math.tan(math.radians(max(-80, min(80, person.pitch - look[1]))))
    return x, y, FACE / person.near * k


def _room(w, h, look, light):
    """A wall with a shelf. It moves in the picture when he turns his head."""
    k = w / 2 / math.tan(math.radians(WIDE / 2))
    x = (np.arange(w) - w / 2) / k * 57.3 - look[0]
    y = (np.arange(h) - h / 2) / k * 57.3 - look[1]
    v = 128 - 0.35 * x[None, :] - 0.3 * y[:, None]
    things = 60 + (np.floor(x / 4.4).astype(int) * 37 % 90)
    shelf = (y < -14) & (y > -19)
    v[shelf] = np.where(np.floor(x / 4.4).astype(int) % 3 != 0, things, v[shelf])
    v[(y >= -14) & (y < -13)] = 70
    v[(y > 9) & (y < 21)] += np.where(np.abs(x - 24) < 5, -52, np.where(np.abs(x + 27) < 7, 38, 0))                # a door and a poster lower down
    return v * light


def _soft(v, s):
    """A little out of focus, as every camera is."""
    if s < 0.3:
        return v
    n = int(3 * s + 1)
    k = np.exp(-np.arange(-n, n + 1) ** 2 / (2 * s * s)).astype(np.float32)
    k /= k.sum()
    for axis in (0, 1):
        pad = np.pad(v, [(n, n), (0, 0)] if axis == 0 else [(0, 0), (n, n)], "edge")
        v = sum(k[i] * (pad[i:i + v.shape[0]] if axis == 0 else pad[:, i:i + v.shape[1]]) for i in range(2 * n + 1))
    return v


def _depth(a, b):
    """How far a point of the face stands out. A head is round, and its nose and its lips are in front."""
    return 0.75 * np.sqrt(np.clip(1 - (a / 0.80) ** 2 - (b / 1.08) ** 2, 0, 1)) + 0.20 * np.exp(-((a / 0.12) ** 2 + ((b - 0.24) / 0.16) ** 2)) + 0.07 * np.exp(-((a / 0.22) ** 2 + ((b - 0.585) / 0.13) ** 2))


def _face(v, a, b, p, light):
    """Draws a person into v. a, b: where each point is in the face, 1 is half its height. Apple's Vision recognizes it from a fifth to nine tenths of the height of a picture."""
    seen = b
    for _ in range(12 if p.nod else 0):                                                                               # which point of the face is seen here when the head nods
        b = 0.5 * b + 0.5 * (seen - (_depth(a, b) - 0.75) * math.sin(math.radians(p.nod))) / math.cos(math.radians(p.nod))
    def spot(x, y, rx, ry):
        return np.exp(-((x / rx) ** 2 + (y / ry) ** 2))
    v = np.where((a / 2.1) ** 2 + ((b - 2.5) / 1.35) ** 2 < 1, (78 - 8 * a) * light, v)                               # shoulders
    v = np.where((b > 0.6) & (np.abs(a) < 0.42 + 0.1 * np.clip(b - 0.9, 0, 1)) & (b < 1.45), (p.skin - 52 - 14 * a) * light, v)
    v = np.where(((a / 0.86) ** 2 + ((b + 0.28) / 0.98) ** 2 < 1) & (b < 0.35), (p.hair + 14 * spot(a + 0.3, b + 0.9, 0.4, 0.3)) * light, v)
    v = np.where(((np.abs(a) - 0.76) / 0.10) ** 2 + ((b - 0.02) / 0.2) ** 2 < 1, (p.skin - 38) * light, v)               # ears
    f = (a / (0.74 - 0.20 * np.clip(b, 0, 1) ** 2)) ** 2 + b ** 2
    g = p.skin + 16 * spot(a + 0.2, b + 0.35, 0.5, 0.3) - 20 * a - 44 * np.clip(f, 0, 1) ** 2.2 + 14 * spot(np.abs(a) - 0.36, b - 0.22, 0.2, 0.18)
    for side in (-1, 1):
        x, y = a - side * 0.31, b + 0.12
        g += 12 * spot(x, y - 0.12, 0.16, 0.05) - 46 * spot(x, y + 0.03, 0.23, 0.13)
        lid = 0.062 * (1 - (x / 0.155) ** 2)
        eye = (np.abs(x) < 0.155) & (np.abs(y) < lid)
        g = np.where(eye, 200 - 30 * np.abs(x) / 0.155, g)
        g = np.where((x * x + y * y < 0.062 ** 2) & eye, 70, g)
        g = np.where(x * x + y * y < 0.03 ** 2, 22, g)
        g = np.where((np.abs(x) < 0.17) & (np.abs(y + lid + 0.004) < 0.016), 48, g)
        g = np.where((np.abs(x) < 0.2) & (np.abs(y + 0.215 - 0.05 * (x / 0.2) ** 2 - 0.02 * side * x) < 0.028), p.hair + 12, g)
    g += 20 * spot(a + 0.02, b - 0.05, 0.055, 0.22) - 20 * spot(a - 0.09, b - 0.12, 0.06, 0.2) + 14 * spot(a, b - 0.27, 0.08, 0.05) - 34 * spot(a, b - 0.355, 0.14, 0.03)            # the nose
    g -= 60 * spot(np.abs(a) - 0.065, b - 0.335, 0.03, 0.018)
    wide = 0.25 * (1 + 0.22 * p.smile) * (1 - 0.15 * p.talk)
    round_ = 1 - (a / wide) ** 2
    m = b - 0.585 + p.smile * (0.10 * (a / wide) ** 2 - 0.02)                                                        # the corners of the mouth go up
    inside = np.abs(a) < wide
    g = np.where(inside & (m > -0.045 * round_) & (m < (0.06 * (1 + 0.6 * p.smile) + 0.24 * p.talk) * round_), 118 - 10 * a, g)
    g = np.where(inside & (m > 0) & (m < 0.24 * p.talk * round_), 45, g)
    g = np.where(inside & (np.abs(m) < 0.012), 60, g)
    if p.smile > 0.4:
        g = np.where((np.abs(a) < wide * 0.8) & (m > -0.004) & (m < 0.035 * round_), 215, g)
    g -= 18 * spot(a, b - 0.70, 0.2, 0.03) + 8 * spot(a, b - 0.82, 0.16, 0.08)
    return np.where((f < 1) & (b > -0.60 + 0.35 * a * a), g * light, v)


def picture(w, h, people=(), look=(0.0, 0.0), light=1.0, noise=5, seed=1):
    v = _room(w, h, look, light).astype(np.float32)
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
    for p in sorted(people, key=lambda p: -p.near):                             # who is near covers who is far
        cx, cy, high = place(p, look, w, h)
        r, c, s = high / 2, math.cos(math.radians(p.roll)), math.sin(math.radians(p.roll))
        if r < 1:
            continue
        dx, dy = (xs - cx) / r, (ys - cy) / r
        v = _soft(_face(v, dx * c + dy * s, dy * c - dx * s, p, light), 0.012 * high)
    dice = np.random.default_rng(seed)
    v = v + dice.integers(-noise, noise + 1, v.shape) if noise else v
    return np.clip(v, 0, 255).astype(np.uint8).tobytes()


def seen(p, people=()):
    """What his camera would see with his head as it was for picture p: all of it, or only the window that p is."""
    look = (p.yaw, p.pitch)
    if (p.w, p.h) in ((160, 120), (320, 240)) and not (p.x0 or p.y0):
        return picture(p.w, p.h, people, look, seed=p.number)
    whole = np.frombuffer(picture(320, 240, people, look, seed=p.number), np.uint8).reshape(240, 320)
    return whole[p.y0:p.y0 + p.h, p.x0:p.x0 + p.w].tobytes()


class Walk:
    """Somebody comes in from the side, sits down in front of him, leans to the left and to the right, smiles, and leaves. It takes LONG seconds, then it begins again."""
    LONG = 60.0

    def at(self, t):
        t %= self.LONG
        if t < 4 or t > 56:
            return []
        if t < 9:                                                               # comes nearer from the right
            part = (t - 4) / 5
            return [Person(yaw=38 - 30 * part, pitch=16, near=2.2 - 1.3 * part)]
        if t < 46:
            sway = math.sin((t - 9) / 37 * 4 * math.pi)
            return [Person(yaw=8 + 14 * sway, pitch=16 + 3 * math.sin(t / 3), near=0.8, roll=12 * math.sin(t / 5) if 20 < t < 34 else 0, smile=1.0 if 26 < t < 32 else 0)]
        part = (t - 46) / 10
        return [Person(yaw=8 - 60 * part, pitch=16, near=0.9 + 1.2 * part)]


if __name__ == "__main__":                                                      # practice.py out.pgm [seconds of the walk]
    import sys
    seconds = float(sys.argv[2]) if len(sys.argv) > 2 else 28
    with open(sys.argv[1], "wb") as f:
        f.write(b"P5 160 120 255\n" + picture(160, 120, Walk().at(seconds)))
