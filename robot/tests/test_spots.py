"""Tests the must-try restaurant of the weekend (spots.py) with made-up places and a pretend city: one a week, open, still licensed. Silent.
Run: .venv/bin/python tests/test_spots.py"""
import asyncio, datetime as dt, json, re, sys
from pathlib import Path
from pretend import ASKED, NET, brain, check, done, has, store
import nearby, panel, remote, spots

T = lambda month, day, hour, minute=0, year=2027: dt.datetime(year, month, day, hour, minute, tzinfo=store.ZONE)
P = lambda name, hours, **more: dict({"name": name, "area": "Chinatown", "address": "%d River Street, Boston" % (len(name) * 7), "food": "Noodles", "dish": "noodles", "price": "$", "order": "The cold noodles", "why": "Ten seats and one pot.",
                                      "hours": hours, "station": "Chinatown", "walk": 3, "license": name, "from": ["https://example.com/a"], "checked": "2027-01-10"}, **more)
MADE_UP = [P("Mama Lin's Back Room", "Mo-Su 11:00-22:00; PH off", tip="Cash only, ten seats.", phone="(617) 555-0142"), P("The Lunch Hatch", "Mo-Fr 11:00-15:00"), P("Uncle Joe's Counter", "Fr-Sa 17:00-01:00; Su 12:00-21:00", listed="7 River"), P("Closed Weekends Cafe", "Mo-Th 08:00-16:00")]
CITY = {"open": {"Mama Lin's Back Room", "The Lunch Hatch", "Uncle Joe's Counter"}, "up": True}


def city(p):
    """The pretend list of licenses: the right name and the right house number."""
    if not CITY["up"]:
        return None
    place = next(x for x in MADE_UP if x["license"] == p["q"])
    rows = [{"businessname": "Somebody else", "address": "1 Other Street", "licstatus": "Active"}]
    return {"result": {"records": rows + ([{"businessname": p["q"], "address": place.get("listed") or place["address"].split(",")[0].replace(" Street", ""), "licstatus": "Active"}] if p["q"] in CITY["open"] else [])}}


NET["data.boston.gov"] = city
questions = lambda: sum("data.boston.gov" in url for url, _ in ASKED)

# ---------------------------------------------------------------- which days are this weekend
W = lambda *when: [d.strftime("%a %-d") for d in spots.weekend(T(*when))]
check("the days of this weekend", [W(1, 13, 12), W(1, 15, 9), W(1, 16, 23), W(1, 17, 12), W(1, 17, 18)] == [["Fri 15", "Sat 16", "Sun 17"], ["Fri 15", "Sat 16", "Sun 17"], ["Sat 16", "Sun 17"], ["Sun 17"], ["Fri 22", "Sat 23", "Sun 24"]],
      [W(1, 13, 12), W(1, 15, 9), W(1, 16, 23), W(1, 17, 12), W(1, 17, 18)])
H = lambda n, *when: spots.say_hours(MADE_UP[n], T(*when))
check("the hours sound right", [H(0, 1, 13, 12), H(2, 1, 13, 12), H(1, 1, 13, 12), H(2, 1, 16, 23)] == ["every day 11 AM to 10 PM", "Friday and Saturday 5 PM to 1 AM, Sunday noon to 9 PM", "Friday 11 AM to 3 PM", "Saturday 5 PM to 1 AM, Sunday noon to 9 PM"],
      [H(0, 1, 13, 12), H(2, 1, 13, 12), H(1, 1, 13, 12), H(2, 1, 16, 23)])


async def main():
    now = [T(1, 13, 12)]
    p = brain(now)
    s = p.spots = p.outings.spots = spots.Spots(p.store, MADE_UP)
    first = await s.fresh(now[0])
    check("this weekend's place, after a look at the city's list", first["name"] == "Mama Lin's Back Room" and questions() == 1, (first, questions()))
    for hour in (13, 18, 20):
        now[0] = T(1, 15, hour)
        await s.fresh(now[0])
    check("it stays the whole weekend, and the city is asked once", s.now(now[0])["name"] == "Mama Lin's Back Room" and questions() == 1, questions())
    text = await p.call("events", {"what": "where should we eat"})
    check("asked for by voice", has(text, "Mama Lin's Back Room", "Chinatown", "cheap", "cold noodles", "every day 11 AM to 10 PM", "3 minute walk", "Good to know: Cash only, ten seats. Chinatown station", "another one") and len(text.encode()) < 915, text)
    text = await p.call("events", {"what": "another restaurant"})
    check("another one: the next that is open", has(text, "Uncle Joe's Counter") and "Lunch Hatch" not in text, text)       # it is Friday at 8 PM: the hatch is closed
    text = await p.call("events", {"what": "must-try restaurant"})
    check("and that one stays", has(text, "Uncle Joe's Counter"), text)
    names = [(await s.another(now[0]))["name"] for _ in range(3)]
    check("after the last one it starts again, never twice the same in a row", names == ["Mama Lin's Back Room", "Uncle Joe's Counter", "Mama Lin's Back Room"], names)

    now[0] = T(1, 20, 12)
    weeks = []
    p.store.doc("spots").update(seen=[], name="", week="")
    for _ in range(4):
        weeks.append((await s.fresh(now[0]))["name"])
        now[0] += dt.timedelta(days=7)
    check("a new one every week, and none twice before all had their turn", len(set(weeks[:3])) == 3 and weeks[3] == weeks[0] and "Closed Weekends Cafe" not in weeks, weeks)

    CITY["open"].discard("The Lunch Hatch")
    p.store.doc("spots").update(seen=["Mama Lin's Back Room"], name="", week="", checked={})
    check("no license any more: the next one", (await s.fresh(now[0]))["name"] == "Uncle Joe's Counter" and "The Lunch Hatch" in p.store.doc("spots")["gone"], p.store.doc("spots"))
    p.store.doc("spots").update(seen=[], name="", week="")
    later = []
    for _ in range(4):
        later.append((await s.fresh(now[0]))["name"])
        now[0] += dt.timedelta(days=7)
    check("and the closed one does not come back", "The Lunch Hatch" not in later, later)
    CITY["up"] = False
    p.store.doc("spots").update(seen=[], name="", week="", checked={})
    check("the city does not answer: a tip all the same, and it asks again later", (await s.fresh(now[0]))["name"] == "Mama Lin's Back Room" and not p.store.doc("spots")["checked"], p.store.doc("spots"))
    CITY["up"] = True

    # on the big holidays nobody knows, so that day is left out and Boop says: call first
    now[0] = T(12, 29, 12, year=2026)
    p.store.doc("spots").update(seen=[], name="", week="")
    text = await p.call("events", {"what": "must-try restaurant"})
    check("New Year's Day is a holiday", has(text, "Saturday and Sunday 11 AM to 10 PM", "New Year's Day is a holiday: call first"), text)
    check("a festival is not a restaurant", not spots.ASKED.search("restaurant week") and not spots.ASKED.search("food festivals") and all(spots.ASKED.search(t) for t in ("must try restaurant", "Where can we eat tonight?", "a hidden gem", "a good place to eat", "another restaurant")))

    # pictures
    screen, page = s.screen(now[0]), s.page(now[0])
    check("on Boop's screen", (screen["when"], screen["way"], screen["dish"], screen["link"]) == ("Sat until 10\u00a0PM, cash only", "Chinatown, 3\u00a0min", "noodles", "https://maps.google.com/?q=Mama+Lin%27s+Back+Room+140+River+Street+Boston"), screen)
    check("on the phone page with the street, the reason, the tip and the number", page["address"].endswith("Boston") and page["say"] and page["open"] and page["tip"] == "Cash only, ten seats." and page["phone"] == "(617) 555-0142", page)
    now[0] = T(1, 16, 13)
    p.store.doc("spots").update(seen=[], name="", week="")
    check("on the day itself it only says how long", s.screen(now[0])["when"] == "Until 10\u00a0PM, cash only", s.screen(now[0]))
    page = remote.Remote(p.store, p.room, p.clock, p.soul, p, None)
    page.powers = p
    before = s.now(now[0])["name"]
    said = await page.do_spot({})
    check("a tap on another one", s.now(now[0])["name"] != before and s.now(now[0])["name"] in said and page.weekend(now[0])["spot"]["name"] in said, said)
    check("the message for the phone has the map", has(s.note(now[0]), "maps.google.com", "Order:"), s.note(now[0]))

    # nothing at all
    empty = p.spots = p.outings.spots = spots.Spots(p.store, [])
    check("no list, no tip, and nothing invented", await empty.fresh(now[0]) is None and empty.screen(now[0]) == {} and empty.short(now[0]) == "" and has(await p.call("events", {"what": "must-try restaurant"}), "no restaurant tip"))
    check("a tap finds nothing, calmly", not page.weekend(now[0])["spot"])

asyncio.run(main())

# ---------------------------------------------------------------- the real list
REAL, seen = spots.PLACES, set()
sizes = {name: int(n) for name, n in re.findall(r"(\w+)\[(\d+)\]", re.search(r"struct Spot \{(.*?)\}", (Path(spots.__file__).parent / "boop/src/know.h").read_text("utf-8"))[1])}
dishes = re.search(r"DISH_NAMES\[\w*\] = \{(.*?)\}", (Path(spots.__file__).parent / "boop/src/posters.cpp").read_text("utf-8"))[1]
check("the list has a place for every week of a season", len(REAL) >= 13 and len({p["name"] for p in REAL}) == len(REAL), len(REAL))
for p in REAL:
    hours = [nearby.hours_on(p["hours"], dt.date(2027, 1, d)) for d in (8, 9, 10)]
    good = all(p.get(k) for k in ("name", "area", "address", "food", "dish", "price", "order", "why", "hours", "station", "license", "from", "checked")) and '"%s"' % p["dish"] in dishes and None not in hours and any(hours) \
        and re.match(r"\d+[A-Z]? ", p["address"]) and all(re.match(r"https?://", u) for u in p["from"]) and 0 < p["walk"] <= 25 and p["price"] in spots.PRICE
    shown = {k: p[k] for k in ("name", "area", "food", "order")}
    long = [k for k, v in shown.items() if len(v.encode()) >= sizes[k]] + (["link"] if len(spots.map_link(p["name"], p["address"])) > 106 else [])
    if not good or long:
        check("%s: complete, open on the weekend, and short enough for the screen" % p["name"], False, (long, hours, p))
check("every place on the real list is complete, open on the weekend, and short enough for the screen", True)
done()
