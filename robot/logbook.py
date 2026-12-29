"""logbook.py - "I took my pills", "when did we last water the plants?", "what did I spend on groceries this month?"

  book.did("took my pills", "", "", "Maria")   note it, with the time; says so when it was already done today
  book.ask("take my pills", "")                 the last time, how often, and sums of amounts
  book.every("water the plants", 7)             a chore that is due again some days after it was done the last time
  book.due(now)                                 what is due today or late
  book.undo()                                   take back the last note

Everything stays in robot/data/logbook.json on this Mac.
"""
import datetime as dt
import difflib
import re

from clock import parse_when
from words import spoken

KEEP = 4000
PAST = {"took": "take", "taken": "take", "ate": "eat", "eaten": "eat", "drank": "drink", "drunk": "drink", "ran": "run", "fed": "feed", "went": "go", "gone": "go", "bought": "buy", "paid": "pay", "gave": "give", "given": "give",
        "slept": "sleep", "wrote": "write", "swam": "swim", "spent": "spend", "swept": "sweep", "made": "make", "read": "read", "rode": "ride", "called": "call", "saw": "see", "met": "meet", "weighed": "weigh", "got": "get", "vacuumed": "vacuum",
        "medicine": "pill", "medication": "pill", "med": "pill", "meds": "pill", "tablet": "pill", "vitamins": "vitamin"}
DROP = set("i we he she they you it me us my our his her their your the a an some of on in at to for and with just already again today yesterday tonight now this that did do does done have has had was were be been is are last time when how "
           "often many much long ago since usually morning evening night afternoon week month year day days all out up off about get got go".split())
SPANS = (("today", r"\btoday\b|\btonight\b"), ("yesterday", r"\byesterday\b"), ("week", r"\bweek\b"), ("month", r"\bmonth\b"), ("year", r"\byear\b"))
NUMBER = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "half": 0.5, "a": 1, "an": 1}


def core(text):
    """The words that matter, in one form: 'I took my pills' and 'take the pill' are the same thing."""
    out = []
    for w in re.findall(r"[a-z]+", str(text).lower().replace("'s", "")):
        w = PAST.get(w, w)
        if w in DROP:
            continue
        if w not in PAST.values():
            for end, put in (("ied", "y"), ("ies", "y"), ("sses", "ss"), ("ing", ""), ("ed", ""), ("s", "")):
                if w.endswith(end) and len(w) - len(end) >= 3 and not w.endswith("ss"):
                    w = w[:-len(end)] + put
                    break
            w = re.sub(r"([bdgmnprt])\1$", r"\1", w)       # mopped -> mop
        out.append(PAST.get(w, w).rstrip("e"))
    return out


def alike(a, b):
    """0 to 1: how much two notes are about the same thing."""
    a, b = set(a), set(b)
    if not a or not b:
        return 0.0
    hit = sum(1 for w in a if w in b or difflib.get_close_matches(w, b, 1, 0.84))
    return hit / min(len(a), len(b)) * 0.7 + hit / max(len(a), len(b)) * 0.3


def number(text):
    """'45 dollars' -> (45.0, 'dollars'), '$12.50' -> (12.5, 'dollars'), 'two glasses' -> (2, 'glasses')"""
    text = str(text).lower().replace(",", "")
    m = re.search(r"(\$)?\s*(\d+(?:\.\d+)?)\s*(?:%|([a-z]+))?", text)
    if m:
        return float(m.group(2)), "dollars" if m.group(1) or (m.group(3) or "").startswith(("dollar", "buck")) else m.group(3) or ""
    m = re.search(r"\b(%s)\s+([a-z]+)" % "|".join(NUMBER), text)
    return (NUMBER[m.group(1)], m.group(2)) if m else (None, "")


def nice(n, unit=""):
    text = "%g" % round(n, 2)
    unit = unit if n != 1 else re.sub(r"(?<=[a-z]{3})s$", "", unit)
    return (text + " " + unit).strip()


def clock(t):
    return t.strftime("%I:%M %p").lstrip("0")


def ago(at, now):
    """'today at 8:12 AM', 'yesterday at 9 PM', '8 days ago, on Saturday, December 19'"""
    days = (now.date() - at.date()).days
    if days <= 1:
        return "%s at %s" % ("today" if days == 0 else "yesterday", clock(at))
    return "%d days ago, on %s %d" % (days, at.strftime("%A, %B"), at.day)


def past(text, now):
    """When it happened, in their words -> a time that is not in the future. Empty means now."""
    low = " ".join(str(text or "").lower().split())
    if not low or re.search(r"\b(now|just|moment)\b", low):
        return now
    m = re.search(r"(\d+|%s) (minute|hour|day|week)s? ago" % "|".join(NUMBER), low)
    if m:
        n = float(m.group(1)) if m.group(1).isdigit() else NUMBER[m.group(1)]
        return now - dt.timedelta(**{m.group(2) + "s": n})
    part = next((h for word, h in (("morning", 8), ("noon", 12), ("afternoon", 15), ("evening", 19), ("last night", 21), ("night", 21)) if word in low), None)
    back = 1 if "yesterday" in low or "last night" in low else 0
    name = re.search(r"\b(mon|tues|wednes|thurs|fri|satur|sun)day\b", low)
    if name:
        back = (now.weekday() - ["mon", "tues", "wednes", "thurs", "fri", "satur", "sun"].index(name.group(1))) % 7 or 7
    at = None
    if re.search(r"\d", low):
        said = re.sub(r"\b(yesterday|today|last night|this|last|on|(?:mon|tues|wednes|thurs|fri|satur|sun)day)\b", " ", low)
        midnight = dt.datetime.combine(now.date(), dt.time(), now.tzinfo) - dt.timedelta(seconds=1)
        at, _ = parse_when(said.strip(), midnight)
    if at:
        day = now.date() - dt.timedelta(days=back)
        at = dt.datetime.combine(day, at.timetz())
        return at if at <= now else at - dt.timedelta(days=1) if not back and at - now > dt.timedelta(hours=2) else now
    day = dt.datetime.combine(now.date() - dt.timedelta(days=back), dt.time(part if part is not None else 12), now.tzinfo)
    return min(day, now) if back or part is not None else now


class Logbook:
    def __init__(self, store):
        self.store = store
        self.data = store.doc("logbook", {})
        self.data.setdefault("next", 1)
        self.data.setdefault("notes", [])
        self.data.setdefault("chores", [])

    def save(self):
        self.store.save("logbook")

    def at(self, note):
        return dt.datetime.fromisoformat(note["at"])

    # ---------------------------------------------------------------- finding
    def like(self, what, least=0.62):
        """All notes about this, oldest first."""
        want = core(what)
        rated = [(alike(want, core(n["what"])), n) for n in self.data["notes"]]
        best = max((r for r, _ in rated), default=0)
        return sorted((n for r, n in rated if r >= max(least, best - 0.12)), key=lambda n: n["at"]) if best >= least else []

    def chore(self, what):
        want = core(what)
        rated = [(alike(want, core(c["what"])), c) for c in self.data["chores"]]
        best = max(rated, key=lambda r: r[0], default=(0, None))
        return best[1] if best[0] >= 0.62 else None

    # ---------------------------------------------------------------- writing
    def did(self, what, amount="", when="", who=""):
        now, what = self.store.now(), spoken(what)[:120].strip(" .!?")
        what = re.sub(r"^(that |i |we |i've |we've |just |have |had )+", "", what, flags=re.IGNORECASE)
        if not core(what) and not amount:
            return "Ask what to write into the logbook."
        n, unit = number(amount) if amount else (None, "")
        if n is None and re.search(r"\$|\d", what) and not amount:
            n, unit = number(what)
        at = past(when, now)
        before = [x for x in self.like(what) if self.at(x).date() == at.date()]
        note = {"id": self.data["next"], "what": what, "at": at.isoformat(timespec="seconds")}
        note.update({k: v for k, v in (("who", spoken(who)[:30]), ("n", n), ("unit", unit)) if v not in ("", None)})
        self.data["next"] += 1
        self.data["notes"] = sorted(self.data["notes"] + [note], key=lambda x: x["at"])[-KEEP:]
        self.save()
        text = "Written down: %s%s, %s." % (what, " (%s)" % nice(n, unit) if n is not None and nice(n) not in what else "", ago(at, now))
        if before and n is None:
            last = before[-1]
            text += " Careful, tell them this: it was already noted that day at %s%s." % (clock(self.at(last)), " by " + last["who"] if last.get("who") and last.get("who") != who else "")
        elif n is not None:
            total = self.total(self.like(what), "month", now, unit)
            if total[1] > 1:
                text += " That makes %s this month." % nice(total[0], unit)
        chore = self.chore(what)
        if chore:
            text += " Next time: %s." % (at + dt.timedelta(days=chore["days"])).strftime("%A, %B %d").replace(" 0", " ")
        return text + " Confirm it in a few words."

    def undo(self):
        if not self.data["notes"]:
            return "The logbook is empty."
        last = max(self.data["notes"], key=lambda n: n["id"])
        self.data["notes"].remove(last)
        self.save()
        return "Taken back: %s, %s. Confirm it in a few words." % (last["what"], ago(self.at(last), self.store.now()))

    # ---------------------------------------------------------------- asking
    def within(self, notes, span, now):
        today = now.date()
        first = {"today": today, "yesterday": today - dt.timedelta(days=1), "week": today - dt.timedelta(days=today.weekday()), "month": today.replace(day=1), "year": today.replace(month=1, day=1)}[span]
        return [n for n in notes if first <= self.at(n).date() <= (first if span == "yesterday" else today)]

    def total(self, notes, span, now, unit=""):
        inside = [n for n in self.within(notes, span, now) if n.get("n") is not None and (not unit or n.get("unit", "") == unit)]
        return sum(n["n"] for n in inside), len(inside)

    def ask(self, what="", span=""):
        now, low = self.store.now(), "%s %s" % (span, what)
        spans = [name for name, pattern in SPANS if re.search(pattern, low.lower())]
        if not core(what):                                     # "what did I do today?"
            found = self.within(self.data["notes"], spans[0] if spans else "today", now)
            return "The logbook of %s: %s." % (spans[0] if spans else "today", "; ".join("%s at %s%s" % (n["what"], clock(self.at(n)), " (%s)" % n["who"] if n.get("who") else "") for n in found[-10:])) if found else "The logbook has nothing for %s." % (spans[0] if spans else "today")
        notes, chore = self.like(what), self.chore(what)
        if not notes:
            return "The logbook has nothing about that%s. Say so, and offer to write it down from now on." % (", but it is planned every %d days" % chore["days"] if chore else "")
        last = notes[-1]
        text = "The last time was %s%s: %s%s." % (ago(self.at(last), now), " (%s)" % last["who"] if last.get("who") else "", last["what"], " (%s)" % nice(last["n"], last.get("unit", "")) if last.get("n") is not None else "")
        today = [n for n in notes if self.at(n).date() == now.date()]
        if "today" in spans or not spans and re.search(r"\bdid\b|\balready\b", low.lower()):
            text = ("Yes, today at %s. " % " and ".join(clock(self.at(n)) for n in today[-3:]) if today else "No, not today. ") + ("" if today and not any(n.get("n") for n in today) else text)
        amounts = [n for n in notes if n.get("n") is not None]
        for name in spans or (["month"] if amounts else []):
            if amounts:
                unit = amounts[-1].get("unit", "")
                total, count = self.total(notes, name, now, unit)
                text += " %s: %s in %d note%s." % ({"today": "Today", "yesterday": "Yesterday", "week": "This week", "month": "This month", "year": "This year"}[name], nice(total, unit), count, "" if count == 1 else "s")
            elif name != "today":
                count = len(self.within(notes, name, now))
                text += " %s: %d time%s." % ({"yesterday": "Yesterday", "week": "This week", "month": "This month", "year": "This year"}[name], count, "" if count == 1 else "s")
        days = sorted({self.at(n).date() for n in notes})
        if chore:
            text += " It is planned every %d days." % chore["days"]
        elif len(days) >= 4 and not spans and not amounts:
            text += " Usually about every %d days." % max(1, round((days[-1] - days[0]).days / (len(days) - 1)))
        return text

    # ---------------------------------------------------------------- chores
    def every(self, what, days):
        what = re.sub(r"\b(every|each)\b.*$", "", spoken(what), flags=re.IGNORECASE)[:80].strip(" .!?,")
        if not core(what):
            return "Ask what has to be done every few days."
        old = self.chore(what)
        if days <= 0:
            if not old:
                return "There is no chore like that."
            self.data["chores"].remove(old)
            self.save()
            return "It is off the chore list: %s. Confirm it in a few words." % old["what"]
        if old:
            old["days"] = days
        else:
            self.data["chores"].append({"what": what, "days": days, "made": self.store.now().isoformat(timespec="seconds")})
        self.save()
        last = self.like(what)
        return "Planned: %s, every %s.%s Confirm it in a few words, and say that you bring it up in the day plan when it is due." % (
            what, "day" if days == 1 else "%d days" % days, " The last time was %s." % ago(self.at(last[-1]), self.store.now()) if last else " Ask when it was done the last time, and write that down with did.")

    def due(self, now=None, ahead=0):
        """Chores that are due: [(days late, text)], the latest first. ahead=1 also takes tomorrow's."""
        now, out = now or self.store.now(), []
        for c in self.data["chores"]:
            last = self.like(c["what"])
            begin = self.at(last[-1]) if last else dt.datetime.fromisoformat(c["made"]) - dt.timedelta(days=c["days"])
            late = (now.date() - begin.date()).days - c["days"]
            if late >= -ahead:
                out.append((late, "%s%s" % (c["what"], " (%d days late)" % late if late > 1 and last else "")))
        return sorted(out, key=lambda x: -x[0])

    def plan(self):
        now, ahead = self.store.now(), []
        for c in self.data["chores"]:
            last = self.like(c["what"])
            begin = self.at(last[-1]) if last else now - dt.timedelta(days=c["days"])
            left = c["days"] - (now.date() - begin.date()).days
            ahead.append((left, "%s %s" % (c["what"], "now" if left <= 0 else "tomorrow" if left == 1 else "in %d days" % left)))
        return "Chores: %s." % "; ".join(t for _, t in sorted(ahead)[:8]) if ahead else "There are no chores yet. Example: water the plants every 7 days."
