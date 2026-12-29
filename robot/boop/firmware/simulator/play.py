"""play.py - runs the program that simulate.sh built on a simulated ESP32-S3, and compares its pictures with those of the browser version.

    python play.py <work folder> [count]

"count": the simulator's clock runs by instructions, 4 nanoseconds each. The times it prints then say how much work the chip has, always the same
numbers for the same program. The real chip needs longer: it also waits for its slow outer memory, which nobody simulates here.

The work folder holds flash.bin and gets the tape and the pictures. A picture may differ a little: the chip rounds some numbers in another way, so an edge can be one
step lighter or darker. What must not happen: a shape at another place, or another text."""
import json
import subprocess
import sys
import time
from pathlib import Path

from PIL import Image, ImageChops

work = Path(sys.argv[1]).resolve()
count = sys.argv[2:] == ["count"]
if count:
    work = work / "count"
boop = Path(__file__).resolve().parents[2]
ours, theirs, flash = work / "chip", work / "browser", Path(sys.argv[1]).resolve() / "flash.bin"
for folder in (ours, theirs):
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("*"):
        old.unlink()

subprocess.run(["node", str(boop / "tools/shoot.mjs"), str(theirs)], check=True, stdout=subprocess.DEVNULL)
started = time.time()
chip = subprocess.run(
    ["docker", "run", "--rm", "--network", "none", "--cpus", "3", "-v", f"{work}:/work", "-v", f"{flash}:/work/flash.bin", "-v", f"{theirs / 'tape.txt'}:/work/tape.txt:ro", "-v", f"{ours}:/work/out", "boop-simulator",
     "timeout", "900", "qemu-system-xtensa", "-nographic", "-machine", "esp32s3", "-m", "8M", "-drive", "file=/work/flash.bin,if=mtd,format=raw",
     "-global", "driver=timer.esp32s3.timg,property=wdt_disable,value=true", "-semihosting", "-no-reboot"] + (["-icount", "2"] if count else []),
    capture_output=True, text=True, errors="replace")
said = chip.stdout + chip.stderr
(work / "chip.log").write_text(said)
for line in said.splitlines():
    if line.startswith(("RESULT", "WRONG")) or "Guru Meditation" in line or "abort()" in line or "Backtrace" in line or "assert" in line:
        print(line)
print(f"the simulated chip stopped after {time.time() - started:.0f} s with code {chip.returncode}")

names, bad = json.loads((theirs / "names.json").read_text()), 0
for i, name in enumerate(names):
    file = ours / f"{i:02d}.565"
    if not file.exists():
        print(f"WRONG no picture of: {name}")
        bad += 1
        continue
    mine = Image.frombytes("RGB", (320, 240), file.read_bytes(), "raw", "BGR;16")
    wanted = Image.frombytes("RGBA", (320, 240), (theirs / f"{i:02d}.rgba").read_bytes()).convert("RGB")
    r, g, b = ImageChops.difference(mine, wanted).split()
    far = ImageChops.lighter(ImageChops.lighter(r, g), b).histogram()                    # how many points are how far away, 0 to 255
    off, most = sum(far[33:]), max(v for v in range(256) if far[v])
    mine.save(ours / f"{i:02d}.png")
    if off > 60:
        print(f"WRONG {name}: {off} of 76800 points look different")
        wanted.save(ours / f"{i:02d}-browser.png")
        bad += 1
    elif most > 9:
        print(f"ok    {name}: {76800 - far[0]} points differ a little, at most by {most} of 255")
print(f"{len(names) - bad} of {len(names)} pictures are the same as in the browser")
sys.exit(1 if bad or chip.returncode else 0)
