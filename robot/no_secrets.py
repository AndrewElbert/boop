"""no_secrets.py - before a commit: does anything private stand in the files that Git would take? It says only where, never what.
  robot safe-to-commit          looks at everything that changed
  robot safe-to-commit --all    looks at every file in Git"""
import json, re, subprocess, sys
from pathlib import Path

HOME = Path(__file__).resolve().parent.parent
DIARY = "STATE.md"                                          # describes this home, so its addresses may stand there
LOOKS_PRIVATE = ((r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", "an e-mail address"), (r"eyJ[\w-]{20,}", "a token"), (r"\b192\.168\.\d+\.\d+", "an address in the home network"))


def first(root):
    """The copy of the project that has the secrets. In a second copy (a Git worktree) they are missing, and without them this check would find nothing."""
    out = subprocess.run(["git", "-C", str(root), "worktree", "list", "--porcelain"], capture_output=True, text=True).stdout
    return Path(out.split("\n")[0].partition(" ")[2] or root)


def secrets_of(root):
    """[(file, secret)]: every long word in the secrets folder, and the key of the phone page."""
    files = [f for f in (root / "secrets").glob("*") if f.is_file()] + [root / "robot/data/remote.key", root / "robot/data/robot.key"]
    return [(f.name, w) for f in files if f.is_file() for w in re.findall(r"[^\s\"']{16,}", f.read_text("utf-8", "ignore"))]


def stops_of(root):
    """The names of the user's own train stops: allowed in a list of all stations, but worth a look."""
    try:
        own = json.loads((root / "robot/data/settings.json").read_text("utf-8")).get("stops", [])
    except (OSError, ValueError):
        return []
    return [s for s in {x.get("station") or x.get("name") or "" for x in own if isinstance(x, dict)} if len(s) > 5]


def files(root, everything=False):
    git = lambda *a: subprocess.run(["git", "-C", str(root), *a, "-z"], capture_output=True, text=True, check=True).stdout.split("\0")
    return sorted(set(filter(None, git("ls-files") if everything else git("ls-files", "-m", "-o", "--exclude-standard") + git("diff", "--cached", "--name-only"))))


def look(root, everything=False):
    """(how many files, problems, notes)"""
    secrets, stops, names, bad, notes = secrets_of(first(root)), stops_of(first(root)), files(root, everything), [], []
    for name in names:
        path = root / name
        if not path.is_file():
            continue                                        # it was deleted
        text = path.read_text("utf-8", "ignore")
        readable = "\n".join(re.findall(r"[ -~]{16,}", text)) if "\0" in text else text          # in a picture: its squeezed data looks like anything, but who made it may stand there in letters
        line = lambda at: text[:at].count("\n") + 1
        bad += ["%s line %d: something from %s" % (name, line(text.index(w)), where) for where, w in secrets if w in text]
        for pattern, what in LOOKS_PRIVATE:
            found = ["%s line %d: %s" % (name, line(m.start()), what) for m in re.finditer(pattern, readable) if "example" not in m.group(0) and "noreply" not in m.group(0)]
            (notes if name == DIARY else bad).extend(found)
        if name.endswith((".py", ".md")):
            notes += ["%s line %d names one of your own stops" % (name, line(text.index(s))) for s in stops if s in text]
    return len(names), bad, notes


if __name__ == "__main__":
    count, bad, notes = look(HOME, "--all" in sys.argv)
    for x in bad:
        print("STOP  " + x)
    for x in notes:
        print("note  " + x)
    print("%d files looked at. %s" % (count, "Nothing private in them." if not bad else "Do not commit before this is fixed."))
    sys.exit(1 if bad else 0)
