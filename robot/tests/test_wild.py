"""Wild days on Boop's screen, with a watchdog for the memory: tests/wild.cpp plays his real screen program on this Mac, and stops at the first byte that is read or
written beside its place, and at the first point on the glass that is old. Silent, no internet, it needs the compiler that came with Xcode's tools.
The first time it also builds LVGL with the watchdog (half a minute). Run: .venv/bin/python tests/test_wild.py [how many days] [the first of them]"""
import os, subprocess, sys, tempfile, zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from pretend import check, done

HERE = Path(__file__).resolve().parent
BOOP, TOOLS = HERE.parent / "boop", Path.home() / "homelab/tools/drawing"
LVGL, PICTURES = TOOLS / "lvgl", 2500
days, first = (int(a) for a in (sys.argv[1:] + ["24", "1"][len(sys.argv) - 1:])[:2])
COMMON = ["-O1", "-gline-tables-only", "-fno-omit-frame-pointer", "-fsanitize=address", "-w", "-DLV_CONF_INCLUDE_SIMPLE", *["-I%s" % f for f in (BOOP, BOOP / "src", BOOP / "fonts", TOOLS / "cjson", LVGL)]]
OURS = ["-std=gnu++20", "-fsanitize=undefined", "-fno-sanitize=float-cast-overflow", "-fno-sanitize-recover=undefined"]
NOT = ("drivers", "freetype", "ffmpeg", "thorvg", "gltf", "nema_gfx", "vg_lite", "opengles", "renesas", "nxp", "espressif", "dma2d", "eve", "sdl", "libjpeg_turbo", "libpng", "libwebp", "rlottie", "gstreamer", "fsdrv", "expat")     # as in boop/build.sh


def compile_all(files, folder):                                                  # gives what went wrong, and the finished parts
    def one(f):
        out = folder / ("_".join(f.parts[-4:]) + ".o")
        r = subprocess.run([*(["clang++", *COMMON, *OURS] if f.suffix == ".cpp" else ["clang", *COMMON]), "-c", str(f), "-o", str(out)], capture_output=True, text=True)
        return r.stderr if r.returncode else "", str(out)
    with ThreadPoolExecutor(3) as pool:
        said = list(pool.map(one, files))
    return "".join(e for e, _ in said), [o for _, o in said]


with tempfile.TemporaryDirectory() as folder:
    folder = Path(folder)
    lib = TOOLS / "build" / ("watched-%08x.a" % zlib.crc32((BOOP / "lv_conf.h").read_bytes() + " ".join(COMMON[:4]).encode()))      # LVGL depends on its settings: every version of them has its own
    if not lib.is_file():
        (folder / "lvgl").mkdir(), lib.parent.mkdir(exist_ok=True)
        wrong, parts = compile_all([f for f in sorted((LVGL / "src").rglob("*.c")) if not set(f.relative_to(LVGL).parts) & set(NOT)], folder / "lvgl")
        subprocess.run(["ar", "rcs", str(folder / "lib.a"), *parts], capture_output=True)
        check("LVGL can be built with the watchdog", not wrong, wrong[:600])
        half = lib.with_suffix(".%d" % os.getpid())
        half.write_bytes((folder / "lib.a").read_bytes()), half.rename(lib)      # in one move: another copy of this test may be reading it
    wrong, parts = compile_all([*sorted((BOOP / "src").glob("*.cpp")), *sorted((BOOP / "fonts").glob("*.c")), TOOLS / "cjson/cJSON.c", HERE / "wild.cpp"], folder)
    r = subprocess.run(["clang++", "-fsanitize=address,undefined", *parts, str(lib), "-o", str(folder / "wild")], capture_output=True, text=True)
    check("his screens can be built with it", not wrong and not r.returncode, (wrong + r.stderr)[:900])
    if wrong or r.returncode:
        done()

    tapes = []
    for name, *command in (("all", "shoot.mjs"), ("night", "shoot.mjs", "night"), ("day", "day.mjs")):
        tapes.append(str(folder / name / "tape.txt"))
        subprocess.run(["node", str(BOOP / "tools" / command[0]), str(folder / name), *command[1:]], check=True, capture_output=True)

    def play(day, pictures=PICTURES):
        r = subprocess.run([str(folder / "wild"), str(day), str(pictures), *tapes], capture_output=True, text=True, env={**os.environ, "ASAN_OPTIONS": "detect_leaks=0:abort_on_error=0:exitcode=99"})       # no abort(): that leaves a crash report on this Mac
        return r.returncode, r.stdout + "\n".join([l for l in r.stderr.split("\n") if "ERROR: Address" in l or "runtime error" in l or "/boop/" in l or l.startswith(("READ", "WRITE"))][:12])

    code, said = play("edge")
    check("the watchdog is awake: a single byte beside a strip is found", code and "heap-buffer-overflow" in said, said[-300:])
    code, said = play("old")
    check("and so is a single old point on the glass", "1 old points on the glass" in said, said[-300:])
    code, said = play("grow", 5 * PICTURES)
    grows = "\n".join(l for l in said.split("\n") if "alone" in l or "WRONG" in l)
    print(grows)
    check("after a long day he needs as much memory as before", not code and grows, said[:900])
    with ThreadPoolExecutor(3) as pool:
        results = dict(zip(range(first, first + days), pool.map(play, range(first, first + days))))
    bad = ["day %d: %s" % (day, said[-1500:]) for day, (code, said) in results.items() if code]
    good = [said.split() for code, said in results.values() if not code]
    print("      %d pictures, the glass compared %d times, he sent %d things" % tuple(sum(int(w[i]) for w in good) for i in (1, 4, 8)))
    check("%d wild days: no byte beside its place, and nothing old stays on the glass" % days, not bad and len(good) == days, "\n".join(bad[:3]))
done()
