"""make_fonts.py - turns three free fonts into C files for LVGL: letters (Nunito), the words for the day (Fraunces Italic) and icons (Material Symbols Rounded).

    ~/homelab/tools/drawing/venv/bin/python -I robot/boop/tools/make_fonts.py

Boop has about 1.3 MB of free space for our program, so only the letters and sizes that the screens really use go in.
Every letter becomes a small picture with 16 steps of gray (4 bits a pixel), plus the distance to the next letter.
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent.parent
SOURCE = Path("~/homelab/tools/drawing/fonts").expanduser()

BASIC = "".join(chr(c) for c in range(32, 127))
LATIN = "".join(chr(c) for c in range(0xA0, 0x100)) + "–—‘’“”„•…€™→←↑↓×−"
CYRILLIC = "".join(chr(c) for c in range(0x410, 0x450)) + "Ёё"
DIGITS = "0123456789:-–.,°%/ APMapmhinsde"

VERSE = BASIC + "–—‘’“”…·ÀÁÂÄÇÈÉÊËÍÎÏÑÓÔÖÚÛÜàáâäçèéêëíîïñóôöúûü"            # tests/test_morning.py knows it, too: no quote may need another letter

FONTS = {                                           # name: (size, weight, letters)
    "boop_16": (16, 700, BASIC + LATIN + CYRILLIC),
    "boop_20": (20, 750, BASIC + LATIN + CYRILLIC),
    "boop_26": (26, 800, BASIC + LATIN + CYRILLIC),
    "boop_36": (36, 850, BASIC + "–—‘’“”…°×"),
    "boop_56": (56, 850, DIGITS),
    "verse_28": (28, 480, VERSE),
    "verse_22": (22, 510, VERSE),
    "verse_18": (18, 570, VERSE),
}
ICONS = {                                           # our name: name in Material Symbols
    "home": "home", "clock": "schedule", "train": "directions_subway", "bus": "directions_bus", "walk": "directions_walk", "weather": "partly_cloudy_day", "cloud": "cloud", "rain": "rainy",
    "today": "calendar_today", "timer": "timer", "alarm": "alarm", "check": "check", "party": "celebration", "music": "music_note",
    "play": "play_arrow", "stop": "stop", "next": "skip_next", "mic": "mic", "mic_off": "mic_off", "volume": "volume_up", "mute": "volume_off",
    "sun": "light_mode", "moon": "bedtime", "heart": "favorite", "mail": "mail", "bell": "notifications", "warn": "warning", "umbrella": "beach_access",
    "coat": "ac_unit", "drop": "water_drop", "wind": "air", "hot": "device_thermostat", "face": "sentiment_satisfied", "palette": "palette", "snooze": "snooze",
    "close": "close", "wifi_off": "wifi_off", "battery": "battery_low", "bolt": "bolt", "pin": "location_on", "ticket": "confirmation_number", "coffee": "coffee",
    "trash": "delete", "cake": "cake", "box": "package_2", "plus": "add", "minus": "remove", "left": "chevron_left", "right": "chevron_right", "shuffle": "shuffle",
    "up": "keyboard_arrow_up", "down": "keyboard_arrow_down", "qr": "qr_code_2", "food": "restaurant", "pause": "pause", "back": "skip_previous", "star": "star",
    "dawn": "wb_twilight", "world": "public",
}
ICON_SIZES = {"icons_20": 20, "icons_28": 28}


def bits(letter_images):
    """4 bits a pixel, rows without gaps between them, every letter starts at a full byte"""
    out, where = bytearray(), []
    for im in letter_images:
        where.append(len(out))
        if im is None:
            continue
        values = [min(15, (v + 8) // 17) for v in im.tobytes()]
        if len(values) % 2:
            values.append(0)
        out += bytes(values[i] << 4 | values[i + 1] for i in range(0, len(values), 2))
    return bytes(out), where


def ranges(codes):
    """groups of letters whose numbers follow each other, or lie close together"""
    groups, start = [], 0
    for i in range(1, len(codes) + 1):
        if i == len(codes) or codes[i] != codes[i - 1] + 1:
            groups.append((start, i))
            start = i
    full = [g for g in groups if g[1] - g[0] >= 8]
    loose = [i for g in groups if g[1] - g[0] < 8 for i in range(*g)]
    return full, loose


def icon(font, c, size, times=8):
    """One icon, drawn much larger and then made small: the filled icons of this font have hairlines inside, and those are closed on the way."""
    big = Image.new("L", ((size + 8) * times,) * 2, 0)
    ImageDraw.Draw(big).text((4 * times, (size + 4) * times), chr(c), font=font, fill=255, anchor="ls")
    small = big.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MinFilter(5)).resize((size + 8,) * 2, Image.BOX)
    box = small.getbbox()
    return small.crop(box), (box[2] - box[0], box[3] - box[1], box[0] - 4, size + 4 - box[3])


def write(name, font, codes, line=None, base=None, pairs=(), large=None):
    codes = sorted(set(codes))
    up, down = font.getmetrics()
    images, boxes, steps = [], [], []
    for c in codes:
        steps.append(font.getlength(chr(c)))
        if large:
            im, box = icon(large, c, line)
            images.append(im), boxes.append(box)
            continue
        box = font.getbbox(chr(c), anchor="ls")
        if box[2] <= box[0] or box[3] <= box[1]:
            images.append(None), boxes.append((0, 0, 0, 0))
            continue
        im = Image.new("L", (box[2] - box[0], box[3] - box[1]), 0)
        ImageDraw.Draw(im).text((-box[0], -box[1]), chr(c), font=font, fill=255, anchor="ls")
        images.append(im), boxes.append((im.width, im.height, box[0], -box[3]))
    data, where = bits(images)
    full, loose = ranges(codes)
    order = [i for g in full for i in range(*g)] + loose                      # LVGL numbers the letters group by group
    top = max(b[1] + b[3] for b in boxes)
    low = max(0, max(-b[3] for b in boxes))
    base = low if base is None else base
    line = top + low if line is None else line
    c_file = ["// made by tools/make_fonts.py, do not edit", '#include "lvgl.h"', "",
              "static const uint8_t bitmap[] = {" + ",".join(map(str, data)) + "};", "",
              "static const lv_font_fmt_txt_glyph_dsc_t letters[] = {{0}," + ",".join(
                  "{%d,%d,%d,%d,%d,%d}" % (where[i], round(steps[i] * 16), *boxes[i]) for i in order) + "};", ""]
    maps, first = [], 1
    for a, b in full:
        maps.append("{%d,%d,%d,NULL,NULL,0,LV_FONT_FMT_TXT_CMAP_FORMAT0_TINY}" % (codes[a], b - a, first))
        first += b - a
    if loose:
        start = codes[loose[0]]
        c_file += ["static const uint16_t loose[] = {" + ",".join(str(codes[i] - start) for i in loose) + "};", ""]
        maps.append("{%d,%d,%d,loose,NULL,%d,LV_FONT_FMT_TXT_CMAP_SPARSE_TINY}" % (start, codes[loose[-1]] - start + 1, first, len(loose)))
    c_file += ["static const lv_font_fmt_txt_cmap_t maps[] = {" + ",".join(maps) + "};", ""]
    kern = "NULL, .kern_scale = 0"
    if pairs:                                                                   # letters that move closer together, such as "To"
        number = {codes[i]: n + 1 for n, i in enumerate(order)}
        rows = []
        for a, b in pairs:
            if a in number and b in number:
                move = font.getlength(chr(a) + chr(b)) - font.getlength(chr(a)) - font.getlength(chr(b))
                if abs(move) >= 0.25:
                    rows.append((number[a], number[b], max(-127, min(127, round(move * 16)))))
        rows.sort()
        if rows:
            c_file += ["static const uint16_t pairs[] = {" + ",".join("%d,%d" % r[:2] for r in rows) + "};",
                       "static const int8_t moves[] = {" + ",".join(str(r[2]) for r in rows) + "};",
                       "static const lv_font_fmt_txt_kern_pair_t kern = {.glyph_ids = pairs, .values = moves, .pair_cnt = %d, .glyph_ids_size = 1};" % len(rows), ""]
            kern = "&kern, .kern_scale = 16"
    c_file += ["static const lv_font_fmt_txt_dsc_t all = {.glyph_bitmap = bitmap, .glyph_dsc = letters, .cmaps = maps, .kern_dsc = %s, .cmap_num = %d, .bpp = 4, .kern_classes = 0, .bitmap_format = 0};" % (kern, len(maps)), "",
               "const lv_font_t %s = {.get_glyph_dsc = lv_font_get_glyph_dsc_fmt_txt, .get_glyph_bitmap = lv_font_get_bitmap_fmt_txt, .line_height = %d, .base_line = %d, .subpx = LV_FONT_SUBPX_NONE, .underline_position = -2, .underline_thickness = 1, .static_bitmap = 0, .dsc = &all, .fallback = NULL, .user_data = NULL};" % (name, line, base), ""]
    (HERE / "fonts" / (name + ".c")).write_text("\n".join(c_file), "utf-8")
    return len(data) + 8 * len(codes)


def main():
    total = 0
    common = "ATVWYFLPR"
    pairs = [(ord(a), ord(b)) for a in common + "Tvwyrkf" for b in "aceoquvwyAOTVWYs.,'’-" if a != b]
    for name, (size, weight, letters) in FONTS.items():
        verse = name.startswith("verse")
        font = ImageFont.truetype(str(SOURCE / ("Fraunces-Italic.ttf" if verse else "Nunito.ttf")), size)
        font.set_variation_by_axes([14 if size < 24 else 22, weight, 100, 0] if verse else [weight])          # made for this size, how bold, how soft, and no wild letters
        used = write(name, font, [ord(c) for c in letters], pairs=pairs if size <= 36 else ())
        total += used
        print("%-9s %5.1f kB" % (name, used / 1024))
    codes = dict(line.split() for line in (SOURCE / "MaterialSymbolsRounded.codepoints").read_text().splitlines() if line.strip())
    missing = [v for v in ICONS.values() if v not in codes]
    if missing:
        sys.exit("not in the icon font: %s" % missing)
    for name, size in ICON_SIZES.items():
        font, large = (ImageFont.truetype(str(SOURCE / "MaterialSymbolsRounded.ttf"), s) for s in (size, size * 8))
        axes = [a.get("name", b"").decode() if isinstance(a.get("name"), bytes) else str(a.get("name")) for a in font.get_variation_axes()]
        want = {"Fill": 1, "Grade": 0, "Optical Size": min(48, max(20, size)), "Weight": 500}
        for f in (font, large):
            f.set_variation_by_axes([want.get(a, 0) for a in axes])
        used = write(name, font, [int(codes[v], 16) for v in ICONS.values()], line=size, base=0, large=large)
        total += used
        print("%-9s %5.1f kB" % (name, used / 1024))
    lines = ["// made by tools/make_fonts.py, do not edit", "#pragma once", '#include "lvgl.h"', ""]
    lines += ["LV_FONT_DECLARE(%s)" % n for n in list(FONTS) + list(ICON_SIZES)] + [""]
    for ours, theirs in ICONS.items():
        text = "".join("\\x%02X" % b for b in chr(int(codes[theirs], 16)).encode())
        lines.append('#define ICON_%s "%s"' % (ours.upper(), text))
    (HERE / "fonts" / "fonts.h").write_text("\n".join(lines) + "\n", "utf-8")
    print("together  %5.1f kB" % (total / 1024))


if __name__ == "__main__":
    main()
