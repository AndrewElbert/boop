"""install_test.py - plays install.py on a simulated chip in its download mode, with the memory of the real robot. About two minutes.

    ~/homelab/tools/esptool/.venv/bin/python -I install_test.py

What it proves: only the places that install.py names are written, byte for byte; it refuses when something is not as it should be, and then writes
nothing; when the cable comes out in the middle, M5Stack's program is the one that starts. That the two entries do what they should is proven by
boot_test.py, which uses the same bytes. The area with the settings is empty here: it is never read from the backup."""
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import random
import stat
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


inst, boot = load("install", HERE.parent / "install.py"), load("boot_test", HERE / "boot_test.py")
REAL, SMALL, WRONG = (boot.BUILD / f"install-{n}.bin" for n in ("real", "small", "wrong"))
bad = 0


def check(name, ok, note=""):
    global bad
    bad += not ok
    print(("ok    " if ok else "WRONG ") + name + ("" if ok else " -> " + str(note)[-900:]), flush=True)


def today():
    """The robot's memory as in the backup, with a made-up stamp where the settings are, to see that nobody touches it."""
    flash = bytearray(b"\xff") * inst.ALL
    for start, size in (0, 0x9000), (0xD000, 0x2000), (0x20000, 0x4F0000), (0x510000, 0x4F0000):
        flash[start:start + size] = boot.copy(start, size)
    flash[0x9000:0xD000] = b"settings" * 0x800
    flash[0xA00000:0xA00100] = bytes(range(256))
    return flash


class Chip:
    """A simulated ESP32-S3 that waits for a computer, as with the button held down. Its serial line is a door on this Mac. While it runs, its
    memory is in the container's own memory: through the shared folder, writing would take minutes."""

    def __init__(self, folder, flash):
        self.after = folder / "after.bin"
        (folder / "flash.bin").write_bytes(flash)
        self.name = "boop-install-%s" % folder.name.rpartition("-")[2]
        subprocess.run(["docker", "run", "-d", "--rm", "--name", self.name, "--cpus", "1.5", "--tmpfs", "/fast:size=20m", "-p", "127.0.0.1::5555", "-v", f"{folder}:/work", "boop-simulator",
                        "sh", "-c", 'cp /work/flash.bin /fast/ && exec "$@"', "sh",
                        "qemu-system-xtensa", "-nographic", "-machine", "esp32s3", "-m", "8M", "-drive", "file=/fast/flash.bin,if=mtd,format=raw",
                        "-global", "driver=esp32s3.gpio,property=strap_mode,value=0x07", "-global", "driver=timer.esp32s3.timg,property=wdt_disable,value=true",
                        "-serial", "tcp::5555,server=on,wait=off"], check=True, capture_output=True)
        self.door = "socket://" + subprocess.run(["docker", "port", self.name, "5555"], check=True, capture_output=True, text=True).stdout.split()[0]
        time.sleep(1.5)

    def run(self, *words, program, cut=0):
        """Runs install.py against it. cut: pull the cable (kill it) that many seconds after it begins to write."""
        p = subprocess.Popen([sys.executable, "-u", "-I", str(HERE.parent / "install.py"), *words, "--program", str(program), "--test", self.door], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        said = ""
        for line in p.stdout:
            said += line
            if cut and "writing" in line:
                time.sleep(cut)
                p.kill()
        return p.wait(timeout=300), said

    def off(self):
        subprocess.run(["docker", "exec", self.name, "cp", "/fast/flash.bin", "/work/after.bin"], check=True, capture_output=True)
        subprocess.run(["docker", "kill", self.name], check=True, capture_output=True)
        return bytearray(self.after.read_bytes())


def play(flash, *words, program=None, cut=0):
    with tempfile.TemporaryDirectory(prefix="boop-install-", dir=boot.BUILD) as folder:
        chip = Chip(Path(folder), flash)
        try:
            code, said = chip.run(*words, program=program or SMALL, cut=cut)
        finally:
            after = chip.off()
    return code, said, after


def expected(flash, program):
    want = bytearray(flash)
    size = -(-len(program) // 0x1000) * 0x1000
    want[0x20000:0x20000 + size] = program.ljust(size, b"\xff")
    want[0xD000:0xE000] = inst.entry(3, inst.NEW).ljust(0x1000, b"\xff")
    return want


def differ(a, b):
    return [hex(i) for i in range(0, len(a), 0x1000) if a[i:i + 0x1000] != b[i:i + 0x1000]][:12]


def main():
    began, clean = time.time(), today()
    real = inst.our_program(boot.BUILDS / "boop/stack-chan.bin")                                       # copies, so somebody can build a new one meanwhile
    small = real[:352] + random.Random(7).randbytes(200000 - 352)               # the same marks, but writing it takes only seconds
    small += hashlib.sha256(small).digest()
    small = small[:23] + b"\1" + small[24:-32]
    small += b"\0" * (-(len(small) + 32) % 16)
    small += hashlib.sha256(small).digest()
    REAL.write_bytes(real), SMALL.write_bytes(small)
    ours, good, back = expected(clean, small), expected(clean, small), bytearray()
    good[0xD000:0xE000] = inst.entry(3, inst.VALID).ljust(0x1000, b"\xff")      # our program after its trial
    back = bytearray(good)
    back[0xD000:0xE000] = b"\xff" * 0x1000

    check("the entry is the one that the start-up test uses", inst.entry(3, inst.NEW) == boot.entry(3, boot.NEW) and inst.read_entry(boot.entry(2, 2)) == (2, 2))
    check("who starts: the higher number, unless it was given up", [inst.starts(e) for e in ([(3, 0), (2, 2)], [(3, 4), (2, 2)], [(3, 1), (2, 2)], [None, (2, 2)], [(3, 2), (4, 0)], [None, None])] == [0, 1, 1, 1, 1, None])

    def the_real_one():
        code, said, after = play(clean, "put", "--yes", program=REAL)
        check("the real program: written, with its entry, and nothing else has changed", code == 0 and after == expected(clean, real), (code, differ(after, expected(clean, real)), said))

    def only_looks():
        code, said, after = play(clean, "put")
        check("without --yes it only looks", code == 0 and "Nothing was written" in said and after == clean, said)

    def look():
        code, said, after = play(ours, "look")
        check("look: who is there, and who starts", code == 0 and "Place 0:  Boop " in said and "<- starts" in said.splitlines()[0] and "M5Stack's stack-chan 1.6.2" in said and after == ours, said)

    def newer():
        code, said, after = play(good, "put", "--yes")
        check("a newer version over a good one: on trial again", code == 0 and after == ours, (code, differ(after, ours), said))

    def cable():
        code, said, after = play(good, "put", "--yes", cut=2)
        check("the cable comes out while it writes: M5Stack's program starts", code != 0 and after[0xD000:0xE000] == b"\xff" * 0x1000 and after[0xE000:0xF000] == clean[0xE000:0xF000]
              and after[0x510000:] == clean[0x510000:] and after[:0xD000] == clean[:0xD000] and after[0x20000:0x510000] != good[0x20000:0x510000], (code, differ(after, good), said))
        code, said, after = play(after, "put", "--yes")
        check("and afterwards it can simply be done again", code == 0 and after == ours, (code, differ(after, ours), said))

    def way_back():
        code, said, after = play(good, "back")
        check("back: only our entry is gone", code == 0 and after == back, (code, differ(after, back), said))
        code, said, after = play(clean, "back")
        check("back, when M5Stack's program starts anyway: nothing to do", code == 0 and "already" in said and after == clean, said)

    def broken(name, words, at, data):
        def case():
            flash = bytearray(clean)
            flash[at:at + len(data)] = data
            code, said, after = play(flash, "put", "--yes")
            check("STOP: " + name, code == 1 and words in said and after == flash, (code, differ(after, flash), said))
        return case

    def bad_files():
        for name, data in (("M5Stack's program instead of ours", bytes(clean[0x510000:0x510000 + 0x300000])), ("half a program", real[:len(real) // 2]), ("one wrong bit", real[:90000] + bytes([real[90000] ^ 1]) + real[90001:])):
            WRONG.write_bytes(data)
            run = subprocess.run([sys.executable, "-I", str(HERE.parent / "install.py"), "put", "--yes", "--program", str(WRONG), "--test", "socket://127.0.0.1:1"], capture_output=True, text=True)
            check("STOP: " + name, run.returncode == 1 and "STOP" in run.stdout and "answer" not in run.stdout, run.stdout + run.stderr)
        run = subprocess.run([sys.executable, "-I", str(HERE.parent / "install.py"), "copy", str(Path.home())], capture_output=True, text=True)
        check("STOP: the second copy on the same disk", run.returncode == 1 and "own disk" in run.stdout, run.stdout + run.stderr)

    def copies():
        """The second copy, with pretend places. The real note and the real folder are not touched."""
        def go(*words):
            try:
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    inst.copy_to(*words)
                return out.getvalue()
            except inst.Stop as e:
                return "STOP: %s" % e
        with tempfile.TemporaryDirectory() as d:
            d, note, here = Path(d), inst.NOTE, inst.HERE
            inst.NOTE, inst.HERE = d / "note.json", d / "Boop backup"
            try:
                image, disk = d / "x.dmg", d / "image"
                disk.mkdir()
                subprocess.run(["hdiutil", "create", "-quiet", "-size", "40m", "-fs", "ExFAT", "-volname", "X", str(image)], check=True)
                subprocess.run(["hdiutil", "attach", "-quiet", "-nobrowse", "-mountpoint", str(disk), str(image)], check=True)
                try:
                    said = go(str(disk))
                    check("STOP: a disk image has a name of its own, but it lies on the same disk", "own disk" in said and not inst.NOTE.exists(), said)
                finally:
                    subprocess.run(["hdiutil", "detach", "-quiet", str(disk)], check=True)
                said, file = go("here"), inst.HERE / "stackchan-backup-2026-12-27/stackchan-2026-12-27.bin"
                check("a second copy on this Mac: whole, locked, and it says so", "byte for byte" in said and "another device" in said and json.loads(inst.NOTE.read_text())["here"] is True
                      and inst.sha(file.read_bytes()) == inst.sha(inst.COPY.read_bytes()) and file.stat().st_flags & stat.UF_IMMUTABLE, said)
                said = go("here")
                check("and it can be made again over the locked one", "byte for byte" in said, said)
                for name, harm in (("damaged", lambda: file.write_bytes(b"x")), ("gone", file.unlink)):
                    os.chflags(file, 0), file.chmod(0o600), harm()
                    try:
                        with contextlib.redirect_stdout(io.StringIO()):
                            inst.put("nowhere", False, False, inst.PROGRAM)
                        said = "went on"
                    except inst.Stop as e:
                        said = str(e)
                    check("STOP: the second copy on this Mac is " + name, "Make it again" in said, said)
                    go("here")
                os.chflags(file, 0)
            finally:
                inst.NOTE, inst.HERE = note, here

    cases = [the_real_one, cable, newer, way_back, only_looks, look, bad_files,
             broken("M5Stack's program is another one", "not the one from the backup", 0x510000 + 1000000, b"x"),
             broken("the list of places is another one", "not the one from the backup", 0x8010, b"x"),
             broken("no entry leads back", "No good entry", 0xE000, b"\xff" * 32),
             broken("the entry of M5Stack's program is bad", "No good entry", 0xE000, inst.entry(2, 3))]
    copies()                                                                    # alone, because it catches what is printed
    with ThreadPoolExecutor(3) as pool:
        for done in [pool.submit(c) for c in cases]:
            done.result()
    for file in (REAL, SMALL, WRONG):
        file.unlink(missing_ok=True)
    print("%s, in %.0f seconds" % ("ALL GOOD" if not bad else "%d WRONG" % bad, time.time() - began))
    if not bad:
        boot.good("install")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
