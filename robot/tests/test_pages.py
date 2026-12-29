"""Checks the phone page, the big screen and the two pages about Boop's health without opening them: nothing from outside, no text that turns into HTML, only buttons
that exist, tidy HTML, and JavaScript that can be read. Silent. Run: .venv/bin/python tests/test_pages.py"""
import re, shutil, subprocess, sys, tempfile
from html.parser import HTMLParser
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent
HEALTH = {"health", "watch", "off", "leave"}                                          # only for the pages about his health
COMMANDS = set("say ask effect music volume show endshow head feel light remind cancel heard snooze remember forget undo message unsend list home hush restart events spot playlist words".split()) | HEALTH
VOID = set("area base br col embed hr img input link meta source track wbr".split())
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/A/Helpers/jsc"
bad = 0


def check(name, ok, note=""):
    global bad
    bad += not ok
    print(("ok    " if ok else "WRONG ") + name + ((" -> " + str(note)[:300]) if not ok else ""))


class Page(HTMLParser):
    """Walks through the page once and writes down what is odd."""

    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.open, self.odd, self.ids, self.outside, self.inline, self.targets, self.silent, self.script = [], [], [], [], [], [], [], ""
        self.button = None
        self.feed(text)
        self.close()
        self.odd += ["<%s> in line %d is never closed" % o for o in self.open]

    def handle_starttag(self, tag, attrs, closed=False):
        line, a = self.getpos()[0], {k: v or "" for k, v in attrs}
        self.ids += [a["id"]] if "id" in a else []
        self.targets += [a["for"]] if "for" in a else []
        self.inline += ["%s in line %d" % (k, line) for k in a if k.startswith("on") or k == "srcdoc"]
        self.outside += ["%s in line %d" % (k, line) for k, v in a.items() if k in ("src", "href", "srcset", "action", "poster", "data") and not re.match(r"data:image/|#|/(?!/)", v)]
        if tag == "button":
            self.button = [line, a.get("aria-label", "") or a.get("id", "")]        # one with an id gets its words from the script
        elif self.button and a.get("aria-label"):
            self.button[1] += a["aria-label"]
        if tag not in VOID and not closed:
            self.open.append((tag, line))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs, closed=True)

    def handle_endtag(self, tag):
        if tag == "button" and self.button:
            self.silent += [] if self.button[1].strip() else ["line %d" % self.button[0]]
            self.button = None
        if self.open and self.open[-1][0] == tag:
            self.open.pop()
        else:
            self.odd.append("</%s> in line %d does not fit" % (tag, self.getpos()[0]))

    def handle_data(self, text):
        if self.open and self.open[-1][0] == "script":
            self.script += text
        elif self.button:
            self.button[1] += text


def parses(script, module=False):
    """"" when the JavaScript can be read, the complaint when not, None when nothing here can tell."""
    with tempfile.TemporaryDirectory(prefix="robot-test-") as d:
        f = Path(d) / ("page.mjs" if module else "page.js")
        f.write_text(script, "utf-8")
        node = shutil.which("node") or shutil.which("node", path="/usr/local/bin:/opt/homebrew/bin")
        how = [node, "--check", str(f)] if node else [JSC, "-e", "checkSyntax('%s')" % f] if Path(JSC).exists() else None
        if not how:
            return None
        r = subprocess.run(how, capture_output=True, text=True, timeout=20)
        return "" if r.returncode == 0 else (r.stderr or r.stdout or "it does not parse").strip()


def main():
    faces, server = [], HERE / "remote.py"
    known = set(re.findall(r"async def do_(\w+)", server.read_text("utf-8"))) if server.exists() else None
    for name, wanted in (("app/remote.html", COMMANDS - HEALTH), ("app/screen.html", {"heard", "snooze"}), ("app/health.html", {"health"}), ("app/monitor.html", HEALTH - {"health"}), ("boop/web/preview.html", {"ask", "remind"})):
        text = (HERE / name).read_text("utf-8")
        page, says = Page(text), lambda what: "%s: %s" % (name, what)
        js, asked = page.script, set(re.findall(r"""\bdo: ?["'`](\w+)""", page.script))
        check(says("the HTML is tidy"), text.lower().startswith("<!doctype html>") and not page.odd, page.odd)
        check(says("every id is there once"), len(page.ids) == len(set(page.ids)), [i for i in page.ids if page.ids.count(i) > 1])
        lost = (set(re.findall(r'\$\("([\w-]+)"\)', js)) | set(page.targets)) - set(page.ids)
        check(says("the script and the labels only point at things that exist"), not lost, lost)
        check(says("every button has words"), not page.silent, page.silent)
        far = [a for a in re.findall(r"https?://[^\s\"'`<>)]*", text) if a != "http://www.w3.org/2000/svg"] + page.outside + re.findall(r"@import[^;]*|url\((?![\"']?(?:data:|#))[^)]*", text)
        check(says("nothing comes from outside"), not far, far)
        risky = re.findall(r"innerHTML|outerHTML|insertAdjacentHTML|createContextualFragment|parseFromString|setHTML\w*|document\.write\w*|\beval\b|new Function|javascript:|set(?:Timeout|Interval)\(\s*[\"'`]", text) + page.inline
        check(says("words are never treated as HTML or as a program"), not risky, risky)
        check(says("the key never goes into a query"), not re.search(r"\?(k|key)=", text) and "location.hash" in js)
        check(says("no button asks for something unknown"), asked <= COMMANDS and not re.search(r"\bdo: ?[^\"'`\s]", js), asked - COMMANDS)
        check(says("everything it should offer is there"), asked == wanted, asked ^ wanted)
        if known is not None:
            check(says("remote.py knows every button"), asked <= known, asked - known)
        wrong = parses(js, 'type="module"' in text)
        print("note  " + says("no JavaScript reader here, so the script was not checked")) if wrong is None else check(says("the script can be read"), bool(js.strip()) and not wrong, wrong)
        faces.append(re.findall(r"// ==== FACE.*?// ==== END OF FACE ====", js, re.S))
    check("both pages draw the same face", len(faces[0]) == 1 and faces[0] == faces[1])
    print("ALL GOOD" if not bad else "%d WRONG" % bad)


main()
sys.exit(1 if bad else 0)
