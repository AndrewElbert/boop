"""morning.py - a deep, real quote for every morning that fits the day, and one goal for the day that grows out of it.

  Morning(powers)
    await today()      -> the words of this day: chosen once, the same until 4 AM
    await another()    -> different ones that fit this day, too
    have()             -> the same as today(), but only when they are chosen already (or None)      page() -> the same for the screens
    due()              -> it is morning and nobody has told them yet
    lived(yes)         -> "I did it": one more star for a goal that somebody really lived
    words(m), alone(m) -> for the robot's voice, for the Mac's voice       answer(wish) -> for the tool

The quotes are content/mornings.json. Every one stands in an old book: quotes.py compares them, word by word. None is ever made up here.
How it chooses: signs() collects what is special about this day, the strongest first: a holiday, their own plans, the moon, the weather, the season,
and for all other days a theme for each day of the week. A sign that had its turn rests for some days, so a rainy week does not get five rain quotes.
Nothing new leaves the house for this: the forecast and the MBTA's list of troubles are there anyway.
"""
import asyncio
import collections
import datetime as dt
import hashlib
import json
import logging
import random
import re
from pathlib import Path

import mbta
import outlook
import web
import words
from store import ZONE

log = logging.getLogger("morning")
FILE = json.loads((Path(__file__).resolve().parent / "content" / "mornings.json").read_text("utf-8"))
ALL = [dict(m, id=hashlib.sha1(m["say"].encode()).hexdigest()[:10], fits=frozenset(m["fits"].split()), **{k: FILE["books"][m["book"]][k] for k in ("by", "note", "link")}) for m in FILE["mornings"]]
FIRST = "Do not say, \u201cIt is morning,\u201d"                  # the very first morning begins with this one
NEW_DAY, NOON = 4, 12                                        # at 1 AM it is still yesterday for everybody who is awake
WEEK = ("a day to begin", "a day for courage", "a day to look closely", "a day to give thanks", "a day for each other", "a day for joy", "a day to be still")
DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
GOOD = {"you": "good for you", "world": "good for the world", "both": "good for you and the world"}

Sign = collections.namedtuple("Sign", "strength tag why rest", defaults=(0,))       # why: "For ...". rest: so many days until the same sign may choose again
SPECIAL = 80                                                 # from here on a sign chooses even when all its quotes had their turn
FIXED = {(1, 1): ("newyear", "New Year's Day"), (2, 2): ("groundhog", "Groundhog Day"), (2, 14): ("valentine", "Valentine's Day"), (3, 14): ("pi", "Pi Day"), (3, 17): ("stpatrick", "Saint Patrick's Day"), (4, 1): ("april1", "April Fools' Day"),
         (4, 22): ("earth", "Earth Day"), (6, 19): ("juneteenth", "Juneteenth"), (7, 4): ("july4", "the Fourth of July"), (10, 31): ("halloween", "Halloween"), (11, 11): ("veterans", "Veterans Day"), (12, 24): ("christmas", "Christmas Eve"),
         (12, 25): ("christmas", "Christmas"), (12, 31): ("newyearseve", "New Year's Eve")}
MOVING = (("mlk", "Martin Luther King Day", lambda y: words._nth(y, 1, 0, 3)), ("presidents", "Presidents' Day", lambda y: words._nth(y, 2, 0, 3)), ("easter", "Easter", words.HOLIDAYS["Easter"]), ("patriots", "Patriots' Day and the marathon", lambda y: words._nth(y, 4, 0, 3)),
          ("mothers", "Mother's Day", words.HOLIDAYS["Mother's Day"]), ("memorial", "Memorial Day", words.HOLIDAYS["Memorial Day"]), ("fathers", "Father's Day", words.HOLIDAYS["Father's Day"]), ("labor", "Labor Day", words.HOLIDAYS["Labor Day"]),
          ("indigenous", "Indigenous Peoples' Day", lambda y: words._nth(y, 10, 0, 2)), ("thanksgiving", "Thanksgiving", words.HOLIDAYS["Thanksgiving"]))
# When spring, summer, fall and winter begin, good to a quarter of an hour (Jean Meeus, Astronomical Algorithms, table 27.B)
TURNS = (("equinox", "the first day of spring", (2451623.80984, 365242.37404, 0.05169, -0.00411, -0.00057)), ("longest", "the longest day of the year", (2451716.56767, 365241.62603, 0.00325, 0.00888, -0.00030)),
         ("equinox", "the first day of fall", (2451810.21715, 365242.01767, -0.11575, 0.00337, 0.00078)), ("shortest", "the shortest day of the year", (2451900.05952, 365242.74049, -0.06223, -0.00823, 0.00032)))
ONCE = {tag for tag, _ in FIXED.values()} | {m[0] for m in MOVING} | {t[0] for t in TURNS}
PLANS = (("exam", "your %s", r"exam|midterm|finals?|test(?! drive)|quiz|presentation|thesis|defense|audition|speech"), ("work", "your %s", r"interview|first day|performance review|deadline|launch"),
         ("doctor", "your appointment", r"doctor|dentist|dr|hospital|surgery|therapy|therapist|check-?up|clinic|x-?ray|mri|physical"), ("move", "moving day", r"moving(?: day)?|move (?:in|out)|movers|u-?haul"),
         ("trip", "your %s", r"flight|road trip|trip|vacation"), ("date", "your %s", r"date(?= night| with)|anniversary"), ("party", "the %s", r"party|wedding|housewarming|concert|festival"),
         ("family", "time with family", r"mom|mum|dad|parents|grandma|grandpa|family|brother|sister"))


def day_of(now):
    return (now - dt.timedelta(hours=NEW_DAY)).date()


# ---------------------------------------------------------------- what is special about a day
def special(day):
    """Holidays and the four turning points of the year: [(tag, name)]"""
    out = [FIXED[day.month, day.day]] if (day.month, day.day) in FIXED else []
    out += [(tag, name) for tag, name, when in MOVING if when(day.year) == day]
    y, begin = (day.year - 2000) / 1000, dt.datetime(2000, 1, 1, 12, tzinfo=dt.timezone.utc)
    return out + [(tag, name) for tag, name, c in TURNS if (begin + dt.timedelta(days=sum(x * y ** i for i, x in enumerate(c)) - 2451545)).astimezone(ZONE).date() == day]


def night_moon(day):
    """'fullmoon' or 'newmoon' when it is one in the night after this day, else ''."""
    noon = dt.datetime.combine(day, dt.time(12), ZONE)
    a, b = web.moon_angle(noon), web.moon_angle(noon + dt.timedelta(days=1))
    return "newmoon" if b < a else "fullmoon" if a < 180 <= b else ""


def season(day):
    """[(tag, why)], as it feels in New England"""
    m = (day.month, day.day)
    out = [("winter", "a winter day")] if m >= (12, 1) or m < (3, 10) else [("spring", "a spring day")] if (3, 21) <= m < (6, 1) else [("summer", "a summer day")] if (6, 1) <= m < (9, 10) else [("autumn", "a fall day")] if (9, 23) <= m < (12, 1) else []
    return out + ([("short", "the darkest weeks of the year")] if m >= (11, 20) or m < (1, 21) else [("long", "the longest days of the year")] if (6, 1) <= m < (7, 11) else [])


def weather(data, now):
    """[(strength, tag, why, rest)] for the hours of this day that are still ahead"""
    warm, us, day = lambda r: outlook._warm(data, r["apparent_temperature"]), data["us"], day_of(now)
    at = lambda h: dt.datetime.combine(day, dt.time()) + dt.timedelta(hours=h)
    rows = outlook.hours(data, max(at(7), outlook.here(data).replace(minute=0)), at(21)) or outlook.hours(data, at(7), at(21))
    if not rows:
        return []
    light, night = [r for r in rows if r["is_day"]] or rows, outlook.hours(data, at(20), at(24))
    gust, wet, snow = max(r["wind_gusts_10m"] or 0 for r in rows) * (1 if us else 0.62), sum((r["precipitation"] or 0) >= (0.01 if us else 0.25) for r in rows), sum(r["snowfall"] or 0 for r in rows) * (1 if us else 0.39)
    part = lambda codes, some: sum(r["weather_code"] in codes for r in some) / len(some) if some else 0
    found = [(70, "storm", "a stormy day", 1, gust >= 50 or part((95, 96, 99), rows) > 0), (65, "snow", "a snowy day", 2, snow >= 0.5), (62, "fog", "a foggy morning", 3, part((45, 48), rows[:3]) > 0.6), (60, "rain", "a rainy day", 4, wet >= 3 and snow < 0.5),
             (58, "cold", "a very cold day", 5, max(map(warm, rows)) <= 20), (58, "heat", "a very hot day", 4, max(map(warm, rows)) >= 92), (50, "wind", "a windy day", 8, gust >= 35), (45, "sunny", "a sunny day", 5, part((0, 1), light) >= 0.7),
             (43, "cloud", "a gray day", 10, wet < 1 and part((3,), light) >= 0.8), (41, "stars", "a clear night ahead", 12, part((0, 1), night) >= 0.9)]
    return [f[:4] for f in found if f[4]]


def plans(events, now):
    """[(tag, why)] from the calendar and the reminders of this day: [(begin, whole day?, title)]"""
    out, day = [], day_of(now)
    for begin, whole, title in events:
        if begin.date() != day and day_of(begin) != day or not whole and begin < now - dt.timedelta(hours=1):
            continue
        for tag, name, pattern in PLANS:
            hit = re.search(r"\b(?:%s)\b" % pattern, title.lower())
            if hit:
                name = name % hit.group() if "%s" in name else name
                out.append((tag, "%s %s" % (name, "today" if whole else "at " + outlook.clock(begin)) if tag != "move" else name))
                break
    return out


class Morning:
    def __init__(self, powers, mornings=ALL):
        self.p, self.store, self.all = powers, powers.store, mornings
        self.of = {m["id"]: m for m in mornings}
        count = collections.Counter(tag for m in mornings for tag in m["fits"])
        self.rare = {tag for tag in ONCE if count[tag] < 4}                  # their few quotes wait for that one day of the year
        self.lock, self.listeners = asyncio.Lock(), []                       # listeners: functions called when the words are told out loud

    # ---------------------------------------------------------------- the notebook
    def _book(self):
        book = self.store.doc("morning", {})
        for k, empty in (("used", {}), ("rested", {}), ("stars", [])):          # stars: [day, goal], one for every goal that was lived
            book.setdefault(k, empty)
        return book

    def _note(self, **what):
        self._book().update(what)
        self.store.save("morning")

    def have(self):
        b, day = self._book(), day_of(self.store.now()).isoformat()
        m = self.of.get(b.get("id"))
        return dict(m, why=b["why"], day=day, told=bool(b.get("told")), seen=bool(b.get("seen")), done=[day, m["goal"]] in b["stars"]) if m and b.get("day") == day else None

    def seen(self):
        """Boop's screen has shown the sunrise."""
        if self.have() and not self._book().get("seen"):
            self._note(seen=True)

    def due(self):
        now = self.store.now()
        return NEW_DAY <= now.hour < NOON and not (self.have() or {}).get("told")

    # ---------------------------------------------------------------- choosing
    async def signs(self):
        """What is special about today, the strongest first."""
        now, home, own = self.store.now(), self.p.settings.get("home"), self.p.settings.get("stops") or []
        day, out = day_of(now), []

        async def soon(job):
            try:
                return await asyncio.wait_for(job, 3)
            except (web.Trouble, asyncio.TimeoutError, KeyError, TypeError, ValueError):
                return None                                      # without the weather it is still a Monday
        out += [Sign(100, tag, name) for tag, name in special(day)]
        out += [Sign(96, "birthday", "%s birthday" % (f["about"] + ("'" if f["about"].endswith("s") else "'s")) if f.get("about") else "a birthday today") for d, f in self.p.memory.coming(0) if d == 0 and "birthday" in f["text"].lower() and day == now.date()]
        clock = self.p.clock
        events = [(b, whole, title) for b, _, whole, title, _ in self.p.agenda.events] + [(clock.when(i), False, i["what"]) for i in clock.waiting() if i["kind"] in ("reminder", "alarm")]
        out += [Sign(90, tag, why) for tag, why in plans(events, now)]
        moon = night_moon(day)
        out += [Sign(78, moon, "the full moon tonight" if moon == "fullmoon" else "the new moon tonight")] if moon else []
        forecast, trouble = await asyncio.gather(soon(web.forecast(home)) if home else asyncio.sleep(0), soon(mbta.alerts(list(dict.fromkeys(e["route"] for e in own)), now)) if own else asyncio.sleep(0))
        if forecast:
            out += [Sign(*w) for w in weather(forecast, now)]
        if any(a["now"] and not a["old"] and a["effect"] in mbta.CLOSED and mbta.touches(a, own) for a in trouble or []):
            out.append(Sign(44, "trains", "patience with the trains", 7))
        out += [Sign(42, tag, why, 9) for tag, why in season(day)]
        out.append(Sign(40, DAYS[day.weekday()], "%s, %s" % (day.strftime("%A"), WEEK[day.weekday()])))
        return sorted(out, key=lambda s: -s.strength)

    def _choose(self, day, signs):
        """-> (quote, sign). Never one that they had in the last ten months, as long as there are others."""
        book, today = self._book(), {s.tag for s in signs}
        ago = lambda days: (day - dt.timedelta(days=days)).isoformat()
        used, seen = book["used"], {self.of[i]["by"] for i, d in book["used"].items() if d > ago(6) and i in self.of}
        first = next((m for m in self.all if m["say"].startswith(FIRST) and m["id"] not in used), None)
        if first and NEW_DAY <= self.store.now().hour < NOON:    # and when somebody looks in the evening before, it still waits for the morning
            return first, Sign(0, "first", "the first of many mornings")

        def score(m):                                            # fits in more than one way; does not wait for another day; not the same voice again; new to them
            other = m["fits"] - today - set(DAYS)
            return 2 * len(m["fits"] & today) - 3 * bool(other) - 4 * (m["by"] in seen and m["by"] != "The Bible") + 2 * (m["id"] not in used)
        last = signs[-1]
        for s in signs:
            if s.rest and book["rested"].get(s.tag, "") > ago(s.rest):
                continue
            some = [m for m in self.all if s.tag in m["fits"] and m is not first and (s.strength >= SPECIAL or not m["fits"] & self.rare)]
            fresh = [m for m in some if used.get(m["id"], "") < ago(300)]
            if not fresh and (s.strength >= SPECIAL or s is last):          # a holiday comes once a year: then the one that is longest ago, but not the one of today
                fresh = sorted((m for m in some if used[m["id"]] < day.isoformat()), key=lambda m: used[m["id"]])[:1]
            if fresh:
                best = max(map(score, fresh))
                return random.choice([m for m in fresh if score(m) == best]), s
        return random.choice(self.all), last

    async def today(self, fresh=False):
        async with self.lock:
            m = None if fresh else self.have()
            if not m:
                signs, day, book = await self.signs(), day_of(self.store.now()), self._book()
                m, sign = self._choose(day, signs)
                book["used"][m["id"]] = book["rested"][sign.tag] = day.isoformat()
                self._note(day=day.isoformat(), id=m["id"], why=sign.why, told=False, seen=False, asked=False)
                log.info("words for today: %s, because of: %s", m["from"], sign.tag)
            return self.have()

    async def another(self):
        return await self.today(fresh=True)

    # ---------------------------------------------------------------- the goal of the day
    def lived(self, yes=True):
        """They did it (or take it back). -> how many goals they have lived"""
        m, stars = self.have(), self._book()["stars"]
        if m and yes != m["done"]:
            (stars.append if yes else stars.remove)([m["day"], m["goal"]])
            self._note()
        return len(stars)

    def month(self):
        return [goal for day, goal in self._book()["stars"] if day[:7] == day_of(self.store.now()).isoformat()[:7]]

    # ---------------------------------------------------------------- words
    def _who(self, m):
        """Kabir, weaver and poet in India, around 1500"""
        return "%s, %s" % (m["by"], m["note"] or m["from"]) if m["by"] != "The Bible" else "the Bible, %s" % spoken(m["from"])

    def words(self, m, room=1000):
        """For the robot's own voice, and from now on they count as told. '' when they need more bytes than there is room for."""
        text = "WORDS FOR TODAY, picked for %s. Say them slowly and exactly like this: %s That is from %s. Then their goal for today, %s: %s" % (m["why"], quoted(m["say"]), self._who(m), GOOD[m["for"]], m["goal"])
        if len(text.encode()) > room:
            return ""
        self._note(told=True)
        for tell in self.listeners:
            tell()
        return text

    def alone(self, m):
        """For the Mac's voice, which says every word as it stands. Every line break is a pause, so that the words have room."""
        self._note(told=True)
        for tell in self.listeners:
            tell()
        return "%sThese words are for %s.\n%s\nThat is from %s.\nAnd here is your goal for today.\n%s" % (
            "Good morning.\n" if self.store.now().hour < NOON else "", m["why"], quoted(m["say"]).replace(" \u2026 ", "\n"), self._who(m), m["goal"])

    async def after(self, woke):
        """What the first answer of the morning gets at its end: the words themselves after the alarm, otherwise an offer, once."""
        if woke:
            return " Then say good morning and give them this. " + self.words(await self.today())
        if self._book().get("offered") != day_of(self.store.now()).isoformat():
            self._note(offered=day_of(self.store.now()).isoformat())
            return " At the end, offer them their words for today in one short sentence (morning_quote)."
        return ""

    def evening(self):
        """Once in the evening the robot asks how it went. '' when it did already, or when the star is there."""
        m = self.have()
        if not m or m["done"] or self._book().get("asked"):
            return ""
        self._note(asked=True)
        return " Also ask gently, without pressure, how today's goal went: %s If they did it, call morning_quote with done." % m["goal"]

    async def answer(self, wish):
        """For the tool."""
        low = wish.lower().replace("\u2019", "'")
        if re.search(r"\b(another|different|other|new one|next|else|instead)\b", low):
            return self.words(await self.another()) + " Nothing more."
        m = await self.today()
        if re.search(r"\b(not|didn't|haven't|couldn't|forgot|undo|take (it|that) back|failed)\b", low) and not re.search(r"\bnot sure\b|\bunderstand\b|\bget it\b", low):
            self.lived(False)
            return "Tell them kindly that this is fine: tomorrow brings new words and a new goal. No pressure."
        if re.search(r"\b(done|did|lived|finished|complet\w+|achieved|made it)\b", low):
            before, n = m["done"], self.lived()
            text = "They lived today's goal: %s That is their star number %d%s." % (m["goal"], n, ", number %d this month" % len(self.month()) if n > len(self.month()) else "")
            return text + (" You knew it already. Say one warm sentence." if before else " Be glad with them in one warm sentence, and ask what it felt like.")
        if re.search(r"\b(stars?|how many|count|so far|this month)\b", low):
            n, month = len(self._book()["stars"]), self.month()
            return "Goals they have lived so far: %d%s. Tell them warmly, without pressure." % (n, ", %d of them this month, the last ones: %s" % (len(month), " / ".join(month[-3:])) if month else "")
        if re.search(r"\b(mean\w*|explain|understand|why|who|about|story)\b", low):
            return "The words: %s They are from %s (%s), picked for %s. The goal for today: %s Explain in two or three short, simple sentences what the words mean and how the goal lives them. If they asked who said it, tell them about that person first." % (quoted(m["say"]), self._who(m), m["from"], m["why"], m["goal"])
        if re.search(r"\b(goal|intention|challenge|do today|mission)\b", low):
            return "Their goal for today, %s: %s It grows out of these words of %s: %s Tell them the goal warmly in one or two sentences." % (GOOD[m["for"]], m["goal"], m["by"], quoted(m["say"]))
        return self.words(m) + " Nothing more, unless they ask."

    # ---------------------------------------------------------------- facts for the screens
    def page(self):
        m, b = self.have(), self._book()
        return dict({k: m[k] for k in ("id", "say", "by", "note", "from", "link", "why", "goal", "for", "day", "done", "told", "seen")}, good=GOOD[m["for"]], stars=len(b["stars"]), month=len(self.month())) if m else None


def spoken(verse):
    """1 John 4:18 -> First John, chapter 4, verse 18. A voice may read the signs as a time of day."""
    verse = re.sub(r"^[123](?= )", lambda n: ("First", "Second", "Third")[int(n[0]) - 1], verse)
    return re.sub(r"^(Psalm) (\d+):(\d+)$|^(.+) (\d+):(\d+)$", lambda n: "%s %s, verse %s" % n.group(1, 2, 3) if n[1] else "%s, chapter %s, verse %s" % n.group(4, 5, 6), verse)


def quoted(text):
    """The quote with marks around it and an end. Marks inside become single ones, as in a book."""
    text = text.replace("\u201c", "\u2018").replace("\u201d", "\u2019") if "\u201c" in text else text
    return "\u201c%s%s\u201d" % (text.rstrip(" ,;:\u2014"), "" if text.rstrip(" ,;:\u2014\u2019")[-1:] in ".!?" else ".")
