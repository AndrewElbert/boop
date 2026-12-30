"""Tests the map of a file (map.py), which spares coding agents from reading whole files: every part is there, in the right line. And that the command "robot" knows a second copy of the project,
such as a Git worktree, from the real one. Silent. Run: .venv/bin/python tests/test_map.py"""
import os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
from pretend import check, done
import map as maps

ROOT = Path(__file__).resolve().parent.parent


def names(file):
    return {name.split("(")[0].replace("class ", ""): line for line, _, name, _ in maps.parts(ROOT / file)}


def lines(file):
    return [""] + (ROOT / file).read_text("utf-8").split("\n")


broken = []
for p in maps.every():
    try:
        maps.parts(p), maps.about(p)
    except Exception as e:
        broken.append("%s: %s" % (p.name, e))
check("no file is too odd for it (%d files)" % len(maps.every()), not broken, broken)

for file, some in (("powers.py", ("Powers", "call", "weather", "remind")), ("boop/src/boop.cpp", ("Boop::touch", "Boop::tick", "slider")), ("boop/src/pages.cpp", ("TimerPage", "fresh", "make_page")),
                   ("boop/src/face.h", ("enum Feeling", "Face")), ("app/remote.html", ("draw", "make", "changed")), ("boop/firmware/robot/boop_robot.cc", ("pulse", "move_head")), ("boop/web/boop.js", ("load",))):
    got, text = names(file), lines(file)
    missing = [n for n in some if n not in got and n != "Face" or n == "Face" and not any("Face" in g for g in got)]
    check("%s: what one looks for is there" % file, not missing, (missing, sorted(got)[:40]))
    wrong = [(n, l) for n, l in got.items() if n and not n.startswith(("---", "<")) and n.split(" ")[-1].split("::")[-1].lstrip("~") not in text[l]]
    check("%s: and in the right line" % file, not wrong, wrong[:5])

for file in ("boop/src/boop.cpp", "boop/src/weekend.cpp", "boop/src/life.cpp", "boop/src/ui.cpp", "boop/firmware/components/boop/device.cpp", "boop/firmware/components/boop/line.cpp"):
    begins = {i for i, l in enumerate(lines(file)) if re.match(r"[A-Za-z][\w:<>*& ]*[ *&]\~?[\w:]+\([^;]*$", l) and not l.startswith(("else", "return", "static const", "using"))}
    found = {line for line, *_ in maps.parts(ROOT / file)}
    check("%s: no function is left out (%d)" % (file, len(begins)), not begins - found, [lines(file)[i][:80] for i in sorted(begins - found)][:5])

run = lambda *a: subprocess.run([sys.executable, str(ROOT / "map.py"), *a], capture_output=True, text=True, cwd="/")
r = run("powers.py", "weather"); check("a word picks a few parts", r.returncode == 0 and "weather(" in r.stdout and "remind(" not in r.stdout.replace("  remind(what", "", 1) and r.stdout.count("\n") < 12, r.stdout)
r = run("pages.cpp"); check("a file is found by its name alone", r.stdout.startswith("boop/src/pages.cpp: "), r.stdout[:80])
r = run("nonsense.py"); check("a file that does not exist", r.returncode == 1 and "no file nonsense.py" in r.stdout, r.stdout)
r = run(); empty = [l for l in r.stdout.split("\n") if re.search(r"  \d+k  $", l)]
names = [str(p.relative_to(ROOT)) for p in maps.every()]
missing = [n for n in names if not n.startswith(("tests/", "content/")) and not re.search(r"^%s(, \.h)?  \d" % re.escape(n), r.stdout, re.M) and not (n.endswith(".h") and re.search(r"^%s\.(cpp|cc), \.h  " % re.escape(n[:-2]), r.stdout, re.M))]
check("no file is left out of it: a .h that says the same as its .cpp stands beside it", not missing and "boop/src/dawn.cpp, .h  " in r.stdout and "\nboop/src/boop.h  " in r.stdout, missing[:5])
check("the list of all files is short, and every one says what it is for (%d bytes)" % len(r.stdout), len(r.stdout) < 16000 and not empty, empty)
check("  a file and its header say it only once", len(re.findall(r"^boop/src/life\.(?:cpp|h)", r.stdout, re.M)) == 1 and "the same\n" not in r.stdout)

# Every test cleans up behind itself: what makes a folder and does not clean up (mkdtemp) has to import tidy.py first, or pretend.py, which does that, too
from_pretend = ("tidy", "pretend", "pretend_boop", "pretend_web", "pretend_spotify")
messy = [p.name for p in sorted((ROOT / "tests").glob("*.py")) if "tempfile.mkdtemp(" in (t := p.read_text("utf-8")) and p.name not in ("tidy.py", "test_sound.py", "test_map.py")
         and not re.search(r"^(import|from) .*\b(%s)\b[^\n]*\n(?s:.*)tempfile\.mkdtemp\(" % "|".join(from_pretend), t, re.M)]
check("no test leaves folders on this Mac", not messy, messy)

# a second copy of the project. The home folder is a pretended one: whatever goes wrong here, the real brain does not notice
with tempfile.TemporaryDirectory() as d:
    d = Path(d); first, second = d / "homelab/robot", d / "copy/robot"
    for folder in (first / ".venv/bin", second):
        folder.mkdir(parents=True)
    (first / ".venv/bin/python").write_text('#!/bin/sh\nexec "%s" "$@"\n' % sys.executable); (first / ".venv/bin/python").chmod(0o755)
    (first / "robot").write_text('#!/bin/sh\necho "ASKED $*"\n'); (first / "robot").chmod(0o755)
    for name in ("robot", "map.py"):
        shutil.copy(ROOT / name, second / name)
    def go(*words, script="robot"):
        env = {k: v for k, v in os.environ.items() if k != "BOOP_BUILD"} | {"HOME": str(d)}      # whoever works in a second copy has it set. Then build.sh would not ask, but begin, in their real folder
        r = subprocess.run(["/bin/bash", str(second / script), *words], capture_output=True, text=True, env=env, cwd="/", timeout=20)
        return r.returncode, r.stdout + r.stderr
    code, said = go("map", "map.py")
    check("a second copy of the project finds a Python, and looks at its own files", code == 0 and said.startswith("map.py: "), said[:200])
    check("asking is answered by the first one", [go(w, "5") for w in ("status", "log")] == [(0, "ASKED status 5\n"), (0, "ASKED log 5\n")], go("status", "5"))
    for words in (("restart", "--no-stage"), ("stop",), ("boop", "put", "--yes"), ("original",), ("phone",), ("autostart", "on")):
        code, said = go(*words)
        check("robot %s does nothing in a second copy, and says where to go" % words[0], code == 1 and str(first / "robot") + " " + " ".join(words) in said and "ASKED" not in said, said[:200])
    (second / "boop/firmware").mkdir(parents=True)
    for name in ("boop/firmware/build.sh", "boop/firmware/simulate.sh"):
        shutil.copy(ROOT / name, second / name)
        code, said = go(script=name)
        check("%s asks for a place of its own there, or two programs get mixed" % name, code == 1 and "BOOP_BUILD=" in said and not (d / "homelab/tools").exists(), said[:200])
done()
