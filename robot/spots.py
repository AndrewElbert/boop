"""spots.py - the must-try restaurant of the weekend: small places that Boston loves and visitors walk past.

  Spots(store)
    now(now)            -> the place of this weekend, or None
    await fresh(now)    -> the same, after asking the city if it still has its license
    await another(now)  -> the next one
    await answer(...)   -> for the robot's voice     screen(now), page(now)  -> for its screen and for the phone page

The list is content/spots.json: picked by hand, each place with its hours, what to order, and where the praise and the hours come from.
One place a week, and none a second time before all of them had their turn. Nothing is invented: without a list there is no tip.
What leaves the house: the name of the place, to the City of Boston's open list of licensed restaurants (data.boston.gov), once a week.
"""
import datetime as dt
import json
import logging
import re
import urllib.parse
from pathlib import Path

import nearby
import outlook
import web
import words

log = logging.getLogger("spots")
PLACES = json.loads((Path(__file__).resolve().parent / "content" / "spots.json").read_text("utf-8"))
CITY = "https://data.boston.gov/api/3/action/datastore_search"
LICENSES = "f1e13724-284d-478c-b8bc-ef042aa5b70b"                 # "Active Food Establishment Licenses", public domain, renewed every day
ASKED = re.compile(r"\brestaurants?\b(?! week)|\bmust.?(try|eat)\b|\bhidden gems?\b|\bwhere\b.*\beat\b|\b(place|places|spot|spots|somewhere) (to eat|for (dinner|lunch|food))\b|\bfood spots?\b|\beat out\b", re.I)
ANOTHER = re.compile(r"\b(another|other|others|different|else|next|new one|not that|instead)\b", re.I)
PRICE = {"$": "cheap", "$$": "normal prices", "$$$": "not cheap"}


def weekend(now):
    """Friday, Saturday and Sunday, without the days that are over. From Sunday at 5 PM on it is the next one."""
    d = (now + dt.timedelta(hours=7)).date()
    friday = d + dt.timedelta(days=4 - d.weekday())
    return [x for x in (friday, friday + dt.timedelta(days=1), friday + dt.timedelta(days=2)) if x >= now.date()]


def open_days(place, now):
    """[(date, [(from, to)])] in minutes, for the days of this weekend on which it is still open for an hour."""
    minute, found = now.hour * 60 + now.minute, []
    for day in weekend(now):
        spans = [s for s in nearby.hours_on(place["hours"], day) or [] if day > now.date() or s[1] > minute + 60]
        if spans:
            found.append((day, spans))
    return found


def _clock(minutes):
    return outlook.clock(dt.datetime(2000, 1, 1) + dt.timedelta(minutes=minutes % 1440))


def say_hours(place, now):
    """Friday and Saturday 11 AM to 10 PM, Sunday noon to 9 PM"""
    groups = []
    for day, spans in open_days(place, now):
        text = " and ".join("%s to %s" % (_clock(a), _clock(b)) for a, b in spans)
        if groups and groups[-1][1] == text:
            groups[-1][0].append(day.strftime("%A"))
        else:
            groups.append(([day.strftime("%A")], text))
    return ", ".join("%s %s" % (" and ".join(days) if len(days) < 3 else "every day", text) for days, text in groups)


TOWNS = re.compile(r"\b(Boston|Cambridge|Somerville|Brookline|Everett|Medford|Malden|Quincy|Watertown|Chelsea|Revere|Newton|Arlington|Waltham)\b", re.I)


def map_link(*parts):
    """A short address that opens the map on a phone."""
    text = re.sub(r"[^\w\s'&.-]", " ", " ".join(str(p) for p in parts if p))
    text = " ".join(text.split())
    while len(urllib.parse.quote_plus(text)) > 64:                 # a longer link needs a finer code, and a phone can't read that from a small screen
        text = text[:-1].rsplit(" ", 1)[0] if " " in text[:-1] else text[:-1]
    return "https://maps.google.com/?q=" + urllib.parse.quote_plus(text) + ("" if TOWNS.search(str(parts[-1])) else "+Boston") if text else ""


async def licensed(place):
    """Is it on the city's list of restaurants with a license? None: nobody answered."""
    try:
        data = await web.get_json(CITY, {"resource_id": LICENSES, "q": place["license"], "limit": 50}, keep=3600, seconds=5, old_ok=False)
        rows = data["result"]["records"]
    except (web.Trouble, KeyError, TypeError):
        return None
    number = re.match(r"\d*", place.get("listed") or place["address"]).group()     # sometimes the city writes the house next door
    return any(r.get("licstatus") == "Active" and re.match(r"\d*", str(r.get("address"))).group() == number for r in rows)


class Spots:
    def __init__(self, store, places=PLACES):
        self.store, self.places = store, places

    def _book(self):
        book = self.store.doc("spots", {})
        for k, empty in (("seen", []), ("gone", {}), ("checked", {})):
            book.setdefault(k, empty)
        return book

    def _find(self, name):
        return next((p for p in self.places if p["name"] == name), None)

    def now(self, now):
        book = self._book()
        if book.get("week") != weekend(now)[-1].isoformat() or not self._find(book.get("name")) or not open_days(self._find(book["name"]), now):
            self._next(now)
        return self._find(book.get("name"))

    def _next(self, now):
        """The next place on the list that is open this weekend and that they have not had yet."""
        book, old = self._book(), (now - dt.timedelta(days=60)).date().isoformat()
        good = [p for p in self.places if book["gone"].get(p["name"], "") < old and open_days(p, now)]
        left = [p for p in good if p["name"] not in book["seen"]]
        if not left:                                             # all of them had their turn: from the beginning
            left, book["seen"] = [p for p in good if p["name"] != book.get("name")] or good, []
        book["week"], book["name"] = weekend(now)[-1].isoformat(), left[0]["name"] if left else ""
        if left:
            book["seen"].append(left[0]["name"])
        self.store.save("spots")
        return left[0] if left else None

    async def fresh(self, now):
        book, p = self._book(), self.now(now)
        for _ in self.places:
            if not p or book["checked"].get(p["name"], "") > (now - dt.timedelta(days=6)).date().isoformat():
                break
            still = await licensed(p)
            if still is None:                                    # the city does not answer: ask again next time
                break
            if still:
                book["checked"][p["name"]] = now.date().isoformat()
                self.store.save("spots")
                break
            log.warning("%s is not on the city's list any more, so I take the next one", p["name"])
            book["gone"][p["name"]] = now.date().isoformat()
            p = self._next(now)
        return p

    async def another(self, now):
        self.now(now)
        self._next(now)
        return await self.fresh(now)

    # ---------------------------------------------------------------- words
    async def answer(self, now, said=""):
        p = await (self.another(now) if ANOTHER.search(said) else self.fresh(now))
        if not p:
            return "You have no restaurant tip right now. Say so, and offer to look for a restaurant near them."
        free = next((name for d in weekend(now) for name in nearby.FREE_DAYS if words.HOLIDAYS[name](d.year) == d), "")
        return "Must-try restaurant of this weekend: %s in %s. %s, %s. %s Order: %s. Open %s.%s%s %s station, %d minute walk. Tell them with appetite, in three short sentences. The map is on their phone page. Then ask: another one, or shall you send it to their phone?" % (
            p["name"], p["area"], p["food"], PRICE.get(p["price"], "price unknown"), p["why"], p["order"], say_hours(p, now), " %s is a holiday: call first." % free if free else "",
            " Good to know: " + p["tip"] if p.get("tip") else "", p["station"], p["walk"])

    def short(self, now):
        """One sentence, for the end of the answer about the weekend."""
        p = self.now(now)
        return "Must-try restaurant: %s in %s, order %s." % (p["name"], p["area"], p["order"][:1].lower() + p["order"][1:]) if p else ""

    def note(self, now):
        """For the phone, as a message."""
        p = self.now(now)
        return "\n".join(x for x in (p["name"], "%s. Order: %s." % (p["food"], p["order"]), "Open " + say_hours(p, now), p.get("tip"), p["address"], p.get("phone"), map_link(p["name"], p["address"])) if x) if p else ""

    # ---------------------------------------------------------------- pictures
    def screen(self, now):
        """For Boop's own screen."""
        p = self.now(now)
        if not p:
            return {}
        days = open_days(p, now)
        day, spans = days[0] if days else (now.date(), [])
        return {"name": p["name"], "area": p["area"], "food": p["food"], "dish": p["dish"], "price": p["price"], "order": p["order"], "link": map_link(p["name"], p["address"]),
                "when": "%s %s%s" % ("Until" if day == now.date() else day.strftime("%a until"), _clock(spans[-1][1]).replace(" ", "\u00a0"), ", cash only" if "cash only" in p.get("tip", "").lower() else "") if spans else "", "way": "%s, %d\u00a0min" % (p["station"], p["walk"])}

    def page(self, now):
        """For the phone page."""
        p = self.now(now)
        return dict(self.screen(now), say=p["why"], tip=p.get("tip", ""), address=p["address"], phone=p.get("phone", ""), open=say_hours(p, now)) if p else None
