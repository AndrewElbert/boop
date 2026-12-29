"""Tests the pages for coding agents (AGENTS.md and what stands behind it): every path, link, command, test and name in them still exists, and the start pages
stay short. It cannot check the sentences around them. Silent, no internet. Run: .venv/bin/python tests/test_docs.py"""
import json, re, subprocess, sys
from pathlib import Path
from pretend import check, done
import datetime as dt
import store
from pretend import brain

ROOT = Path(__file__).resolve().parent.parent
HOME = ROOT.parent
START = {HOME / "AGENTS.md": 60, ROOT / "AGENTS.md": 130}                       # loaded into every session: so many lines at the most
PAGES = [*START, ROOT / "README.md", ROOT / "docs/brain.md", ROOT / "docs/robot-facts.md", ROOT / "docs/health.md", ROOT / "docs/tried.md", ROOT / "boop/README.md", ROOT / "boop/firmware/README.md",
         ROOT / "boop/firmware/FIRST-START.md", ROOT / "android/README.md"]
PRIVATE = re.compile(r"^(~/|/|(\.\./)?(data|secrets|backups|logs|\.venv|\.env|tools/robot|tools/drawing|tools/esptool)\b)|data/|secrets/|\.venv/|/Volumes/|^tools/$")     # not in Git: a fresh copy does not have them
ELSEWHERE = {"calendars.txt", "phone-alerts.txt", "status.json", "pulse.json", "health.db", "STATE.md", "idf.py", "otatool.py", "boop.log", "chip.log", "tape/chip.log", "tape/count/chip.log"}
PLACEHOLDER = re.compile(r"NAME|\bDIR\b|\bDAY\b|STICK")

files = subprocess.run(["git", "-C", str(HOME), "ls-files", "--cached", "--others", "--exclude-standard"], capture_output=True, text=True).stdout.split("\n")
files = [f for f in files if f and (HOME / f).exists()]
names = {Path(f).name for f in files}
code = "\n".join((HOME / f).read_text("utf-8", "ignore") for f in files if f.startswith("robot/") and re.search(r"\.(py|cpp|cc|c|h|mjs|js|html|swift|sh|patch|defaults|plist)$|/robot$|CMakeLists", f)
                 and "/fonts/" not in f and not f.endswith("test_docs.py"))
known = set(re.findall(r"[A-Za-z_]\w+", code))
command = (ROOT / "robot").read_text()
words = {w for line in re.findall(r"^    ([a-z|-]+)\)", command, re.M) for w in line.split("|")}
installer = set(re.search(r'choices=\[([^\]]+)\]', (ROOT / "boop/firmware/install.py").read_text())[1].replace('"', "").replace(" ", "").split(","))
tests = {p.stem[5:] for p in (ROOT / "tests").glob("test_*.py")}
parts = {p.stem for p in (ROOT / "boop/tools/checks").glob("*.mjs")}
patch = (ROOT / "boop/firmware/stackchan.patch").read_text("utf-8")               # names M5Stack's files that we change


def there(token, page):
    """Does this path exist, seen from the page, from robot/, from the top, or from the folders a page talks about?"""
    if PRIVATE.search(token) or PLACEHOLDER.search(token) or token in ELSEWHERE or "/%s\t" % token in patch or "/%s\n" % token in patch:
        return True
    token = token.split("#")[0].rstrip("/")
    bases = [page.parent, ROOT, HOME, ROOT / "boop", ROOT / "boop/firmware", ROOT / "boop/src", ROOT / "tests", ROOT / "app", ROOT / "content"]
    return any(b.glob(token) and list(b.glob(token)) if "*" in token else (b / token).exists() for b in bases) or "/" not in token and token in names


def slug(title):
    return re.sub(r"[^\w\- ]", "", re.sub(r"[`*]", "", title).strip().lower()).replace(" ", "-")


for page in PAGES:
    name, text = str(page.relative_to(HOME)), page.read_text("utf-8")
    plain = re.sub(r"```.*?```", "", text, flags=re.S)
    blocks = re.findall(r"```\w*\n(.*?)```", text, flags=re.S) + re.findall(r"^    (?=\S)(.*)$", plain, flags=re.M)
    ticks = re.findall(r"`([^`\n]+)`", plain)
    # links
    bad = []
    for target in re.findall(r"\]\(([^)\s]+)\)", plain):
        if re.match(r"https?:|mailto:", target):
            continue
        path, _, anchor = target.partition("#")
        file = (page.parent / path).resolve() if path else page
        if not file.exists():
            bad.append(target)
        elif anchor and file.suffix == ".md" and anchor not in {slug(t) for t in re.findall(r"^#+ (.+)$", file.read_text("utf-8"), re.M)}:
            bad.append(target)
    for target, title in re.findall(r"\]\(([^)\s#]+\.md)\), \"([^\"]+)\"", plain):              # [the page](README.md), "A headline in it"
        if (page.parent / target).exists() and "# %s\n" % title not in (page.parent / target).read_text("utf-8"):
            bad.append("%s in %s" % (title, target))
    check("%s: every link leads somewhere" % name, not bad, bad)
    # paths
    paths = [w.strip(".,;:()'\"") for t in ticks + blocks for w in t.split() if re.fullmatch(r"[\w./*~-]+\.(py|md|cpp|cc|c|h|json|mjs|js|html|sh|swift|txt|patch|yaml|defaults|wasm|css|xml|csv|lock|plist)|[\w./~-]+/", w.strip(".,;:()'\""))]
    bad = sorted({p for p in paths if not there(p, page) and not (page.parent.name == "android" and re.search(r"firmware/|app/lib|\.(cpp|h|dart)$|^(build|gradle)/$|^res/", p))})     # M5Stack's app, and the app that nobody has written yet
    check("%s: every path exists (%d looked at)" % (name, len(set(paths))), not bad, bad)
    # commands
    bad = []
    for line in ticks + blocks:
        for w, rest in re.findall(r"(?:^|[ /])robot ([a-z][a-z-]+)([^\n`]*)", line):
            if w in ("start", "stop") or w in words:
                if w == "boop" and (m := re.match(r"\s+([a-z]+)", rest)) and m[1] not in installer:
                    bad.append("robot boop " + m[1])
                if w == "test":
                    bad += ["robot test " + t for t in re.sub(r"[#;|&].*", "", rest).split() if re.fullmatch(r"[a-z_]+", t) and t != "quiet" and t not in tests]
            elif re.search(r"(^|\./|~/homelab/robot/)robot " + w, line):
                bad.append("robot " + w)
        bad += ["check.mjs " + w for m in re.findall(r"check\.mjs((?: [a-z]+)+)", line) for w in m.split() if w not in parts]
    check("%s: every command exists" % name, not bad, sorted(set(bad)))
    # names of functions and settings
    if page.parent.name != "android":
        bad = []
        for t in ticks:
            t = re.sub(r"\(.*", "()", t.strip())
            if re.fullmatch(r"[A-Za-z_][\w]*((\.|::)[A-Za-z_]\w*)*(\(\))?", t) and (re.search(r"[_(]|::|[a-z]\.[A-Za-z]", t) or re.fullmatch(r"[A-Z][A-Z_]{3,}", t)) and not re.search(r"\.(py|md|sh|cc|h|c|cpp|mjs|json|html|swift|patch|sock|key|yaml|wasm)$", t) and not PLACEHOLDER.search(t):
                last = re.split(r"\.|::", t.rstrip("()"))[-1]
                if last not in known | tests | parts:
                    bad.append(t)
        check("%s: every name is still in the code" % name, not bad, sorted(set(bad)))

for page, most in START.items():
    n = len(page.read_text("utf-8").split("\n"))
    check("%s is short: %d lines of at most %d" % (page.relative_to(HOME), n, most), n <= most)
    check("%s beside it reads it" % (page.parent / "CLAUDE.md").relative_to(HOME), (page.parent / "CLAUDE.md").read_text().strip().split("\n")[0] == "@AGENTS.md")

guide, start = (ROOT / "docs/brain.md").read_text("utf-8"), (ROOT / "AGENTS.md").read_text("utf-8")
table = guide[guide.index("## Which file does what"):]
bad = [p.name for p in ROOT.glob("*.py") if "`%s`" % p.name not in table]
check("every program of the brain stands in the table", not bad, bad)
bad = sorted(t for t in tests if "`%s`" % t not in table and t not in ("docs",))
check("every test stands in the table", not bad, bad)
bad = [p.name for p in (ROOT / "boop/src").iterdir() if p.suffix in (".cpp", ".h") and not re.search(r"`(src/)?%s(\.\w+)?`" % re.escape(p.stem), (ROOT / "boop/README.md").read_text("utf-8"))]
check("every file of the screens stands in their page", not bad, bad)

p = brain([dt.datetime(2026, 12, 28, 9, 0, tzinfo=store.ZONE)])
listed, quotes = len(p.listing()), json.loads((ROOT / "content/mornings.json").read_text("utf-8"))
for page in (ROOT / "AGENTS.md", ROOT / "docs/brain.md"):
    said = {int(n) for n in re.findall(r"\b(\d+) tools", page.read_text("utf-8"))} - {32}
    check("%s says how many tools there are (%d)" % (page.name, listed), said <= {listed}, said)
many = len(quotes["mornings"]), len({b["link"] for b in quotes["books"].values()})      # some books are there in two parts
check("and how many quotes", "%d quotes from %d old books" % many in guide, many)
done()
