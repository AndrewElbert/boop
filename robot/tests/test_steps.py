"""The steps of his dances (boop/src/dance.cpp, steps.h): no hand, no foot and no part of his real head may ever jump from one place to another. tests/steps.cpp looks at every moment where that could happen.
Silent, no internet, it needs the compiler that came with Xcode's tools. Run: .venv/bin/python tests/test_steps.py"""
import re, subprocess, tempfile
from pathlib import Path
from pretend import check, done

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "boop/src"


def play(folder, dance):
    """-> what steps.cpp says about this dance.cpp"""
    test = Path(folder) / "steps.cpp"
    test.write_text((ROOT / "tests/steps.cpp").read_text("utf-8").replace('"../boop/src/dance.cpp"', '"%s"' % dance), "utf-8")
    made = subprocess.run(["clang++", "-std=c++20", "-O1", "-Wall", "-Wno-unused-function", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-I", str(SRC),
                           str(test), str(SRC / "scene.cpp"), str(SRC / "look.cpp"), "-o", folder + "/steps"], capture_output=True, text=True)
    return made if made.returncode else subprocess.run([folder + "/steps"], capture_output=True, text=True)


with tempfile.TemporaryDirectory() as folder:
    r = play(folder, SRC / "dance.cpp")
    lines = r.stdout.splitlines()
    for line in lines:
        check(line[6:], line.startswith("ok"))
    check("that were all dances, %d of them" % (len(lines) // 2), len(lines) == 6 and not r.returncode, r.stderr[:900])
    old = Path(folder) / "dance.cpp"                                             # as it was for one evening: the next step began, and the foot of the last one fell to the floor
    text, n = re.subn(r"p\.lift_a = fmaxf\(p\.lift_a, (5 \* hop\(raw\))\)", r"p.lift_a = \1", (SRC / "dance.cpp").read_text("utf-8"))
    old.write_text(text, "utf-8")
    check("and a foot that falls would be found", n == 1 and "left foot, high" in play(folder, old).stdout)
done()
