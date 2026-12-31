"""The boxes in his pictures: his head, his cards, his arms' ends. His painter takes a short way to them, and tests/boxes.cpp asks every single point the slow way.
Silent, no internet, it needs the compiler that came with Xcode's tools. Run: .venv/bin/python tests/test_boxes.py [how many boxes] [another number for other boxes]"""
import subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from pretend import check, done

ROOT = Path(__file__).resolve().parent.parent
many, first = (int(a) for a in (sys.argv[1:] + ["6000", "1"][len(sys.argv) - 1:])[:2])

with tempfile.TemporaryDirectory() as folder:
    r = subprocess.run(["clang++", "-std=c++20", "-O2", "-Wall", "-I", str(ROOT / "boop/src"), str(ROOT / "tests/boxes.cpp"), str(ROOT / "boop/src/scene.cpp"), "-o", folder + "/boxes"], capture_output=True, text=True)
    check("his painter can be built on this Mac", not r.returncode, r.stderr[:900])
    if r.returncode:
        done()
    play = lambda *a: subprocess.run([folder + "/boxes", *map(str, a)], capture_output=True, text=True)
    with ThreadPoolExecutor(3) as pool:
        said = list(pool.map(lambda i: play(many // 3, first * 3 + i), range(3)))
    print("".join("      " + s.stdout.splitlines()[-1] + "\n" for s in said if s.stdout), end="")
    check("%d boxes of every kind: each point has the color that it should have, however the picture is cut into strips" % (many // 3 * 3), all(not s.returncode for s in said), "\n".join(s.stdout + s.stderr for s in said if s.returncode)[:900])
    check("and a box that is a quarter of a pixel too wide would be found", play(100, 1, "wrong").returncode == 1)
done()
