"""nearby.py - "where is the nearest pharmacy, and is it open?", "is there a bike near me?"

  await find(settings, now, what, near)   -> a text for the robot

Places and opening hours come from OpenStreetMap, bikes from Bluebikes' live feed, both free and without an account.
What leaves the house: what is looked for, and the point it is looked for around: the middle of their own train stops, a station or
a street somebody said, or the middle of the home town. Never a home address, unless somebody says it.
"""
import asyncio
import datetime as dt
import math
import re

import mbta
import outlook
import web
import words

MAPS = ("https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter")
KINDS = (                                                       # (how to say it, what people say, what the map calls it)
    ("pharmacies", r"pharmac|drug ?store|medicine", '["amenity"="pharmacy"]'), ("supermarkets", r"super ?market|grocer|food store", '["shop"~"^(supermarket|grocery)$"]'),
    ("convenience stores", r"convenience|corner store|bodega|snacks?", '["shop"="convenience"]'), ("places for ice cream", r"ice cream|gelato", '["amenity"="ice_cream"]'), ("bakeries", r"baker|bread|donut|doughnut|pastr|bagel", '["shop"~"^(bakery|pastry)$"]'),
    ("coffee shops", r"coffee|caf[eé]|espresso|\btea\b", '["amenity"="cafe"]'), ("cash machines", r"\batm\b|cash", '["amenity"="atm"]'), ("banks", r"\bbanks?\b", '["amenity"="bank"]'),
    ("hospitals", r"hospital|emergency room|\ber\b", '["amenity"="hospital"]'), ("urgent care clinics", r"urgent care|walk.?in|minute ?clinic", '["amenity"~"^(clinic|doctors|hospital)$"]["name"~"urgent|walk.?in|minute.?clinic|convenient|express",i]'),
    ("clinics", r"clinic|doctor", '["amenity"~"^(clinic|doctors)$"]'), ("dentists", r"dentist|tooth", '["amenity"="dentist"]'),
    ("vets", r"\bvets?\b|veterinar", '["amenity"="veterinary"]'), ("pet stores", r"\bpet\b", '["shop"="pet"]'), ("hardware stores", r"hardware|screws?|tools?\b|paint|light ?bulb", '["shop"~"^(hardware|doityourself|paint)$"]'),
    ("post offices", r"post office|stamps?|mail (a|my|the)|usps", '["amenity"="post_office"]'), ("gas stations", r"gas station|fuel", '["amenity"="fuel"]'), ("laundries", r"laundr|dry.?clean", '["shop"~"^(laundry|dry_cleaning)$"]'),
    ("liquor stores", r"liquor|wine (shop|store)|alcohol|beer store|packie", '["shop"~"^(alcohol|wine)$"]'), ("bars", r"\bbars?\b|\bpubs?\b|\bdrinks?\b", '["amenity"~"^(bar|pub)$"]'), ("gyms", r"\bgyms?\b|fitness", '["leisure"="fitness_centre"]'),
    ("libraries", r"librar", '["amenity"="library"]'), ("parking", r"parking|garage", '["amenity"="parking"]["access"!="private"]'), ("restrooms", r"toilet|rest ?room|bathroom", '["amenity"="toilets"]'), ("parks", r"\bparks?\b|playground", '["leisure"~"^(park|playground)$"]["name"]'),
    ("bike shops", r"(bike|bicycle) (shop|store|repair)", '["shop"="bicycle"]'), ("flower shops", r"flower|florist", '["shop"="florist"]'), ("electronics stores", r"electronics|charger|batter|computer (shop|store)|phone (shop|store|repair)", '["shop"~"^(electronics|computer|mobile_phone)$"]'),
    ("movie theaters", r"cinema|movie|theater", '["amenity"="cinema"]'), ("hair salons", r"barber|hair", '["shop"="hairdresser"]'), ("bookstores", r"book ?(shop|store)|books", '["shop"="books"]'), ("copy shops", r"\bprint|copies|copy shop", '["shop"="copyshop"]'),
    ("police stations", r"police", '["amenity"="police"]'), ("hotels", r"hotel", '["tourism"="hotel"]'), ("opticians", r"optician|glasses|eye ?wear", '["shop"="optician"]'), ("locksmiths", r"locksmith|key cut|spare key", '["shop"="locksmith"]'),
    ("tailors", r"tailor|seamstress", '["shop"="tailor"]'), ("shoe repairs", r"shoe repair|cobbler", '["shop"="shoe_repair"]'), ("swimming pools", r"\bpools?\b|swim", '["leisure"="swimming_pool"]["access"!="private"]["name"]'))
FOOD = r"pizza|sushi|thai|indian|mexican|taco|chinese|italian|burger|vietnamese|pho|korean|ramen|japanese|greek|russian|vegan|vegetarian|seafood|breakfast|sandwich|kebab|french|spanish|turkish|ethiopian|american|steak|noodle|chicken|salad|poke|mediterranean|irish|barbecue|bbq"
CUISINE = {"taco": "mexican|taco", "pho": "vietnamese", "ramen": "ramen|japanese", "bbq": "barbecue|bbq", "barbecue": "barbecue|bbq", "steak": "steak"}
WEEK = ["mo", "tu", "we", "th", "fr", "sa", "su"]
_day = r"(?:mo|tu|we|th|fr|sa|su|ph|sh)"
_hour = r"\d{1,2}:\d\d"
FREE_DAYS = ("New Year's Day", "Memorial Day", "Independence Day", "Labor Day", "Thanksgiving", "Christmas")


# ---------------------------------------------------------------- opening hours
def hours_on(text, date):
    """[(from, to)] in minutes for that day, [] when closed, None when the text is too complicated. Knows the usual forms: 'Mo-Fr 08:00-21:00; Sa,Su 10:00-18:00; PH off'."""
    holiday = any(words.HOLIDAYS[h](date.year) == date for h in FREE_DAYS)
    found = None
    for rule in re.split(r";|\|\||(?<=\d),\s*(?=%s\b)" % _day, text.lower()):
        rule = re.sub(r'"[^"]*"', "", rule).strip()
        if not rule:
            continue
        if rule == "24/7":
            found = [(0, 1440)]
            continue
        m = re.match(r"((?:%s(?:\s*-\s*%s)?\s*,?\s*)+)?:?\s*(.*)$" % (_day, _day), rule)
        names, rest = m.group(1) or "", m.group(2).strip()
        days, special = set(), "ph" in names
        for a, b in re.findall(r"(%s)(?:\s*-\s*(%s))?" % (_day, _day), names):
            if a in WEEK:
                i, k = WEEK.index(a), WEEK.index(b) if b in WEEK else WEEK.index(a)
                days |= {(i + n) % 7 for n in range((k - i) % 7 + 1)}
        if rest in ("off", "closed"):
            times = []
        elif re.fullmatch(r"%s\s*(-\s*%s\+?|\+)(\s*,\s*%s\s*(-\s*%s\+?|\+))*" % (_hour, _hour, _hour, _hour), rest):
            minute = lambda t: int(t.split(":")[0]) * 60 + int(t.split(":")[1])
            times = [(minute(a), minute(b) + (1440 if minute(b) <= minute(a) else 0) if b else 1440) for a, b in re.findall(r"(%s)\s*(?:-\s*(%s))?" % (_hour, _hour), rest)]
        else:
            return None                                          # months, weeks, sunsets: rather say nothing than something wrong
        if holiday and special or (date.weekday() in days and not (holiday and found == [])) or not names:
            found = times
    return found if found is not None else []


def open_now(text, now):
    """-> (True, "open until 10 PM"), (False, "closed, opens tomorrow at 8 AM") or (None, "hours unknown")"""
    if not text:
        return None, "hours unknown"
    minute, today, before = now.hour * 60 + now.minute, hours_on(text, now.date()), hours_on(text, now.date() - dt.timedelta(days=1))
    if today is None or before is None:
        return None, "hours unknown"
    say = lambda m: outlook.clock(dt.datetime(2000, 1, 1) + dt.timedelta(minutes=m % 1440))
    for a, b in today + [(a - 1440, b - 1440) for a, b in before if b > 1440]:
        if a <= minute < b:
            after = hours_on(text, now.date() + dt.timedelta(days=1)) or []
            return True, "open around the clock" if b - a >= 1440 or b == 1440 and any(x == 0 and y >= 1440 for x, y in after) else "open until " + say(b)
    for ahead in range(0, 7):
        spans = [a for a, _ in hours_on(text, now.date() + dt.timedelta(days=ahead)) or [] if ahead or a > minute]
        if spans:
            return False, "closed, opens %sat %s" % ("" if ahead == 0 else "tomorrow " if ahead == 1 else (now + dt.timedelta(days=ahead)).strftime("%A "), say(min(spans)))
    return False, "closed"


# ---------------------------------------------------------------- where
def meters(a, b):
    x, y = math.radians(b[1] - a[1]) * math.cos(math.radians((a[0] + b[0]) / 2)), math.radians(b[0] - a[0])
    return 6371000 * math.hypot(x, y)


def walk(m):
    """Minutes on foot; streets are about a third longer than the straight line."""
    return max(1, round(m * 1.3 / 80))


async def center(settings, near):
    """-> ((lat, lon), how to say it)"""
    async def stations(ids):
        if all(i in mbta.MAP["spots"] for i in ids):               # stations do not move, so there is no need to ask
            return [tuple(mbta.MAP["spots"][i]) for i in ids]
        data = await web.get_json(mbta.API + "stops", {"filter[id]": ",".join(ids)}, keep=86400 * 30)
        return [(x["attributes"]["latitude"], x["attributes"]["longitude"]) for x in data.get("data") or [] if x["attributes"].get("latitude")]
    plain = lambda name: " ".join(re.sub(r"\b(station|stop|the)\b|[^a-z0-9 ]", " ", name.lower().replace("/", " ")).split())
    near = "" if re.fullmatch(r"\s*(me|here|us|home|our (place|home)|my (place|home|house)|nearby|around( here)?|close|)\s*", near.lower()) else near
    home, own = settings.get("home"), list(dict.fromkeys(s["station"] for s in settings.get("stops") or []))
    if near:
        stop = next((i for i, n in mbta.STATIONS.items() if plain(n) == plain(near)), None) or (mbta.find(near) if re.search(r"\b(station|stop)\b", near.lower()) else None)
        points = await stations([stop]) if stop else []
        if points:
            return points[0], mbta.say(mbta.STATIONS[stop])
        found = await web.get_json("https://nominatim.openstreetmap.org/search", {"q": near + (", %s, %s" % (home["name"], home["region"]) if home and "," not in near else ""), "format": "json", "limit": 1}, keep=86400 * 30)
        if not found:
            stop = mbta.find(near)
            points = await stations([stop]) if stop else []
            if points:
                return points[0], mbta.say(mbta.STATIONS[stop])
            raise web.Trouble("I can't find %s on the map." % near)
        return (float(found[0]["lat"]), float(found[0]["lon"])), near
    points = await stations(own) if own else []
    if points:
        return (sum(p[0] for p in points) / len(points), sum(p[1] for p in points) / len(points)), "their train stops"
    if home:
        return (home["lat"], home["lon"]), "the middle of " + home["name"]
    raise web.Trouble("You don't know where they are. Ask for a station, a street or their town.")


async def gazetteer(rule, spot, radius):
    """The same question for OpenStreetMap's address search. It knows one kind of place at a time, but it is hardly ever busy."""
    tests = dict(re.findall(r'\["([\w:]+)"~"([^"]+)"', rule))
    kind = next(iter(re.findall(r'\["(amenity|shop|leisure|tourism)"(?:=|~)"\^?\(?([a-z_]+)', rule)), None)
    dy, dx = radius / 111000, radius / (111000 * math.cos(math.radians(spot[0])))
    found = await web.get_json("https://nominatim.openstreetmap.org/search", {
        "q": "[%s=%s]" % kind if kind else tests.get("name", "").replace(".?", " "), "format": "json", "limit": 40, "bounded": 1, "extratags": 1, "addressdetails": 1,
        "viewbox": "%.4f,%.4f,%.4f,%.4f" % (spot[1] - dx, spot[0] - dy, spot[1] + dx, spot[0] + dy)}, keep=86400, seconds=7)
    out = []
    for x in found if isinstance(found, list) else []:
        tags = dict(x.get("extratags") or {}, name=x.get("name") or "")
        tags.update({"addr:housenumber": (x.get("address") or {}).get("house_number", ""), "addr:street": (x.get("address") or {}).get("road", "")})
        if all(re.search(want, tags.get(key) or "", re.IGNORECASE) for key, want in tests.items() if key in ("name", "cuisine")):
            out.append({"lat": float(x["lat"]), "lon": float(x["lon"]), "tags": tags})
    return out


async def places(rule, spot, radius):
    """The free map servers are sometimes busy: ask the next one after a moment, or at once when one says no, and take the first answer."""
    query = "[out:json][timeout:8];nwr%s(around:%d,%.4f,%.4f);out center tags 80;" % (rule, radius, *spot)

    async def overpass(url):
        return (await web.get_json(url, {"data": query}, keep=86400, seconds=7)).get("elements") or []
    waiting, trouble = set(), None
    left = [lambda: overpass(MAPS[0]), lambda: gazetteer(rule, spot, radius), lambda: overpass(MAPS[1])]
    try:
        while left or waiting:
            if left:
                waiting.add(asyncio.ensure_future(left.pop(0)()))
            done, waiting = await asyncio.wait(waiting, timeout=1.5 if left else None, return_when=asyncio.FIRST_COMPLETED)
            for job in done:
                if job.exception() is None:
                    return job.result()
                trouble = job.exception()
        raise trouble if isinstance(trouble, web.Trouble) else web.Trouble("The map does not answer right now.")
    finally:
        for job in waiting:
            job.cancel()


# ---------------------------------------------------------------- the answers
async def bikes(settings, near, back=False):
    spot, name = await center(settings, near)
    base = "https://gbfs.lyft.com/gbfs/2.3/bos/en/"
    info, status = await asyncio.gather(web.get_json(base + "station_information.json", keep=86400), web.get_json(base + "station_status.json", keep=30, old_ok=False))
    now = {s["station_id"]: s for s in status["data"]["stations"]}
    rows = sorted((meters(spot, (s["lat"], s["lon"])), s["name"], now[s["station_id"]]) for s in info["data"]["stations"] if s["station_id"] in now)
    good = [r for r in rows[:15] if r[2].get("is_installed") and (r[2].get("num_docks_available", 0) if back else r[2].get("num_bikes_available", 0)) > 0][:3]
    if not good or good[0][0] > 4000:
        return "There is no Bluebikes station with %s near %s. Tell them." % ("a free dock" if back else "a bike", name)
    line = lambda d, n, s: "%s, %d minutes on foot: %d bikes%s, %d free docks" % (n, walk(d), s["num_bikes_available"], " (%d electric)" % s["num_ebikes_available"] if s.get("num_ebikes_available") else "", s["num_docks_available"])
    return "Bluebikes near %s, live: %s. Tell them the best one or two." % (name, "; ".join(line(*r) for r in good))


async def find(settings, now, what, near=""):
    low = " ".join(re.sub(r"[^\w\s'&.-]", " ", what.lower()).split())
    if re.search(r"\bblue ?bikes?|\b(rent|share|city|free|a|any|next|nearest)?\s*bikes?\b(?! (shop|store|repair))|\bbike docks?|\bdocks?\b", low):
        return await bikes(settings, near, bool(re.search(r"dock|return|park|give back", low)))
    spot, name = await center(settings, near)
    dish = re.search(r"\b(%s)" % FOOD, low)
    kind = next(((title, rule) for title, pattern, rule in KINDS if re.search(pattern, low)), None)
    if not kind and (dish or re.search(r"restaurant|\beat\b|dinner|lunch|\bfood\b|takeout|take.?away", low)):
        kind = ("%srestaurants" % (dish.group(1) + " " if dish else ""), '["amenity"~"^(restaurant|fast_food)$"]' + ('["cuisine"~"%s",i]' % CUISINE.get(dish.group(1), dish.group(1)) if dish else ""))
    if not kind:                                                 # a name, such as a shop
        title = re.sub(r"\b(the|a|an|nearest|closest|next|is|there|any|open|now|where|near|me|store|shop|find|to)\b", " ", re.sub(r"[^\w\s']", " ", what))
        title = " ".join(title.split())[:40]
        if len(title) < 3:
            return "Ask what they are looking for."
        kind = (title, '["name"~"%s",i]["name"]["highway"!~"."]["public_transport"!~"."]' % re.sub(r"[\s']+", ".?", title))
    found = await places(kind[1], spot, 1300) or await places(kind[1], spot, 4500)
    rows, seen = [], set()
    for x in found:
        tags, at = x.get("tags") or {}, x.get("center") or x
        title = tags.get("name") or tags.get("brand") or tags.get("operator") or ""
        if not at.get("lat") or not title and kind[0] not in ("cash machines", "restrooms", "parking"):
            continue
        street = " ".join(t for t in (tags.get("addr:housenumber", ""), tags.get("addr:street", "")) if t)
        if (title, street) in seen:
            continue
        seen.add((title, street))
        good, note = open_now(tags.get("opening_hours", ""), now)
        rows.append((meters(spot, (at["lat"], at["lon"])), title or "one without a name", street, good, note, tags.get("phone") or tags.get("contact:phone") or ""))
    rows.sort(key=lambda r: r[0])
    if not rows:
        return "The map shows no %s near %s. Tell them, and offer to look near another station." % (kind[0], name)
    pick = [r for r in rows if r[3]][:3] if re.search(r"\bopen\b|\bnow\b", low) and any(r[3] for r in rows) else rows[:3]
    if not any(r[3] for r in pick) and any(r[3] for r in rows):
        pick = pick[:2] + [next(r for r in rows if r[3])]
    line = lambda r: "%s%s, %d minutes on foot, %s" % (r[1], " at " + r[2] if r[2] else "", walk(r[0]), r[4])
    feast = next((h for h in FREE_DAYS if words.HOLIDAYS[h](now.year) == now.date()), "")
    return "%s near %s: %s. Tell them the best one or two, with the minutes. %sThe hours are from OpenStreetMap: if it matters, they should call first%s." % (
        kind[0][0].upper() + kind[0][1:], name, "; ".join(line(r) for r in pick), "Today is %s, so many places close early or stay closed. " % feast if feast else "", " (%s)" % re.sub(r"^\+1[ -]?", "", pick[0][5]) if pick[0][5] and len(pick) == 1 else "")
