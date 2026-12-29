"""quotes.py - are the morning quotes real? It compares every one, word by word, with the old book it comes from.

    .venv/bin/python quotes.py           (or: robot quotes)

Many famous "quotes" were never said by the people under them. So nothing goes into content/mornings.json that does not pass here.
All books are older than the copyright (Project Gutenberg, and Wikisource for five texts). The first run loads them, about 100 files, one after
another with a pause, into ~/homelab/tools/books; after that it takes a few seconds and needs no internet. What leaves the house: the numbers of the books.
When everything is right it writes content/mornings.checked. tests/test_morning.py looks at that, so a quote that nobody compared can't slip in.
"""
import hashlib
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

BOOKS = Path("~/homelab/tools/books").expanduser()
FILE = Path(__file__).resolve().parent / "content" / "mornings.json"
SEAL = FILE.with_suffix(".checked")


def flat(text):
    """Only the words count: no line ends and marks, no footnote numbers, verse numbers or brackets of the translators."""
    text = text.replace("\u2019", "'").replace("_", "").replace("\ufeff", "")
    text = re.sub(r"\(\d+\)|\{\d+\}|\[\d+\]|\[Pg \d+\]", "", re.sub(r"\s+", " ", text))
    text = re.sub(r"\b\d+:\d+ |\b\d{1,3}\. ", "", text)
    return " %s " % " ".join(re.findall(r"\w+(?:'\w+)*", re.sub(r"[()\[\]]", "", text).lower()))


def missing(quote, book):
    """The part of the quote that does not stand in the book, or ''. A quote may leave something out where it has an ellipsis. book: already flat."""
    at = 0
    for piece in quote.split("\u2026"):
        at = book.find(flat(piece), at) + 1
        if not at:
            return piece.strip()
    return ""


def _get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "home-robot/1.0"}), timeout=30).read()


def load(link):
    """The text of a book: from the folder, or once from the library."""
    name = urllib.parse.unquote(link.rstrip("/").split("/wiki/")[-1] if "/wiki/" in link else link.rstrip("/").rsplit("/", 1)[1])
    path = BOOKS / (re.sub(r"[^\w-]", "_", name) + ".txt")
    if not path.exists():
        BOOKS.mkdir(parents=True, exist_ok=True)
        (BOOKS / ".gitignore").write_text("*\n")
        if "/wiki/" in link:
            page = json.loads(_get("https://en.wikisource.org/w/api.php?" + urllib.parse.urlencode({"action": "parse", "page": name, "prop": "text", "redirects": 1, "format": "json", "formatversion": 2})))["parse"]["text"]
            page = re.sub(r"(?s)<style.*?</style>|<sup.*?</sup>|<span class=\"pagenum.*?</span>|<[^>]+>", " ", page)
            text = page.replace("&#160;", " ").replace("&amp;", "&")
        else:
            base = "https://gutenberg.pglaf.org/%s/%s/" % ("/".join(name[:-1]) or "0", name)          # their mirror for programs
            files = re.findall(r'href="(%s(?:-0|-8)?\.txt)"' % name, _get(base).decode("utf-8", "replace"))
            best = next((f for end in ("-0.txt", "-8.txt", ".txt") for f in files if f.endswith(end)), "")
            raw = _get(base + best) if best else re.sub(rb"<[^>]+>", b" ", _get(base + "%s-h/%s-h.htm" % (name, name)))
            text = raw.decode("utf-8" if best.endswith("-0.txt") or not best else "latin-1")
        path.write_text(text, "utf-8")
        time.sleep(7 if "/wiki/" in link else 1.5)
    return path.read_text("utf-8")


def seal(data):
    """A number that changes with every letter of a quote and with every book. The test compares it: so nobody forgets to run this program."""
    return hashlib.sha256(json.dumps([[data["books"][m["book"]]["link"], m["say"]] for m in data["mornings"]]).encode()).hexdigest()


def main():
    data, books, bad = json.loads(FILE.read_text("utf-8")), {}, 0
    for m in data["mornings"]:
        link = data["books"][m["book"]]["link"]
        if link not in books:
            books[link] = flat(load(link))
        gap = missing(m["say"], books[link])
        if gap:
            bad += 1
            print("NOT IN THE BOOK: %s, %s: %s" % (data["books"][m["book"]]["by"], m["from"], gap))
    print("%d quotes compared with %d old books. %s" % (len(data["mornings"]), len(books), "%d %s wrong." % (bad, "is" if bad == 1 else "are") if bad else "Every word is right."))
    if not bad:
        SEAL.write_text(seal(data) + "\n")
    return bad


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
