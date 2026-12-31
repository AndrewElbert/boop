"""portrait.py - Boop draws you: a picture becomes some hundred points

    strokes(seen)      seen: what eyes.look("draw") gives. -> [(pen, [(x, y), ...]), ...] in points of his screen, in the order in which he draws them. []: no face in it that is large enough
    pack(strokes)      -> a short text for {"t": "drawing", "lines": ...}. boop/src/drawing.cpp reads it

A drawing is made of three things. Where the person ends comes from the map that Apple's Vision makes of a picture, eyes and nose and mouth from its points of a face. And wherever the picture is much darker than the
skin he makes many thin lines, as people do with a pencil: that is the hair, a beard or a dark shirt, and it is what makes a drawing look like somebody.
The picture itself is not needed any more after that. It is never saved, and only the lines go to his screen."""
import base64
import math

import numpy as np

WIDE, HIGH = 320, 240                                        # his screen
EDGE, FACE, FINE, SHADE, DOT, LIPS, BLUSH = range(7)         # his pens: around the person | eyes and brows | thin | many thin ones | a dot: its middle and a point on its edge | the mouth | a soft pink one, the same
MOST = 380                                                   # points in one drawing. His screen has room for 900, and other things need some, too
DARK, VERY = 0.64, 0.40                                      # so much of the light of the skin: there he makes lines, and there twice as many
CELL = 4                                                     # the map has one value for so many points of the picture, from side to side and from top to bottom


# ---------------------------------------------------------------- lines
def smooth(p, turns=2):
    """Without the little steps of the map. The ends stay where they are."""
    p = np.asarray(p, float)
    for _ in range(turns if len(p) > 4 else 0):
        q = p.copy()
        q[1:-1] = p[:-2] * 0.25 + p[1:-1] * 0.5 + p[2:] * 0.25
        p = q
    return p


def simple(p, off=0.8):
    """As few points as possible, and none of the others is farther than off from the line."""
    p = np.asarray(p, float)
    if len(p) < 3:
        return p
    keep, todo = {0, len(p) - 1}, [(0, len(p) - 1)]
    while todo:
        a, b = todo.pop()
        if b - a < 2:
            continue
        d, q = p[b] - p[a], p[a + 1:b] - p[a]
        n = math.hypot(*d)
        far = np.abs(q[:, 0] * d[1] - q[:, 1] * d[0]) / n if n > 1e-6 else np.hypot(q[:, 0], q[:, 1])
        i = int(np.argmax(far))
        if far[i] > off:
            keep.add(a + 1 + i)
            todo += [(a, a + 1 + i), (a + 1 + i, b)]
    return p[sorted(keep)]


def around(v, level):
    """The longest line around what is above that level, as places in v (x, y). v: numbers in rows. Between two of them it finds the exact place, so the line has no steps."""
    v = np.pad(np.asarray(v, float), 1)
    h, w = v.shape
    on = v > level
    def cut(a, b):                                           # between two neighbors
        va, vb = v[a[1], a[0]], v[b[1], b[0]]
        t = (level - va) / (vb - va)
        return a[0] + (b[0] - a[0]) * t - 1, a[1] + (b[1] - a[1]) * t - 1
    ways = {}                                                # from one cut to the next. Inside is always on the same side
    mixed = on[:-1, :-1].astype(int) + on[:-1, 1:] + on[1:, :-1] + on[1:, 1:]
    for y, x in zip(*np.nonzero((mixed > 0) & (mixed < 4))):
        c = [(x, y), (x + 1, y), (x + 1, y + 1), (x, y + 1)]
        o = [on[q[1], q[0]] for q in c]
        come = [i for i in range(4) if o[i] and not o[(i + 1) % 4]]
        for i in come:                                       # from this edge along to the one where it gets inside again
            j = next(k % 4 for k in range(i + 1, i + 5) if not o[k % 4] and o[(k + 1) % 4])
            edge = lambda n: tuple(sorted((c[n], c[(n + 1) % 4])))
            ways[edge(i)] = edge(j)
    best = []
    while ways:
        first = at = next(iter(ways))
        line = []
        while at in ways:
            line.append(cut(*at))
            at = ways.pop(at)
        line.append(line[0]) if at == first else line.append(cut(*at))
        best = max(best, line, key=len)
    return best


def part_with(v, x, y):
    """Only what hangs together with the place x, y."""
    on, seen = v > 127, np.zeros(v.shape, bool)
    h, w = v.shape
    todo = [(min(h - 1, max(0, int(y))), min(w - 1, max(0, int(x))))]
    while todo:
        j, i = todo.pop()
        if 0 <= j < h and 0 <= i < w and on[j, i] and not seen[j, i]:
            seen[j, i] = True
            todo += [(j + 1, i), (j - 1, i), (j, i + 1), (j, i - 1)]
    near = seen.copy()                                       # with its soft edge
    near[1:] |= seen[:-1]
    near[:-1] |= seen[1:]
    near[:, 1:] |= seen[:, :-1]
    near[:, :-1] |= seen[:, 1:]
    return np.where(near, v, 0)


def curve(p, n=5):
    """The middle of a longish thing, such as a brow: a bow through all its points."""
    p = np.asarray(p, float)
    x, y = p[:, 0], p[:, 1]
    if np.ptp(x) < 2:
        return p[[0, -1]]
    k, at = np.polyfit(x, y, 2 if len(p) > 3 else 1), np.linspace(x.min(), x.max(), n)
    return np.stack([at, np.polyval(k, at)], 1)


# ---------------------------------------------------------------- the drawing
def strokes(seen):
    p = seen.get("picture")
    faces = [f for f in seen.get("faces", []) if len((f.get("points") or {}).get("chin", [])) > 5 and f["h"] * p.h >= 30]
    if not faces:
        return []
    f = max(faces, key=lambda f: f["h"])
    at = {name: np.array(v, float).reshape(-1, 2) * (p.w, p.h) for name, v in f["points"].items() if v}
    light = np.frombuffer(bytes(p.raw), np.uint8).reshape(p.h, p.w).astype(np.float32)
    small = light[:p.h // CELL * CELL, :p.w // CELL * CELL].reshape(p.h // CELL, CELL, p.w // CELL, CELL).mean((1, 3))
    left, top, wide, high = f["x"] * p.w, f["y"] * p.h, f["w"] * p.w, f["h"] * p.h
    middle, chin = left + wide / 2, float(at["chin"][:, 1].max())
    body = seen.get("body") or {}
    map_ = np.zeros(small.shape)
    if body.get("map") and (body["h"], body["w"]) == small.shape:
        map_ = part_with(np.frombuffer(base64.b64decode(body["map"]), np.uint8).reshape(small.shape).astype(float), middle / CELL, (top + high * 0.6) / CELL)

    # how large, and where: from the top of the head to the chin it takes five eighths of the screen, so there is room for the shoulders
    columns = map_[:, max(0, int((middle - wide * 0.4) / CELL)):int((middle + wide * 0.4) / CELL) + 1]
    rows = np.nonzero((columns > 127).any(1))[0]
    crown = min(rows[0] * CELL if len(rows) else 1e9, top - high * 0.12)
    crown = max(crown, top - high * 0.75, 0)                                                      # a hat, or somebody who stands behind
    k = max(0.7, min(4.5, max(150 / max(20.0, chin - crown), (HIGH - 20) / (p.h - crown))))         # the picture of somebody who is near ends below the chin. So does the screen then
    across = lambda q: np.stack([(np.asarray(q, float)[:, 0] - middle) * k + WIDE / 2, (np.asarray(q, float)[:, 1] - crown) * k + 20], 1)
    back = lambda x, y: ((x - WIDE / 2) / k + middle, (y - 20) / k + crown)
    out, on_glass = [], lambda q, d=1: (q[:, 0] > d) & (q[:, 0] < WIDE - d) & (q[:, 1] > d) & (q[:, 1] < HIGH - d)

    def add(pen, q, off=0.8):
        if len(q) > 1:
            out.append((pen, [(int(round(min(WIDE - 1, max(0, x)))), int(round(min(HIGH - 1, max(0, y))))) for x, y in simple(q, off)]))

    # the face, and then all around the person: not along the edges of the picture, because nobody ends there
    add(EDGE, smooth(across(at["chin"]), 1))
    if map_.any():
        line = (np.array(around(map_, 127)) + 0.5) * CELL
        inside = (line[:, 0] > 5) & (line[:, 0] < p.w - 5) & (line[:, 1] > 3) & (line[:, 1] < p.h - 5)
        start = int(np.argmin(inside)) if not inside.all() else int(np.argmax(line[:, 1]))        # it goes around, so it may begin anywhere: best where there is a gap
        line, inside = np.roll(line[:-1], -start, 0), np.roll(inside[:-1], -start)
        line = across(smooth(line, 3))
        inside &= on_glass(line)
        ends = np.flatnonzero(np.diff(np.concatenate([[0], inside.astype(int), [0]])))
        for a, b in zip(ends[::2], ends[1::2]):
            if np.hypot(*np.diff(line[a:b], axis=0).T).sum() > 30:
                add(EDGE, line[a:b], 1.0)
    else:                                                    # no map: a round head has to do
        c, r = at["chin"], np.linspace(math.pi, 2 * math.pi, 13)
        a, b = sorted((c[0], c[-1]), key=lambda q: q[0])
        add(EDGE, across(np.stack([(a[0] + b[0]) / 2 + np.cos(r) * (b[0] - a[0]) / 2, (a[1] + b[1]) / 2 + np.sin(r) * ((a[1] + b[1]) / 2 - crown)], 1)))

    # eyes, brows, nose, mouth
    for eye, pupil, brow in (("left", "pupil", "brow"), ("right", "pupil2", "brow2")):
        if eye not in at:
            continue
        e = across(at[eye])
        w, m = np.ptp(e[:, 0]), e.mean(0)
        a, b = e[np.argmin(e[:, 0])], e[np.argmax(e[:, 0])]
        high_, low = max(3.0, m[1] - e[:, 1].min()), max(2.0, e[:, 1].max() - m[1])
        bow = lambda d, n=5: np.stack([np.linspace(a[0], b[0], n), np.linspace(a[1], b[1], n) + d * np.sin(np.linspace(0, math.pi, n))], 1)
        add(FACE, bow(-high_ * 1.35), 0.3)
        add(FINE, bow(low * 1.1)[1:-1], 0.3)
        i = across(at[pupil])[0] if pupil in at else m
        i = (max(a[0] + w * 0.28, min(b[0] - w * 0.28, i[0])), m[1] - high_ * 0.1)
        add(DOT, np.array([i, (i[0] + max(2.5, w * 0.19), i[1])]), 0)
        if brow in at:
            add(FACE, curve(across(at[brow])), 0.4)
    if "nose" in at and len(at["nose"]) >= 8:
        n = across(at["nose"])
        low = n[np.argsort(n[:, 1])[-5:]]                    # its lower edge, from wing to wing
        add(FINE, low[np.argsort(low[:, 0])], 0.4)
        add(FINE, smooth(np.stack([n[0] * 0.45 + n[1] * 0.55 + (1, 0), n[1] * 0.6 + n[2] * 0.4, n[2]])), 0.3)
    if "lips" in at:
        l = across(at["lips"])
        a, b = l[np.argmin(l[:, 0])], l[np.argmax(l[:, 0])]
        i, j = sorted((int(np.argmin(l[:, 0])), int(np.argmax(l[:, 0]))))                        # the points go around it, so between the corners lies one lip, and then the other
        for q in (l[i:j + 1], np.vstack([l[j:], l[:i + 1]])):
            add(LIPS, q, 0.5)
        if "inner" in at:
            i = across(at["inner"])
            i = i[np.argsort(i[:, 0])]
            if np.ptp(i[:, 1]) > np.ptp(l[:, 0]) * 0.25:     # it is open
                o = i.mean(0)
                i = i[np.argsort(np.arctan2(i[:, 1] - o[1], i[:, 0] - o[0]))]
                add(FACE, np.vstack([i, i[:1]]), 0.4)
            else:
                add(FACE, curve(np.vstack([a * 0.94 + b * 0.06, i, b * 0.94 + a * 0.06]), 7), 0.4)

    # what is dark
    skin_ = [q for name in ("left", "right") if name in at for q in at[name]]
    if skin_ and "lips" in at and map_.any():
        (x0, y0), (x1, y1) = np.min(skin_, 0), np.max(skin_, 0)
        y2 = at["lips"][:, 1].min()
        cheeks = light[int(y1 + 2):int(max(y1 + 5, y2 - 2)), int(max(0, x0)):int(x1) + 1]
        skin = float(np.median(cheeks)) if cheeks.size else 0.0
        if skin > 45:
            tone = np.where(map_ > 127, small / skin, 9.0)
            for name in ("brow", "brow2", "left", "right", "lips", "nose"):                       # they are drawn already
                if name in at:
                    (a0, b0), (a1, b1) = at[name].min(0) / CELL, at[name].max(0) / CELL
                    tone[max(0, int(b0 - 0.6)):int(b1 + 1.6), max(0, int(a0 - 0.8)):int(a1 + 1.8)] = 9.0
            line = hairline(light, at, map_, skin)
            js, is_ = np.mgrid[0:tone.shape[0], 0:tone.shape[1]] * CELL + CELL / 2
            c = at["chin"][np.argsort(at["chin"][:, 0])]
            cheek = (is_ > c[0, 0]) & (is_ < c[-1, 0]) & (js < np.interp(is_, c[:, 0], c[:, 1])) & (js > (np.interp(is_, line[:, 0], line[:, 1]) if len(line) else y0))
            tone[cheek] *= 1.3
            hair = (js < np.interp(is_, line[:, 0], line[:, 1])) & (map_ > 127) if len(line) else np.zeros(tone.shape, bool)
            if len(line):
                add(FINE, smooth(across(line)), 0.5)
            room = MOST - sum(len(q) for _, q in out) - 8
            if hair.any() and np.median(tone[hair]) >= DARK:                                      # light hair: only a few lines
                out += [(SHADE, q) for q in shade(np.where(hair, 0.5, 9.0), back, 17, HIGH)[:30]]
            for step in (7.0, 9.0, 12.0, 16.0):
                many = shade(tone, back, step, (chin - crown) * k + 14)
                if sum(map(len, many)) <= room:
                    break
            out += [(SHADE, q) for q in many[:80]]
    for side in (0, 1):                                      # and the cheeks, as he has them himself
        name = ("left", "right")[side]
        if name in at and "lips" in at:
            e, l = across(at[name]).mean(0), across(at["lips"])
            corner = l[np.argmin(l[:, 0])] if e[0] < l[:, 0].mean() else l[np.argmax(l[:, 0])]
            c = (e[0] + (e[0] - l[:, 0].mean()) * 0.22, e[1] * 0.45 + corner[1] * 0.55)
            add(BLUSH, np.array([c, (c[0] + wide * k * 0.085, c[1])]), 0)
    if seen.get("mirrored"):                                 # his lens shows everything as a mirror does. On paper people are as others see them
        out = [(pen, [(WIDE - 1 - x, y) for x, y in q]) for pen, q in out]
    return out


def hairline(light, at, map_, skin):
    """Where the forehead ends, as places in the picture from side to side: there the light changes at once. []: nowhere, so there is no hair, or a cap."""
    if "brow" not in at or "brow2" not in at:
        return []
    brows = np.vstack([at["brow"], at["brow2"]])
    x0, x1, found = brows[:, 0].min(), brows[:, 0].max(), []
    for x in np.linspace(x0, x1, 13):
        there = np.flatnonzero(map_[:, min(map_.shape[1] - 1, int(x / CELL))] > 127)
        low, up = int(np.interp(x, *brows[np.argsort(brows[:, 0])].T)) - 5, int(there[0] + 2) * CELL if len(there) else 0            # not the edge of the head itself
        v = light[up:low, max(0, int(x) - 3):int(x) + 4]
        if v.shape[0] < 12 or not v.shape[1]:
            continue
        c = np.concatenate([[0], np.cumsum(v.mean(1))])
        step = np.abs(c[8:] - 2 * c[4:-4] + c[:-8]) / 4      # the four points below against the four above
        strong = np.flatnonzero(step > 0.06 * skin)
        if len(strong):                                      # the first one above the brows: farther up comes the edge of the head
            low = max(0, strong[-1] - int((x1 - x0) / 5))    # near by, the change is softer
            found.append((x, up + 4 + low + int(np.argmax(step[low:strong[-1] + 1]))))
    if len(found) < 8:
        return []
    f = np.array(found, float)
    for _ in range(2):                                       # a lock of hair is no hairline
        off = np.abs(f[:, 1] - np.polyval(np.polyfit(f[:, 0], f[:, 1], 2), f[:, 0]))
        f = f[off <= max(3.0, 2 * np.median(off))]
        if len(f) < 7:
            return []
    return f


def shade(tone, back, step, chin):
    """Lines side by side wherever it is dark, as a hand makes them: down and up again without lifting the pencil. Above the chin they lean one way, below the other: so nobody takes the hair for the shirt."""
    out = []
    h, w = tone.shape
    def dark(x, y):
        px, py = back(x, y)
        i, j = px / CELL, py / CELL
        return tone[int(j), int(i)] if 0 <= i < w and 0 <= j < h else 9.0
    for above in (True, False):
        angle = math.radians(62 if above else -40)
        dx, dy = math.cos(angle), -math.sin(angle)
        nx, ny = -dy, dx                                     # from one line to the next
        corners = [x * nx + y * ny for x in (0, WIDE) for y in (0, HIGH)]
        open_, n, d = [], 0, min(corners) + step / 2
        while d < max(corners):
            n += 1
            runs, run = [], []
            limit = VERY if n % 2 else DARK                  # every second line only where it is very dark
            for t in range(-420, 420, 3):
                x, y = nx * d + dx * t, ny * d + dy * t
                good = 2 < x < WIDE - 2 and 2 < y < HIGH - 2 and (y < chin) == above and dark(x, y) < limit
                if good:
                    run.append((x, y))
                if run and (not good or t > 415):
                    if len(run) > 3:
                        runs.append((run[0], run[-1]))
                    run = []
            still = []
            for a, b in runs:
                back_ = next((z for z in open_ if len(z) < 9 and math.dist(z[-1], b if len(z) % 2 == 0 else a) < step * 1.9), None)          # where the one before ended, this one begins
                if back_:
                    open_.remove(back_)
                    back_ += [b, a] if len(back_) % 4 == 2 else [a, b]
                    still.append(back_)
                else:
                    z = [a, b]
                    out.append(z)
                    still.append(z)
            open_ = still
            d += step / 2
    return [[(int(round(x)), int(round(y))) for x, y in z] for z in out]


# ---------------------------------------------------------------- as a text
FIRST = 35                                                   # "#" and the 56 signs after it: none of them means anything in JSON


def pack(all_):
    """Three signs for a point. In front of each line stands its pen, as a small letter."""
    text = ""
    for pen, points in all_:
        text += "abcdefg"[pen]
        for x, y in points:
            n = y * WIDE + x
            text += chr(FIRST + n // 3249) + chr(FIRST + n // 57 % 57) + chr(FIRST + n % 57)
    return text
