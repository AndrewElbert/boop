"""talk.py - starts the simulated chip on which he speaks (main/talk.cpp), and reads what it says.

    ~/homelab/robot/.venv/bin/python -I simulator/talk.py <folder with flash.bin>

At the end the guard is sent away, and then the watchdog has to bite: that is what happened to the real robot on 2026-12-29. Its last words must name whoever had that half of the chip."""
import re
import subprocess
import sys
from pathlib import Path

work = Path(sys.argv[1]).resolve()
# -icount: the clock counts instructions, so a busy Mac changes nothing. sleep=off: when nobody works, the clock jumps on
chip = subprocess.run(["docker", "run", "--rm", "--network", "none", "--cpus", "1.5", "-v", f"{work}:/work", "boop-simulator", "timeout", "240", "qemu-system-xtensa", "-nographic", "-machine", "esp32s3", "-m", "8M",
                       "-drive", "file=/work/flash.bin,if=mtd,format=raw", "-semihosting", "-no-reboot", "-icount", "2,sleep=off"], capture_output=True)
text = re.sub(r"\x1b\[[0-9;]*m", "", (chip.stdout + b"\n" + chip.stderr).decode(errors="replace").replace("\r", ""))
(work / "talk.log").write_text(text)
wrong = 0


def check(name, ok, note=""):
    global wrong
    wrong += not ok
    print(("ok    " if ok else "WRONG ") + name + (f"  {note}" if note and not ok else ""))


before, _, after = text.partition("NOW   the same without the guard")
for line in before.splitlines():
    if line.startswith(("ok    ", "WRONG ")):
        check(line[6:], line.startswith("ok"))
check("he came to the last part", bool(after), text[-1500:])
if after:
    check("without the guard the watchdog bites, as on the real robot", "Task watchdog got triggered" in after and "the watchdog did not bite" not in after, after[-1500:])
    words = re.search(r"task_wdt: the first half of the chip looked \d+ ms ago\. Percent of the half second before that: nobody \d+, audio_input \d+, main \d+, wifi \d+,", after)
    check("  its last words: who waits in vain, and who has the chip", " - IDLE0 (CPU 0)" in after and "CPU 0: audio_input" in after and words, after[:1500])
    check("  they do not stop the rest: where in the program it was, and the restart", bool(re.search(r"Backtrace: ?(0x[0-9a-f]{8}:0x[0-9a-f]{8} ?){3,}", after)) and "Rebooting" in after, after[-1500:])
    if words:
        print("      " + after[words.start():].split("\n")[0])
print("%s   all of it: %s" % ("ALL GOOD" if not wrong else "%d WRONG" % wrong, work / "talk.log"))
sys.exit(wrong != 0)
