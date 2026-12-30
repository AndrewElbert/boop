"""His waves, worked out the short way (boop/firmware/components/boop/quick_math.h): are the numbers right for every age of his clock, are his pictures still the same,
and does his face twitch when the clock begins anew? It paints his real face on this Mac. Silent, no internet, it needs the compiler that came with Xcode's tools.
Run: .venv/bin/python tests/test_waves.py"""
import subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from pretend import check, done

ROOT = Path(__file__).resolve().parent.parent
QUICK = ROOT / "boop/firmware/components/boop/quick_math.h"
FACE = [ROOT / "boop/src" / (n + ".cpp") for n in ("scene", "look", "face", "stage", "sleep", "life")]                   # all that his face needs, no LVGL in it
HERE = Path(__file__).resolve().parent / "waves.cpp"

with tempfile.TemporaryDirectory() as folder:
    jobs = [(HERE, "main", [])] + [(f, kind, ["-Dboop=" + kind, *more]) for f in [*FACE, HERE] for kind, more in (("usual", []), ("quick", ["-include", str(QUICK)]))]
    def build(job):
        out = "%s/%s-%s.o" % (folder, job[1], job[0].stem)
        return out, subprocess.run(["clang++", "-std=c++20", "-O2", "-I", str(ROOT / "boop/src"), *job[2], "-c", str(job[0]), "-o", out], capture_output=True, text=True)
    with ThreadPoolExecutor(3) as pool:
        built = list(pool.map(build, jobs))
    built.append(("", subprocess.run(["clang++", *[o for o, _ in built], "-o", folder + "/waves"], capture_output=True, text=True)))
    wrong = "".join(b.stderr for _, b in built if b.returncode)
    check("his face can be built on this Mac, with both kinds", not wrong, wrong)
    if wrong:
        done()
    said = {w[0]: [float(x) for x in w[1:]] for w in (line.split() for line in subprocess.run([folder + "/waves"], capture_output=True, text=True, check=True).stdout.splitlines())}

exact, library = said["sine"]
print("      the sine is at most %.7f beside the exact one, %.7f beside the library's: %d of its last digits" % (exact, library, round(library * 2 ** 24)))
check("the sine is right for every angle that his clock can make, forward and backward", library < 0.000003 and exact < 0.000003, said["sine"])
check("floor and ceil give the same as the library's, for every number", said["floor"] == [0], said["floor"])
pictures, other, points, most, far = said["life"]
print("      %d pictures from 53 minutes of his life: %d are not the same, by %d points at the most, a color by %d of 255" % (pictures, other, most, far))
check("a whole lap of his clock: nobody can see which kind it was", pictures == 2000 and other < pictures / 100 and most <= 30 and far <= 41, said["life"])
for kind in ("usual", "quick"):
    pictures, other, points, most, far = said["lap-" + kind]
    print("      his clock begins anew, with the %s sine: %d of %d pictures are not as if it went on, by %d points at the most, a color by %d of 255" % (kind, other, pictures, most, far))
    # after 52 minutes the clock can only count in steps of a quarter of a millisecond, so a swaying face stands an eighth of a pixel beside its place now and then, before that moment as after it
    check("nobody sees a twitch there, no point moves by more than an eighth of a pixel", most <= 1000 and far <= 48, said["lap-" + kind])
check("the test did go over the moment in which his clock begins anew", said["clock"][0] > 3141 and 0 < said["clock"][1] < 1, said["clock"])
done()
