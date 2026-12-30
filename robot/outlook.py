"""outlook.py - the weather the way people need it: official warnings, when it gets wet, what to wear, the best time to go out.

  await warnings(place, now)      the National Weather Service's warnings for a place in the US, worst first
  wet(data)                       "Rain starts around 5:45 PM and lasts until about 9 PM."
  clothes(data) / outside(data)   from web.forecast(place)
  await special(place, when, now) the answer to a special question (rain, wear, outside, sun, air, storm), or ""

What leaves the house: the rough position of the town (about a kilometer), to the National Weather Service (api.weather.gov) and
to Open-Meteo. No names, no account.
"""
import datetime as dt
import re

import web

WORST = {"Extreme": 0, "Severe": 1, "Moderate": 2, "Minor": 3}
KINDS = {"Warning": 0, "Emergency": 0, "Watch": 1, "Advisory": 2}
QUARTER, HOUR = dt.timedelta(minutes=15), dt.timedelta(hours=1)
ICY = (56, 57, 66, 67)                                      # freezing drizzle and freezing rain


def clock(t):
    """5 PM, 5:45 PM, noon"""
    text = t.strftime("%I:%M %p").lstrip("0").replace(":00 ", " ")
    return {"12 PM": "noon", "12 AM": "midnight"}.get(text, text)


def day(t, now):
    """'', 'tomorrow', 'Friday'"""
    days = (t.date() - now.date()).days
    return "" if days == 0 else "tomorrow" if days == 1 else t.strftime("%A")


def moment(t, now, word=""):
    """'tomorrow 7 AM', with a word in between: 'tomorrow around 7 AM'"""
    return " ".join(p for p in (day(t, now), word, clock(t)) if p)


# ---------------------------------------------------------------- official warnings
def _part(text, name):
    m = re.search(r"\* %s\.\.\.(.*?)(?=\n\s*\n?\* |\Z)" % name, text or "", re.S)
    return _plain(m.group(1)) if m else ""


def _plain(text):
    text = re.sub(r"\([^)]*\)", "", " ".join(str(text or "").split()))
    for a, b in ((r"\bmph\b", "miles an hour"), (r"\bmiles an hour with gusts up to (\d+) miles an hour", r"with gusts up to \1 miles an hour"), (r"\s+([,.])", r"\1"), (r"\s{2,}", " ")):
        text = re.sub(a, b, text)
    return text.strip()


async def warnings(place, now, hours=48):
    """What the National Weather Service warns about there, worst first: from now on, or beginning in the next hours. "to" is None when nobody knows the end yet (rivers)."""
    if place.get("country") != "US":
        return []
    data = await web.get_json("https://api.weather.gov/alerts/active", {"point": "%s,%s" % (place["lat"], place["lon"])}, keep=240, seconds=5, old_ok=900)              # "no warnings" from hours ago would be a lie
    time, out = lambda t: dt.datetime.fromisoformat(t).astimezone(now.tzinfo) if t else None, {}
    for x in data.get("features") or []:
        a = x.get("properties") or {}
        text = a.get("description") or ""
        begin, end, valid = time(a.get("onset") or a.get("effective")), time(a.get("ends")), time(a.get("expires"))
        if not end and begin and valid and valid > begin and "further notice" not in " ".join(text.lower().split()):
            end = valid                                     # a short notice has no end of its own: it holds as long as its message
        if a.get("status") != "Actual" or a.get("messageType") == "Cancel" or a.get("urgency") == "Past" or a.get("certainty") == "Unlikely" or not begin or not (end or valid) or (end or valid) <= now or begin - now > dt.timedelta(hours=hours):
            continue
        w = {"event": a.get("event") or "Weather warning", "from": begin, "to": end, "severity": a.get("severity") or "", "urgency": a.get("urgency") or "",
             "what": re.sub(r"\s*(is|are|continues? to be|remains?)? (expected|possible)\.?$", "", _part(text, "WHAT")).rstrip(".") or web.clip(_plain(text), 160), "impact": _part(text, "IMPACTS?"), "do": _plain(a.get("instruction"))}
        old = out.get(w["event"])
        if old:                                             # the same warning for a second stretch of time
            old["from"], old["to"] = min(old["from"], begin), max(old["to"], end) if old["to"] and end else None
        else:
            out[w["event"]] = w
    return sorted(out.values(), key=lambda w: (WORST.get(w["severity"], 4), KINDS.get(w["event"].split()[-1], 3), w["from"]))


def span(w, now):
    if not w["to"]:
        return ("until further notice" if w["from"] <= now else "%s from %s until further notice" % (day(w["from"], now), clock(w["from"]))).strip()
    if w["from"] <= now:
        return "until " + moment(w["to"], now)
    same = w["from"].date() == w["to"].date()
    return ("%s from %s %s %s" % (day(w["from"], now), clock(w["from"]), "to" if same else "until", clock(w["to"]) if same else moment(w["to"], now))).strip()


def one(w, now, size=130):
    """'High Wind Warning tomorrow from 10 AM to 10 PM: east winds 25 to 35, with gusts up to 60 miles an hour.'"""
    what = web.clip(w["what"], size).rstrip(".")
    return "%s %s%s." % (w["event"], span(w, now), ": " + what[0].lower() + what[1:] if what else "")


def told(found, now, count=3, size=130):
    """Several warnings in a row; the details only for the worst one, and for the second when there are just two."""
    return " ".join(one(w, now, size if i == 0 else 80) if i == 0 or len(found) == 2 else "%s %s." % (w["event"], span(w, now)) for i, w in enumerate(found[:count]))


# ---------------------------------------------------------------- rain and snow
def _times(rows):
    return [dt.datetime.fromisoformat(t) for t in rows]


def here(data):
    return dt.datetime.fromisoformat(data["current"]["time"])


def spells(data, hours=30):
    """When it is wet from now on: [[begin, end, "rain", "snow" or "freezing rain", on and off?]]. By the quarter of an hour for six hours, then by the hour."""
    now, inch, slots = here(data), data["us"], []
    near = data.get("minutely_15") or {"time": []}
    for t, p, s in zip(_times(near["time"]), near.get("precipitation") or [], near.get("snowfall") or []):
        if (p or 0) >= (0.004 if inch else 0.1):            # every number is the sum of the quarter of an hour before
            slots.append((t - QUARTER, t, "snow" if s else "rain"))
    edge = max(_times(near["time"]), default=now)
    h = data["hourly"]
    for t, p, s, chance, code in zip(_times(h["time"]), h["precipitation"], h["snowfall"], h["precipitation_probability"], h["weather_code"]):
        if t - HOUR >= edge and t - now <= dt.timedelta(hours=hours) and (p or 0) >= (0.01 if inch else 0.25) and (chance is None or chance >= 45):
            slots.append((t - HOUR, t, "freezing rain" if code in ICY else "snow" if s else "rain"))
    out = []
    for begin, end, kind in slots:
        if end <= now:
            continue
        if out and begin - out[-1][1] <= (HOUR if begin < edge else 3 * HOUR):      # far ahead nobody needs every little break
            out[-1][3] = out[-1][3] or begin - out[-1][1] > HOUR
            out[-1][1] = end
            out[-1][2].append(kind)
        else:
            out.append([begin, end, [kind], False])
    name = lambda kinds: "freezing rain" if "freezing rain" in kinds else "snow" if kinds.count("snow") > 0.7 * len(kinds) else "rain and snow" if kinds.count("snow") > 0.25 * len(kinds) else "rain"
    return [[b, e, name(k), breaks] for b, e, k, breaks in out]


def wet(data):
    """One or two sentences: does it rain or snow, when does it start, when does it stop."""
    now, found = here(data), spells(data)
    if not found:
        return "No rain or snow in the next 30 hours."
    begin, end, kind, breaks = found[0]
    far, breaks = end - now > dt.timedelta(hours=26), ", on and off," if breaks else ""
    if begin <= now + dt.timedelta(minutes=5):
        text = "There is %s now, and it goes on for more than a day." % kind if far else "There is %s now; it goes on%s until %s." % (kind, breaks, moment(end, now, "about"))
    else:
        text = "%s starts %s%s." % (kind.capitalize(), moment(begin, now, "around"), " and goes on for at least %d hours" % ((end - begin).total_seconds() // 3600) if far else " and lasts%s until %s" % (breaks, "about " + clock(end) if end.date() == begin.date() else moment(end, now, "about")))
    if len(found) > 1:
        text += " More %s from %s." % (found[1][2], moment(found[1][0], now, "about"))
    return text


# ---------------------------------------------------------------- what to wear, when to go
def hours(data, begin, end):
    h = data["hourly"]
    return [dict(zip([k for k in h if k != "time"], v), at=t) for t, *v in zip(_times(h["time"]), *[h[k] for k in h if k != "time"]) if begin <= t < end]


def _warm(data, value):
    """Everything is judged in Fahrenheit."""
    return value if data["us"] else value * 9 / 5 + 32


def clothes(data, tomorrow=False):
    """What to put on for the next ten hours, or for tomorrow between 7 and 21."""
    now = here(data)
    begin = dt.datetime.combine(now.date() + dt.timedelta(days=1), dt.time(7)) if tomorrow else now.replace(minute=0)
    rows = hours(data, begin, begin + dt.timedelta(hours=14 if tomorrow else 10))
    feels = [_warm(data, r["apparent_temperature"]) for r in rows]
    low, high = min(feels), max(feels)
    gust = max(r["wind_gusts_10m"] or 0 for r in rows) * (1 if data["us"] else 0.62)
    rain = [s for s in spells(data, 38) if s[0] < rows[-1]["at"] + HOUR and s[1] > begin]
    wear = ("your warmest coat, hat, gloves and a scarf, and cover your face" if low <= 10 else "a winter coat, hat and gloves" if low <= 28 else "a winter coat and a hat" if low <= 39 else "a warm jacket" if low <= 51
            else "a light jacket or a sweater" if low <= 63 else "long sleeves for the evening" if low <= 69 and high < 80 else "a T-shirt")
    if high - low >= 22 and low > 28:
        wear += ", in layers, it gets much warmer"
    more = []
    if any(s[2] != "snow" for s in rain):
        more.append("a rain jacket with a hood, because an umbrella would break in this wind" if gust >= 32 else "an umbrella")
    if any("snow" in s[2] for s in rain):
        more.append("boots")
    if any("freezing" in s[2] for s in rain) or rain and low <= 30 and any("snow" not in s[2] for s in rain):
        more.append("shoes with grip, it can be icy")
    if max(r["uv_index"] or 0 for r in rows) >= 6:
        more.append("sunscreen")
    return "It feels like %d%s. Wear %s%s." % (round(low if data["us"] else (low - 32) * 5 / 9), " to %d" % round(high if data["us"] else (high - 32) * 5 / 9) if high - low >= 6 else "", wear, ", and take " + " and ".join(more) if more else "")


def outside(data, tomorrow=False):
    """The best two hours for a walk, a run or a ride, in daylight."""
    now, chances = here(data), dict(zip(_times(data["hourly"]["time"]), data["hourly"]["precipitation_probability"]))
    chance = lambda r: chances.get(r["at"] + HOUR) or 0            # the number at 3 PM is about the hour before 3 PM
    for ahead in ((1,) if tomorrow else (0, 1)):
        date = now.date() + dt.timedelta(days=ahead)
        rows = [r for r in hours(data, max(now.replace(minute=0), dt.datetime.combine(date, dt.time(7))), dt.datetime.combine(date, dt.time(21))) if r["is_day"]]
        wind = lambda r: (r["wind_gusts_10m"] or 0) * (1 if data["us"] else 0.62)
        bad = lambda r: abs(_warm(data, r["apparent_temperature"]) - 66) * (1 if _warm(data, r["apparent_temperature"]) < 66 else 1.6) + chance(r) * 0.6 + max(0, wind(r) - 12) * 0.9
        pairs = [(bad(a) + bad(b), a, b) for a, b in zip(rows, rows[1:])]
        if not pairs:
            continue
        _, a, b = min(pairs, key=lambda x: x[0])
        rain = max(chance(a), chance(b))
        text = "The best time %s is %s to %s: feels like %d, %s, %s." % ("today" if ahead == 0 else "tomorrow", clock(a["at"]), clock(b["at"] + HOUR), round(a["apparent_temperature"]),
                                                                          "dry" if rain < 25 else "%d percent chance of rain or snow" % rain, "hardly any wind" if wind(a) < 14 else "gusts of %d miles an hour" % round(wind(a)))
        return text + (" Honestly, no good day for it." if min(pairs, key=lambda x: x[0])[0] > 130 else "")
    return ""


async def air(place):
    data = (await web.get_json("https://air-quality-api.open-meteo.com/v1/air-quality", {"latitude": place["lat"], "longitude": place["lon"], "current": "us_aqi,uv_index", "timezone": place["zone"]}, keep=1800, old_ok=10800))["current"]
    n = data.get("us_aqi")
    if n is None:
        raise web.Trouble("Nobody measures the air there right now.")
    grade = "good" if n <= 50 else "okay" if n <= 100 else "bad for people with asthma or a weak heart" if n <= 150 else "unhealthy, better stay inside" if n <= 200 else "very unhealthy, stay inside"
    return "The air quality index in %s is %d, that is %s. The UV index is %d." % (place["name"], n, grade, round(data.get("uv_index") or 0))


def sun(data):
    now, d = here(data), data["daily"]
    rise, down = [dt.datetime.fromisoformat(t) for t in d["sunrise"][:2]], [dt.datetime.fromisoformat(t) for t in d["sunset"][:2]]
    if now < down[0]:
        left = down[0] - max(now, rise[0])
        return "%sSunset is at %s, dark about half an hour later. %d hours and %d minutes of daylight left. Sunrise tomorrow is at %s." % ("Sunrise is at %s. " % clock(rise[0]) if now < rise[0] else "", clock(down[0]), left.seconds // 3600, left.seconds % 3600 // 60, clock(rise[1]))
    return "The sun set at %s. Sunrise tomorrow is at %s, sunset at %s." % (clock(down[0]), clock(rise[1]), clock(down[1]))


# ---------------------------------------------------------------- special questions
async def special(place, when, now):
    """The answer to a question that needs more than the forecast, or '' when it is a plain one."""
    low = when.lower()
    if re.search(r"\b(warn|storm|alert|emergenc|hurricane|blizzard|nor.?easter|tornado|flood)", low):
        found = await warnings(place, now, 96)
        if place.get("country") != "US":
            return "You only get official warnings for places in the United States. Look at the plain forecast instead."
        if not found:
            return "There are no official weather warnings for %s." % place["name"]
        first = found[0]
        return "Official warnings for %s: %s%s%s" % (place["name"], told(found, now, 4, 170), " Expect this: " + web.clip(first["impact"], 200) if first["impact"] else "", " Advice: " + web.clip(first["do"], 160) if first["do"] else "")
    tomorrow = "tomorrow" in low
    if re.search(r"\b(rain|raining|wet|umbrella|snow|snowing|dry|drizzl\w*)\b", low):
        return "%s: %s" % (place["name"], wet(await web.forecast(place)))
    if re.search(r"\b(wear|clothes|clothing|coat|jacket|dress|outfit|shoes)\b", low):
        return "%s%s: %s" % (place["name"], " tomorrow" if tomorrow else "", clothes(await web.forecast(place), tomorrow))
    if re.search(r"\b(outside|outdoors?|walk|run|running|jog|bike|ride|hike|picnic|best time|dog)\b", low):
        return "%s: %s" % (place["name"], outside(await web.forecast(place), tomorrow))
    if re.search(r"\b(sun|sunset|sunrise|dark|daylight|dusk|dawn)\b", low):
        return "%s: %s" % (place["name"], sun(await web.forecast(place)))
    if re.search(r"\b(air|smog|smoke|smoky|pollution|pollen|aqi|uv)\b", low):
        return await air(place)
    return ""
