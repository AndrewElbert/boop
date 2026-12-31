"""hot.py - the functions that a picture waits for go into the fast memory. This makes the list of them, and looks whether the finished program follows it.

The program lies in the flash and comes through a cache of 32 kB, which everybody in the chip shares. What was thrown out has to be fetched again, 32 bytes in about
1.1 microseconds, and the drawing stands still for so long. What lies in the fast memory is always there. But that memory is small, and the voice and the Wi-Fi need
it, too. So only the functions that save the most for their size, as the slow chip has counted it (simulator/slow).

    python3 hot.py make <build> 24      writes the list anew, for 24 kB: components/boop/hot.lf. <build> is the folder where "simulate.sh slow" has played the day.
                                        Was that with a list, or has the program changed since? Then it plays the day once more, without one: some minutes
    python3 hot.py look <map>           does the finished program have them all inside? build.sh asks that every time
    python3 hot.py none                 empties the list. build.sh does not take that: a face without it needs twice as long

If build.sh says that some are missing: somebody has changed a function or its name. Nothing is broken, but a picture takes longer. The first line makes it good again:
then build, and "simulate.sh slow" shows what it brings."""
import ast
import collections
import csv
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
LIST = HERE / "components/boop/hot.lf"
EMPTY = "# No list yet, or emptied to make a new one: tools/hot.py\n"
KINDS = ast.literal_eval(re.search(r"^KINDS = (\[.*\])$", (HERE / "simulator/slow/slow.py").read_text(), re.M)[1])       # what the numbers in the measured day mean. By name: a new screen moves the numbers
NAMES = {KINDS.index(k): words for k, words in (("Face", "his face"), ("talk", "a talk"), ("big", "big pictures"), ("Dance", "a dance"), ("asleep", "asleep"))}
COUNTS = dict(zip(NAMES, (0.3, 0.3, 0.15, 0.15, 0.1)))                          # most of all what somebody looks at, and then what is the most work. big: half the glass or more, so every page that opens
BIG = KINDS.index("big")
DATA, BACK, CODE, HALF = 1.85, 1.75, 1.10, 320 * 240 // 2                       # as in slow.py: microseconds to get a line of data, to write one back, to get a line of code; what a big picture is
FOREIGN = ("libm.a", "libc.a", "libgcc.a")                                      # come with the compiler. The linker generator does not look into them: it only takes a whole file of theirs, and says nothing about a name


def pieces(file):                                                               # every piece of code in the map: where it lies, how big it is, what it is called
    name, inside = None, None
    for line in open(file, errors="replace"):
        if re.match(r"\.\w", line):
            inside = line.split()[0]
        m = re.match(r" (\.(?:text|literal)\S*)?\s+0x([0-9a-f]+)\s+0x([0-9a-f]+) \S*?(lib[^/\s]+\.a)\((\S+)\)$", line)
        if m and (m[1] or name) and int(m[3], 16):
            yield inside, m[1] or name, int(m[2], 16), int(m[3], 16), m[4], m[5].split(".")[0]
        alone = re.match(r" (\.(?:text|literal)\S*)$", line)                    # a long name has a line for itself, and the numbers follow in the next one
        name = alone[1] if alone else None


def fits(build):                                                                # a finished day, played by the program as it is now, and without a list: what lies inside waits for nothing
    day, program = build / "slow/functions.csv", build / "simulator/boop-simulator.map"
    own = [HERE / "settings.defaults"] + [f for d in ("components", "simulator", "../src", "../fonts") for f in (HERE / d).rglob("*") if f.is_file() and f != LIST]
    return (day.exists() and program.exists() and max(f.stat().st_mtime for f in own + [program]) < day.stat().st_mtime
            and not any(where == ".iram0.text" and lib == "libboop.a" for where, _, _, _, lib, _ in pieces(program)))


def make(build, kB):
    build, code = Path(build).resolve(), {}
    if not fits(build):
        print("First the day has to be played without a list. That takes some minutes", flush=True)
        old, played = LIST.read_text(), False
        LIST.write_text(EMPTY)
        try:
            played = not subprocess.run([str(HERE / "simulate.sh"), "slow"], env={**os.environ, "BOOP_BUILD": str(build)}).returncode
        finally:                                                                # also when somebody stops it
            if not played:
                LIST.write_text(old)
        if not played:
            sys.exit("The day could not be played. The list is as it was")
    size = collections.Counter()                                                # with the numbers that belong to a function (.literal): they move together
    for _, name, at, n, lib, file in pieces(build / "simulator/boop-simulator.map"):
        what = (lib, file, "" if lib in FOREIGN else name.split(".", 2)[2] if name.count(".") > 1 else "?")
        size[what] += n
        if name.startswith(".text"):
            code[at] = what
    time = collections.Counter()
    for r in csv.reader(open(build / "slow/frames.csv")):                       # screen, strips, points, the five costs of thinking, and of painting
        c = [int(r[i]) + int(r[i + 5]) for i in range(3, 8)]
        for kind in [int(r[0])] + [BIG] * (int(r[2]) >= HALF):
            time[kind] += c[1] / 240 + c[2] * DATA + c[3] * BACK + c[4] * CODE
    waits, strange = [collections.defaultdict(collections.Counter) for _ in range(2)]                                     # each function: for which part of a picture's time it waits, for each kind of picture
    for r in csv.reader(open(build / "slow/functions.csv")):                    # screen, the five costs of the function itself, five with all that it calls, address, size, name
        kind, us, what = int(r[0]), int(r[5]) * CODE, code.get(int(r[11], 16))
        if kind in COUNTS and what and what[0] != "libmain.a":                  # libmain: the simulator's own part, the robot has another one
            (waits if re.fullmatch(r"\w*", what[2]) else strange)[what][kind] += us / time[kind]
    def worth(parts): return sum(COUNTS[kind] * part for kind, part in parts.items())
    left, took = kB * 1024, []
    for what, parts in sorted(waits.items(), key=lambda w: -worth(w[1]) / size[w[0]]):
        if worth(parts) > 1e-4 and size[what] <= left:
            left -= size[what]
            took.append(what)
    def saved(of): return ", ".join(f"{NAMES[kind]} {100 * sum(parts[kind] for parts in of):.0f} %" for kind in COUNTS)
    text = [f"# Written by tools/hot.py, not by hand: the functions that a picture waits for. They lie in the fast memory, {kB - left / 1024:.1f} kB.",
            f"# So much of a picture's time was waiting for them, on the slow chip: {saved([waits[w] for w in took])}",
            f"# After a change of the drawing, or when build.sh misses some of them, this makes it anew: python3 tools/hot.py make <build> {kB}    (<build>: where simulate.sh slow has played)"]
    for lib in sorted({w[0] for w in took}):
        text += ["", f"[mapping:hot_{re.sub('[^a-z0-9]', '_', lib[3:-2])}]", f"archive: {lib}", "entries:"]
        text += [f"    {file}{':' * bool(name)}{name} (noflash_text)" for _, file, name in sorted(w for w in took if w[0] == lib)]
    LIST.write_text("\n".join(text) + "\n")
    print(f"{len(took)} functions, {kB - left / 1024:.1f} kB. Without waiting for them a picture takes less time: {saved([waits[w] for w in took])}")
    print(f"All the waiting for code: {saved(list(waits.values()) + list(strange.values()))}. Now build and measure")
    for (lib, file, name), parts in sorted(strange.items(), key=lambda w: -worth(w[1]))[:5]:
        if worth(parts) > 1e-3:
            print(f"  can not be on the list, because the linker generator only knows letters, digits and _ : {100 * worth(parts):.1f} % {lib} {file} {name}")


def look(file):
    there = collections.defaultdict(int)
    for inside, name, _, n, lib, obj in pieces(file):
        if inside == ".iram0.text":
            there[lib, obj, ""] += n
            there[lib, obj, name.split(".", 2)[-1]] += n
    lib, wanted = None, []
    for line in LIST.read_text().splitlines():
        lib = line.split()[1] if line.startswith("archive:") else lib
        m = re.match(r"    ([\w-]+):?(\w*) \(", line)
        wanted += [(lib, m[1], m[2])] if m else []
    lost = [w for w in wanted if not there.get(w)]
    for lib, obj, name in lost:                                                 # the linker says nothing about them
        print(f"WARNING: not in the fast memory any more, because it is gone or has a new name: {lib} {obj} {name}")
    if lost:
        print("Nothing is broken, but a picture takes longer. How to make the list anew: see the head of components/boop/hot.lf")
    if not wanted:
        print("The list of hot functions is empty, so all of them wait for the flash")
        sys.exit(1)
    size = sum(there.get(w, 0) for w in wanted)
    print(f"{len(lost)} OF {len(wanted)} HOT FUNCTIONS ARE LOST, {size} bytes are inside" if lost else f"{len(wanted)} hot functions inside, {size} bytes")
    sys.exit(len(lost) * 5 > len(wanted))                                       # more than a fifth: that is no slip any more, the list belongs to another program. build.sh stops


if sys.argv[1:2] == ["none"]:
    LIST.write_text(EMPTY)
elif sys.argv[1:2] == ["make"] and len(sys.argv) == 4:
    make(sys.argv[2], int(sys.argv[3]))
elif sys.argv[1:2] == ["look"] and len(sys.argv) == 3:
    look(sys.argv[2])
else:
    sys.exit(__doc__)
