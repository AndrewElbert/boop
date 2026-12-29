"""boot_test.py - can a program of ours leave Boop dead? Plays every accident on a simulated chip that starts with Boop's real bootloader.

    python3 boot_test.py            all cases, about two minutes (the first time it also builds the programs, that takes some minutes)
    python3 boot_test.py d h2       only these: all that begin with d, and h2

A second copy of this folder needs its own place for what it builds: BOOP_BUILD=/some/folder python3 boot_test.py
Nothing goes to the robot, there are only files. The bootloader, the partition table, the boot entries (otadata) and the old program in ota_0 are the
real ones, from the copy of Boop's flash. The area with the Wi-Fi password is never read, it is empty here. A stand-in (boot/main/main.c) plays our
program in ota_0 and M5Stack's original in ota_1. The console of every case stays in tools/robot/build/boot/cases.

"0t crash 1v 1v 1v" is one life from power on to power off. Every start is the slot (0 is ours in ota_0, 1 the original in ota_1) and its state in the
boot entries (t on trial, v valid, a aborted). In between stands why the chip restarted, if it was not simply told to. And there is
    0x          the bootloader looked at ota_0 and refused it
    complaint   the task watchdog wrote to the console and did nothing else
    stuck       nothing happens any more, somebody has to switch Boop off and on
    lost        the same, but the bootloader itself stands still. The real chip has a watchdog for that, the simulated one does not: after 9 seconds
                it would start again, so what the next life shows happens by itself"""
import os
import re
import struct
import subprocess
import sys
import time
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE, HOME = Path(__file__).resolve().parent, Path.home() / "homelab"
TOOLS, COPY = HOME / "tools/robot", HOME / "backups/stackchan/stackchan-2026-12-27-read1.bin"
BUILDS = Path(os.environ.get("BOOP_BUILD") or TOOLS / "build")
if not os.environ.get("BOOP_BUILD") and HERE != HOME / "robot/boop/firmware/simulator":
    sys.exit("STOP: this is a second copy of the project. It needs a place of its own for what it builds: BOOP_BUILD=/some/folder")
BUILD = BUILDS / "boot"
SECTOR, OTA_0, OTA_1, SLOT, OLD_PROGRAM = 0x1000, 0x20000, 0x510000, 0x4f0000, 3790288                  # M5Stack's 1.5.1 is so long
ENTRY_A, ENTRY_B = 0xd000, 0xe000
NEW, TRIAL, VALID, BAD, ABORTED = range(5)


# ---------------------------------------------------------------- what is in the flash
def copy(start, size):
    assert start + size <= 0x9000 or ENTRY_A <= start and start + size <= 0xf000 or OTA_0 <= start and start + size <= OTA_1 + SLOT, "not this area"
    with open(COPY, "rb", buffering=0) as f:                                    # without a buffer, so not one byte more is read
        f.seek(start)
        return f.read(size)


def entry(sequence, state, wrong=0):
    """The 32 bytes of a boot entry: the sequence (1, 3, 5 mean ota_0, 2, 4, 6 mean ota_1, the highest wins), an empty label, the state, a checksum."""
    number = struct.pack("<I", sequence)
    return number + b"\xff" * 20 + struct.pack("<II", state, zlib.crc32(number, 0xffffffff) ^ wrong)


def entries(flash):
    def one(e):
        sequence, state, check = struct.unpack("<I20xII", e)
        name = ["new", "trial", "valid", "bad", "aborted"][state] if state < 5 else "?"
        return "empty" if sequence == 0xffffffff else f"{sequence} {name}" + ("" if e == entry(sequence, state) else " with a wrong checksum")
    return ", ".join(one(bytes(flash[at:at + 32])) for at in (ENTRY_A, ENTRY_B))


# Changes, as esptool would make them: every one is a function that gets the flash
def put(at, data):
    return lambda flash: flash.__setitem__(slice(at, at + len(data)), data)


def erase(at, size=SECTOR):
    return put(at, b"\xff" * size)


def boot(sequence, state=NEW, at=ENTRY_A, wrong=0):
    return put(at, entry(sequence, state, wrong).ljust(SECTOR, b"\xff"))


def say(words, slot=OTA_0):                                                     # tells the stand-in in this slot who it is and what it does
    return put(slot + SLOT - SECTOR, words.encode().ljust(SECTOR, b"\0"))


def flip(at):
    return lambda flash: flash.__setitem__(at, flash[at] ^ 1)


def ours(words):
    return [put(OTA_0, stand_in), say("ours " + words), boot(3)]


def original(words):
    return say("original " + words, OTA_1)


def today():
    flash = bytearray(b"\xff") * 0x1000000
    for start, size in (0, 0x9000), (ENTRY_A, 2 * SECTOR), (OTA_0, OLD_PROGRAM):
        put(start, copy(start, size))(flash)
    put(OTA_1, stand_in)(flash), original("confirm again off")(flash)           # "confirm" is what the real original does after 20 seconds
    return flash


# ---------------------------------------------------------------- the cases: what is changed before the power comes on, what must happen, the entries after it
def cases():
    half = put(OTA_0, stand_in[:len(stand_in) // 2])
    second = 32 + struct.unpack("<I", stand_in[28:32])[0]                       # here is the header of the program's second part: its address and length
    torn = [put(OTA_0, stand_in[:second]), put(OTA_0 + second, copy(0x67d30, 8))]           # and these 8 bytes of the old 1.5.1 are where our real screen
    stays, gone = "1v 1v 1v", "0t crash 1v 1v 1v"                               # program has its own. As a header they mean "2 GB to skip"
    good = (ours("1 valid again off"), "0t 0v 0v", "3 valid, 2 valid")
    return {
        "a": ("Boop as it is today", ([], stays, "1 valid, 2 valid")),
        "b": ("our program is written, then the cable comes out: no boot entry yet", (ours("crash")[:2], stays, "1 valid, 2 valid")),
        "c": ("only half of our program is written, no boot entry", ([half, say("ours crash")], stays, "1 valid, 2 valid")),
        "d1": ("half of our program in an empty slot, but the boot entry is there",
               ([erase(OTA_0, SLOT), half, boot(3)], "0x " + stays, "3 aborted, 2 valid"), ([], stays, "3 aborted, 2 valid")),
        "d2": ("a single bit of our program is wrong", (ours("crash") + [flip(OTA_0 + 100000)], "0x " + stays, "3 aborted, 2 valid")),
        "d3": ("the boot entry is there, but the slot is empty", ([erase(OTA_0, SLOT), boot(3)], "0x " + stays, "3 aborted, 2 valid")),
        "d4": ("half of our program over the old one, and the boot entry: the leftovers confuse the bootloader, but only once",
               (torn + [boot(3)], "lost", "3 trial, 2 valid"), ([], stays, "3 aborted, 2 valid")),
        "d5": ("ours is valid, and writing a newer one over it stops halfway: DEAD, until the cable takes the boot entry away",
               good, (torn, "lost", "3 valid, 2 valid"), ([], "lost", "3 valid, 2 valid"), ([erase(ENTRY_A)], stays, "empty, 2 valid")),
        "d6": ("the same in the right order: first the boot entry goes, then the program is written, then comes the new entry",
               good, ([erase(ENTRY_A)] + torn, stays, "empty, 2 valid"), good),
        "e": ("our program is good: it marks itself valid and stays", good, ([], "0v 0v 0v", "3 valid, 2 valid")),
        "f": ("it crashes at once", (ours("crash"), gone, "3 aborted, 2 valid"), ([], stays, "3 aborted, 2 valid")),
        "g": ("it crashes after two seconds, before it marked itself", (ours("2 crash"), gone, "3 aborted, 2 valid"), ([], stays, "3 aborted, 2 valid")),
        "h1": ("it hangs with interrupts off", (ours("2 hang"), "0t interrupt-watchdog " + stays, "3 aborted, 2 valid")),
        "h2": ("it is stuck in a loop with interrupts on: nothing restarts Boop, only switching it off and on helps",
               (ours("loop"), "0t complaint stuck", "3 trial, 2 valid"), ([], stays, "3 aborted, 2 valid")),
        "h3": ("the same, but it began with safe_start(): the trial ends after 5 seconds", (ours("safe loop good"), "0t " + stays, "3 aborted, 2 valid")),
        "h4": ("it gets stuck after it was valid. It began with safe_start(): the watchdog bites, and the fifth time brings the original back",
               (ours("safe good restart / safe loop"), "0t 0v" + 5 * " complaint task-watchdog 0v" + " " + stays, "3 bad, 2 valid")),
        "i1": ("it restarts by itself before it is valid", (ours("1 restart"), "0t " + stays, "3 aborted, 2 valid")),
        "i2": ("the same, but it began with safe_start(): a restart on purpose is no crash, it stays", (ours("safe 1 restart / safe again off"), "0t 0v 0v", "3 valid, 2 valid")),
        "i3": ("it restarts again and again on purpose, and is never fine: after eight times the original is back",
               (ours("safe restart / safe restart"), "0t" + 8 * " 0v" + " " + stays, "3 bad, 2 valid")),
        "i4": ("five crashes, but every time it had run well for long: it stays",
               (ours("safe good restart / safe again-crash"), "0t 0v" + 6 * " crash 0v", "3 valid, 2 valid")),
        "j": ("the power goes off before it is valid", (ours("1 off"), "0t", "3 trial, 2 valid"), ([], stays, "3 aborted, 2 valid")),
        "k1": ("the way back: the sector 0xd000 is erased", good, ([erase(ENTRY_A)], stays, "empty, 2 valid")),
        "k2": ("the way back with an entry 4 in the sector 0xd000", good, ([boot(4)], "1t 1v 1v", "4 valid, 2 valid")),
        "k3": ("the same, but the power goes off before the original has confirmed itself: still the original, because entry 2 is there", good,
               ([boot(4), original("1 off")], "1t", "4 trial, 2 valid"), ([original("confirm again off")], "1a 1a 1a", "4 aborted, 2 valid")),
        "k4": ("the way back from inside: safe_go_back()", (ours("1 valid restart / back"), "0t 0v " + stays, "3 bad, 2 valid")),
        "k5": ("the way back as ESP-IDF does it, with an entry 4 in the other sector", (ours("1 valid switch"), "0t 1t 1v 1v", "3 valid, 4 valid")),
        "k6": ("the same, but the power goes off before the original has confirmed itself: ours is back",
               ([original("1 off")] + ours("1 valid switch / again off"), "0t 1t", "3 valid, 4 trial"), ([], "0v 0v 0v", "3 valid, 4 aborted")),
        "l1": ("it crashes again and again after it was valid: nobody steps in, until the sector 0xd000 is erased",
               (ours("1 valid restart / crash"), "0t 0v crash 0v ...", "3 valid, 2 valid"), ([erase(ENTRY_A)], stays, "empty, 2 valid")),
        "l2": ("the same, but it began with safe_start(): the fifth crash in a row brings the original back",
               (ours("safe 1 good restart / safe crash"), "0t 0v" + 5 * " crash 0v" + " " + stays, "3 bad, 2 valid"), ([], stays, "3 bad, 2 valid")),
        "m1": ("the boot entry has a wrong checksum", (ours("crash") + [boot(3, wrong=1)], stays, "3 new with a wrong checksum, 2 valid")),
        "m2": ("both boot entries are erased: ota_0 starts without a trial, and nobody steps in when it crashes",
               (ours("crash") + [erase(ENTRY_A), erase(ENTRY_B)], "0v crash 0v ...", "1 valid, empty")),
        "m3": ("the same, but it began with safe_start()",
               (ours("safe crash") + [erase(ENTRY_A), erase(ENTRY_B)], "0v" + 5 * " crash 0v" + " 1t 1v 1v", "1 valid, 2 valid")),
        "m4": ("the boot entry says valid instead of new, as ESP-IDF's otatool.py writes it: no trial, and nobody steps in when it crashes",
               (ours("crash") + [boot(3, VALID)], "0v crash 0v ...", "3 valid, 2 valid")),
        "n": ("after a crash the repaired program gets the same boot entry again", (ours("crash"), gone, "3 aborted, 2 valid"), good),
        "r": ("our real screen program: it starts, finds its memory and stops because it has no tape. It never marked itself, so the original is next",
              ([put(OTA_0, screens), boot(3)], "0t no-tape", "3 trial, 2 valid"), ([], stays, "3 aborted, 2 valid")),
    }


# ---------------------------------------------------------------- one life of the chip
def seen(console, flash, code):
    """What the console said, in short words. Whatever does not fit together makes a word with a question mark, so the case fails."""
    said, loaded, began, bootloader = [], None, entries(flash), False
    for line in console.splitlines():
        if "2nd stage bootloader" in line:
            bootloader = True
        elif m := re.search(r"Loaded app from partition at offset 0x(\w+)", line):
            bootloader = False
            said += [f"{loaded}?"] if loaded else []                            # the one before did not say a word
            loaded = {"20000": "0", "510000": "1"}.get(m[1], m[1])
        elif m := re.search(r"OTA app partition slot (\d) is not bootable", line):
            said.append(m[1] + "x")
        elif m := re.match(r"START ota_(\d) (\S+) (\S+) after (\S+), psram (\d+)$", line):
            slot, name, state, why, memory = m.groups()
            fits = slot == loaded and name == ("ours", "original")[int(slot)] and memory == str(8 << 20)
            said += ([] if why in ("power", "restart") else [why]) + [slot + state[0] + ("" if fits else "?")]
            loaded = None
        elif line == "WRONG no tape":                                           # the screen program does not say START
            said += [loaded + {"3 trial": "t"}.get(began.split(",")[0], "?"), "no-tape"]
            loaded = None
        elif "Task watchdog got triggered" in line and said[-1:] != ["complaint"]:
            said.append("complaint")
        elif line.startswith("WRONG"):
            said.append(line + "?")
    said += [f"{loaded}?"] if loaded else []
    if console.count("Loaded app from") != console.count("Found 8MB PSRAM device"):
        said.append("memory?")
    if code == 124:                                                             # the time was up
        said.append("lost" if bootloader else "stuck")
    elif code != (2 if "no-tape" in said else 0):
        said.append(f"simulator ended with {code}?")
    return re.sub(r"( crash 0v)\1{8,}$", r"\1 ...", " ".join(said))


def life(folder, flash, seconds):
    """Power on, and off again when the program says so or the time is up. Returns the console, the flash after it, and how the simulator ended."""
    (folder / "flash.bin").write_bytes(flash)
    chip = subprocess.run(["docker", "run", "--rm", "--network", "none", "--cpus", "1", "-v", f"{folder}:/work", "boop-simulator", "timeout", str(seconds),
                           "qemu-system-xtensa", "-nographic", "-machine", "esp32s3", "-m", "8M", "-drive", "file=/work/flash.bin,if=mtd,format=raw", "-semihosting",
                           "-accel", "tcg,thread=single"], capture_output=True)                 # with two threads the simulator itself crashes at times
    if chip.returncode in (125, 126, 127):
        raise RuntimeError("the simulator does not start: " + chip.stderr.decode(errors="replace"))
    return (chip.stdout + b"\n" + chip.stderr).decode(errors="replace").replace("\r", ""), bytearray((folder / "flash.bin").read_bytes()), chip.returncode


def play(name):
    title, *lives = all_cases[name]
    folder, flash, lines, log = BUILD / "cases" / name, today(), [], ""
    folder.mkdir(parents=True, exist_ok=True)
    for changes, wanted, wanted_entries in lives:
        for change in changes:
            change(flash)
        console, after, code = life(folder, flash, {"lost": 12, "stuck": 20}.get(wanted.split()[-1], 150))
        saw, now = seen(console, after, code), entries(after)
        lines.append(f"            {saw}   [{now}]")
        if (saw, now) != (wanted, wanted_entries):
            lines.append(f"      WRONG should be {wanted}   [{wanted_entries}]")
        if after[:ENTRY_A] != flash[:ENTRY_A] or after[ENTRY_B + SECTOR:] != flash[ENTRY_B + SECTOR:]:
            lines.append("      WRONG something was written outside of the boot entries")
        flash, log = after, log + f"\n======== power on, {entries(flash)}\n{console}"
    (folder / "console.txt").write_text(log)
    (folder / "flash.bin").unlink()
    right = not any("WRONG" in line for line in lines)
    return right, "\n".join([f"{'ok   ' if right else 'WRONG'} {name:<3}   {title}", *lines])


# ---------------------------------------------------------------- the programs
def build():
    out, log = BUILD / "stand-in", BUILD / "stand-in.log"
    BUILD.mkdir(parents=True, exist_ok=True)
    make = f"""set -e; exec > "{log}" 2>&1; . "{HERE.parent}/tools/env.sh"; export ESPPORT=/dev/null
        [ "{out}/build.ninja" -nt "{HERE}/boot/sdkconfig.defaults" ] || rm -f "{out}.sdkconfig"
        [ -f "{out}.sdkconfig" ] || idf.py -C "{HERE}/boot" -B "{out}" -DSDKCONFIG="{out}.sdkconfig" -DIDF_TARGET=esp32s3 \\
            -DSDKCONFIG_DEFAULTS="{TOOLS}/stackchan/firmware/sdkconfig.defaults;{HERE}/boot/sdkconfig.defaults" reconfigure
        nice -n 10 ninja -C "{out}" -j 4"""
    if subprocess.run(["bash", "-c", make]).returncode:
        sys.exit("the stand-in cannot be built:\n" + "\n".join(line for line in log.read_text().splitlines() if "rror" in line)[:3000])
    subprocess.run(["env", "ESPPORT=/dev/null", str(HERE.parent / "simulate.sh"), "build"], check=True, stdout=subprocess.DEVNULL)
    return (out / "boop-stand-in.bin").read_bytes(), (BUILDS / "simulator/boop-simulator.bin").read_bytes()


def asks(program):
    """What a program asks of the chip: the bootloader refuses it on a chip of another kind or age. The simulated chip cannot tell, but M5Stack's own program can."""
    return program[2:4], program[8:24], program[32:40], program[208:213]


def good(name):
    """Before a program goes on the robot, "robot trial" asks whether it passed all tests."""
    subprocess.run([str(HOME / "robot/.venv/bin/python"), str(HERE.parents[2] / "trials.py"), "tested", name])


if __name__ == "__main__":
    started = time.time()
    stand_in, screens = build()
    all_cases = cases()
    names = [name for name in all_cases if name.startswith(tuple(sys.argv[1:]) or "")]
    print(f"entry for ota_0, new:   {entry(3, NEW).hex(' ')}\nand its sector 0xd000 is ff behind it. The way back is this sector full of ff\n")
    with ThreadPoolExecutor(3) as three:                                        # three simulators at a time, one processor each
        results = []
        for right, text in three.map(play, names):
            results.append(right)
            print(text, flush=True)
    same = asks(screens) == asks(stand_in) == asks(copy(OTA_1, 288))
    print(f"\n{'ok   ' if same else 'WRONG'}       our programs ask the same of the chip as M5Stack's own 1.6.2 does")
    print(f"{sum(results)} of {len(results)} cases went as they should, in {time.time() - started:.0f} seconds")
    if same and all(results) and not sys.argv[1:]:
        good("boot")
    sys.exit(0 if same and all(results) else 1)
