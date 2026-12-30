"""words.py - names, time phrases and jokes shared by all the robot's powers. The word lists and the plain time parser are in phrases.py."""
import datetime as dt
import difflib
import random
import re

from phrases import COMPLIMENTS, FORTUNES, HYPE, JOKES, SERIOUS, find_time, find_what, say_when

MONTH = "jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec"
DAYS_OF = (31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)


def _nth(year, month, weekday, n):
    """The nth weekday of a month (Monday is 0); n=-1 is the last one."""
    if n > 0:
        first = dt.date(year, month, 1)
        return first + dt.timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))
    last = dt.date(year + (month == 12), month % 12 + 1, 1) - dt.timedelta(days=1)
    return last - dt.timedelta(days=(last.weekday() - weekday) % 7)


def _easter(year):
    a, b, c = year % 19, year // 100, year % 100
    d = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    e = (32 + 2 * (b % 4) + 2 * (c // 4) - d - c % 4) % 7
    f = d + e - 7 * ((a + 11 * d + 22 * e) // 451) + 114
    return dt.date(year, f // 31, f % 31 + 1)


HOLIDAYS = {
    "New Year's Eve": lambda y: dt.date(y, 12, 31), "New Year's Day": lambda y: dt.date(y, 1, 1), "Valentine's Day": lambda y: dt.date(y, 2, 14),
    "Saint Patrick's Day": lambda y: dt.date(y, 3, 17), "Easter": _easter, "Mother's Day": lambda y: _nth(y, 5, 6, 2), "Memorial Day": lambda y: _nth(y, 5, 0, -1),
    "Father's Day": lambda y: _nth(y, 6, 6, 3), "Independence Day": lambda y: dt.date(y, 7, 4), "Labor Day": lambda y: _nth(y, 9, 0, 1), "Halloween": lambda y: dt.date(y, 10, 31),
    "Thanksgiving": lambda y: _nth(y, 11, 3, 4), "Christmas Eve": lambda y: dt.date(y, 12, 24), "Christmas": lambda y: dt.date(y, 12, 25), "Groundhog Day": lambda y: dt.date(y, 2, 2),
    "April Fools' Day": lambda y: dt.date(y, 4, 1), "Pi Day": lambda y: dt.date(y, 3, 14)}
_SAID = [(r"new year'?s'? ?eve|nye", "New Year's Eve"), (r"new year'?s?(?:'? day)?", "New Year's Day"), (r"valentine'?s?(?:'? day)?", "Valentine's Day"), (r"(?:st\.?|saint) (?:patrick'?s|paddy'?s)(?: day)?", "Saint Patrick's Day"),
         (r"easter(?: sunday)?", "Easter"), (r"mothers?'?s?'? day", "Mother's Day"), (r"memorial day", "Memorial Day"), (r"fathers?'?s?'? day", "Father's Day"), (r"independence day|(?:the )?(?:4th|fourth) of july", "Independence Day"),
         (r"labor day", "Labor Day"), (r"halloween", "Halloween"), (r"thanksgiving(?: day)?", "Thanksgiving"), (r"(?:christmas|xmas) ?eve", "Christmas Eve"), (r"(?:christmas|xmas)(?: day)?", "Christmas"),
         (r"groundhog day", "Groundhog Day"), (r"april fool'?s?'?(?: day)?", "April Fools' Day"), (r"pi day", "Pi Day")]


def next_holiday(name, today):
    day = HOLIDAYS[name](today.year)
    return day if day >= today else HOLIDAYS[name](today.year + 1)


def plain_dates(text, today):
    """'New Year's Eve at 11' -> 'December 31 at 11', so the time parser understands it."""
    text = str(text).replace("\u2019", "'")
    for pattern, name in _SAID:
        text = re.sub(r"\b(?:%s)(?![a-z])" % pattern, lambda _: next_holiday(name, today).strftime("%B ") + str(next_holiday(name, today).day), text, flags=re.IGNORECASE)
    return text


def spoken(text):
    """Text that sounds right out loud: no emoji, no markup."""
    text = re.sub(r"https?://\S+", "", str(text))
    text = re.sub(r"[*_#`|<>\[\]{}\\~^]", " ", text)
    text = "".join(c for c in text if ord(c) < 0x2190 or 0x2E80 <= ord(c) < 0xE000 or c in "\u2019\u2018\u201c\u201d\u2026")
    return re.sub(r"[ \t]+", " ", text).strip()


def clean_story(text):
    """What a small model wrote, made fit to say: one paragraph, no quotes around it, no half sentence at the end."""
    text = " ".join(spoken(text).split()).strip("\"\u201c\u201d' ")
    text = re.sub(r"^(beep|robot|answer|dream)\s*:\s*", "", text, flags=re.IGNORECASE)
    if text and text[-1] not in ".!?\u2026":
        end = max(text.rfind(c) for c in ".!?")
        text = text[:end + 1] if end > 15 else text + "."
    return text


def fit(text, limit=1000):
    """Cut to at most this many bytes, at the end of a sentence if there is one. The robot's cloud drops longer answers."""
    text = spoken(text)
    if len(text.encode()) <= limit:
        return text
    cut = text.encode()[:limit].decode("utf-8", "ignore")
    end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "), cut.rfind("\n"))
    return cut[:end + 1].strip() if end > limit * 0.5 else cut[:cut.rfind(" ")].strip() + "..."


def which_action(said, meanings):
    """What a tool is to do: (action, warning). meanings: {"read": "show list", "clear": "empty"}, every action with the other words for it, the harmless one first.
    Never by likeness: "set" was once close enough to "empty", and the shopping list was gone. For a word that nobody knows it is the harmless one, and the
    warning goes in front of the answer, or the model in the cloud takes a polite answer for a yes."""
    for w in re.findall(r"[a-z]+", re.sub(r"\b(check|tick|cross)\w*( it)? off\b", "done", str(said).lower())):        # "check" is to look, "check off" is not
        for name, others in meanings.items():
            if any(w == k or len(k) > 2 and w.startswith(k[:-1] if k.endswith("e") and len(k) > 4 else k) for k in [name, *others.split()]):
                return name, ""
    return next(iter(meanings)), "Nothing was changed: this tool can't do \"%s\", only %s. " % (str(said)[:30], ", ".join(meanings)) if str(said).strip() else ""


def closest(word, choices, cutoff=0.55):
    """The best matching choice for what somebody said, or None."""
    word = re.sub(r"[^a-z0-9 ]", " ", str(word).lower()).strip()
    word = re.sub(r"\s+", " ", word)
    if not word:
        return None
    table = {re.sub(r"[^a-z0-9 ]", " ", str(c).lower()).strip(): c for c in choices}
    if word in table:
        return table[word]
    said = set(word.split())
    inside = [k for k in table if k and set(k.split()) <= said]
    if inside:
        return table[max(inside, key=len)]
    around = [k for k in table if len(word) > 2 and word in k]
    if around:
        return table[min(around, key=len)]
    near = difflib.get_close_matches(word, list(table), n=1, cutoff=cutoff)
    return table[near[0]] if near else None


class Deck:
    """Deals items in random order and does not repeat one until all have been used. Remembers across restarts."""

    def __init__(self, store, name, items):
        self.store, self.name, self.items = store, name, list(items)

    def draw(self):
        decks = self.store.doc("decks", {})
        left = [i for i in decks.get(self.name, []) if isinstance(i, int) and i < len(self.items)]
        if not left:
            left = list(range(len(self.items)))
            random.shuffle(left)
        item = self.items[left.pop()]
        decks[self.name] = left
        self.store.save("decks")
        return item
