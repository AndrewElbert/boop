"""poster.py - puts the pictures of poster.mjs together, for the documents:
  node tools/poster.mjs <folder> && ~/homelab/tools/drawing/venv/bin/python -I tools/poster.py <folder>      makes <folder>/faces.png, dreams.png, screens.png, weekend.png and morning.png"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT = str(Path("~/homelab/tools/drawing/fonts/Nunito.ttf").expanduser())
WIDE, HIGH, GAP, WORDS, EDGE, ROUND = 320, 240, 22, 40, 30, 26
BACK, RIM, INK = (35, 40, 69), (62, 69, 108), (255, 240, 221)                       # the night-blue ink and the cream of the new look


def poster(folder, columns):
    names = json.loads((folder / "names.json").read_text("utf-8"))
    rows = (len(names) + columns - 1) // columns
    size = (EDGE * 2 + columns * WIDE + (columns - 1) * GAP, EDGE * 2 + rows * (HIGH + WORDS) + (rows - 1) * GAP - 6)
    big = Image.new("L", (size[0] * 2, size[1] * 2), 0)                                     # drawn at double size, so that the round corners are smooth
    ImageDraw.Draw(big).rounded_rectangle((0, 0, size[0] * 2 - 1, size[1] * 2 - 1), 72, fill=255)
    sheet, card = Image.new("RGBA", size, (0, 0, 0, 0)), Image.new("RGBA", size, BACK + (255,))
    pen, font = ImageDraw.Draw(card), ImageFont.truetype(FONT, 21)
    font.set_variation_by_axes([700])
    glass = Image.new("L", (WIDE * 4, HIGH * 4), 0)
    ImageDraw.Draw(glass).rounded_rectangle((0, 0, WIDE * 4 - 1, HIGH * 4 - 1), ROUND * 4, fill=255)
    glass = glass.resize((WIDE, HIGH), Image.LANCZOS)
    for i, name in enumerate(names):
        x, y = EDGE + i % columns * (WIDE + GAP), EDGE + i // columns * (HIGH + WORDS + GAP)
        pen.rounded_rectangle((x - 3, y - 3, x + WIDE + 2, y + HIGH + 2), ROUND + 3, fill=RIM)
        card.paste(Image.frombytes("RGBA", (WIDE, HIGH), (folder / ("%02d.rgba" % i)).read_bytes()).convert("RGB"), (x, y), glass)
        assert font.getlength(name) <= WIDE + GAP - 6, "these words need two places: " + name
        pen.text((x + WIDE / 2, y + HIGH + 24), name, font=font, fill=INK, anchor="mm")
    sheet.paste(card, (0, 0), big.resize(size, Image.LANCZOS))
    return sheet


if __name__ == "__main__":
    for name, columns in (("faces", 4), ("dreams", 3), ("screens", 3), ("weekend", 3), ("morning", 3)):
        out = Path(sys.argv[1]) / (name + ".png")
        poster(Path(sys.argv[1]) / name, columns).save(out, optimize=True)
        print(out, Image.open(out).size, out.stat().st_size // 1024, "kB")
