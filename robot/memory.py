"""memory.py - what the robot remembers about people and things, kept on this Mac.

Forgetting is gentle: a forgotten fact is hidden and can be brought back with undo. Passwords and card numbers are refused.
Surprises and secrets are kept but never told: the robot only says that it promised not to tell.
"""
import datetime as dt
import difflib
import re

from words import DAYS_OF, MONTH, spoken

STOP = set("""a about all am an and any are as at be been but by can did do does for from get got had has have he her him his how i if in is it its just know like
 me my of on or our remember said say she so tell that the their them then there they this to told us was we were what when where which who why will with you your""".split())
SECRET = re.compile(r"\b(password|passcode|pin (code|number)|pin is|social security|ssn|credit card|card number|cvv|security code|bank account|routing number|api key)\b|\b(?:\d[ -]?){13,19}\b|\b\d{3}-\d{2}-\d{4}\b", re.IGNORECASE)
HUSH = re.compile(r"\bsurprise|\bsecret|\bdon'?t tell\b|\bdo not tell\b|\bbetween us\b|\b(gift|present) for\b|\bpropos(e|al|ing)\b|\bengagement ring\b", re.IGNORECASE)
NOBODY = set("""user|you|me|i|the user|someone|somebody|unknown|guest|friend|human|person|none|null|everyone|nobody|speaker|owner|uncertain|unsure|unclear|not sure|not certain|not known|not given|not provided
|not specified|unspecified|undefined|unnamed|no name|name|na|n a|anonymous|stranger|visitor|new user|new person|unknown user|unknown person|current user|player|kid|child|parent|adult|man|woman|boy|girl|family|family member
|boop|robot|the robot|stack chan|stackchan|hi stack chan|hello|hi|hey|empty|empty string|string|default|test|assistant|maybe|yes|no|ok|okay|good morning|good night|laptop""".replace("\n", "").split("|")) | {""}


def person_name(name):
    """A tidy name for a person, or "" when it is not a name."""
    name = re.sub(r"[^\w\s'-]", " ", spoken(re.sub(r"['\u2019]s\b", "", str(name))))
    name = " ".join(re.sub(r"^(my|the|our) ", "", " ".join(name.split()), flags=re.IGNORECASE).split()[:3])[:30]
    if name.lower() in NOBODY:
        return ""
    return " ".join(w[:1].upper() + w[1:] for w in name.split())


def keys(text):
    return {w[:-1] if len(w) > 3 and w.endswith("s") else w for w in re.findall(r"[^\W_]+", str(text).lower().replace("'s", "")) if w not in STOP}


class Memory:
    def __init__(self, store):
        self.store = store
        self.facts = store.doc("memory", [])
        self.people = store.doc("people", {})

    def live(self):
        return [f for f in self.facts if not f.get("gone")]

    def add(self, text, about=""):
        """Returns ("new" | "known" | "updated" | "secret" | "empty", fact)."""
        text, about = spoken(text)[:300].strip(), person_name(about)
        text = re.sub(r"^(remember|please remember|note)( that)?[:, ]+", "", text, flags=re.IGNORECASE)
        if len(text) < 3:
            return "empty", None
        if SECRET.search(text):
            return "secret", None
        mine = keys(text)
        for f in self.live():
            same = difflib.SequenceMatcher(None, f["text"].lower(), text.lower()).ratio()
            if same > 0.93 or (mine and mine == keys(f["text"])):
                changed = keys(f["text"]) != mine
                f.update(text=text, about=about or f["about"], at=self.store.now().isoformat(timespec="seconds"))
                if HUSH.search(text):
                    f["hush"] = True
                self._date(f)
                self.store.save("memory")
                return "updated" if changed else "known", f
        fact = {"id": max([f["id"] for f in self.facts], default=0) + 1, "text": text, "about": about, "at": self.store.now().isoformat(timespec="seconds")}
        if HUSH.search(text):
            fact["hush"] = True
        self._date(fact)
        self.facts.append(fact)
        self.store.save("memory")
        return "new", fact

    def _date(self, fact):
        """Birthdays, trips and other dated facts also go in the robot's calendar."""
        fact.pop("month", None), fact.pop("day", None), fact.pop("year", None)
        t = fact["text"]
        m = re.search(r"\b(%s)[a-z]*\.? (\d{1,2})(?:st|nd|rd|th)?\b(?:,? (\d{4}))?" % MONTH, t, re.IGNORECASE)
        n = None if m else re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?(?: of)? (%s)[a-z]*\b(?:,? (\d{4}))?" % MONTH, t, re.IGNORECASE)
        if not m and not n:
            return
        month, day, year = (m.group(1), m.group(2), m.group(3)) if m else (n.group(2), n.group(1), n.group(3))
        month, day = MONTH.split("|").index(month[:3].lower()) + 1, int(day)
        if 1 <= day <= DAYS_OF[month - 1]:
            fact.update(month=month, day=day, yearly=bool(re.search(r"\b(birthday|born|anniversary|b-day)\b", t, re.IGNORECASE)))
            if year:
                fact["year"] = int(year)

    def coming(self, days=30):
        """Dated facts in the next days: [(days until, fact)], nearest first."""
        today, out = self.store.now().date(), []
        for f in self.live():
            if "month" not in f or f.get("hush"):
                continue
            for year in (today.year, today.year + 1):
                try:
                    d = dt.date(year, f["month"], f["day"])
                except ValueError:
                    d = dt.date(year, 3, 1)
                if d >= today:
                    break
            if not f.get("yearly") and (f.get("year", d.year) != d.year or f.get("year") is None and (today - dt.datetime.fromisoformat(f["at"]).date()).days > 300):
                continue
            if (d - today).days <= days:
                out.append(((d - today).days, f))
        return sorted(out, key=lambda x: x[0])

    def search(self, query, limit=8, secrets=False):
        """The facts that fit best, best first. An empty question gives the newest ones. Secrets only when asked for them."""
        want, pool = keys(query), [f for f in self.live() if bool(f.get("hush")) == secrets]
        if not want:
            return sorted(pool, key=lambda f: f["at"], reverse=True)[:limit]
        scored = []
        for f in pool:
            have, who = keys(f["text"]), keys(f["about"])
            s = 3.0 * len(want & who) + 2.0 * len(want & have)
            if not s:
                s = sum(1.0 for w in want if len(w) > 3 and difflib.get_close_matches(w, have | who, 1, 0.82))
            if s:
                scored.append((s + 0.001 * f["id"], f))
        return [f for _, f in sorted(scored, key=lambda x: x[0], reverse=True)[:limit]]

    def forget(self, what):
        hits = (self.search(what, 1) or self.search(what, 1, secrets=True)) if keys(what) else []
        if hits:
            hits[0]["gone"] = self.store.now().isoformat(timespec="milliseconds")
            self.store.save("memory")
            return hits[0]
        return None

    def drop(self, number):
        """Forget the fact with this number (the phone page shows them all)."""
        for f in self.live():
            if f["id"] == number:
                f["gone"] = self.store.now().isoformat(timespec="milliseconds")
                self.store.save("memory")
                return f
        return None

    def undo(self):
        gone = [f for f in self.facts if f.get("gone")]
        if not gone:
            return None
        last = max(gone, key=lambda f: f["gone"])
        last.pop("gone")
        self.store.save("memory")
        return last

    # ---------------------------------------------------------------- people
    def meet(self, name):
        """Note that this person is here now. Returns (person, how it was before) or (None, None)."""
        name = person_name(name)
        if not name:
            return None, None
        key = next((k for k in self.people if k.lower() == name.lower()), name)
        now = self.store.now()
        p = self.people.setdefault(key, {"first": now.isoformat(timespec="seconds"), "last": "", "days": 0, "chats": 0})
        before = dict(p)
        if not p["last"] or p["last"][:10] != now.date().isoformat():
            p["days"] += 1
        p["chats"] += 1
        p["last"] = now.isoformat(timespec="seconds")
        self.store.save("people")
        return dict(p, name=key), before
