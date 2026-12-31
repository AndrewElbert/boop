"""The driver of his camera on the chip: Espressif's program with our change (boop/firmware/stackchan.patch). tests/camera.c puts a pretend chip around it, whose bell for "a picture begins" rings in the worst
moment there is. On the night of December 31, 2026, that was missing: the driver switched its interrupt on before the queue for it was there, some noise rang the bell, and Boop crashed one second after his start.
Silent, no internet. It needs M5Stack's source (~/homelab/tools/robot/stackchan) and the compiler that came with Xcode's tools. Run: .venv/bin/python tests/test_camera.py"""
import re, subprocess, tempfile
from pathlib import Path
from pretend import check, done

ROOT = Path(__file__).resolve().parent.parent
FILE = "managed_components/espressif__esp_cam_sensor/src/driver_dvp/esp_cam_ctlr_dvp_cam.c"
SOURCE = Path.home() / "homelab/tools/robot/stackchan/firmware" / FILE
SET = dict(re.findall(r"^CONFIG_CAM_CTRL_DVP_(\w+)=(\w+)", (ROOT / "boop/firmware/settings.defaults").read_text("utf-8"), re.M))
BUFFER, PRINTS = int(SET["DMA_BUFFER_SIZE"]), int(SET.get("LOG_ENABLE") != "n")              # it prints, says Espressif, unless somebody says no


def patched(folder):
    """-> the driver as it gets onto the chip"""
    part = re.search(r"^--- a/%s\n.*?(?=^--- a/|\Z)" % re.escape(FILE), (ROOT / "boop/firmware/stackchan.patch").read_text("utf-8"), re.M | re.S)[0]
    to = Path(folder) / FILE
    to.parent.mkdir(parents=True)
    to.write_bytes(SOURCE.read_bytes())
    r = subprocess.run(["patch", "-p1", "-s", "-d", folder], input=part, capture_output=True, text=True)
    check("our change fits M5Stack's source", not r.returncode, r.stdout + r.stderr)
    return to.read_text("utf-8")


def play(folder, driver, name, buffer=BUFFER, prints=PRINTS):
    """-> what camera.c says about this driver"""
    place = Path(folder) / name
    place.mkdir()
    (place / "driver.c").write_text(driver, "utf-8")
    for asked in re.findall(r'^#include "([^"]+)"', driver, re.M):               # its libraries. What it needs of them is in camera.c
        (place / asked).parent.mkdir(parents=True, exist_ok=True)
        (place / asked).touch()
    made = subprocess.run(["clang", "-std=gnu17", "-O1", "-g", "-Wall", "-Wno-unused", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-DBUFFER=%d" % buffer, "-DCONFIG_CAM_CTRL_DVP_LOG_ENABLE=%d" % prints, '-DDRIVER="%s"' % (place / "driver.c"),
                           "-I", str(place), str(ROOT / "tests/camera.c"), "-o", str(place / "camera")], capture_output=True, text=True)
    if made.returncode:
        return made
    try:
        return subprocess.run([str(place / "camera")], capture_output=True, text=True, timeout=30)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess([], 1, "WRONG the driver never comes to rest\n", "")


if not SOURCE.exists():
    check("(M5Stack's source is not on this Mac, so there is nothing to test)", True)
    done()
with tempfile.TemporaryDirectory(prefix="robot-test-") as folder:
    driver = patched(folder)
    r = play(folder, driver, "now")
    lines = r.stdout.splitlines()
    for line in lines:
        check(line[6:], line.startswith("ok"))
    check("the driver with a buffer of %d bytes: %d checks" % (BUFFER, len(lines)), len(lines) == 11 and not r.returncode, r.stderr[:1500])
    r = play(folder, driver, "large", 16384)
    check("and with the large buffer, in case we go back to it", len(r.stdout.splitlines()) == 11 and "WRONG" not in r.stdout and not r.returncode, r.stdout + r.stderr[:900])
    old, n = re.subn(r"gpio_set_intr_type\(ctlr->vsync_pin, GPIO_INTR_DISABLE\), fail2", "gpio_set_intr_type(ctlr->vsync_pin, GPIO_INTR_NEGEDGE), fail2", driver)
    check("and the gap of that night would be found", n == 1 and "a queue that is not there yet" in play(folder, old, "old").stdout)
    check("and an interrupt that prints", "Its words lie in the flash" in play(folder, driver, "loud", prints=1).stdout)
    old, n = re.subn(r"boop_late\(\);\n", ";\n", driver)
    check("and a driver that does not tell when it is too late, too", n == 1 and "WRONG his task comes too late" in play(folder, old, "mute").stdout)
done()
