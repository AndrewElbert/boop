"""lesson.py - two pictures for the document "How we build Boop":   ~/homelab/tools/drawing/venv/bin/python -I tools/lesson.py <folder>
  eye.png       one distance formula, used three times, makes an eye with an outline (the same formula as Scene::eye_at in src/scene.cpp)
  colors.png    the job colors on cream, before and after, with their contrast (the colors are read from src/look.h and src/look.cpp)"""
import math
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SRC, FONT = Path(__file__).resolve().parent.parent / "src", str(Path("~/homelab/tools/drawing/fonts/Nunito.ttf").expanduser())
CREAM, INK, QUIET, WHITE, LOW, PUPIL, GLOW = (255, 240, 221), (35, 40, 69), (92, 97, 128), (255, 255, 255), (213, 228, 255), (20, 26, 44), (84, 104, 216)


def font(size, weight=700):
    f = ImageFont.truetype(FONT, size)
    f.set_variation_by_axes([weight])
    return f


def mix(a, b, t):
    t = min(1, max(0, t))
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


# ---------------------------------------------------------------- the eye
def eye_at(x, y, hw=42, hh=48, r=42, lid=-30, slope=0.24):
    """how far (x, y) is from the edge of the eye; less than 0 is inside"""
    qx, qy = abs(x) - hw + r, abs(y) - hh + r
    d = (math.hypot(qx, qy) if qx > 0 and qy > 0 else max(qx, qy)) - r
    top = (lid + x * slope - y) * (1 - 0.3 * abs(slope))
    return math.hypot(d, top) if d > 0 and top > 0 else max(d, top)


def oval_at(x, y, w, h):
    k = math.hypot(x / w, y / h)
    return (k - 1) * min(w, h)


def eye(folder):
    side, unit, gap = 324, 2.75, 22
    steps = ["1. how far is the edge?", "2. less than 4.6: ink", "3. less than 0: white", "4. the pupil, cut off by 0"]
    im = Image.new("RGB", (4 * side + 5 * gap, side + 2 * gap + 34), CREAM)
    px, pen = im.load(), ImageDraw.Draw(im)
    for step in range(4):
        left = gap + step * (side + gap)
        for j in range(side):
            for i in range(side):
                x, y = (i + 0.5 - side / 2) / unit, (j + 0.5 - side / 2) / unit
                d = eye_at(x, y)
                cover = lambda dist: 0.5 - dist * unit                          # half a pixel around the edge is the transparency
                if step == 0:
                    c = mix((226, 235, 255), (140, 166, 240), -d / 48) if d < 0 else mix((255, 226, 190), CREAM, d / 26)
                    line = abs((d + 4) % 8 - 4) * unit                          # a thin line every 8 pixels, a thick one where the distance is 0
                    c = mix(c, INK, 0.33 * (1.1 - line)) if abs(d) > 3 else mix(c, INK, 2.2 - abs(d) * unit)
                else:
                    c = mix(CREAM, INK, cover(d - 4.6 * (1 - 0.25 * max(-1, min(1, y / 48)))))
                    if step > 1:
                        c = mix(c, mix(WHITE, LOW, y / 96 + 0.5), cover(d))
                    if step > 2:
                        inside = lambda dist: cover(max(dist, d - 0.6))          # a bit under the rim, or a light seam stays
                        c = mix(c, PUPIL, inside(oval_at(x - 2, y - 3, 31, 36.5)))
                        c = mix(c, GLOW, 0.75 * min(1, max(0, 1 - oval_at(x - 2, y - 25, 29, 20) / 20 - 1)) if inside(oval_at(x - 2, y - 3, 31, 36.5)) >= 1 else 0)
                        c = mix(c, WHITE, inside(oval_at(x + 8.6, y + 12.3, 10.5, 11.3)))
                        c = mix(c, WHITE, 0.85 * min(1, max(0, inside(oval_at(x - 14.4, y - 16.9, 5, 5.3)))))
                px[left + i, gap + j] = c
        pen.text((left + side / 2, side + gap + 20), steps[step], font=font(25), fill=INK, anchor="mm")
    im.save(folder / "eye.png", optimize=True)


# ---------------------------------------------------------------- the colors
def rgb(text):
    return tuple(int(text[i:i + 2], 16) for i in (0, 2, 4))


def brightness(c):
    part = [v / 255 for v in c]
    part = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in part]
    return 0.2126 * part[0] + 0.7152 * part[1] + 0.0722 * part[2]


def contrast(a, b):
    high, low = sorted((brightness(a), brightness(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def colors(folder):
    tints = dict(re.findall(r"\b([A-Z]+) = 0x([0-9A-F]{6})", (SRC / "look.h").read_text()))
    by_day = dict(re.findall(r"\{tint::([A-Z]+), 0x([0-9A-F]{6})\}", (SRC / "look.cpp").read_text()))
    jobs = [("Weather", "BLUE"), ("Trains", "GREEN"), ("Timers", "YELLOW"), ("Today", "ORANGE"), ("Music", "PINK"), ("Weekend", "VIOLET")]
    wide, edge = 196, 26
    im = Image.new("RGB", (edge * 2 + wide * len(jobs), 306), CREAM)
    pen = ImageDraw.Draw(im)
    for row, (title, table) in enumerate((("made for a dark screen", tints), ("the stronger brothers, for cream", by_day))):
        top = 20 + row * 142
        pen.text((edge + 10, top), title, font=font(23), fill=QUIET)
        for i, (job, tint) in enumerate(jobs):
            c, x = rgb(table[tint]), edge + 10 + i * wide
            pen.text((x, top + 34), job, font=font(38, 800), fill=c)
            pen.text((x, top + 84), "%.1f" % contrast(c, CREAM), font=font(25), fill=INK)
    im.save(folder / "colors.png", optimize=True)


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    eye(out), colors(out)
    for name in ("eye.png", "colors.png"):
        print(out / name, Image.open(out / name).size, (out / name).stat().st_size // 1024, "kB")
