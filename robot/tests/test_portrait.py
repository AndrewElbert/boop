"""Boop draws whoever sits in front of him (portrait.py): out of one picture come a few hundred points. Here he draws people that this Mac has drawn itself. No camera and no real picture."""
import asyncio, base64, math, re, sys, time, types
from pretend import check, done
import numpy as np
import eyes, portrait, practice

P = practice.Person
SIZE = (320, 240)


def unpack(text):
    """What boop/src/drawing.cpp reads."""
    out, i = [], 0
    while i < len(text):
        if text[i] in "abcdefg":
            out.append(("abcdefg".index(text[i]), [])); i += 1
        n = 0
        for c in text[i:i + 3]:
            n = n * 57 + ord(c) - 35
        out[-1][1].append((n % 320, n // 320)); i += 3
    return out


# ---------------------------------------------------------------- lines
p = np.array([(x, 20 * math.sin(x / 15)) for x in range(100)])
q = portrait.simple(p, 0.8)
off = max(abs(np.interp(x, q[:, 0], q[:, 1]) - y) for x, y in p)
check("a line with as few points as possible is still the same line: %d of %d points, at most %.1f off" % (len(q), len(p), off), 6 < len(q) < 25 and off < 1.2 and (q[0] == p[0]).all() and (q[-1] == p[-1]).all())
ys, xs = np.mgrid[0:60, 0:80].astype(float)
ball = np.clip((15 - np.hypot(xs - 40, ys - 30)) * 60 + 127, 0, 255)
line = np.array(portrait.around(ball, 127))
r = np.hypot(line[:, 0] - 40, line[:, 1] - 30)
check("the line around a ball is round and closed: %.2f to %.2f" % (r.min(), r.max()), abs(r - 15).max() < 0.15 and np.hypot(*(line[0] - line[-1])) < 1.5 and len(line) > 60)
two = np.maximum(ball, np.clip((8 - np.hypot(xs - 70, ys - 30)) * 60 + 127, 0, 255))
one = portrait.part_with(two, 40, 30)
check("two people: only the one with this face is drawn", one[30, 40] > 200 and one[30, 70] < 100)
check("nothing in the picture: no line, and no trouble", portrait.around(np.zeros((60, 80)), 127) in ([], None) or len(portrait.around(np.zeros((60, 80)), 127)) == 0)

# ---------------------------------------------------------------- the text for his screen
some = [(0, [(0, 0), (319, 239)]), (4, [(160, 120), (163, 120)]), (3, [(7, 200), (9, 100), (11, 200)])]
text = portrait.pack(some)
check("three signs for a point", unpack(text) == some and len(text) == 3 + 3 * 7, text)
every = portrait.pack([(0, [(x, y) for y in range(240) for x in range(320)])])
check("and for no point of the screen a sign that needs a backslash in JSON", {ord(c) for c in every[1:]} <= set(range(35, 92)) and len(every) == 1 + 3 * 76800)
sample = re.search(r'DRAWING = (?:String\.raw)?`([^`]+)`', (portrait.__spec__.origin and open(eyes.HERE / "boop/tools/sample.mjs", encoding="utf-8").read()))
check("the drawing that the check of his screens uses is written the same way", sample and portrait.pack(unpack(sample[1])) == sample[1])


# ---------------------------------------------------------------- people
def draws(a, raw, **more):
    a = dict(a, picture=types.SimpleNamespace(w=320, h=240, raw=raw), **more)
    t = time.perf_counter()
    s = portrait.strokes(a)
    return s, (time.perf_counter() - t) * 1000


async def people():
    if not eyes.HELPER.exists() or sys.platform != "darwin":
        return print("ok    (without app/eyes nobody can look at a picture here)")
    h, slow = eyes.Helper(60), []
    async def of(*people, **more):
        raw = practice.picture(*SIZE, people)
        a = await h.ask(raw, *SIZE, ["faces", "face", "body"], patience=30)
        s, ms = draws(a, raw, **more)
        slow.append(ms)
        return s, a, raw
    for name, who in (("somebody near", P(3, 2, 0.5)), ("somebody who smiles", P(-6, 4, 0.7, smile=1)), ("somebody farther away with a tilted head", P(8, 0, 1.1, roll=8)), ("somebody with light hair", P(0, 3, 0.6, hair=170))):
        s, a, raw = await of(who)
        n, points, pens = len(portrait.pack(s)), [q for _, l in s for q in l], [pen for pen, _ in s]
        check("%s: %d lines, %d points, %d bytes" % (name, len(s), len(points), n), 25 < len(s) <= 100 and len(points) <= portrait.MOST and n < 1300 and all(0 <= x < 320 and 0 <= y < 240 for x, y in points), s[:3])
        chin, eyes_ = s[0][1], [l[0] for pen, l in s if pen == portrait.DOT]
        low, high = max(y for _, y in chin), min(y for pen, l in s if pen == portrait.EDGE for _, y in l)
        check("   the head is large and in the middle, with two eyes, a mouth, brows and a nose", 140 < low < 225 and 10 <= high < 40 and len(eyes_) == 2 and abs(sum(x for x, _ in eyes_) / 2 - 160) < 14 and pens.count(portrait.LIPS) == 2
              and pens.count(portrait.FACE) >= 5 and pens.count(portrait.BLUSH) == 2, (low, high, eyes_, pens))
        hair = [l for pen, l in s if pen == portrait.SHADE and max(y for _, y in l) < min(y for _, y in eyes_)]
        check("   and his hair: %d lines" % len(hair), (3 <= len(hair) <= 12) if who.hair > 100 else len(hair) > 12, hair[:4])
    s, a, raw = await of(P(-9, 4, 0.7))
    m, _ = draws(a, raw, mirrored=True)
    check("a lens that shows everything the wrong way round: the drawing is right all the same", [(pen, [(319 - x, y) for x, y in l]) for pen, l in m] == s)
    bare, _ = draws(dict(a, body=None), raw)
    check("no outline of the person came: then he draws a round head", sum(pen == portrait.EDGE for pen, _ in bare) == 2 and any(pen == portrait.LIPS for pen, _ in bare))
    s, a, raw = await of(P(-10, 3, 0.6), P(14, 3, 1.3))
    near = max(a["faces"], key=lambda f: f["h"])
    check("two people: he draws the one who is nearer", len(a["faces"]) == 2 and near["x"] > 0.4 and s and 25 < len(s) <= 100, a["faces"])
    empty, _, _ = await of()
    far, _, _ = await of(P(0, 0, 3.0))
    check("nobody there, or much too far away: the paper stays empty", empty == [] and far == [], (len(empty), len(far)))
    noise = np.random.default_rng(3).integers(0, 256, 320 * 240, np.uint8).tobytes()
    odd = [draws(dict(a, body={"w": 80, "h": 60, "map": base64.b64encode(bytes(v) * 4800).decode()}), noise)[0] for v in ([0], [255])] + [draws(dict(a, body={"w": 80, "h": 60, "map": base64.b64encode(noise[:4800]).decode()}), noise)[0]]
    check("a picture full of noise makes no trouble, and no drawing that is too large for him", all(sum(len(l) for _, l in o) <= 400 and len(o) <= 100 for o in odd), [(len(o), sum(len(l) for _, l in o)) for o in odd])
    check("one drawing costs this Mac %.0f ms, the slowest %.0f" % (sorted(slow)[len(slow) // 2], max(slow)), sorted(slow)[len(slow) // 2] < 400, slow)
    h.close()


asyncio.run(people())
done()
