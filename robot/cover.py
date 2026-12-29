"""cover.py - the picture of an album, small enough for Boop's screen (96 x 96 points, two bytes each) and for the phone page (a little JPEG).

Nothing had to be installed for this: macOS brings a picture tool of its own, called sips.
"""
import array
import asyncio
import struct
import sys
import tempfile
from pathlib import Path

SIDE = 96
STEPS = (0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5)      # ordered dithering: neighbors round up or down in turn, so 65,000 colors look like more


def squeeze(bmp):
    """A BMP file of 96 x 96 -> two bytes for each point: 5 bits red, 6 green, 5 blue, row by row from the top."""
    (start,), (wide, high, _, bits) = struct.unpack_from("<I", bmp, 10), struct.unpack_from("<iiHH", bmp, 18)
    if (wide, abs(high)) != (SIDE, SIDE) or bits not in (24, 32):
        raise ValueError("a strange picture")
    out, step, row = array.array("H"), bits // 8, (wide * bits + 31) // 32 * 4
    for y in range(SIDE):
        at = start + (y if high < 0 else SIDE - 1 - y) * row
        for x in range(SIDE):
            b, g, r = bmp[at:at + 3]
            d = STEPS[y % 4 * 4 + x % 4]
            out.append((r * 496 // 255 + d >> 4) << 11 | (g * 1008 // 255 + d >> 4) << 5 | b * 496 // 255 + d >> 4)
            at += step
    if sys.byteorder == "big":
        out.byteswap()
    return out.tobytes()


async def _sips(*words):
    process = await asyncio.create_subprocess_exec("/usr/bin/sips", *map(str, words), stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
    try:
        if await asyncio.wait_for(process.wait(), 10):
            raise ValueError("not a picture")
    except asyncio.TimeoutError:
        process.kill()
        raise ValueError("a picture that takes too long") from None


async def make(data):
    """A picture as it came from the internet -> (the points for Boop, a JPEG for the phone). ValueError when it is none."""
    with tempfile.TemporaryDirectory(prefix="cover-") as folder:
        folder = Path(folder)
        (folder / "in").write_bytes(data)
        await asyncio.gather(_sips("-z", SIDE, SIDE, "-s", "format", "bmp", folder / "in", "--out", folder / "small.bmp"),
                             _sips("-z", 240, 240, "-s", "format", "jpeg", "-s", "formatOptions", 65, folder / "in", "--out", folder / "page.jpg"))
        try:
            return await asyncio.to_thread(squeeze, (folder / "small.bmp").read_bytes()), (folder / "page.jpg").read_bytes()
        except (OSError, struct.error, IndexError) as e:
            raise ValueError("not a picture") from e
