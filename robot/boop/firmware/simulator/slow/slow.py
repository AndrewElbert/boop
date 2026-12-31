"""slow.py - what a picture costs on the real chip

With its slow memory. It plays the day of tools/day.mjs on the simulated chip while slow.c looks on, and makes
time out of what that one has counted. ./simulate.sh slow calls it.

    python slow.py <work folder> [<others>]         plays the day (one to two minutes) and prints a table. In brackets: the time before
    python slow.py <work folder> show asleep 30     once more from the files of the last run: the 30 functions that take the most time while he sleeps
                                                    (or Face, talk, Words ... or big: all pictures that paint half of the glass or more, or made: those that only
                                                    make a screen. The worst ones are there)

A line that is not in the cache costs what its wires need: flash and PSRAM have four of them with 80 MHz, so half a byte for each clock, after 14 to 20 clocks for
the address. That is reckoned, not measured. What nobody can reckon: the caches do not belong to the drawing alone. The listener for "Hi, Stack Chan", the microphone
and the Wi-Fi throw its lines out, and nobody simulates them here. So "others" is the one number that was fitted to the real robot: after 75000 instructions of the
drawing everything is gone. With that a picture takes 16.0 ms awake and 28.8 asleep. The real ones took 16.0 and 33.5 on December 28 (`load` in the pulse: 30 % of
the time for 18.7 pictures a second, 41 % for 12.2). With 0 it is alone in the chip: 9.8 and 17.2.

So trust the comparison of two runs, and which function is on top. Do not trust the last ten percent, and not a change that only moves lines between the caches."""
import csv
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

DATA, BACK, CODE = 1.85, 1.75, 1.10                                             # microseconds: to get a line of data, to write one back, to get a line of code
KINDS = ["Face", "Words", "Trains", "Weather", "Today", "Timers", "Weekend", "Food", "Music", "Dance", "Drawing", "pop-up", "asleep", "nothing", "talk", "made", "big"]
HALF, MADE, BIG = 320 * 240 // 2, KINDS.index("made"), KINDS.index("big")        # as in slow.c
assert (len(KINDS), MADE) == tuple(int(n) for n in re.search(r"CLASSES = (\d+), MADE = (\d+)", (Path(__file__).parent / "slow.c").read_text()).groups()), "KINDS here and the numbers in slow.c differ"
work = Path(sys.argv[1]).resolve()
here = Path(__file__).resolve().parent


def ms(c):                                                                      # c: instructions, their clocks, lines of data, written back, of code
    return (c[1] / 240 + c[2] * DATA + c[3] * BACK + c[4] * CODE) / 1000


def run(others):
    if (work / "frames.csv").exists():
        shutil.copy(work / "frames.csv", work / "before.csv")
    subprocess.run(["node", str(here.parents[2] / "tools/day.mjs"), str(work)], check=True, stdout=subprocess.DEVNULL)
    began = time.time()
    chip = subprocess.run(
        ["docker", "run", "--rm", "--network", "none", "--cpus", "3", "-v", f"{work}:/work", "boop-simulator-slow", "timeout", "1500", "qemu-system-xtensa", "-nographic", "-machine", "esp32s3", "-m", "8M",
         "-drive", "file=/work/flash.bin,if=mtd,format=raw", "-global", "driver=timer.esp32s3.timg,property=wdt_disable,value=true", "-semihosting", "-no-reboot", "-icount", "2",
         "-plugin", f"/opt/slow.so,names=/work/names.txt,out=/work,others={others}"], capture_output=True, text=True, errors="replace")
    said = chip.stdout + chip.stderr
    (work / "chip.log").write_text(said)
    for line in said.splitlines():
        if line.startswith(("WRONG", "slow:")) or "Guru Meditation" in line or "abort()" in line or "Backtrace" in line or "assert" in line:
            print(line)
    print(f"the simulated chip stopped after {time.time() - began:.0f} s with code {chip.returncode}")
    return chip.returncode


def pictures(name):
    rows = {}
    if (work / name).exists():
        for r in csv.reader((work / name).open()):
            p = [int(x) for x in r[1:]]
            rows.setdefault(int(r[0]), []).append(p)
            if p[1] >= HALF or p[1] == 1:
                rows.setdefault(BIG if p[1] >= HALF else MADE, []).append(p)
    return rows


def table():
    rows, before = pictures("frames.csv"), pictures("before.csv")
    print("\n           pictures strips points | ms for one: think paint    all  (before)  worst (before) | a strip:   ms instructions clocks for one  lines of data, back, code | ms on the wire")
    for k in sorted(rows, key=lambda k: (KINDS[k] not in ("Face", "talk", "asleep"), k)):
        p, old = rows[k], before.get(k)
        n = len(p)
        mean = [sum(v[i] for v in p) / n for i in range(12)]
        whole = [ms([v[2 + i] + v[7 + i] for i in range(5)]) for v in p]
        was = [ms([v[2 + i] + v[7 + i] for i in range(5)]) for v in old] if old else []
        s, both = mean[0] or 1, [mean[2 + i] + mean[7 + i] for i in range(5)]
        print(f"{KINDS[k]:10s} {n:8d} {mean[0]:6.2f} {mean[1]:6.0f} | {ms(mean[2:7]):17.2f} {ms(mean[7:12]):5.2f} {sum(whole) / n:6.2f}  " + (f"{'(%.2f)' % (sum(was) / len(was)):>8s}" if was else " " * 8) + f" {max(whole):6.1f} " + (f"{'(%.1f)' % max(was):>8s}" if was else " " * 8) +
              f" | {sum(whole) / n / s:14.2f} {both[0] / s:12.0f} {both[1] / both[0]:14.2f} {both[2] / s:14.0f} {both[3] / s:5.0f} {both[4] / s:5.0f} | {mean[1] * 0.0004 + mean[0] * 0.03:8.2f}")


def functions(kind, most):
    n = len(pictures("frames.csv").get(KINDS.index(kind), []))
    rows = [[int(x) for x in r[1:11]] + [",".join(r[13:])] for r in csv.reader((work / "functions.csv").open()) if int(r[0]) == KINDS.index(kind)]
    if not n:
        return
    print(f"{kind}: microseconds for a picture ({n} pictures), and how many instructions, clocks and missing lines")
    for title, at in (("by itself", 0), ("with all that it calls", 5)):
        print(f"\n  {title:22s}   us instructions   clocks   data   back   code")
        for r in sorted(rows, key=lambda r: -ms(r[at:at + 5]))[:most]:
            print(f"  {ms(r[at:at + 5]) * 1000 / n:27.0f} {r[at] / n:12.0f} {r[at + 1] / n:8.0f} {r[at + 2] / n:6.1f} {r[at + 3] / n:6.1f} {r[at + 4] / n:6.1f}   {r[10][:150]}")


if sys.argv[2:3] == ["show"]:
    functions(sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 20)
    sys.exit()
code = run(int(sys.argv[2]) if len(sys.argv) > 2 else 75000)
table()
sys.exit(code)
