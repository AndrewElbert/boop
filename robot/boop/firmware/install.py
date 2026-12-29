"""install.py - puts Boop's own program on the robot, and takes it off again. The only file in this project that writes to the robot.

    robot boop look             what is on the robot now. Changes nothing
    robot boop copy <folder>    a second copy of the backup, for example on a USB stick: /Volumes/<name of the stick>
    robot boop copy here        the same in a folder of its own on this Mac (~/Boop backup), to be taken to another device later
    robot boop put              all checks, and nothing else. With --yes behind it: our program goes in and starts
    robot original              M5Stack's program starts again. Ours stays in its place, but sleeps

What is where in the robot's memory:
    0x000000  start program, list of places     never written
    0x009000  settings, Wi-Fi, keys             never written, and never read either
    0x00d000  which place starts                our entry is taken away first and written last, so the robot can always start
    0x020000  place 0                           our program. Before that: an old one of M5Stack's (1.5.1)
    0x510000  place 1                           M5Stack's program. Never written: it is the way back
    0xa00000  pictures and sounds               never written

At its first start our program is on trial: if it crashes, hangs or loses its power in the first minute, the start program takes
M5Stack's again by itself (components/safe_start). simulator/boot_test.py plays all these accidents, simulator/install_test.py plays
this file, both on a simulated chip."""
import argparse
import errno
import fcntl
import hashlib
import json
import os
import plistlib
import re
import select
import signal
import stat
import struct
import subprocess
import sys
import time
import tty
import zlib
from pathlib import Path

HOME = Path.home() / "homelab"
PROGRAM = HOME / "tools/robot/build/boop/stack-chan.bin"
BACKUPS, ROBOT = HOME / "backups/stackchan", str(HOME / "robot/robot")
COPY, TWIN, ID, NOTE = BACKUPS / "stackchan-2026-12-27-read1.bin", BACKUPS / "stackchan-2026-12-27-read2.bin", BACKUPS / "flash-id.txt", BACKUPS / "second-copy.json"
HERE = Path.home() / "Boop backup"                                             # outside of the project, so nothing that goes wrong there can take both copies along
SECTOR, START, SETTINGS, ENTRIES, OURS, ORIGINAL, ROOM, PICTURES, ALL = 0x1000, 0, 0x9000, 0xD000, 0x20000, 0x510000, 0x4F0000, 0xA00000, 0x1000000
NEW, VALID = 0, 2
STATES = {0: "new", 1: "on trial", 2: "good", 3: "bad", 4: "given up"}


class Stop(Exception):
    """A reason not to go on. Nothing has been written when it comes from a check."""


# ---------------------------------------------------------------- which place starts: two entries, the one with the higher number wins
def entry(number, state):
    n = struct.pack("<I", number)
    return n + b"\xff" * 20 + struct.pack("<II", state, zlib.crc32(n, 0xFFFFFFFF))


def read_entry(raw):
    """(number, state) or None. Odd numbers start place 0, even ones place 1."""
    number, state = struct.unpack("<I20xI", raw[:28])
    return (number, state) if number not in (0, 0xFFFFFFFF) and raw[:32] == entry(number, state) else None


def starts(entries):
    """Which place the start program takes at the next start: 0, 1, or None when there is no entry that counts. (One that is still on trial
    has not said that it is fine, so it is given up then.)"""
    good = [e for e in entries if e and e[1] not in (1, 3, 4)]
    return (max(good)[0] - 1) % 2 if good else None


def about(head):
    """What kind of program begins with these 352 bytes."""
    if head[0] != 0xE9 or head[32:36] != b"\x32\x54\xcd\xab":
        return "nothing that could start"
    words = lambda a, n: head[a:a + n].split(b"\0")[0].decode("ascii", "replace")
    return "Boop %s" % words(293, 59) if head[288:293] == b"BOOP " else "M5Stack's %s %s" % (words(80, 32), words(48, 32))


# ---------------------------------------------------------------- the files on this Mac
def sha(data):
    return hashlib.sha256(data).hexdigest()


def md5(data):
    return hashlib.md5(data).hexdigest()


def our_program(path):
    try:
        b = path.read_bytes()
    except OSError:
        raise Stop("There is no program yet. Build it with: ~/homelab/robot/boop/firmware/build.sh")
    if not about(b[:352]).startswith("Boop "):
        raise Stop("%s is not Boop's program but %s." % (path.name, about(b[:352])))
    if len(b) > ROOM or len(b) % 16 or b[23] != 1 or hashlib.sha256(b[:-32]).digest() != b[-32:]:
        raise Stop("Boop's program is not whole. Build it again.")
    return b


def backup():
    """The two readings of December 27 must still be the same. Gives the file: it is read in pieces, and never where the settings are."""
    one, two = sha(COPY.read_bytes()), sha(TWIN.read_bytes())
    if one != two or COPY.stat().st_size != ALL:
        raise Stop("The backup on this Mac has changed. Do not go on.")
    return one


def piece(start, size):
    assert start + size <= SETTINGS or start >= ENTRIES, "not the settings"
    with open(COPY, "rb", buffering=0) as f:
        f.seek(start)
        return f.read(size)


def own_disk(folder):
    """Is that another piece of hardware? An opened disk image (.dmg) has a number and a name of its own, but it lies on this Mac's disk."""
    top = Path(folder).resolve()
    while not os.path.ismount(top):
        top = top.parent
    if os.stat(top).st_dev == os.stat(COPY).st_dev:
        return False
    try:
        info = plistlib.loads(subprocess.run(["/usr/sbin/diskutil", "info", "-plist", str(top)], capture_output=True, timeout=20).stdout)
    except (plistlib.InvalidFileException, ValueError, subprocess.TimeoutExpired):
        return False
    return info.get("BusProtocol") not in (None, "Disk Image") and not (info.get("Internal") and info.get("BusProtocol") != "Secure Digital")


def sticks():
    return [str(v) for v in sorted(Path("/Volumes").iterdir()) if not v.is_symlink() and v.is_dir() and own_disk(v)]


def copy_to(folder):
    here, want = folder == "here", backup()
    folder = HERE if here else Path(folder)
    if here:
        folder.mkdir(mode=0o700, exist_ok=True)
    elif not folder.is_dir():
        raise Stop("There is no folder %s. Is the stick plugged in?%s" % (folder, "".join(" I see this one: " + v for v in sticks())))
    if not here and not own_disk(folder):
        raise Stop("That folder is on this Mac's own disk, like the first copy. Take another disk, such as a USB stick. A copy on this Mac: robot boop copy here")
    target = folder / "stackchan-backup-2026-12-27"
    file = target / "stackchan-2026-12-27.bin"
    try:
        target.mkdir(exist_ok=True)
        if here and file.exists():
            os.chflags(file, 0), file.chmod(0o600)                              # it was locked, see below
        with open(file, "wb") as f:
            fcntl.fcntl(f.fileno(), fcntl.F_NOCACHE, 1)                         # straight to the stick
            f.write(COPY.read_bytes())
            f.flush()
            os.fsync(f.fileno())
    except OSError as e:
        if e.errno == errno.ENOSPC:
            file.unlink(missing_ok=True)
            raise Stop("Not enough room there. It needs 17 MB.")
        raise Stop("This Mac cannot write to %s (%s). Some sticks from Windows can only be read here: take another one." % (folder, e.strerror))
    (target / "READ ME.txt").write_text(
        "The whole memory of the robot Boop (M5Stack StackChan), as it was on December 27, 2026, with M5Stack's software 1.6.2.\n"
        "Keep it private: the name and the password of the Wi-Fi are in there.\n\nTo put it back, with the robot on the USB cable:\n"
        "    esptool --chip esp32s3 write-flash 0 stackchan-2026-12-27.bin\n\nSHA-256: %s\n" % want
        + ("\nThis copy is on the same Mac as the first one. Take the whole folder to another device some day.\n" if here else ""), "utf-8")
    with open(file, "rb", buffering=0) as f:                                    # what really is on the stick, not what the Mac still remembers
        fcntl.fcntl(f.fileno(), fcntl.F_NOCACHE, 1)
        got = hashlib.sha256()
        while part := f.read(1 << 20):
            got.update(part)
    if got.hexdigest() != want:
        raise Stop("The copy is not the same. Try " + ("again." if here else "another stick."))
    if here:
        file.chmod(0o400), os.chflags(file, stat.UF_IMMUTABLE)                  # locked, as Finder calls it: nobody deletes or changes it by mistake
    NOTE.write_text(json.dumps({"where": str(target), "sha256": want, "at": time.strftime("%Y-%m-%d %H:%M"), "here": here}))
    print("The second copy is in %s, and it is the same, byte for byte.%s" % (target, " It is on this Mac as well: take that folder to another device some day." if here else ""))


# ---------------------------------------------------------------- the robot
def find_robot():
    """The robot's port. There must be exactly one, and nobody guesses."""
    out = subprocess.run(["/usr/sbin/ioreg", "-rc", "IOUSBHostDevice", "-l", "-w0"], capture_output=True, text=True, timeout=20).stdout
    maker, ports = None, set()
    for line in out.splitlines():
        if m := re.search(r'"idVendor" = (\d+)', line):
            maker = int(m[1])
        if (m := re.search(r'"IOCalloutDevice" = "(/dev/cu\.usb[^"]+)"', line)) and maker == 0x303A:
            ports.add(m[1])
    if len(ports) != 1:
        raise Stop("The robot is not on the USB cable." if not ports else "There are several devices like the robot on this Mac. Leave only the robot plugged in.")
    return ports.pop()


class Robot:
    """The robot while its programs sleep and its memory can be read and written. One connection for everything, and at the end it starts again."""

    def __init__(self, port):
        self.port, self.esp = port, None

    def __enter__(self):
        from esptool.cmds import attach_flash, detect_chip, run_stub
        from esptool.logger import log
        log.set_verbosity("silent")
        chip = detect_chip(self.port)
        if chip.CHIP_NAME != "ESP32-S3":
            raise Stop("This is not the robot but a chip of the kind %s." % chip.CHIP_NAME)
        self.esp = run_stub(chip)
        attach_flash(self.esp)
        if self.port.startswith("socket:"):
            self.esp.change_baud(4000000)                                       # a simulated line is as slow as a real one was in 1995. USB does not care
        return self

    def __exit__(self, *_):
        try:
            self.esp.hard_reset()
        finally:
            self.esp._port.close()

    def name(self):
        return ":".join("%02x" % b for b in self.esp.read_mac())

    def read(self, at, size):
        assert at + size <= SETTINGS or at >= ENTRIES, "not the settings"
        return self.esp.read_flash(at, size)

    def md5(self, at, size):
        return self.esp.flash_md5sum(at, size)

    def write(self, at, data):
        from esptool.cmds import write_flash
        assert at in (ENTRIES, ENTRIES + SECTOR) and len(data) == SECTOR or at == OURS and len(data) <= ROOM, "only these places"
        write_flash(self.esp, [(at, data)], no_progress=True)
        whole = data + b"\xff" * (-len(data) % SECTOR)
        if self.md5(at, len(whole)) != md5(whole):
            raise Stop("What was written is not what is there. Do nothing else, and ask.")

    def entries(self):
        return [read_entry(self.read(ENTRIES + i * SECTOR, 32)) for i in (0, 1)]

    def others(self, but):
        """A fingerprint of everything that must not change. The robot works it out itself, so the settings never leave it."""
        parts = {"the start program": (START, SETTINGS), "the settings": (SETTINGS, ENTRIES), "the entry of M5Stack's program": (ENTRIES + (1 - but) * SECTOR, ENTRIES + (2 - but) * SECTOR),
                 "the space between": (ENTRIES + 2 * SECTOR, OURS), "M5Stack's program": (ORIGINAL, PICTURES), "the pictures and sounds": (PICTURES, ALL)}
        return {name: self.md5(a, b - a) for name, (a, b) in parts.items()}


def check_robot(robot, testing):
    """Is it this robot, is everything where it should be, and is the way back whole? Gives the number (0 or 1) of the entry that is ours."""
    if not testing and robot.name() not in ID.read_text().lower():
        raise Stop("This is another robot than the one in the backup.")
    if robot.md5(START, SETTINGS) != md5(piece(START, SETTINGS)):
        raise Stop("The start program or the list of places is not the one from the backup.")
    if robot.md5(ORIGINAL, ROOM) != md5(piece(ORIGINAL, ROOM)):
        raise Stop("M5Stack's program on the robot is not the one from the backup. Was there an update? Then it needs a new backup first.")
    entries = robot.entries()
    back = [i for i, e in enumerate(entries) if e and e[0] % 2 == 0 and e[1] == VALID]
    if len(back) != 1:
        raise Stop("No good entry leads to M5Stack's program: %s." % say_entries(entries))
    return 1 - back[0], entries


def say_entries(entries):
    return ", ".join("empty" if not e else "place %d (%s)" % ((e[0] - 1) % 2, STATES.get(e[1], "no trial")) for e in entries)


def let_go():
    """The Mac's brain holds the cable, so it has to stop meanwhile. Gives the words it ran with (such as --no-stage), or None when it was not running."""
    if subprocess.run([ROBOT, "status"], capture_output=True).returncode:
        return None
    number = json.loads((HOME / "robot/data/status.json").read_text())["pid"]
    ran = subprocess.run(["/bin/ps", "-ww", "-o", "command=", "-p", str(number)], capture_output=True, text=True).stdout.split()
    subprocess.run([ROBOT, "stop"], check=True, stdout=subprocess.DEVNULL)
    return [w for w in ran if w.startswith("--no-")]


def come_back(words):
    subprocess.run([ROBOT, "start", *words], check=True, stdout=subprocess.DEVNULL)


def lines(port, seconds):
    """What the robot says, line by line, after a restart. Its port goes away for a moment then."""
    end, fd, rest = time.time() + seconds, None, b""
    try:
        while time.time() < end:
            if fd is None:
                try:
                    fd = os.open(port, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
                    tty.setraw(fd)
                except OSError:
                    time.sleep(.1)
                    continue
            try:
                got = os.read(fd, 4096) if select.select([fd], [], [], .5)[0] else None
            except OSError:
                got = b""
            if got == b"":
                os.close(fd)
                fd = None
            elif got:
                *whole, rest = (rest + got).split(b"\n")
                for line in whole:
                    yield re.sub(r"\x1b\[[0-9;]*m", "", line.decode("utf-8", "replace")).strip()
    finally:
        if fd is not None:
            os.close(fd)


def watch(port):
    """The first minutes of a new program. True when it stays."""
    print("It starts. Boop's face comes up in about ten seconds, and after a minute the trial is over. Please don't unplug it now.")
    began, crashed, asked = time.time(), False, False
    for line in lines(port, 200):
        at = "   %3d s  " % (time.time() - began)
        if m := re.search(r"boop: (Boop .* started after: .*)", line):
            print(at + m[1])
        elif "looking for a home" in line:
            if not asked:
                print(at + "It asks where this Mac is. The brain will tell it afterwards")
            asked = True
        elif m := re.search(r"Found AP: .*RSSI: (-\d+), Channel: (\d+)", line):
            print(at + "It hears a router of this home: %s on channel %s" % m.groups())
        elif re.search(r"State: \S+ -> idle", line):
            print(at + "It is ready to talk")
        elif re.search(r"Guru Meditation|Backtrace:|abort\(\) was called|stack overflow|assert failed|Task watchdog got triggered", line):
            crashed = True
            print(at + "TROUBLE: " + line[:300])
        elif "safe: this program stays: ESP_OK" in line:
            print(at + "The trial is over: it stays.")
            return True
        elif re.search(r"App version:|Project name:", line):
            print(at + line.split("app_init:")[-1].strip())
    print("It did not say that it stays. " + ("It crashed, so M5Stack's program is back, or it comes back by itself." if crashed else "Look at the robot: which face does it show?"))
    return False


# ---------------------------------------------------------------- the commands
def look(port):
    with Robot(port) as robot:
        entries = robot.entries()
        for place, at in enumerate((OURS, ORIGINAL)):
            print("Place %d:  %s%s" % (place, about(robot.read(at, 352)), "   <- starts" if starts(entries) == place else ""))
        print("Entries:  " + say_entries(entries))


def put(port, yes, testing, program):
    new = our_program(program)
    print("ok  the program: %s, %.1f MB, whole" % (about(new[:352]), len(new) / 1e6))
    backup()
    print("ok  the backup on this Mac is whole")
    if not testing:
        note = json.loads(NOTE.read_text()) if NOTE.exists() else {}
        if note.get("sha256") != sha(COPY.read_bytes()):
            raise Stop("There is no second copy of the backup yet. Plug in a USB stick, then: robot boop copy /Volumes/<its name>. Or, on this Mac: robot boop copy here")
        twin = Path(note["where"]) / "stackchan-2026-12-27.bin"
        if note.get("here") and (not twin.is_file() or sha(twin.read_bytes()) != note["sha256"]):
            raise Stop("The second copy in %s is gone or damaged. Make it again: robot boop copy here" % note["where"])
        print("ok  a second copy was made on %s%s" % (note["at"], ", also on this Mac" if note.get("here") else ""))
    with Robot(port) as robot:
        mine, entries = check_robot(robot, testing)
        print("ok  it is the robot from the backup, and M5Stack's program in place 1 is whole")
        print("ok  place 0 has: %s. It starts from place %s" % (about(robot.read(OURS, 352)), starts(entries)))
        if not yes:
            print("Everything is ready. Nothing was written. To do it: robot boop put --yes")
            return True
        before = robot.others(mine)
        robot.write(ENTRIES + mine * SECTOR, b"\xff" * SECTOR)                  # from here on it starts M5Stack's program, whatever happens to this cable
        print("...  writing, about half a minute. Please leave the cable alone")
        robot.write(OURS, new)
        after = robot.others(mine)
        if changed := [name for name in before if before[name] != after[name]]:
            raise Stop("Something changed that should not: %s. M5Stack's program still starts. Do nothing else, and ask." % ", ".join(changed))
        print("ok  written and compared. Nothing else has changed")
        number = entries[1 - mine][0] + 1
        robot.write(ENTRIES + mine * SECTOR, entry(number, NEW).ljust(SECTOR, b"\xff"))
        if starts(robot.entries()) != 0:
            raise Stop("The entry does not lead to our program. M5Stack's program starts.")
        print("ok  the entry: place 0 starts next, on trial")
    return testing or watch(port)


def back(port, testing):
    with Robot(port) as robot:
        mine, entries = check_robot(robot, testing)
        if starts(entries) == 1:
            print("M5Stack's program is the one that starts already.")
            return True
        robot.write(ENTRIES + mine * SECTOR, b"\xff" * SECTOR)
        if starts(robot.entries()) != 1:
            raise Stop("The entry does not lead to M5Stack's program.")
        print("ok  M5Stack's program starts now. Ours stays in place 0. To start it again: robot boop put --yes")
    return True


def main():
    p = argparse.ArgumentParser(prog="robot boop", description=__doc__.split("\n\n")[0])
    p.add_argument("what", choices=["look", "copy", "put", "back"])
    p.add_argument("folder", nargs="?")
    p.add_argument("--yes", action="store_true", help="really write")
    p.add_argument("--program", type=Path, default=PROGRAM, help=argparse.SUPPRESS)
    p.add_argument("--test", metavar="PORT", help=argparse.SUPPRESS)              # a simulated chip, for simulator/install_test.py
    a = p.parse_args()
    ran = None
    for s in (signal.SIGTERM, signal.SIGHUP):                                    # somebody stops us from outside, such as a tool that lost its patience: the brain comes back all the same
        signal.signal(s, lambda *_: sys.exit("STOP: ended from outside. The robot can start: M5Stack's program is whole, and our entry comes last."))
    try:
        if a.what == "copy":
            if not a.folder:
                found = sticks()
                raise Stop("Where to? " + (" or ".join('robot boop copy "%s"' % v for v in found) if found else "I see no USB stick. Plug one in, it needs 17 MB of room. Then: robot boop copy /Volumes/STICK"))
            return copy_to(a.folder)
        port = a.test or find_robot()
        if a.test and not re.match(r"socket://(127\.0\.0\.1|localhost):\d+$", a.test):
            raise Stop("Tests only play with a simulated chip.")
        ran = None if a.test else let_go()
        good = look(port) or True if a.what == "look" else put(port, a.yes, bool(a.test), a.program) if a.what == "put" else back(port, bool(a.test))
        return None if good else 1
    except Stop as e:
        print("STOP: %s" % e)
        return 1
    except Exception as e:                                                      # the cable came out, or the robot did not answer
        print("STOP: the robot does not answer any more (%s: %s). Whatever was written so far, it can start: M5Stack's program is whole, and our entry comes last." % (type(e).__name__, str(e)[:200]))
        return 1
    finally:
        if ran is not None:
            come_back(ran)


if __name__ == "__main__":
    sys.exit(main())
