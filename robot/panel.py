"""panel.py - what Boop's own screen gets to know. One small message for each subject, only when something changed.

The screen program (boop/) runs on a tiny computer, so the brain does the thinking and sends plain facts: {"t": "sky", "now": 41, ...}.
remote.py sends them to every page that said it is a "boop": today the preview in the browser, later Boop itself.
boop/src/read.cpp is the other end; whoever changes a name here has to change it there.
"""
import base64
import datetime as dt
import json
import re
from pathlib import Path

import mbta
import outlook
import spots
import web

PAGE_OF = {"morning_quote": "Words", "trains": "Trains", "weather": "Weather", "my_day": "Today", "reminders": "Today", "events": "Weekend", "music": "Music"}      # tool -> screen
CALM = json.loads((Path(__file__).parent / "content" / "calm.json").read_text("utf-8"))
SIGNS = {"Red": "RL", "Orange": "OL", "Blue": "BL", "Mattapan": "M", **{route: "SL" + name.upper() for name, route in mbta.SILVER.items()}}


def clip(text, size):
    """A text that fits into the fixed space on the other side (bytes, not letters), cut at a word."""
    text = re.sub(r"[ \t\r\n]+", " ", str(text or "")).strip()       # not split(): that would also break up "4 min", which a no-break space holds together
    if len(text.encode()) < size:
        return text
    short = text.encode()[:size - 4].decode("utf-8", "ignore")
    return (short.rsplit(" ", 1)[0] if " " in short[8:] else short).rstrip(" ,.;:-") + "…"


# ---------------------------------------------------------------- the weather
def wet(data):
    """In a few words: Rain until about 8 PM. Snow tomorrow from 3 to 6 AM. Or how the day goes on when it stays dry. -> (long, short)"""
    now, hour, daily = outlook.here(data), outlook.clock, data["daily"]
    soon = [s for s in outlook.spells(data, 44) if s[0] - now < dt.timedelta(hours=18)]           # looks further ahead, so that the end is a real end
    if soon:
        begin, end, kind, breaks = soon[0]
        short, kind = kind.capitalize(), ("on and off " + kind if breaks else kind).capitalize()
        name = lambda t, since: outlook.day(t, since) + " " if t.date() != since.date() and t.hour > 8 else ""      # everybody knows which 3 AM is meant
        endless = end - now > dt.timedelta(hours=40)
        night = not endless and 0 < end.hour <= 8 and end.date() > max(begin, now).date() and end - max(begin, now) > dt.timedelta(hours=12)      # "from 6 AM to 3 AM" would puzzle everybody
        if begin <= now + dt.timedelta(minutes=5):
            return ("%s all day and all night" % kind, "%s all day" % short) if endless else ("%s into the night" % kind, "%s into the night" % short) if night else ("%s until about %s%s" % (kind, name(end, now), hour(end)), "%s until %s" % (short, name(end, now).strip() or hour(end)))
        day, a, b = outlook.day(begin, now), hour(begin), name(end, begin) + hour(end)
        a_ = a[:-3] if a[-3:] == b[-3:] and a[-1] == "M" and end.date() == begin.date() else a
        return "%s %sfrom %s%s" % (kind, day + " " if day else "", a if endless or night else a_, "" if endless else " into the night" if night else " to " + b), "%s from %s" % (short, a)
    look = web.SKY.get(data["current"]["weather_code"], "dry").capitalize()
    if now.hour < 15:
        high = round(daily["temperature_2m_max"][0])
        return "Dry today, up to %d°" % high, "%s, high %d°" % (look, high)
    low = round(daily["temperature_2m_min"][1] if len(daily["temperature_2m_min"]) > 1 else daily["temperature_2m_min"][0])
    return "Dry tonight, down to %d°" % low, "%s, low %d°" % (look, low)


def sky(data, place):
    c, now, daily = data["current"], outlook.here(data), data["daily"]
    feels, temp = round(c["apparent_temperature"]), round(c["temperature_2m"])
    soon = [s for s in outlook.spells(data, 12) if outlook.here(data) + dt.timedelta(hours=12) > s[0]]
    rows, zone = [], dt.timezone(dt.timedelta(seconds=data.get("utc_offset_seconds", 0)))
    for i, t in enumerate(data["hourly"]["time"]):
        t, h = dt.datetime.fromisoformat(t), data["hourly"]
        if t > now and len(rows) < 6 and (not rows or (t - last).total_seconds() >= 7200):
            last = t
            rows.append({"at": int(t.replace(tzinfo=zone).timestamp()), "temp": round(h["temperature_2m"][i]), "rain": h["precipitation_probability"][i] or 0,
                         "code": h["weather_code"][i], "night": 0 if h["is_day"][i] else 1})
    freezing, (say, brief) = feels <= (32 if data["us"] else 0), wet(data)
    return {"t": "sky", "now": temp, "high": round(daily["temperature_2m_max"][0]), "low": round(daily["temperature_2m_min"][0]), "code": c["weather_code"],
            "night": 0 if c.get("is_day", 1) else 1, "text": clip(web.SKY.get(c["weather_code"], "mixed"), 28), "place": clip(place["name"], 24), "rain": daily["precipitation_probability_max"][0] or 0,
            "more": "feels like %d°" % feels if abs(feels - temp) >= 4 else "wind %d %s" % (round(c["wind_speed_10m"]), "mph" if data["us"] else "km/h"),
            "say": clip(say, 72), "brief": clip(brief, 30), "take": "coat" if any("snow" in s[2] for s in soon) or not soon and freezing else "umbrella" if soon else "", "rows": rows}


# ---------------------------------------------------------------- trains
def sign(route):
    """What stands on the round sign of a line: E, RL, OL, 39"""
    return SIGNS.get(route) or route.replace("Green-", "")[:5]


def trains(board, settings, now):
    """One row for each direction, at the stop where they can catch a train first."""
    rows = []
    for r in board:
        stops = []
        for s in r["stops"]:
            at = [t for t in s["at"] if t - s["walk"] * 60 > now - 20]
            if at:
                stops.append((at[0] - s["walk"] * 60, s, at))
        if stops:
            _, s, at = min(stops, key=lambda x: x[0])
            rows.append({"tag": sign(r["route"]), "ink": int(r["color"].lstrip("#"), 16), "to": clip(r["to"], 26), "stop": clip(s["name"], 24), "walk": s["walk"] or -1, "at": [int(t) for t in at[:4]]})
    return {"t": "trains", "rows": rows[:6], "none": "" if rows else "Tell me your stops, and your trains show up here." if not settings.get("stops") else "No trains right now."}


# ---------------------------------------------------------------- the day, timers, lists
def plans(powers, clock, now):
    """Appointments, reminders, alarms and chores until tomorrow night, in one row."""
    rows, last = [], (now + dt.timedelta(days=2)).replace(hour=0, minute=0, second=0, microsecond=0)
    for begin, end, whole, title, place in powers.agenda.events:
        if end > now and begin < last:
            rows.append({"at": int(begin.timestamp()), "what": clip(title, 56), "kind": "e", "all": int(bool(whole))})
    for i in clock.waiting():
        if i["kind"] in ("reminder", "alarm") and clock.when(i) < last:
            rows.append({"at": int(clock.when(i).timestamp()), "what": clip(i["what"], 56) if i["what"] not in ("alarm", "reminder") else i["what"].capitalize(), "kind": i["kind"][0], "all": 0})
    evening = now.replace(hour=20, minute=0, second=0, microsecond=0)
    rows += [{"at": int(evening.timestamp()), "what": clip(text[:1].upper() + text[1:], 56), "kind": "c", "all": 1} for _, text in powers.logbook_.due(now)[:2]]
    return {"t": "plans", "rows": sorted(rows, key=lambda r: (r["at"], r["what"]))[:7]}


def calm(now):
    """A few words for a screen on which nothing waits: other ones every hour, and every third hour the owner's own."""
    third, hour = divmod(now.toordinal() * 24 + now.hour, 3)
    return CALM[(third * 2 + hour) % len(CALM)] if hour else "Be here now."


def timers(clock, now):
    rows = [{"id": str(i["id"])[:13], "what": clip(i["what"].capitalize(), 30), "at": int(clock.when(i).timestamp()), "made": int(dt.datetime.fromisoformat(i["made"]).timestamp()), "kind": i["kind"]}
            for i in clock.waiting() if i["kind"] in ("timer", "alarm")]
    return {"t": "timers", "rows": rows[:5], "calm": calm(now)}


def ring(clock):
    for r in clock.ringing.values():
        if r["item"]["kind"] in ("timer", "alarm", "reminder") and not r["heard"].is_set():      # storms come as a notice, not as an alarm clock
            what = r["item"]["what"]
            return {"t": "ring", "id": str(r["item"]["id"])[:13], "what": "" if what in ("alarm", "timer", "reminder") else clip(what[:1].upper() + what[1:], 72), "kind": r["item"]["kind"]}
    return {"t": "ring", "id": ""}


SHOWS = (("fireworks", r"firework|first night"), ("karaoke", r"karaoke"), ("quiz", r"trivia|quiz|\bbingo|game ?night|board ?game"), ("sports", r"skat|\bice\b.*\brink|hockey|curling|\b5k\b"), ("comedy", r"comed|stand.?up|improv"),
         ("drinks", r"crawl|\bbeer|brew|\bwine|cocktail|happy hour|\bcider|whisk"), ("market", r"market|\bfair\b|\bflea|bazaar|festival|\bfest\b"), ("movie", r"\bmovie|\bfilm|screening"), ("theater", r"musical\b|theat|burlesque|cabaret"))
SHOW_OF = {"clubbing": "party", "music": "music", "comedy": "comedy", "markets": "market", "food": "drinks", "film": "movie", "theater": "theater", "art": "art", "sports": "sports", "outdoors": "sports", "gaming": "quiz", "fireworks": "fireworks"}


def show_of(kind, title):
    """Which poster Boop plays for an event."""
    found = next((name for name, words in SHOWS if re.search(words, title.lower())), "")
    return found if found and not (kind == "music" and found in ("drinks", "market")) else SHOW_OF.get(kind, "party")


def title_of(f, now):
    """This weekend. Tonight. Comedy next weekend. New Year's Eve."""
    first, last, today = f["first"], f["last"], now.date()
    friday = today + dt.timedelta(days=(4 - today.weekday()) % 7)
    when = ("Tonight" if now.hour >= 15 or f["hour"] >= 17 else "Today") if first == last == today else "New Year's Eve" if first == last and (first.month, first.day) == (12, 31) else first.strftime("%A") if first == last else \
        ("This weekend" if last <= friday + dt.timedelta(days=2) else "Next weekend") if last.weekday() == 6 and (last - first).days < 3 else "Coming up"
    what = f["style"] or (f["names"][0] if len(f["names"]) == 1 else "")
    return "%s %s" % (what[:1].upper() + what[1:], when if when[:3] in ("New", first.strftime("%A")[:3]) else when.lower()) if what else when


def address_of(r):
    """The street and the house number, without what everybody knows."""
    street = re.sub(r",? *(MA\b|Massachusetts\b(?! Ave)).*$", "", str(r.get("address") or ""))
    parts = [p.strip() for p in street.split(",") if p.strip() and p.strip().lower() != str(r.get("venue") or "").lower()]
    return ", ".join(p for p in parts[:2] if p.lower() != "boston")


def link_of(r):
    """What the code on the screen says -> (link, 1 when it is a map). A long link makes a code with dots that are too small for a phone."""
    link = re.sub(r"[?&](utm_\w+|fbclid|gclid|ref|aff)=[^&]*", "", str(r.get("link") or "")).rstrip("?&")
    return (link, 0) if link and len(link) <= 106 else (spots.map_link(r.get("venue"), address_of(r)), 1)


def tip(p):
    """The must-try restaurant, cut to the space it has on the screen."""
    return {k: clip(p.get(k), n) for k, n in (("name", 48), ("area", 28), ("food", 28), ("dish", 16), ("price", 8), ("order", 90), ("when", 40), ("way", 48), ("link", 124))} if p else {}


def out(outings, f, now, spot=None, going=()):
    """What is going on in town, a list of ideas. Without a known age limit it says so: they are young, and nobody likes to stand at the door."""
    if not f:
        return {"t": "out", "title": "This weekend", "rows": [], "spot": tip(spot)}
    rows = []
    for r in outings.posters(f, now):
        if r["start"] < now - dt.timedelta(hours=1) and not r["big"]:
            continue
        link, is_map = link_of(r)
        place = ", ".join(p for p in (r["venue"], r["spot"] if r["spot"].lower() not in r["venue"].lower() else "") if p)
        rows.append({"title": clip(r["title"], 72), "at": int(r["start"].timestamp()), "place": clip(place, 40), "address": clip(address_of(r), 56), "price": clip(r["price"], 16), "ages": clip(r["ages"] or "age limit?", 12), "kind": show_of(r["kind"], r["raw"]),
                     "way": clip(r.get("way") or "", 48), "link": link, "map": is_map, "going": int(clip(r["title"], 72) in going)})
    return {"t": "out", "title": clip(title_of(f, now), 48), "rows": rows[:12], "spot": tip(spot)}


def music(room, spotify, now):
    """What is on, and what else there is to choose from. For a song that plays, "began" is all the screen needs to move the bar by itself."""
    on = room.on() or {"kind": "", "name": "", "by": ""}
    calm = [(n, n.capitalize()) for n in (("rain", "ocean", "fireplace", "night", "birds", "train") if spotify.hint() else ("rain", "fireplace"))]
    picks = ([] if spotify.hint() else spotify.picks(now, 4)) + calm
    return {"t": "music", "kind": on["kind"][:1], "name": clip(on["name"].capitalize() if on["kind"] == "calm" else on["name"], 72), "by": clip(on["by"], 48), "playing": int(on.get("playing", False)), "began": on.get("began", 0), "at": on.get("at", 0),
            "length": on.get("length", 0), "cover": on.get("cover", ""), "volume": round(room.volume * 100), "hint": clip(spotify.hint(), 110), "picks": [{"say": clip(w, 32), "name": clip(n, 20), "calm": int((w, n) in calm)} for w, n in picks]}


def cover(spotify):
    """The picture of the album: 96 x 96 points, two bytes each. It goes out once for every song."""
    c = spotify.picture
    return {"t": "cover", "id": c["id"] if c else "", "px": base64.b64encode(c["small"]).decode() if c else ""}


def words(morning, now):
    """The words of this day and its goal, how many goals were lived so far (each one is a star), and how the moon stood that night: 0 is new, 180 full."""
    m = morning.page()
    if not m:
        return {"t": "words", "id": ""}
    begin = dt.datetime.combine(dt.date.fromisoformat(m["day"]), dt.time(4), now.tzinfo)
    return {"t": "words", "id": m["id"], "say": clip(m["say"], 240), "by": clip(m["by"] if m["by"] != "The Bible" else m["from"], 40), "note": clip(m["note"] or m["from"], 52), "why": clip(m["why"][:1].upper() + m["why"][1:], 48), "goal": clip(m["goal"], 128), "good": m["for"],
            "done": int(m["done"]), "stars": m["stars"], "day": int(begin.timestamp()), "seen": int(m["told"] or m["seen"]), "moon": round(web.moon_angle(begin)) % 360}


def mail(box):
    """The first message that nobody has heard yet. The screen shows only for whom it is until somebody taps it."""
    for m in box:
        if not m.get("delivered"):
            return {"t": "mail", "id": m["at"], "to": clip(m["to"], 20), "from": clip(m["from"], 20), "text": clip(m["text"], 800)}
    return {"t": "mail", "id": ""}


def everything(remote):
    """All subjects as they are now."""
    r, now = remote, remote.store.now()
    found = [{"t": "hello", "zone": int(now.utcoffset().total_seconds())},
             trains(r.trains, r.powers.settings, now.timestamp()), plans(r.powers, r.clock, now), timers(r.clock, now), r.weekend(now),
             music(r.room, r.powers.spotify, now), cover(r.powers.spotify),
             {"t": "notices", "rows": [{"kind": a["kind"], "title": clip(a["title"], 34), "text": clip(a["text"], 150), "bad": int(bool(a["bad"]))} for a in sorted(r.alerts, key=lambda a: not a["bad"])[:4]]},
             words(r.powers.morning, now), mail(r.store.doc("messages", [])), ring(r.clock), r.powers.eyes.rules()]
    return found + ([r.view] if r.view else [])


# ---------------------------------------------------------------- how it feels
WORDS = [("laughing", r"\b(ha(ha)+|hehe|lol|funny|joke)\b"), ("loving", r"\b(love you|i love|sweetheart|proud of you|hug)\b"), ("sad", r"\b(sorry|sadly|unfortunately|oh no|miss you)\b"),
         ("surprised", r"\b(wow|whoa|really\?|no way)\b"), ("embarrassed", r"\b(oops|my mistake|i can't|i could not)\b"), ("happy", r"\b(yay|great|awesome|perfect|good morning|welcome|congrat\w*|enjoy|have fun|done)\b|!")]


def feeling(text):
    """The AI tells Boop how it feels, but the cable does not tell us. So the preview guesses from the words."""
    low = text.lower()
    return next((name for name, words in WORDS if re.search(words, low)), "neutral")


def asked_for(given, rows):
    """Which of the trains on the screen the question was about: its direction, or ''."""
    toward, line, station = (str((given or {}).get(k) or "").lower() for k in ("toward", "line", "station"))
    letter = re.search(r"\bgreen\b.*?\b([b-e])\b|^([b-e])$", line)
    alike = lambda a, b: not a or a in b.lower() or b.lower() in a

    def on(tag):
        if letter:
            return tag.lower() in letter.groups()
        color = next((c for c in ("red", "orange", "blue", "green", "mattapan") if c in line), "")
        return tag in "BCDE" if color == "green" else tag == SIGNS[color.capitalize()] if color else not line or tag.lower() in re.findall(r"\w+", line)

    return next((r["to"] for r in rows if (toward or line or station) and alike(toward, r["to"]) and alike(station, r["stop"]) and on(r["tag"])), "")


def page_for(tool, given, spot=""):
    """Which screen belongs to the answer of a tool; '' for none. spot is the restaurant on the screen: who asks for it by its name wants to see it."""
    given = {k: str(v or "").lower() for k, v in (given or {}).items()}
    if tool == "remind":
        return "Timers" if given.get("kind") == "timer" or re.match(r"\s*(in )?\d+ ?(s|sec|second|m|min|minute)", given.get("when", "")) else "Today"
    if tool == "events" and (spots.ASKED.search(given.get("what", "")) or spot and spot.lower() in given.get("what", "")):
        return "Food"
    return PAGE_OF.get(tool, "")
