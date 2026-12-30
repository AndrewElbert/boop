"""web.py - free outside information for the robot: weather, news, facts, scores, the sky, money.

What leaves the house: only the question itself (a town, a topic, a team). No names, no account, no key.
Every function returns short text that is easy to say out loud, or raises Trouble with a sentence the robot can say.
"""
import asyncio
import contextvars
import datetime as dt
import difflib
import gzip
import html
import http.client
import io
import json
import math
import random
import re
import select
import socket
import ssl
import string
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache, partial
from zoneinfo import ZoneInfo

AGENT = "home-robot/1.0"
IDLE, MOST = 55, 4_000_000                                # seconds that a quiet line stays open (the MBTA hangs up after 60, Open-Meteo after 75); bytes of one answer
PATIENCE = 1.5                                            # seconds. Then an older answer has to do, where one is allowed
EARLY = contextvars.ContextVar("early", default=False)    # set by whoever fetches ahead: then an answer is renewed after half of its time, so that it is still good when somebody asks
_cache, _asked = {}, {}                                   # answers and when they came; questions that are on their way
_lines, _lock = {}, threading.Lock()                      # open lines that nobody uses at the moment, by house
_hands = ThreadPoolExecutor(12, "web")                    # threads of its own: slow websites must not take the few that the rest of the brain shares (they also look up where the cloud lives)


class Trouble(Exception):
    """Something the robot can say out loud."""


# ---------------------------------------------------------------- the way to a website
# A new line costs three or four trips there and back, the question itself one: 89 ms against 23 for the forecast, 109 against 26 for the trains (old and new way in turns, 2026-12-28).
# So a line stays open after its answer, and the next question to the same house takes it.
@lru_cache(1)
def _proof():
    """The certificates we trust. Reading the list takes 25 ms, so it is read once."""
    context = ssl.create_default_context()
    context.set_alpn_protocols(["http/1.1"])
    return context


def _works(at, clock, line):
    """Will this quiet line take another question? One that is dead without a word would swallow it, and only the time-out would tell."""
    quiet = time.monotonic() - at
    if quiet > IDLE or time.time() - clock - quiet > 2 or select.select([line.sock], [], [], 0)[0]:      # too old; this Mac has slept in between; they have hung up (then there is something to read: the end)
        return False
    with socket.socket(line.sock.family, socket.SOCK_DGRAM) as way:                                      # nothing is sent. It only tells from where this Mac would go there now: another address is another network
        way.connect(line.sock.getpeername())
        return way.getsockname()[0] == line.sock.getsockname()[0]


def _free(house):
    """An open line to this house that nobody uses, or None."""
    while True:
        with _lock:
            if not _lines.get(house):
                return None
            at, clock, line = _lines[house].pop()
        try:
            if _works(at, clock, line):
                return line
        except (OSError, ValueError):
            pass
        line.close()


def _put(house, line):
    """The next question may have this line. Lines that nobody has wanted for long are hung up."""
    now = time.monotonic()
    with _lock:
        _lines.setdefault(house, []).append((now, time.time(), line))
        old = [(kept, x) for kept in _lines.values() for x in kept if now - x[0] > IDLE]
        for kept, x in old:
            kept.remove(x)
    for _, x in old:
        x[2].close()


def _ask(url, seconds, data, head):
    """One question to one house -> (status, headers, what came)"""
    u = urllib.parse.urlsplit(url)
    if u.scheme not in ("http", "https") or not u.hostname:
        raise OSError("not a website")
    house = u.scheme, u.hostname, u.port
    for line in (_free(house), None):                     # they may hang up in the very moment when we ask: then once more, on a new line
        new = line is None
        if new:
            if u.scheme in urllib.request.getproxies() and not urllib.request.proxy_bypass(u.hostname):  # this Mac goes out through a proxy: Python's own way knows how, with a new line every time
                with urllib.request.urlopen(urllib.request.Request(url, data, head), timeout=seconds) as answer:
                    return answer.status, answer.headers, answer.read(MOST)
            line = http.client.HTTPSConnection(u.hostname, u.port, timeout=seconds, context=_proof()) if u.scheme == "https" else http.client.HTTPConnection(u.hostname, u.port, timeout=seconds)
        else:
            line.sock.settimeout(seconds)
        try:
            line.request("GET" if data is None else "POST", (u.path or "/") + ("?" + u.query if u.query else ""), data, head)
            answer = line.getresponse()
            break
        except Exception as e:
            line.close()
            if new or not isinstance(e, (ConnectionError, http.client.BadStatusLine, ssl.SSLError)):
                raise
    try:
        raw = answer.read(MOST)
        if answer.length and len(raw) < MOST:
            raise OSError("the answer broke off")         # half an answer must never be kept as a whole one
    finally:
        _put(house, line) if answer.isclosed() and line.sock else line.close()
    return answer.status, answer.headers, raw


def _get(url, seconds, body=None):
    """The whole question, in a thread."""
    data, head = None, {"User-Agent": AGENT, "Accept": "*/*", "Accept-Encoding": "gzip"}               # packed, most answers are a fifth of the size
    if body is not None:
        data, head["Accept"], head["Content-Type"] = json.dumps(body).encode(), "application/json, text/event-stream", "application/json"
    for _ in range(8):
        status, told, raw = _ask(url, seconds, data, head)
        if status < 300:
            return gzip.GzipFile(fileobj=io.BytesIO(raw)).read(MOST) if told.get("Content-Encoding", "").lower() == "gzip" else raw
        if status not in (301, 302, 303, 307, 308) or not told.get("Location"):
            raise urllib.error.HTTPError(url, status, "", told, None)
        url = urllib.parse.urljoin(url, urllib.parse.quote(told["Location"], string.punctuation, "iso-8859-1"))           # they live somewhere else now
        data = data if status > 303 else None
    raise OSError("sent from door to door")


def _note(key, job):
    """The answer is here. It is kept, also when nobody waits for it any more."""
    _asked.pop(key, None)
    if job.cancelled() or job.exception():
        return
    if len(_cache) > 200:
        for k in sorted(_cache, key=lambda k: _cache[k][0])[:100]:
            del _cache[k]
    _cache[key] = (time.time(), job.result())


async def get(url, params=None, keep=600, seconds=6, old_ok=True, body=None):
    """Fetch a page. The same question within `keep` seconds is answered from memory. body: send this as JSON.
    old_ok: an older answer is better than none, and better than a long wait. True, or how many seconds old it may be."""
    if params:
        url += "?" + urllib.parse.urlencode(params)
    key = url if body is None else url + " " + json.dumps(body, sort_keys=True)
    old = _cache.get(key)
    age = time.time() - old[0] if old else math.inf
    if age < (keep / 2 if EARLY.get() else keep):
        return old[1]
    if key not in _asked:                                 # two who want to know the same at the same moment ask once
        _asked[key] = asyncio.get_running_loop().run_in_executor(_hands, _get, url, seconds, body)
        _asked[key].add_done_callback(partial(_note, key))
    usable = bool(old) and (old_ok is True or age < old_ok)
    try:
        return await asyncio.wait_for(asyncio.shield(_asked[key]), PATIENCE if usable else None)         # shield: who gives up takes the answer away from nobody, and whoever asks next finds it here
    except urllib.error.HTTPError as e:
        if usable and (e.code == 429 or e.code >= 500):
            return old[1]
        if e.code == 429:
            raise Trouble("That service is busy, we asked it too often. Try again in a minute.") from None
        raise Trouble("That website said no, with error %d." % e.code) from None
    except Exception:
        if usable:
            return old[1]
        raise Trouble("I can't reach that website right now. The internet may be slow.") from None


async def get_json(url, params=None, keep=600, seconds=6, old_ok=True):
    for patience in (0.4, 0.8, 0):
        try:
            data = json.loads(await get(url, params, keep, seconds, old_ok))
        except ValueError:
            raise Trouble("That website sent something I can't read.") from None
        if not (isinstance(data, dict) and isinstance(data.get("error"), dict) and "code" in data["error"]):
            return data
        # Wikipedia and Wikidata say "too busy, try again later" with the code of a good answer. It must never be remembered as the truth
        _cache.pop(url + ("?" + urllib.parse.urlencode(params) if params else ""), None)
        if patience:
            await asyncio.sleep(patience)
    raise Trouble("That service is busy right now. Try again in a minute.")


def clip(text, limit):
    """Whole sentences, up to about this many characters."""
    text = " ".join(str(text).split())
    if len(text) <= limit:
        return text
    cut = text[:limit]
    end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
    return cut[:end + 1] if end > 60 else cut[:cut.rfind(" ")] + "..."


# ---------------------------------------------------------------- places and weather
STATES = dict(zip(
    "AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC".split(),
    ("Alabama,Alaska,Arizona,Arkansas,California,Colorado,Connecticut,Delaware,Florida,Georgia,Hawaii,Idaho,Illinois,Indiana,Iowa,Kansas,Kentucky,"
     "Louisiana,Maine,Maryland,Massachusetts,Michigan,Minnesota,Mississippi,Missouri,Montana,Nebraska,Nevada,New Hampshire,New Jersey,New Mexico,"
     "New York,North Carolina,North Dakota,Ohio,Oklahoma,Oregon,Pennsylvania,Rhode Island,South Carolina,South Dakota,Tennessee,Texas,Utah,Vermont,"
     "Virginia,Washington,West Virginia,Wisconsin,Wyoming,District of Columbia").split(",")))
SKY = {0: "clear", 1: "mostly clear", 2: "partly cloudy", 3: "cloudy", 45: "foggy", 48: "freezing fog", 51: "light drizzle", 53: "drizzle", 55: "heavy drizzle",
       56: "freezing drizzle", 57: "freezing drizzle", 61: "light rain", 63: "rain", 65: "heavy rain", 66: "freezing rain", 67: "freezing rain", 71: "light snow",
       73: "snow", 75: "heavy snow", 77: "snow grains", 80: "light showers", 81: "showers", 82: "heavy showers", 85: "snow showers", 86: "heavy snow showers",
       95: "thunderstorms", 96: "thunderstorms with hail", 99: "thunderstorms with heavy hail"}
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def _near(home, town):
    """How much more a town counts when it lies close to home. The service knows the size, not who asks: for Quincy it says Illinois first, for Salem India."""
    miles = 69 * math.hypot(town["latitude"] - home["lat"], (town["longitude"] - home["lon"]) * math.cos(math.radians(home["lat"])))
    return 100 if miles <= 40 else 10 if miles <= 100 else 1


async def find_place(said, home=None):
    """A town as people say it ("Boston", "Boston MA", "Portland, Maine") -> name, region, lat, lon, zone. others: states with a town of that name, when it is not clear which one they mean.
    home: without a state, the one next door counts more than a bigger one far away. Berlin stays in Germany, and Concord near Boston is not in California."""
    said = re.sub(r"\s+", " ", re.sub(r"[^\w\s,.'-]", " ", str(said))).strip(" ,.")[:80]
    if not said:
        raise Trouble("I need the name of a town.")
    parts = [p.strip(" .") for p in said.split(",") if p.strip(" .")]
    tries = [(parts[0], " ".join(parts[1:]))]
    words = parts[0].split()
    if len(parts) == 1 and len(words) > 1:
        tries.append((" ".join(words[:-1]), words[-1]))
        if len(words) > 2:
            tries.append((" ".join(words[:-2]), " ".join(words[-2:])))
    for name, region in tries:
        data = await get_json("https://geocoding-api.open-meteo.com/v1/search", {"name": name, "count": 100, "language": "en"}, keep=86400 * 30)       # with 10 the town next door is often not among them
        found = data.get("results") or []
        if region:
            want = STATES.get(region.upper().replace(".", ""), region).lower()
            found = [f for f in found if want in (str(f.get("admin1", "")).lower(), str(f.get("country", "")).lower(), str(f.get("country_code", "")).lower())
                     or (want in ("usa", "us", "united states", "america") and f.get("country_code") == "US")]
        if found:
            f, near = found[0], 1
            if home and not region:
                f = max((o for o in found if o["name"] == f["name"]), key=lambda o: ((o.get("population") or 0) * _near(home, o), o is f))
                near = _near(home, f)
                f = f if near > 1 else found[0]
            others = [] if region or near == 100 else list(dict.fromkeys(o["admin1"] for o in found if o["name"] == f["name"] and o.get("admin1") and o["admin1"] != f.get("admin1") and o.get("country_code") == f.get("country_code")
                                                          and (o.get("population") or 0) > max(5000, (f.get("population") or 0) / 60)))
            return {"name": f["name"], "region": f.get("admin1") or f.get("country") or "", "country": f.get("country_code", ""), "others": others,
                    "lat": round(f["latitude"], 2), "lon": round(f["longitude"], 2), "zone": f.get("timezone") or "America/New_York"}
    raise Trouble("I can't find a town called %s." % said)


async def forecast(place):
    us = place["country"] == "US"
    data = await get_json("https://api.open-meteo.com/v1/forecast", {
        "latitude": place["lat"], "longitude": place["lon"], "timezone": place["zone"], "forecast_days": 7,
        "current": "temperature_2m,apparent_temperature,weather_code,wind_speed_10m,wind_gusts_10m,precipitation,is_day",
        "hourly": "precipitation_probability,weather_code,temperature_2m,apparent_temperature,precipitation,snowfall,wind_gusts_10m,uv_index,is_day",
        "minutely_15": "precipitation,snowfall", "forecast_minutely_15": 24,
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,snowfall_sum,sunrise,sunset,uv_index_max",
        "temperature_unit": "fahrenheit" if us else "celsius", "wind_speed_unit": "mph" if us else "kmh", "precipitation_unit": "inch" if us else "mm"}, keep=600, old_ok=3600)
    data["us"] = us
    return data


def _day(data, i, label):
    d = data["daily"]
    text = "%s: %s, high %d, low %d" % (label, SKY.get(d["weather_code"][i], "mixed"), round(d["temperature_2m_max"][i]), round(d["temperature_2m_min"][i]))
    rain = d["precipitation_probability_max"][i]
    if rain:
        text += ", %d percent chance of %s" % (rain, "snow" if (d["snowfall_sum"][i] or 0) > 0 else "rain")
    if data["us"] and (d["snowfall_sum"][i] or 0) >= 0.5:
        text += ", about %g inches of snow" % round(d["snowfall_sum"][i], 1)
    return text + "."


async def weather(place, when=""):
    import outlook
    data = await forecast(place)
    c, when = data["current"], str(when).lower()
    head = "%s%s. " % (place["name"], ", " + place["region"] if place["region"] else "")
    now = "Now %d degrees%s, %s, feels like %d, %s." % (
        round(c["temperature_2m"]), "" if data["us"] else " Celsius", SKY.get(c["weather_code"], "mixed"), round(c["apparent_temperature"]),
        "hardly any wind" if c["wind_speed_10m"] < 3 else "wind %d %s" % (round(c["wind_speed_10m"]), "miles an hour" if data["us"] else "kilometers an hour"))
    dates = [dt.date.fromisoformat(d) for d in data["daily"]["time"]]
    name = lambda i: "Today" if i == 0 else "Tomorrow" if i == 1 else DAYS[dates[i].weekday()]
    pick = []
    if "tomorrow" in when:
        pick = [1]
    elif "weekend" in when:
        pick = [i for i, d in enumerate(dates) if d.weekday() >= 5][:2]
    elif "week" in when or "next" in when and "day" in when:
        pick = list(range(len(dates)))
    else:
        pick = [i for i, d in enumerate(dates) if i and DAYS[d.weekday()].lower() in when][:1]
    if pick:
        return head + " ".join(_day(data, i, name(i)) for i in pick)
    sun = data["daily"]["sunset"][0][11:16] if c["is_day"] else data["daily"]["sunrise"][1][11:16]
    hour, minute = int(sun[:2]), sun[3:]
    return head + now + " " + outlook.wet(data) + " " + _day(data, 0, "Today") + " " + _day(data, 1, "Tomorrow") + " %s at %d:%s %s." % (
        "Sunset is" if c["is_day"] else "Sunrise is", hour % 12 or 12, minute, "AM" if hour < 12 else "PM")


async def sky(place):
    """The weather in a few words, for a screen."""
    data = await forecast(place)
    c = data["current"]
    return {"now": round(c["temperature_2m"]), "text": SKY.get(c["weather_code"], "mixed"), "place": place["name"],
            "high": round(data["daily"]["temperature_2m_max"][0]), "low": round(data["daily"]["temperature_2m_min"][0]), "rain": data["daily"]["precipitation_probability_max"][0] or 0}


# ---------------------------------------------------------------- news and facts
def _headline(title):
    title = html.unescape(title)
    head, _, source = title.rpartition(" - ")
    return (head or title).strip(), source.strip()


async def news(topic="", count=5):
    topic = re.sub(r"[^\w\s'.&-]", " ", str(topic)).strip()[:80]
    if topic.lower() in ("", "news", "headlines", "top", "today", "general", "world news", "the news", "top stories"):
        url, params = "https://news.google.com/rss", {"hl": "en-US", "gl": "US", "ceid": "US:en"}
    else:
        url, params = "https://news.google.com/rss/search", {"q": topic + " when:4d", "hl": "en-US", "gl": "US", "ceid": "US:en"}
    try:
        items = ET.fromstring(await get(url, params, keep=900, old_ok=6 * 3600)).iter("item")
    except ET.ParseError:
        raise Trouble("The news page is unreadable right now.") from None
    lines, seen = [], []
    for item in items:
        head, source = _headline(item.findtext("title") or "")
        if len(head) < 15 or any(difflib.SequenceMatcher(None, head.lower(), s).ratio() > 0.6 for s in seen):
            continue
        seen.append(head.lower())
        lines.append("%s%s" % (clip(head, 150), " (%s)" % source if source else ""))
        if len(lines) >= count:
            break
    if not lines:
        raise Trouble("I found no fresh news about %s." % (topic or "that"))
    return lines


async def wikipedia(question):
    """The best matching article: title, a few sentences, a picture address (may be empty)."""
    q = re.sub(r"^(who|what|where|when|tell me about|how)( (is|are|was|were|did|does|do))?( (a|an|the))? ", "", str(question).strip(" ?.!"), flags=re.IGNORECASE)[:120]
    if not q:
        raise Trouble("I need something to look up.")
    data = await get_json("https://en.wikipedia.org/w/api.php", {
        "action": "query", "format": "json", "generator": "search", "gsrsearch": q, "gsrlimit": 4, "prop": "extracts|pageimages|pageprops",
        "exintro": 1, "explaintext": 1, "exlimit": 4, "piprop": "thumbnail", "pithumbsize": 1000, "redirects": 1}, keep=86400)
    pages = sorted((data.get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 99))
    pages = [p for p in pages if len(p.get("extract") or "") > 60 and "disambiguation" not in (p.get("pageprops") or {})]
    if not pages:
        raise Trouble("Wikipedia has nothing clear about %s." % q)
    exact = [p for p in pages if p["title"].lower() == q.lower()]
    p = (exact or pages)[0]
    text = re.sub(r"\s*\([^()]*\)", "", p["extract"])                  # pronunciations and dates in brackets are awful out loud
    return {"title": p["title"], "text": clip(text, 650), "picture": (p.get("thumbnail") or {}).get("source", "")}


GRIM = re.compile(r"\b(kill|murder|massacre|bomb|war\b|dead|death|die[sd]?\b|crash|attack|execut|genocide|terror|shoot|shot|assassin|invade|invasion|hostage|earthquake|tsunami|famine|suicide|rape|slave)", re.IGNORECASE)


async def on_this_day(now, count=3):
    data = await get_json("https://en.wikipedia.org/api/rest_v1/feed/onthisday/selected/%02d/%02d" % (now.month, now.day), keep=86400)
    good = [e for e in data.get("selected", []) if not GRIM.search(e.get("text", "")) and len(e.get("text", "")) < 260]
    if not good:
        raise Trouble("History is keeping quiet about today.")
    pick = sorted(random.sample(good, min(count, len(good))), key=lambda e: e["year"])
    return ["In %s: %s" % (e["year"], clip(re.sub(r"\s*\([^()]*\)", "", e["text"]), 220)) for e in pick]


# ---------------------------------------------------------------- sports
TEAMS = {
    "NFL": "Arizona Cardinals,Atlanta Falcons,Baltimore Ravens,Buffalo Bills,Carolina Panthers,Chicago Bears,Cincinnati Bengals,Cleveland Browns,Dallas Cowboys,Denver Broncos,Detroit Lions,"
           "Green Bay Packers,Houston Texans,Indianapolis Colts,Jacksonville Jaguars,Kansas City Chiefs,Las Vegas Raiders,Los Angeles Chargers,Los Angeles Rams,Miami Dolphins,Minnesota Vikings,"
           "New England Patriots,New Orleans Saints,New York Giants,New York Jets,Philadelphia Eagles,Pittsburgh Steelers,San Francisco 49ers,Seattle Seahawks,Tampa Bay Buccaneers,Tennessee Titans,Washington Commanders",
    "NBA": "Atlanta Hawks,Boston Celtics,Brooklyn Nets,Charlotte Hornets,Chicago Bulls,Cleveland Cavaliers,Dallas Mavericks,Denver Nuggets,Detroit Pistons,Golden State Warriors,Houston Rockets,Indiana Pacers,"
           "Los Angeles Clippers,Los Angeles Lakers,Memphis Grizzlies,Miami Heat,Milwaukee Bucks,Minnesota Timberwolves,New Orleans Pelicans,New York Knicks,Oklahoma City Thunder,Orlando Magic,Philadelphia 76ers,"
           "Phoenix Suns,Portland Trail Blazers,Sacramento Kings,San Antonio Spurs,Toronto Raptors,Utah Jazz,Washington Wizards",
    "NHL": "Anaheim Ducks,Boston Bruins,Buffalo Sabres,Calgary Flames,Carolina Hurricanes,Chicago Blackhawks,Colorado Avalanche,Columbus Blue Jackets,Dallas Stars,Detroit Red Wings,Edmonton Oilers,Florida Panthers,"
           "Los Angeles Kings,Minnesota Wild,Montreal Canadiens,Nashville Predators,New Jersey Devils,New York Islanders,New York Rangers,Ottawa Senators,Philadelphia Flyers,Pittsburgh Penguins,San Jose Sharks,"
           "Seattle Kraken,St. Louis Blues,Tampa Bay Lightning,Toronto Maple Leafs,Utah Mammoth,Vancouver Canucks,Vegas Golden Knights,Washington Capitals,Winnipeg Jets",
    "MLB": "Arizona Diamondbacks,Athletics,Atlanta Braves,Baltimore Orioles,Boston Red Sox,Chicago Cubs,Chicago White Sox,Cincinnati Reds,Cleveland Guardians,Colorado Rockies,Detroit Tigers,Houston Astros,"
           "Kansas City Royals,Los Angeles Angels,Los Angeles Dodgers,Miami Marlins,Milwaukee Brewers,Minnesota Twins,New York Mets,New York Yankees,Philadelphia Phillies,Pittsburgh Pirates,San Diego Padres,"
           "San Francisco Giants,Seattle Mariners,St. Louis Cardinals,Tampa Bay Rays,Texas Rangers,Toronto Blue Jays,Washington Nationals"}
SEASON = {"NFL": (9, 10, 11, 12, 1, 2), "NBA": (10, 11, 12, 1, 2, 3, 4, 5, 6), "NHL": (10, 11, 12, 1, 2, 3, 4, 5, 6), "MLB": (3, 4, 5, 6, 7, 8, 9, 10)}
BOARDS = {"nfl": "4391", "nba": "4387", "nhl": "4380", "mlb": "4424", "premier league": "4328", "mls": "4346", "champions league": "4480", "la liga": "4335", "college football": "4479"}
ALIAS = {"football": "nfl", "basketball": "nba", "hockey": "nhl", "baseball": "mlb", "soccer": "premier league", "epl": "premier league"}
SPORTS = "https://www.thesportsdb.com/api/v1/json/123/"                 # their free key; about 30 questions a minute


def _score(e, zone):
    when = dt.datetime.fromisoformat(e.get("strTimestamp") or e["dateEvent"] + "T17:00:00").replace(tzinfo=dt.timezone.utc).astimezone(zone)
    days = (when.date() - dt.datetime.now(zone).date()).days
    day = {0: "today", 1: "tomorrow", -1: "yesterday"}.get(days) or (when.strftime("%A") if -7 < days < 7 else when.strftime("%B ") + str(when.day))
    home, away, h, a = e.get("strHomeTeam") or "", e.get("strAwayTeam") or "", e.get("intHomeScore"), e.get("intAwayScore")
    status = (e.get("strStatus") or "").upper()
    if h in (None, "") or a in (None, "") or status in ("NS", "NOT STARTED"):
        if when < dt.datetime.now(zone):
            return "%s at %s started %s at %s, no score yet here" % (away, home, day, when.strftime("%I:%M %p").lstrip("0"))
        return "%s at %s, %s at %s" % (away, home, day, when.strftime("%I:%M %p").lstrip("0"))
    done = status in ("FT", "AOT", "AET", "AP", "MATCH FINISHED", "FINAL", "")
    return "%s %s, %s %s (%s, %s)" % (home, h, away, a, "final" if done else "still playing", day)


def find_team(said, month):
    """The best American team for what somebody said -> (full name, league, other possible names)."""
    best = []
    for league, names in TEAMS.items():
        for full in names.split(","):
            low = full.lower()
            parts = low.split()
            nick = " ".join(parts[-2:]) if len(parts) > 2 and parts[-2] in ("red", "white", "blue", "maple", "trail", "golden") else parts[-1]
            s = 1.0 if said == low else 0.97 if re.search(r"\b%s\b" % re.escape(nick), said) else 0.0
            if s and s < 1 and low[:-len(nick)].strip() and low[:-len(nick)].strip() in said:
                s = 0.99
            if not s:
                s = max(difflib.SequenceMatcher(None, nick, said).ratio(), difflib.SequenceMatcher(None, low, said).ratio()) * 0.95
            best.append((s + (0.005 if month in SEASON[league] else 0), full, league))
    best.sort(reverse=True)
    if best[0][0] < 0.8:
        return None
    return best[0][1], best[0][2], [b[1] for b in best[1:3] if b[0] > 0.96 and best[0][0] < 0.98]


async def sports(what, zone):
    said = re.sub(r"[^\w\s.&-]", " ", str(what).lower())
    said = re.sub(r"\b(the|score|scores|game|games|of|did|win|today|tonight|last night|yesterday|playing|play|when|do|does|next|who|won|how|are|is|what|s|for|in|on|team|results?)\b", " ", said)
    said = " ".join(said.split())
    now = dt.datetime.now(zone)
    league = next((k for k in sorted(list(BOARDS) + list(ALIAS), key=len, reverse=True) if re.fullmatch(re.escape(k), said)), None)
    if league:
        league = ALIAS.get(league, league)
        if league == "nhl":
            data = await get_json("https://api-web.nhle.com/v1/score/now", keep=60, old_ok=300)            # "still playing" is soon wrong
            lines = []
            for g in data.get("games", [])[:9]:
                a, h = g["awayTeam"], g["homeTeam"]
                start = dt.datetime.fromisoformat(g["startTimeUTC"].replace("Z", "+00:00")).astimezone(zone)
                if g.get("gameState") in ("FUT", "PRE"):
                    lines.append("%s at %s, %s" % (a["name"]["default"], h["name"]["default"], start.strftime("%A %I:%M %p").replace(" 0", " ")))
                else:
                    lines.append("%s %s, %s %s (%s)" % (a["name"]["default"], a.get("score", 0), h["name"]["default"], h.get("score", 0), "final" if g.get("gameState") in ("OFF", "FINAL") else "still playing"))
            if lines:
                return "NHL: " + "; ".join(lines) + "."
        board = lambda day: get_json(SPORTS + "eventsday.php", {"d": day.strftime("%Y-%m-%d"), "l": BOARDS[league]}, keep=120, old_ok=600)
        *boards, heads = await asyncio.gather(board(now), board(now - dt.timedelta(days=1)), news(league + " scores", 3))
        lines = [_score(e, zone) for data in boards for e in data.get("events") or []]
        text = "%s games I can see (not all of them): %s. " % (league.upper() if len(league) < 5 else league.title(), "; ".join(lines)) if lines else ""
        return text + "Headlines: " + "; ".join(heads) + "."
    if not said:
        raise Trouble("I need a team or a league, like the NFL.")
    known = find_team(said, now.month)
    name = known[0] if known else said
    heads = asyncio.ensure_future(news(name + " final score", 3)) if known else None             # they come from another house, so they can be on their way meanwhile
    if heads:
        heads.add_done_callback(lambda job: job.cancelled() or job.exception())                  # and when nobody needs them in the end, that is no trouble
    data = await get_json(SPORTS + "searchteams.php", {"t": name}, keep=86400 * 7)
    teams = sorted(data.get("teams") or [], key=lambda t: difflib.SequenceMatcher(None, str(t.get("strTeam")).lower(), name.lower()).ratio(), reverse=True)
    lines = []
    if teams:
        t = teams[0]
        name = t["strTeam"]
        last, following = await asyncio.gather(get_json(SPORTS + "eventslast.php", {"id": t["idTeam"]}, keep=120, old_ok=600), get_json(SPORTS + "eventsnext.php", {"id": t["idTeam"]}, keep=600), return_exceptions=True)
        if isinstance(last, dict) and last.get("results"):
            lines.append("Latest home game: %s." % _score(last["results"][0], zone))
        if isinstance(following, dict) and following.get("events"):
            lines.append("Next home game: %s." % _score(following["events"][0], zone))
    elif not known:
        raise Trouble("I can't find a team called %s." % said)
    try:
        lines.append("Headlines, which often have the newest score: " + "; ".join(await (heads or news(name + " final score", 3))) + ".")
    except Trouble:
        pass
    also = known[2] if known else []
    return "%s%s. %s%s" % (name, " (%s)" % known[1] if known else "", " ".join(lines), " They may have meant: %s." % ", ".join(also) if also else "")


# ---------------------------------------------------------------- the sky
MOON = ["new moon", "waxing crescent", "first quarter", "waxing gibbous", "full moon", "waning gibbous", "last quarter", "waning crescent"]


def moon_angle(now):
    """How far the moon is ahead of the sun, in degrees: 0 is a new moon, 180 a full one. Good to half an hour (Jean Meeus, Astronomical Algorithms, chapter 48)."""
    t = ((now.astimezone(dt.timezone.utc) - dt.datetime(2000, 1, 1, 12, tzinfo=dt.timezone.utc)).total_seconds() + 69) / 86400 / 36525
    ahead, sun, moon_ = (math.radians(x % 360) for x in (297.8501921 + 445267.1114034 * t, 357.5291092 + 35999.0502909 * t, 134.9633964 + 477198.8675055 * t))
    return (math.degrees(ahead) + 6.289 * math.sin(moon_) - 2.100 * math.sin(sun) + 1.274 * math.sin(2 * ahead - moon_) + 0.658 * math.sin(2 * ahead) + 0.214 * math.sin(2 * moon_) + 0.110 * math.sin(ahead)) % 360


def moon(now):
    """Phase name, how much is lit, days until the next full moon."""
    angle = moon_angle(now)
    days = next(n for n in range(32) if (moon_angle(now + dt.timedelta(days=n)) - 180) % 360 < 90 and (moon_angle(now + dt.timedelta(days=n - 1)) - 180) % 360 > 180)
    return MOON[int(angle / 45 + 0.5) % 8], round((1 - math.cos(math.radians(angle))) * 50), days


async def space_station(seconds=4):
    begin = time.monotonic()
    data = await get_json("https://api.wheretheiss.at/v1/satellites/25544", keep=5, old_ok=False)
    lat, lon = data["latitude"], data["longitude"]
    try:                                                   # this service is slow, 2 to 4 seconds for each question: the country is nice to have, but not worth a long silence
        spot = await asyncio.wait_for(get_json("https://api.wheretheiss.at/v1/coordinates/%.2f,%.2f" % (lat, lon), keep=5, old_ok=False), max(0.5, seconds - (time.monotonic() - begin)))
        code = spot.get("country_code") or "??"
        where = "over the ocean " if code == "??" else "over country code %s " % code
    except (Trouble, asyncio.TimeoutError):
        where = ""                                         # nobody knows: then it says nothing about it
    return "The space station is %sright now, at %d degrees %s, %d degrees %s, about %d miles up, moving at %s miles an hour." % (
        where, abs(round(lat)), "north" if lat >= 0 else "south", abs(round(lon)), "east" if lon >= 0 else "west",
        round(data["altitude"] / 1.609), "{:,}".format(round(data["velocity"] / 1.609 / 100) * 100))


# ---------------------------------------------------------------- money
async def exchange(amount, a, b):
    a, b = a.upper(), b.upper()
    data = await get_json("https://api.frankfurter.dev/v1/latest", {"base": a, "symbols": b}, keep=3600 * 6)
    rate = (data.get("rates") or {}).get(b)
    if not rate:
        raise Trouble("I don't know that currency.")
    return amount * rate


# ---------------------------------------------------------------- is it only me, or is it down for everybody?
STATUS = {"GitHub": "www.githubstatus.com", "Claude": "status.claude.com", "ChatGPT": "status.openai.com", "Discord": "discordstatus.com", "Reddit": "www.redditstatus.com", "Zoom": "www.zoomstatus.com", "Dropbox": "status.dropbox.com",
          "Cloudflare": "www.cloudflarestatus.com", "Figma": "status.figma.com", "Notion": "www.notion-status.com", "Twitch": "status.twitch.com", "npm": "status.npmjs.org", "Vercel": "www.vercel-status.com", "Netlify": "www.netlifystatus.com",
          "Bitbucket": "bitbucket.status.atlassian.com", "Jira": "jira-software.status.atlassian.com", "Stripe": "www.stripestatus.com", "Mixpanel": "www.mixpanelstatus.com", "CircleCI": "status.circleci.com", "Duolingo": "status.duolingo.com",
          "Linear": "linearstatus.com", "Epic Games": "status.epicgames.com", "Docker": "www.dockerstatus.com", "Sentry": "status.sentry.io", "Ring": "status.ring.com"}
STATUS_NICK = {"git hub": "GitHub", "cloud ai": "Claude", "anthropic": "Claude", "chat gpt": "ChatGPT", "open ai": "ChatGPT", "openai": "ChatGPT", "fortnite": "Epic Games", "docker hub": "Docker", "circle ci": "CircleCI", "cloud flare": "Cloudflare",
               "the ring": "Ring", "ring camera": "Ring", "ring doorbell": "Ring"}


def service_name(said):
    """A website or app that has a public status page, or None."""
    low = " ".join(re.sub(r"[^a-z0-9 ]", " ", str(said).lower()).split())
    for nick, name in STATUS_NICK.items():
        if re.search(r"\b%s\b" % nick, low):
            return name
    return next((n for n in STATUS if n not in ("Ring", "Linear", "Notion") and re.search(r"\b%s\b" % n.lower(), low)), None) or next((n for n in ("Ring", "Linear", "Notion") if re.search(r"\b%s\b(?! line)" % n.lower(), low)), None)


async def service(name):
    """-> (True when it works, one or two sentences from its own status page)"""
    data = await get_json("https://%s/api/v2/summary.json" % STATUS[name], keep=60, old_ok=False)
    level = (data.get("status") or {}).get("indicator") or "none"
    if level == "none":
        return True, "%s works, says its status page." % name
    bad = [i.get("name", "") for i in data.get("incidents") or []] or [c["name"] for c in data.get("components") or [] if c.get("status") not in ("operational", None)]
    return False, "%s has %s problems, says its status page%s." % (name, {"minor": "small", "major": "big", "critical": "very big"}.get(level, "some"), ": " + "; ".join(clip(b, 90) for b in bad[:2]) if bad else "")


PAGES = {"Netflix": "https://www.netflix.com", "YouTube": "https://www.youtube.com", "Google": "https://www.google.com", "Gmail": "https://mail.google.com", "Instagram": "https://www.instagram.com", "Facebook": "https://www.facebook.com",
         "WhatsApp": "https://web.whatsapp.com", "Amazon": "https://www.amazon.com", "Spotify": "https://open.spotify.com", "Hulu": "https://www.hulu.com", "TikTok": "https://www.tiktok.com", "Twitter": "https://x.com",
         "LinkedIn": "https://www.linkedin.com", "Outlook": "https://outlook.live.com", "Apple": "https://www.apple.com", "iCloud": "https://www.icloud.com", "Venmo": "https://venmo.com", "PayPal": "https://www.paypal.com",
         "Steam": "https://store.steampowered.com", "Disney Plus": "https://www.disneyplus.com", "Wikipedia": "https://en.wikipedia.org", "Uber": "https://www.uber.com", "DoorDash": "https://www.doordash.com"}


async def reachable(url, seconds=5):
    """How many seconds a website needs to answer from here (a refusal counts as an answer), or None."""
    begin = time.monotonic()
    try:
        await get(url, keep=0, seconds=seconds, old_ok=False)
    except Trouble as e:
        if "error" not in str(e) and "busy" not in str(e):
            return None
    return time.monotonic() - begin


# ---------------------------------------------------------------- airports
AIRPORTS = {"BOS": r"logan|boston", "JFK": r"jfk|kennedy", "LGA": r"la ?guardia", "EWR": r"newark", "ORD": r"o.?hare|chicago", "MDW": r"midway", "ATL": r"atlanta", "LAX": r"los angeles|\blax\b", "SFO": r"san francisco|\bsfo\b",
            "DCA": r"reagan|washington", "IAD": r"dulles", "BWI": r"baltimore", "PHL": r"philadelphia|philly", "MIA": r"miami", "FLL": r"lauderdale", "MCO": r"orlando", "TPA": r"tampa", "DFW": r"dallas|fort worth", "DEN": r"denver",
            "SEA": r"seattle", "LAS": r"las vegas|vegas", "PHX": r"phoenix", "MSP": r"minneapolis", "DTW": r"detroit", "CLT": r"charlotte", "IAH": r"houston", "SAN": r"san diego", "PVD": r"providence", "MHT": r"manchester",
            "BDL": r"hartford|bradley", "BTV": r"burlington", "BNA": r"nashville", "AUS": r"austin", "RDU": r"raleigh", "SLC": r"salt lake", "PDX": r"portland", "MSY": r"new orleans", "STL": r"st\.? louis", "PIT": r"pittsburgh",
            "CLE": r"cleveland", "SJU": r"san juan", "HNL": r"honolulu|hawaii", "BUF": r"buffalo", "RSW": r"fort myers", "PBI": r"palm beach"}


async def airports(said, home=""):
    """Delays that hit a whole airport, from the FAA's own live page."""
    import xml.etree.ElementTree as tree
    low = said.lower()
    codes = [c for c, names in AIRPORTS.items() if re.search(names, low)] or [c for c in re.findall(r"\b[A-Z]{3}\b", said) if c not in ("FAA", "USA", "THE")]
    other = re.sub(r"\b(airports?|flights?|delay\w*|late|cancel\w*|closed|open|on time|leaving|are|is|there|any|the|a|my|our|your|at|to|from|in|of|for|faa|now|today|right|how|what|status|live|local|nearest|big|problems?|trouble)\b|\W", " ", low).split()
    if not codes and not other:
        codes = [c for c, names in AIRPORTS.items() if home and re.search(names, home.lower())]
    if not codes and other:
        raise Trouble("I only know the big airports by name. Ask for the three letters on the ticket.")
    if not codes:
        raise Trouble("I need the name of the airport.")
    try:
        book = tree.fromstring(await get("https://nasstatus.faa.gov/api/airport-status-information", keep=120, old_ok=False))
    except tree.ParseError:
        raise Trouble("The airport page sent something I can't read.") from None
    text = lambda e, name: " ".join((e.findtext(name) or "").split())
    out = []
    for code in codes[:3]:
        found = []
        for e in book.iter():
            if text(e, "ARPT") != code:
                continue
            why = " because of " + text(e, "Reason").lower() if text(e, "Reason") else ""
            if e.tag == "Ground_Delay":
                found.append("flights to there wait on the ground, %s on average, up to %s%s" % (text(e, "Avg"), text(e, "Max"), why))
            elif e.tag == "Program":
                found.append("no flight may start to there%s%s" % (" until " + text(e, "End_Time") if text(e, "End_Time") else "", why))
            elif e.tag == "Delay":
                for way in e.iter("Arrival_Departure"):
                    found.append("%ss are %s to %s late%s" % (way.get("Type", "flight").lower(), text(way, "Min"), text(way, "Max"), why))
            elif e.tag == "Airport" and not re.search(r"clsd to|non.?sked|transient|\bga\b|\bppr\b", why):      # often only closed for small private planes
                found.append("closed%s%s" % (why, ", opens again " + text(e, "Reopen") if text(e, "Reopen") else ""))
        nick = AIRPORTS.get(code, "").split("|")[0]
        name = "Logan" if code == "BOS" else re.sub(r"\W+", " ", nick).strip().title() if len(nick) > 3 else code
        out.append("%s airport: %s" % (name, "; ".join(dict.fromkeys(found)) if found else "no general delays right now"))
    return "From the FAA, live: %s. A single flight can still be late or cancelled: the airline's app knows that." % ". ".join(out)
