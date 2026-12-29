"""mbta.py - Boston's T, live: the next trains and the alerts, from the MBTA's free service (no account, 20 questions a minute).

What leaves the house: which stations and lines are asked about. People's own stops are only in data/settings.json:
  "stops": [{"station": "place-davis", "route": "Red", "way": 1}]    way 0 or 1 as in content/mbta.json, null for both ways
  "walk": {"place-davis": 6}                                          minutes on foot; trains they can't catch are left out
"""
import asyncio
import datetime as dt
import json
import re
from pathlib import Path

import web
from words import closest

API = "https://api-v3.mbta.com/"
MAP = json.loads((Path(__file__).resolve().parent / "content" / "mbta.json").read_text("utf-8"))
LINES, RAIL, STATIONS = MAP["lines"], MAP["rail"], {**MAP["rail_stations"], **MAP["stations"]}
GREEN = [r for r in LINES if r.startswith("Green")]
SILVER = {"1": "741", "2": "742", "3": "743", "4": "751", "5": "749", "w": "746"}
CENTER = {"Red": "place-pktrm", "Orange": "place-dwnxg", "Blue": "place-gover", "Mattapan": "place-asmnl"}       # where "inbound" goes; Green: Park Street
RAIL_TOO = ("place-bbsta", "place-brntn", "place-forhl", "place-jfk", "place-mlmnl", "place-north", "place-ogmnl", "place-portr", "place-qnctr", "place-rugg", "place-sstat")    # subway stations with commuter rail
COLOURS = {"Red": "#e5534f", "Mattapan": "#e5534f", "Orange": "#ed8b00", "Blue": "#4a8df0", "Green": "#22a565", "CR-": "#b45cb0"}      # brighter than the real ones, for dark pages
LOCAL = ("STATION_CLOSURE", "STOP_CLOSURE")                         # matters only to people who use that station
CLOSED = ("SUSPENSION", "SHUTTLE", "STATION_CLOSURE", "STOP_CLOSURE", "NO_SERVICE")
DULL = ("NOTICE", "STATION_ISSUE", "ELEVATOR_CLOSURE", "ESCALATOR_CLOSURE", "ACCESS_ISSUE", "FACILITY_ISSUE", "PARKING_CLOSURE", "PARKING_ISSUE", "BIKE_ISSUE", "POLICY_CHANGE", "AMBER_ALERT")
NICK = {"pru": "Prudential", "mass ave": "Massachusetts Avenue", "mass avenue": "Massachusetts Avenue", "massachusetts ave": "Massachusetts Avenue", "downtown": "Downtown Crossing",
        "dtx": "Downtown Crossing", "tufts medical": "Tufts Medical Center", "northeastern": "Northeastern University", "mfa": "Museum of Fine Arts", "hynes": "Hynes Convention Center",
        "longwood medical": "Longwood Medical Area", "bu east": "Boston University East", "bu central": "Boston University Central", "bc": "Boston College", "logan": "Airport",
        "logan airport": "Airport", "gov center": "Government Center", "government": "Government Center", "sullivan": "Sullivan Square", "malden": "Malden Center", "quincy": "Quincy Center",
        "harvard ave": "Harvard Avenue", "heath": "Heath Street", "assembly row": "Assembly", "assembly square": "Assembly", "tufts university": "Medford/Tufts"}
SUBWAY, ALL = {}, {}
for table, source in ((SUBWAY, MAP["stations"]), (ALL, MAP["stations"]), (ALL, MAP["rail_stations"])):
    for number, title in source.items():
        for piece in [title] + title.split("/"):
            table.setdefault(piece.lower(), number)
for short, title in NICK.items():
    SUBWAY[short] = ALL[short] = SUBWAY[title.lower()]
UNKNOWN = "You don't know their stops yet. Ask which station and line they use, then call trains with what=save, station, line, and toward if it is only one direction."


# ---------------------------------------------------------------- names
def say(name):
    return name.replace("Massachusetts Avenue", "Mass Avenue").replace("/", " ")


def find(said, rail=False):
    """A station the way people say it -> its number, or None."""
    for table in (ALL,) if rail else (SUBWAY, ALL):
        name = closest(said, table, 0.72)
        if name:
            return table[name]
    return None


def label(route, routes=()):
    """How to say a line. The Green Line gets its letter only when more than one branch is on the board."""
    if route in LINES:
        return "Green Line" if route in GREEN and len(set(routes) & set(GREEN)) < 2 else LINES[route]["name"]
    silver = next((k for k, v in SILVER.items() if v == route), "")
    return RAIL.get(route) or ("Silver Line " + silver.upper() if silver else "Bus " + route)


def labels(routes, letters=False):
    """'the Green Line and the Orange Line'. letters: always say which branch of the Green Line."""
    if set(RAIL) <= set(routes) or set(LINES) <= set(routes):
        return "the commuter rail" if set(RAIL) <= set(routes) else "the subway"
    names = [LINES[r]["name"] if letters and r in LINES else "Green Line" if set(GREEN) <= set(routes) and r in GREEN else label(r, routes) for r in routes]
    return " and ".join(", ".join(dict.fromkeys(("the " + n) if "Line" in n else n for n in names)).rsplit(", ", 1))


def serves(route, station):
    return any(station in p for p in LINES[route]["paths"])


def lines_for(said):
    """What people call a line -> its route numbers. [] when they named none, None when it is unknown."""
    words = re.sub(r"[^a-z0-9]+", " ", str(said).lower()).split()
    text = " ".join(words)
    if re.search(r"commuter|purple", text):
        return list(RAIL)
    if "silver" in words or re.search(r"\bsl ?[1-5w]\b", text):
        number = re.search(r"\b(?:sl|line|silver) ?([1-5w])\b", text)
        return [SILVER[number.group(1)]] if number else list(SILVER.values())
    bus = re.search(r"\b(ct[1-3]|\d{1,3})\b", text)
    if bus:
        return [bus.group(1).upper()]
    found = [n for n in ("Orange", "Red", "Blue", "Mattapan") if n.lower() in words]
    branches = ["Green-" + w.upper() for w in words if w in ("b", "c", "d", "e")]
    if "green" in words or branches:
        found += branches or GREEN
    found = found or [r for r, n in RAIL.items() if set(re.findall(r"[a-z]{4,}", n.lower())) - {"line", "river"} & set(words)]
    left = set(words) - set("all any every each the a t mbta subway train trains metro line lines nearest closest next my our own usual boston both home".split())
    return found or (None if left else [])


def heading(route, station, toward):
    """(way, last stops): how a train from this station gets there. None when this line does not go there."""
    line, text = LINES[route], " ".join(re.sub(r"\b(to|towards?|the|going|heading|direction|trains?|side|way)\b|[^a-z0-9/' ]", " ", toward.lower()).split())
    compass = re.fullmatch(r"(north|south|east|west)(bound|ern)?", text)
    if compass:
        way = compass.group(1).title()
        return (line["ways"].index(way), None) if way in line["ways"] else None
    out, into = re.fullmatch(r"out ?(bound|of town)?", text), re.fullmatch(r"in ?(bound|town|to town)?|down ?town|(the )?city", text)
    target = CENTER.get(route, "place-pktrm") if out or into else find(text)
    for path in line["paths"]:
        if station in path and target in path and station != target:
            way = 0 if path.index(target) > path.index(station) else 1
            good = [p for p in line["paths"] if target in p]
            return (1 - way if out else way), ({STATIONS[p[-1]] for p in good} if way == 0 and len(good) < len(line["paths"]) else None)
    return None


def change(entry, target):
    """Where to change trains for a station on another line: (stops until there, way, station), or None."""
    best = None
    for path in LINES[entry["route"]]["paths"]:
        if entry["station"] in path:
            here = path.index(entry["station"])
            for other, line in LINES.items():
                for p in line["paths"] if other != entry["route"] else ():
                    for s in set(path) & set(p) if target in p else ():
                        far = abs(path.index(s) - here)
                        if far and (best is None or far < best[0]):
                            best = (far, 0 if path.index(s) > here else 1, s)
    return best


def choose(settings, line, station, toward):
    """What to ask about: (list of {"station", "route", "way", "ends"}, a hint about changing trains). A Trouble when that is not clear."""
    own, routes = settings.get("stops") or [], lines_for(line)
    if routes is None:
        raise web.Trouble("I don't know that line. Which line is it: red, orange, green, blue, silver, the commuter rail, or a bus number?")
    if station:
        entries = []
        for name in [n for n in re.split(r"[,;]|\band\b|\bor\b", station) if n.strip()]:
            place = find(name, bool(routes) and routes[0] in RAIL)
            if not place:
                raise web.Trouble("I don't know a station called %s." % name.strip())
            here = [r for r in LINES if serves(r, place)]
            entries += [s for s in own if s["station"] == place and (not routes or s["route"] in routes)] or [{"station": place, "route": r} for r in routes or here or RAIL if r not in LINES or r in here]
        if not entries:
            raise web.Trouble("I can't find %s at %s." % (labels(routes), station))
    else:
        entries = [s for s in own if not routes or s["route"] in routes]
        entries = entries or [{"station": s, "route": r} for s in dict.fromkeys(o["station"] for o in own) for r in routes if r not in LINES or serves(r, s)]
        if not entries:
            raise web.Trouble("None of their own stops is on %s. Which station do they mean?" % labels(routes) if own else UNKNOWN)
    if not toward or entries[0]["route"] not in LINES:             # each direction by itself, but not beyond the end of a line
        both = [(e, w, LINES[e["route"]]["paths"] if e["route"] in LINES else []) for e in entries for w in ((1, 0) if e["route"] in LINES and e.get("way") is None else (e.get("way"),))]
        return [dict(e, way=w) for e, w, paths in both if not paths or any(e["station"] in p and e["station"] != p[0 if w else -1] for p in paths)], ""
    direct = [dict(e, way=h[0], ends=h[1]) for e, h in ((e, heading(e["route"], e["station"], toward)) for e in entries) if h]
    if direct:
        return direct, ""
    target = find(toward)
    ways = [(e, c) for e, c in ((e, change(e, target)) for e in entries) if c] if target in MAP["stations"] else []
    if not ways:
        raise web.Trouble("I can't find a train from there to %s." % toward)
    near = min(c[0] for _, c in ways) + 3
    ways = [(e, c) for e, c in ways if c[0] <= near]
    then = {c[2]: [r for r in LINES if serves(r, target) and serves(r, c[2])] for _, c in ways}
    then = {s: labels([r for r in rs if r not in GREEN] or rs) if len(set(rs) & set(GREEN)) in (0, 4) else "the Green Line %s" % " or ".join(r[-1] for r in rs if r in GREEN) for s, rs in then.items()}
    hints = dict.fromkeys("With the %s, change at %s to %s." % (label(e["route"]), say(STATIONS[c[2]]), then[c[2]]) for e, c in ways)
    return [dict(e, way=c[1], ends=None) for e, c in ways], " ".join(hints)


# ---------------------------------------------------------------- times
def when(text):
    return dt.datetime.fromisoformat(text) if text else None


def clock(t):
    return t.strftime("%I:%M %p").lstrip("0")


def records(data):
    """Predictions or timetable rows -> plain dictionaries. A live time goes before a planned one."""
    more, out = {(i["type"], i["id"]): i for i in data.get("included") or []}, []
    for x in data.get("data") or []:
        a, links = x["attributes"], x.get("relationships") or {}
        number = lambda kind: ((links.get(kind) or {}).get("data") or {}).get("id")
        part = lambda kind: (more.get((kind, number(kind))) or {})
        live, stop = part("prediction").get("attributes") or {}, part("stop")
        leaves = when(live.get("departure_time") or a.get("departure_time"))
        comes = when(live.get("arrival_time") or a.get("arrival_time")) or leaves
        if comes:
            out.append({"station": (((stop.get("relationships") or {}).get("parent_station") or {}).get("data") or {}).get("id") or number("stop"),
                        "route": number("route"), "way": a.get("direction_id"), "trip": number("trip"), "to": (part("trip").get("attributes") or {}).get("headsign") or "", "at": comes, "leaves": leaves,
                        "late": round((when(live["departure_time"]) - when(a["departure_time"])).total_seconds() / 60) if live.get("departure_time") and a.get("departure_time") else 0,
                        "last": bool(a.get("last_trip")), "gone": (live.get("schedule_relationship") or a.get("schedule_relationship")) in ("CANCELLED", "SKIPPED", "NO_DATA")})
    return sorted(out, key=lambda r: r["at"])


async def live(stations, routes):
    return records(await web.get_json(API + "predictions", {"filter[stop]": ",".join(stations), "filter[route]": ",".join(routes), "include": "stop,trip"}, keep=12, old_ok=False))


async def planned(stations, routes, now, hours, most=200):
    """The timetable from now on. The MBTA's day starts at 3 in the morning; hours after midnight are 24, 25, 26."""
    day = (now - dt.timedelta(hours=3)).date()
    begin = (now - dt.datetime.combine(day, dt.time(), now.tzinfo)).total_seconds() / 60
    spell = lambda m: "%02d:%02d" % divmod(int(m), 60)
    return records(await web.get_json(API + "schedules", {
        "filter[stop]": ",".join(stations), "filter[route]": ",".join(routes), "filter[date]": day.isoformat(), "filter[min_time]": spell(begin), "filter[max_time]": spell(begin + hours * 60),
        "include": "stop,trip,prediction", "sort": "departure_time", "page[limit]": most}, keep=20, old_ok=False))


def fits(e, x):
    return x["station"] == e["station"] and x["route"] == e["route"] and e.get("way") in (None, x["way"]) and (not e.get("ends") or x["to"] in e["ends"])


def waits(times, now, walk, count):
    """'in 3 and 10 minutes', 'now, and in 7 minutes', 'in 12 minutes (leave in 6)', 'at 5:21 AM'."""
    if walk:
        times = [x for x in times if (x["at"] - now).total_seconds() >= walk * 60 - 20]
        if not times:
            return "none they can still catch on foot"
    minutes = [max(0, int((x["at"] - now).total_seconds() / 60 + 0.5)) for x in times]
    if minutes[0] >= 60:
        return "at " + clock(times[0]["at"])
    count = max(count, 2 if minutes[0] < 6 and not walk else 1)
    shown = [m for m in minutes[:count] if m < 60]
    later = [str(m) for m in shown if m]
    text = " and ".join(p for p in ("now" if len(later) < len(shown) else "", "in %s minute%s" % (" and ".join(", ".join(later).rsplit(", ", 1)), "" if later == ["1"] else "s") if later else "") if p)
    if walk:
        text += " (leave now)" if minutes[0] <= walk else " (leave in %d)" % (minutes[0] - walk)
    return text + (" (the last one today)" if times[len(shown) - 1]["last"] else "")


def board(entries, found, now, walk, count):
    """One sentence for each line and direction, with the stations in the order the train reaches them."""
    rows, order = {}, list(dict.fromkeys(e["route"] for e in entries))
    for e in entries:
        for x in found:
            if fits(e, x) and x["leaves"] and x["leaves"] > now and not x["gone"]:
                rows.setdefault((x["route"], x["way"], x["to"]), {}).setdefault(x["station"], []).append(x)
    out = []
    for (route, way, to), places in sorted(rows.items(), key=lambda r: (order.index(r[0][0]), -(r[0][1] or 0))):
        path = next((p for p in LINES[route]["paths"] if set(places) <= set(p)), list(places)) if route in LINES else list(places)
        stations = sorted(places, key=path.index, reverse=way == 1 and route in LINES)
        out.append((min(x[0]["at"] for x in places.values()), "%s to %s: %s." % (label(route, order), say(to), ", ".join("%s %s" % (say(STATIONS[s]), waits(places[s], now, walk.get(s, 0), count)) for s in stations))))
    if len(out) > 6:                                               # a big station: only what comes first
        soon = sorted(out)[:5]
        return [row[1] for row in out if row in soon] + ["More lines stop there; ask which one they want."]
    return [row[1] for row in out]


async def by_rail(entries, now, toward):
    """The commuter rail runs by the clock: the next trains with their times, and live how late they are."""
    stations, routes = list(dict.fromkeys(e["station"] for e in entries)), list(dict.fromkeys(e["route"] for e in entries))
    inbound = re.search(r"\bin ?bound|\boutbound|\bout ?bound", toward.lower())
    target = find(toward, True) if toward and not inbound else None
    found = await planned(stations + [target] * bool(target and target not in stations), routes, now, 5)
    arrive = {x["trip"]: x["at"] for x in found if x["station"] == target}
    trains = [x for x in found if x["station"] in stations and x["station"] != target and x["leaves"] and x["leaves"] > now and (not target or arrive.get(x["trip"], x["at"]) > x["at"])]
    if inbound:
        trains = [x for x in trains if x["way"] == (1 if inbound.group().startswith("in") else 0)]
    rows = ["%s from %s to %s on the %s%s%s" % (
        clock(x["leaves"]), say(STATIONS[x["station"]]), say(x["to"]), say(label(x["route"])), ", there at " + clock(arrive[x["trip"]]) if target else "",
        " (cancelled)" if x["gone"] else " (%d minutes late)" % x["late"] if x["late"] > 1 else "") for x in trains[:4]]
    if not rows:
        raise web.Trouble("I see no commuter rail train%s in the next five hours." % (" to " + say(STATIONS[target]) if target else ""))
    return "Commuter rail: %s. Tell them the next one or two, with the exact times." % "; ".join(rows)


async def coming(settings, now, line="", station="", toward=""):
    """The next trains, live, as text for the robot."""
    entries, hint = choose(settings, line, station, toward)
    stations, routes = list(dict.fromkeys(e["station"] for e in entries)), list(dict.fromkeys(e["route"] for e in entries))
    if routes[0] in RAIL:
        return await by_rail(entries, now, toward)
    found, trouble = await asyncio.gather(live(stations, routes), alerts(routes, now), return_exceptions=True)
    if isinstance(found, BaseException):
        raise found
    trouble = [a for a in trouble if a["now"] and not a["old"] and touches(a, entries) and (a["effect"] not in LOCAL or a["stops"] & set(stations))] if isinstance(trouble, list) else []
    walk, count = settings.get("walk") or {}, 1 if not (line or station or toward) else 3 if len(entries) < 3 else 2
    if toward and routes[0] not in LINES:                          # a bus: the sign on its front decides
        signs = {x["to"] for x in found}
        sign = closest(toward, signs, 0.6) if signs else None
        found = [x for x in found if x["to"] == sign] if sign else found
    rows = board(entries, found, now, walk, count)
    quiet = [e for e in entries if not any(fits(e, x) and x["leaves"] and x["leaves"] > now and not x["gone"] for x in found)]
    if quiet and not any(a["effect"] in CLOSED for a in trouble):
        plan = await asyncio.gather(planned(stations, routes, now, 3), planned(stations, routes, now.replace(hour=3, minute=0) + dt.timedelta(days=now.hour >= 3), 6), return_exceptions=True)
        plan = [x for part in plan if isinstance(part, list) for x in part]
        first = board(quiet, plan, now, {}, 1)
        if first:
            rows += ["For the others, by the timetable:" if rows else "No trains are coming there right now. The next ones, by the timetable:"] + first
    text = " ".join(rows) or "The MBTA shows no trains there right now."
    if hint:
        text += " " + hint
    if trouble:
        text += " Important: " + web.clip(trouble[0]["text"], 200)
    return "Live from the MBTA. %s Tell them every line and direction here, in short sentences, with exactly these times. This answer may be longer than usual." % text


async def wall(settings, now):
    """Their own stops as a board for the phone page and the big screen: one row for each line and direction, with real times."""
    entries, walk, rows = settings.get("stops") or [], settings.get("walk") or {}, {}
    if not entries:
        return []
    for x in await live(list(dict.fromkeys(e["station"] for e in entries)), list(dict.fromkeys(e["route"] for e in entries))):
        if x["leaves"] and x["leaves"] > now and not x["gone"] and any(fits(e, x) for e in entries):
            rows.setdefault((x["route"], x["way"], x["to"]), {}).setdefault(x["station"], []).append(x["at"].timestamp())
    order = list(dict.fromkeys(e["route"] for e in entries))
    return [{"color": next((c for k, c in COLOURS.items() if route.startswith(k)), "#9aa4ad" if route in SILVER.values() else "#ffc72c"), "line": label(route, order), "route": route, "to": to,
             "stops": [{"name": STATIONS[s].replace("Massachusetts Avenue", "Mass Ave"), "at": times[:4], "walk": walk.get(s) or 0} for s, times in sorted(stops.items(), key=lambda x: x[1][0])]}
            for (route, way, to), stops in sorted(rows.items(), key=lambda r: (order.index(r[0][0]), -(r[0][1] or 0)))][:6]


# ---------------------------------------------------------------- when to leave, and when they are there
def on_foot(settings, entries):
    """Only stops with a known walking time help here."""
    walk = settings.get("walk") or {}
    good = [e for e in entries if walk.get(e["station"]) is not None]
    if not good:
        names = " and ".join(dict.fromkeys(say(STATIONS[e["station"]]) for e in entries[:3]))
        raise web.Trouble("You don't know how many minutes they walk to %s. Ask, and save it with trains, what=save and walk. Then try again." % names)
    return good, walk


async def catch(settings, now, line="", station="", toward="", at=None):
    """The train to leave for: the next one they can catch without running, or the one around a certain time."""
    entries, _ = choose(settings, line, station, toward)
    entries, walk = on_foot(settings, entries)
    stations, routes = list(dict.fromkeys(e["station"] for e in entries)), list(dict.fromkeys(e["route"] for e in entries))
    found = await live(stations, routes) if routes[0] in LINES else []
    if routes[0] not in LINES or at and at - now > dt.timedelta(minutes=20):
        found = found + await planned(stations, routes, (at or now) - dt.timedelta(minutes=10 if at else 0), 1.5)
    good = {(x["trip"], x["station"]): x for x in found if any(fits(e, x) for e in entries) and x["leaves"] and not x["gone"] and (x["leaves"] - now).total_seconds() / 60 >= walk[x["station"]] + 2}
    if not good:
        raise web.Trouble("I see no train there that they can still catch.")
    x = min(good.values(), key=lambda x: abs((x["leaves"] - at).total_seconds()) if at else x["leaves"].timestamp())
    return dict(x, walk=walk[x["station"]], leave=x["leaves"] - dt.timedelta(minutes=walk[x["station"]] + 1), name="%s to %s" % (label(x["route"]), say(x["to"])))


async def again(x):
    """Where that train is now: its newest time, or None when the MBTA no longer shows it."""
    return next((y for y in await live([x["station"]], [x["route"]]) if y["trip"] == x["trip"] and y["leaves"]), None)


async def rides(a, b, routes, begin, hours):
    """Every ride from one station to another, live where there is something live: [(leaves, there, route, sign)]"""
    rows = await planned([a, b], routes, begin, hours)
    start = {x["trip"]: x for x in rows if x["station"] == a and x["leaves"] and not x["gone"]}
    return sorted((start[x["trip"]]["leaves"], x["at"], x["route"], x["to"]) for x in rows if x["station"] == b and x["trip"] in start and x["at"] > start[x["trip"]]["leaves"])


def ways(p, target, routes=(), every=False):
    """By subway from one station to another, direct or with one change: [(stops before the change, from, change at, first lines, then lines)]
    every: all the lines that go there, not only the one with the nearest place to change."""
    out = []
    for r in [r for r in LINES if serves(r, p) and (not routes or r in routes)]:
        if any(p in path and target in path for path in LINES[r]["paths"]):
            out.append((0, p, None, [r], []))
        elif every:
            places = {}
            for o in [o for o in LINES if o != r and serves(o, target)]:
                near = [(abs(path.index(s) - path.index(p)), s) for path in LINES[r]["paths"] if p in path for q in LINES[o]["paths"] if target in q for s in set(path) & set(q) if s != p]
                if near:
                    places.setdefault(min(near), []).append(o)
            out += [(far + 4, p, s, [r], lines) for (far, s), lines in places.items()]
        else:
            c = change({"station": p, "route": r}, target)
            if c:
                out.append((c[0] + 4, p, c[2], [r], [o for o in LINES if serves(o, target) and serves(o, c[2])]))
    return out


async def trip(settings, now, line="", station="", toward="", by=None):
    """From their stops, or a station, to another one: when to leave, where to change, when they are there."""
    target = find(toward) if toward else None
    if not target:
        raise web.Trouble("I need the station where they want to go." if not toward else "I don't know a station called %s." % toward)
    own, walk, routes = settings.get("stops") or [], settings.get("walk") or {}, lines_for(line) or []
    places = [find(station)] if station else list(dict.fromkeys(s["station"] for s in own))
    if not places or None in places:
        raise web.Trouble(UNKNOWN if not station else "I don't know a station called %s." % station)
    if target in places:
        return "%s is where they get on. Ask where they want to go." % say(STATIONS[target])
    begin, hours = (by - dt.timedelta(minutes=110), 2) if by else (now, 1.7)
    begin, limit, spare = max(begin, now), by - dt.timedelta(minutes=3) if by else None, dt.timedelta(minutes=3)
    options = [o for p in places for o in ways(p, target, routes)]
    far = target in MAP["rail_stations"]
    if far or not options and target in RAIL_TOO:
        options += [(20, p, None, list(RAIL), []) for p in places if p in RAIL_TOO or p in MAP["rail_stations"]]
        begin, hours = (max(now, by - dt.timedelta(hours=4)), 4) if by else (now, 5)
    if not options and far:
        raise web.Trouble("%s is on the commuter rail, and that does not stop at their stations. Ask if they start at North Station, South Station or Back Bay." % say(STATIONS[target]))
    if not options:
        raise web.Trouble("That needs more than one change of trains. Ask me for the parts, one after the other.")

    async def plan(p, over, first, second):
        ready = now + dt.timedelta(minutes=walk.get(p, 0))
        one = [x for x in await rides(p, over or target, first, begin, hours) if x[0] >= ready]
        if not over:
            fits_ = [x for x in one if not by or x[1] <= limit]
            return [(p, x, None) for x in (fits_[-1:] if by else fits_[:1])]
        two = await rides(over, target, second, begin, hours + 0.7)
        pairs = [(p, x, next((y for y in two if y[0] >= x[1] + spare), None)) for x in one]
        pairs = [q for q in pairs if q[2] and (not by or q[2][1] <= limit)]
        return pairs[-1:] if by else pairs[:1]
    options = sorted(options, key=lambda o: o[0])[:3]
    results = await asyncio.gather(*(plan(*o[1:]) for o in options), return_exceptions=True)
    found = [q for r in results if isinstance(r, list) for q in r]
    if not found:
        wrong = next((r for r in results if isinstance(r, BaseException)), None)
        raise wrong if isinstance(wrong, web.Trouble) else web.Trouble("I find no train that gets them to %s%s." % (say(STATIONS[target]), " by " + clock(by) if by else " in the next hour or so"))
    leave = lambda q: q[1][0] - dt.timedelta(minutes=walk.get(q[0], 0))
    there = lambda q: (q[2] or q[1])[1]
    p, one, two = max(found, key=lambda q: (leave(q), -there(q).timestamp())) if by else min(found, key=lambda q: (there(q), -leave(q).timestamp()))
    over = next((o[2] for o in options if o[1] == p and one[2] in o[3]), None)
    foot = walk.get(p)
    text = "%sthe %s to %s leaves %s at %s" % ("Leave at %s, walk %d minutes, " % (clock(leave((p, one, two))), foot) if foot else "", label(one[2]), say(one[3]), say(STATIONS[p]), clock(one[0]))
    if two:
        text += ", change at %s to the %s at %s" % (say(STATIONS[over]), label(two[2]), clock(two[0]))
    done = (two or one)[1]
    text += ". They are at %s at %s, %d minutes in all." % (say(STATIONS[target]), clock(done), round((done - leave((p, one, two))).total_seconds() / 60))
    if target == "place-aport":                                     # mbta.com/destinations/logan-airport
        text += " A free Massport shuttle bus goes from there to every terminal."
    trouble = [a for a in await alerts(list({one[2], (two or one)[2]}), now) if a["now"] and not a["old"] and a["effect"] not in LOCAL] if not by or by - now < dt.timedelta(hours=2) else []
    if trouble:
        text += " Important: " + web.clip(trouble[0]["text"], 180)
    return text[0].upper() + text[1:] + (" Tell them these times. Then offer to remind them when to leave." if by else " Tell them these times.")


def nearest(spot):
    """The subway station next to a point on the map: (name, meters), or None when it is too far to walk. Needs no internet."""
    import nearby
    far, name = min((nearby.meters(spot, MAP["spots"][s]), n) for s, n in MAP["stations"].items() if s in MAP["spots"])
    return (name, far) if far < 2500 else None


async def last(settings, now, station="", line="", day=None):
    """The last train home of a night, from a station to one of their own stops. Without a station: the last ones at their own stops, each way.
    The timetable knows longer nights by itself: later trains on weekends, and until after two on New Year's Eve."""
    own, routes = settings.get("stops") or [], lines_for(line) or []
    night = day or (now - dt.timedelta(hours=3)).date()            # a night ends at three
    begin = max(now, dt.datetime.combine(night, dt.time(22, 45), now.tzinfo))
    hours = (dt.datetime.combine(night + dt.timedelta(days=1), dt.time(3, 30)) - begin.replace(tzinfo=None)).total_seconds() / 3600
    word = "tonight" if night == (now - dt.timedelta(hours=3)).date() else "on the night of " + night.strftime("%A, %B ") + str(night.day)
    if not own:
        raise web.Trouble(UNKNOWN)
    here = find(station) if station else None
    if station and not here:
        raise web.Trouble("I don't know a station called %s." % station)
    homes = list(dict.fromkeys(e["station"] for e in own))
    if not here or here in homes:
        mine = [e for e in own if (not routes or e["route"] in routes) and (not here or e["station"] == here)]
        rows = [x for x in await planned(list(dict.fromkeys(e["station"] for e in mine)), list(dict.fromkeys(e["route"] for e in mine)), begin, hours, 400) if x["leaves"] and not x["gone"] and x["leaves"] >= now] if mine else []
        out = {}
        for e in mine:
            for x in rows:
                if fits(e, x):
                    out[(e["station"], label(x["route"]), x["way"])] = x       # sorted by time, so the last one stays
        if not out:
            raise web.Trouble("I find no train of theirs that late. The last one may be gone, or a shuttle bus runs instead.")
        text = "The last trains %s at their own stops: %s." % (word, "; ".join("%s, %s to %s at %s" % (say(STATIONS[s]), l, say(x["to"]), clock(x["leaves"])) for (s, l, _), x in out.items()))
        used = {x["route"] for x in out.values()}
    else:
        roads = {(o[2], tuple(o[3]), tuple(o[4]), h): o for h in homes for o in ways(here, h, routes, True)}
        if not roads:
            raise web.Trouble("From %s they need more than one change. Ask me for the parts, one after the other." % say(STATIONS[here]) if here in MAP["stations"] else "%s is on the commuter rail. Ask them to check the last train on mbta.com." % say(STATIONS[here]))
        first = {r for o in roads.values() for r in o[3]}
        then, over = {r for o in roads.values() for r in o[4]}, {o[2] for o in roads.values() if o[2]}
        ask = [planned([here] + sorted(over | {h for (c, _, _, h) in roads if not c}), sorted(first), begin, hours, 600)] + ([planned(sorted(over | set(homes)), sorted(then), begin, hours, 600)] if then else [])
        got = await asyncio.gather(*ask)

        def runs(rows, a, b, lines):
            start = {x["trip"]: x for x in rows if x["station"] == a and x["route"] in lines and x["leaves"] and not x["gone"] and x["leaves"] >= now}
            return sorted(((start[x["trip"]]["leaves"], x["at"], x["route"], x["to"]) for x in rows if x["station"] == b and x["trip"] in start and x["at"] > start[x["trip"]]["leaves"]), key=lambda r: r[0])
        found = []
        for (c, one, two, h) in roads:
            legs = runs(got[0], here, c or h, one)
            if not c:
                found += [(x[0], -x[1].timestamp(), x, None, None, h) for x in legs[-1:]]
                continue
            after = runs(got[1], c, h, two)
            pairs = [(x, next((y for y in after if y[0] >= x[1] + dt.timedelta(minutes=2)), None)) for x in legs]
            found += [(x[0], -y[1].timestamp(), x, y, c, h) for x, y in [q for q in pairs if q[1]][-1:]]
        if not found:
            raise web.Trouble("I find no train home from %s that late. The last one may be gone, or a shuttle bus runs instead." % say(STATIONS[here]))
        _, _, one, two, c, h = max(found, key=lambda f: f[:2])
        text = "The last train home from %s %s: the %s to %s at %s" % (say(STATIONS[here]), word, label(one[2]), say(one[3]), clock(one[0]))
        if two:
            text += ", change at %s to the %s to %s at %s" % (say(STATIONS[c]), label(two[2]), say(two[3]), clock(two[0]))
        text += ". They are at %s at %s." % (say(STATIONS[h]), clock((two or one)[1]))
        used = {x[2] for x in (one, two) if x}
    trouble = [a for a in await alerts(sorted(used), now) if a["now"] and not a["old"] and a["effect"] in CLOSED and a["effect"] not in LOCAL] if night <= now.date() else []
    return text + (" Important: " + web.clip(trouble[0]["text"], 160) if trouble else "") + " Tell them these times, and to be there ten minutes early. Offer a reminder."


# ---------------------------------------------------------------- alerts
def clean(text):
    for a, b in ((r"\s*&\s*", " and "), (r"\bSt\b\.?(?!\.? (Mary|Paul))", "Street"), (r"\bAve\b\.?", "Avenue"), (r"\bbtwn\b", "between"), (r"\bapprox\b\.?", "about"), (r"\b(\d+) min\b\.?", r"\1 minutes"),
                 (r"\bsvc\b", "service"), (r"(\d) ?- ?(\d)", r"\1 to \2")):
        text = re.sub(a, b, text)
    return " ".join(text.split())


async def alerts(routes, now):
    """What the MBTA says about these lines, worst first. Parking, elevators and other small notices are left out."""
    ask = {"filter[route_type]": "0,1"} if set(routes) <= set(LINES) else {"filter[route]": ",".join(routes)}
    data, out = await web.get_json(API + "alerts", ask, keep=60, old_ok=False), []
    for x in data.get("data") or []:
        a = x["attributes"]
        if (a.get("severity") or 0) < 3 or a.get("effect") in DULL:
            continue
        spans = [(when(p.get("start")), when(p.get("end"))) for p in a.get("active_period") or []]
        begun = [s for s, e in spans if (s is None or s <= now) and (e is None or e > now)]
        later = [s for s, _ in spans if s and s > now]
        ways = {}
        for e in a.get("informed_entity") or []:
            if e.get("route"):
                ways.setdefault(e["route"], set()).add(e.get("direction_id"))
        out.append({"text": clean(a.get("short_header") or a.get("header") or ""), "effect": a.get("effect"), "severity": a["severity"], "now": bool(begun), "starts": min(later) if later else None,
                    "old": bool(begun) and any(s is None or now - s > dt.timedelta(days=14) for s in begun), "ways": ways, "stops": {e.get("stop") for e in a.get("informed_entity") or []}})
    return sorted(out, key=lambda a: -a["severity"])


def touches(alert, entries):
    """Is it about one of these lines, in a direction they use?"""
    return any(e["route"] in alert["ways"] and (e.get("way") is None or alert["ways"][e["route"]] & {None, e["way"]}) for e in entries)


def full(alert, entries, size=270):
    """The text, and which of their own stops it closes."""
    shut = [say(STATIONS[s]) for s in dict.fromkeys(e["station"] for e in entries if e.get("station")) if s in alert["stops"]] if alert["effect"] in CLOSED else []
    return web.clip(alert["text"], size) + (" This includes their stop %s." % " and ".join(shut) if shut else "")


async def news(settings, now, line="", station=""):
    """All that matters about their own lines, or about the line or station they asked for."""
    own, routes, place = settings.get("stops") or [], lines_for(line), find(station) if station else None
    if routes is None:
        raise web.Trouble("I don't know that line. Which line is it?")
    if place and not routes:
        routes = [r for r in LINES if serves(r, place)] or list(RAIL)
    entries = [e for e in own if not routes or e["route"] in routes] or [{"route": r} for r in routes or LINES]
    asked = list(dict.fromkeys(e["route"] for e in entries))
    found = await alerts(asked, now)
    mine = [a for a in found if touches(a, entries)]
    fresh = [a for a in mine if a["now"] and not a["old"]]
    soon = sorted((a for a in mine if not a["now"] and a["starts"] and a["starts"] - now < dt.timedelta(days=30)), key=lambda a: a["starts"])
    old = [a for a in mine if a["old"]]
    fresh, soon = fresh[:2], soon[:1 if fresh else 2]
    size = 270 if len(fresh + soon) < 3 else 190                   # the cloud takes 1000 bytes in all
    text = "Right now: " + " ".join(full(a, entries, size) for a in fresh) if fresh else "Right now there are no delays or closures on %s." % labels(asked)
    if soon:
        text += " Planned: " + " ".join(full(a, entries, size) for a in soon)
    others = list(dict.fromkeys(r for a in found if a["now"] and not a["old"] and a not in mine and a["effect"] not in LOCAL for r in a["ways"] if r in LINES)) if not routes else []
    if others:
        text += " Other lines with trouble right now: %s." % labels(others, True)
    if old and len(text) < 560:
        text += " Old news, only if they want more: " + web.clip(old[0]["text"], 130)
    return "From the MBTA. %s Tell them the important part in one or two short sentences, with the exact dates." % text


async def brief(settings, now, size=230):
    """One sentence about their own lines, to go with the weather. '' when they have no stops or the MBTA does not answer."""
    own = settings.get("stops") or []
    if not own:
        return ""
    try:
        found = [a for a in await asyncio.wait_for(alerts(list(dict.fromkeys(e["route"] for e in own)), now), 4) if touches(a, own)]
    except (web.Trouble, asyncio.TimeoutError):
        return ""
    big = [a for a in found if a["now"] and not a["old"]] or [a for a in found if a["starts"] and a["starts"] - now < dt.timedelta(hours=36)]
    return " Then tell them about their trains in one short sentence: " + (full(big[0], own, size) if big else "no alerts on %s." % labels(list(dict.fromkeys(e["route"] for e in own))))


# ---------------------------------------------------------------- their own stops
def walks(text, station):
    """'5', '5 minutes' or 'Davis 5, Lechmere 8' -> {station number: minutes}. An empty name means the given station, or all of them (None)."""
    out = {}
    for piece in re.split(r"[,;]|\band\b", str(text)):
        n = re.search(r"\d{1,2}", piece)
        if n:
            name = " ".join(re.sub(r"\d+|\b(minutes?|mins?|to|walk(ing)?|is|are|about|from|for|each|it|takes?|me|us)\b|[^\w\s'/]", " ", piece).split())
            out[find(name) if name else find(station) if station else None] = int(n.group())
    return out


def learn(settings, line, station, toward, walk):
    """Keep one of their own stops, or how long they walk to it."""
    own, minutes, told = settings.setdefault("stops", []), walks(walk, station), []
    known = {s["station"] for s in own}
    place = find(station) if station else None
    if station and not place:
        raise web.Trouble("I don't know a station called %s." % station)
    if place and (place not in known or line or toward):
        routes = [r for r in lines_for(line) or [r for r in LINES if serves(r, place)] if r not in LINES or serves(r, place)]
        if not routes:
            raise web.Trouble("That line does not stop at %s." % say(STATIONS[place]))
        for r in routes:
            way = heading(r, place, toward) if toward and r in LINES else None
            own[:] = [s for s in own if (s["station"], s["route"]) != (place, r)] + [{"station": place, "route": r, "way": way[0] if way else None}]
        told.append("%s, %s%s" % (say(STATIONS[place]), " and ".join(label(r, routes) for r in routes), " towards " + say(toward) if toward else ""))
    for s, n in minutes.items():
        for each in [s] if s else list(known):
            settings.setdefault("walk", {})[each] = n
        told.append("%d minutes on foot to %s" % (n, say(STATIONS[s]) if s else "each of their stops"))
    if not told:
        return "Ask which station it is, and how many minutes they walk there."
    return "Saved: %s.%s Confirm it in a few words." % ("; ".join(told), " From now on you leave out trains they can't catch, and say when to leave." if minutes else "")


def forget(settings, station):
    place = find(station) if station else None
    left = [s for s in settings.get("stops") or [] if s["station"] != place]
    if not place or len(left) == len(settings.get("stops") or []):
        return "That is not one of their own stops. Ask which one they mean."
    settings["stops"] = left
    (settings.get("walk") or {}).pop(place, None)
    return "%s is no longer one of their stops. Confirm it in a few words." % say(STATIONS[place])


async def answer(settings, now, what="", station="", line="", toward="", walk="", by=None, day=None):
    """The whole power. -> (text, True when the settings changed)"""
    empty = lambda t: "" if re.fullmatch(r"[\s.]*((my|our|the|your|their|a|any|all|both|either|own|usual|near(est|by)?|closest|home|here|boston|stops?|stations?|places?|directions?|ways?|none|null|empty|unknown|default)[\s.]*)*", str(t).lower()) else str(t)
    station, toward, what = empty(station), "" if re.search(r"[,;]|\band\b|\bor\b", toward) else empty(toward), what.lower()
    if re.search(r"remov|delet|forget", what):
        return forget(settings, station), True
    if re.search(r"\d", walk) or re.search(r"save|add|learn|set", what):
        return learn(settings, line, station, toward, walk), True
    if re.search(r"alert|delay|status|problem|clos|news|running|service|disrupt", what):
        return await news(settings, now, line, station), False
    if re.search(r"last|night", what):
        return await last(settings, now, station or toward, line, day), False
    if toward and (by or re.search(r"trip|route|how|get|long|arriv|leave", what)) and find(toward):
        return await trip(settings, now, line, station, toward, by), False
    return await coming(settings, now, line, station, toward), False
