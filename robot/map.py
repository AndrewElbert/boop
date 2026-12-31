"""map.py - the map of a file: its parts and in which line they begin, so that nobody has to read the whole file. For coding agents.

  robot map                       every file with its size and what it is for
  robot map powers.py             the parts of one file. Then read only what you need: sed -n '639,665p' powers.py
  robot map powers.py weather     only the parts with that word in their name or their description
"""
import ast
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NO_USE = re.compile(r"boop/fonts/|\.(wasm|checked|plist|svg|webmanifest|lock|csv)$|\.gitignore$|CLAUDE\.md$|CMakeLists|sdkconfig")           # made by programs, or nothing to read in them
SECTION = re.compile(r"^\s*(?:#|//) ?-{4,} (.+?)\s*$")
C_START = re.compile(r"^(?:    )?(?!return|else|if|for|while|switch|case|using|static_assert|new|delete|throw|#)"
                     r"((?:template ?<[^>]*> ?)?(?:[\w:]+(?:<[^()]*?>)?[&*]* +(?:const )?[&*]?)*~?[\w:]+)\((?:[^;]*|[^;]*\{.*)$")
C_TYPE = re.compile(r"^(?:    )?(?:typedef )?((?:class|struct|enum(?: class)?|namespace) \w+)")
JS_START = re.compile(r"^(?:export )?(?:(?:async )?function\*? (\w+)|(?:const|let) (\w+) = (?:async )?(?:\([^)]*\)|\w+) =>)")
HTML_PART = re.compile(r"^\s*<(section|dialog|main|nav|header|footer|style|script)\b([^>]*)>")


def short(text, room=110):
    text = " ".join(str(text or "").split())
    return text if len(text) <= room else text[:room - 1] + "…"


def python(text):
    """(line, how deep, name, what it does) for every class, function and headline."""
    rows, tree = [], ast.parse(text)

    def look(body, depth):
        for n in body:
            if isinstance(n, ast.ClassDef):
                rows.append((n.lineno, depth, "class " + n.name, ast.get_docstring(n)))
                look(n.body, depth + 1)
            elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                about = ast.get_docstring(n) or ""
                for d in n.decorator_list:                                       # a tool: what the cloud reads
                    if isinstance(d, ast.Call) and d.args and isinstance(d.args[0], ast.Constant):
                        about = str(d.args[0].value)
                rows.append((n.lineno, depth, "%s(%s)" % (n.name, ", ".join(a.arg for a in n.args.posonlyargs + n.args.args + n.args.kwonlyargs if a.arg != "self")), about))
            elif isinstance(n, ast.Assign) and depth == 0 and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name) and n.targets[0].id.isupper():
                rows.append((n.lineno, depth, n.targets[0].id, ""))
    look(tree.body, 0)
    return rows


def c(text):
    rows = []
    for i, l in enumerate(text.split("\n"), 1):
        code, _, note = l.partition("//")
        m, code = C_TYPE.match(code), code.rstrip()
        if m and not code.endswith(";") or m and "enum" in m[1]:
            rows.append((i, l.startswith(" "), m[1], note))
        elif (m := C_START.match(code)) and not code.endswith((",", ";")) and " " in m[1].strip() + (" " if "::" in m[1] else ""):
            rows.append((i, l.startswith(" "), m[1].strip().split(" ")[-1].lstrip("*&") + "()", note))
    return rows


def web(text):
    rows = []
    for i, l in enumerate(text.split("\n"), 1):
        if m := JS_START.match(l):
            rows.append((i, 0, (m[1] or m[2]) + "()", l.partition(" // ")[2]))
        elif m := HTML_PART.match(l):
            rows.append((i, 0, "<%s%s>" % (m[1], " " + short(m[2].strip(), 40) if m[2].strip() else ""), ""))
    return rows


def markdown(text):
    code = False
    rows = []
    for i, l in enumerate(text.split("\n"), 1):
        code ^= l.startswith("```")
        if not code and (m := re.match(r"(#+) (.+)", l)):
            rows.append((i, len(m[1]) - 1, m[2], ""))
    return rows


def parts(path):
    text = path.read_text("utf-8", "replace")
    kind = path.suffix
    rows = python(text) if kind == ".py" else c(text) if kind in (".cpp", ".cc", ".c", ".h") else web(text) if kind in (".html", ".js", ".mjs") else markdown(text) if kind == ".md" else []
    if kind != ".md":
        rows += [(i, 0, "--- " + m[1], "") for i, l in enumerate(text.split("\n"), 1) if (m := SECTION.match(l))]
    return sorted(rows)


def about(path):
    """What a file is for, in its own words: the first line of its description, or its headline."""
    if path.suffix == ".json":
        return (re.search(r'"about": *"([^"]+)', path.read_text("utf-8")[:3000]) or [0, "texts" if "content" in path.parts else ""])[1]
    if path.suffix == ".patch":
        return "every change to the maker's own files"
    if path.suffix in (".cpp", ".cc", ".c") and re.search(r"\bsee %s\.h" % re.escape(path.stem), path.read_text("utf-8")[:300]) and path.with_suffix(".h").is_file():
        return about(path.with_suffix(".h"))
    for l in path.read_text("utf-8", "replace").split("\n")[:12]:
        l = re.sub(r'^(#!.*|<!doctype.*|<html.*|<head.*|<meta.*|#pragma.*|\s*)$|^(\s*("""|//|/\*|#+|<!--)\s*)', "", l, flags=re.I).strip()
        if len(l) > 8 and not re.match(r"(import|from|#?include|using|cmake_|set\()", l):
            return re.sub(r"^%s\s*[-:]\s*" % re.escape(path.name), "", re.sub(r"<[^>]+>|\"\"\"$|-->$", "", l))
    return ""


def tokens(path):
    return path.stat().st_size / 3.6


def every():
    names = subprocess.run(["git", "-C", str(HERE), "ls-files", "--cached", "--others", "--exclude-standard"], capture_output=True, text=True).stdout.split("\n")
    return sorted((HERE / n for n in names if n and (HERE / n).is_file() and not NO_USE.search(n)), key=lambda p: (len(p.relative_to(HERE).parts) > 1, p))


def main(args):
    if not args:
        same = {"tests": [], "content": []}                                      # they all do the same kind of thing: one line for all of them
        for p in every():
            folder = p.relative_to(HERE).parts[0]
            pair = [q for q in (p.with_suffix(s) for s in ((".cpp", ".cc") if p.suffix == ".h" else (".h",) if p.suffix in (".cpp", ".cc") else ())) if q.is_file() and about(q) == about(p)]
            if folder in same:
                same[folder].append(p.name)
            elif not (pair and p.suffix == ".h"):                                # it stands beside its .cpp, which says the same about itself
                print("%s  %.0fk  %s" % ("%s%s" % (p.relative_to(HERE), ", .h" if pair else ""), max(1, sum(map(tokens, [p, *pair])) / 1000), short(about(p), 56)))
        names = [re.fullmatch(r"test_(.+)\.py", n) for n in same["tests"]]        # robot test wants only this part of the name
        print("tests/  %s\ntests/test_NAME.py  %s" % (" ".join(n for n, m in zip(same["tests"], names) if not m), " ".join(m[1] for m in names if m)))
        print("content/NAME.json  %s" % " ".join(n.removesuffix(".json") for n in same["content"]))
        print("\nThe number: how many thousand tokens the whole file costs. robot map FILE shows its parts with their lines.")
        return 0
    path = next((p for p in (Path(args[0]), HERE / args[0], HERE / "boop" / args[0], HERE / "boop/src" / args[0]) if p.is_file()), None) or next((p for p in every() if p.name == args[0]), None)
    if not path:
        print("There is no file %s. robot map, without a name, lists them all." % args[0])
        return 1
    rows, words = parts(path), [w.lower() for w in args[1:]]
    path = path.resolve()
    print("%s: %d lines, about %.1fk tokens. %s" % (path.relative_to(HERE) if HERE in path.parents else path, path.read_text("utf-8", "replace").count("\n"), tokens(path) / 1000, short(about(path))))
    for line, depth, name, what in rows:
        if all(w in (name + " " + str(what)).lower() for w in words):
            print("%5d  %s%s%s" % (line, "    " * depth, short(name, 80), "   " + short(what, 100 - 4 * depth) if what else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
