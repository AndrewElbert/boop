"""sheet.py - puts pictures from shoot.mjs together:   python -I sheet.py <folder> <out.png> [columns] [scale]"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

folder, out = Path(sys.argv[1]), sys.argv[2]
columns, scale = int(sys.argv[3]) if len(sys.argv) > 3 else 5, float(sys.argv[4]) if len(sys.argv) > 4 else 1
names = json.loads((folder / "names.json").read_text())
sheet = Image.new("RGB", (columns * 330, (len(names) + columns - 1) // columns * 260), (110, 110, 118))
pen = ImageDraw.Draw(sheet)
for i, name in enumerate(names):
    x, y = i % columns * 330 + 5, i // columns * 260 + 16
    sheet.paste(Image.frombytes("RGBA", (320, 240), (folder / ("%02d.rgba" % i)).read_bytes()).convert("RGB"), (x, y))
    pen.text((x + 3, y - 13), name, fill="white")
if scale != 1:
    sheet = sheet.resize((int(sheet.width * scale), int(sheet.height * scale)), Image.LANCZOS)
sheet.save(out)
