"""watch.py - "tell me when ...": the laptop keeps an eye on something and speaks up by itself.

  await start(powers, text)     "when the rain stops" -> what the robot should answer now, or "" when it is not something to watch
  await Watcher(powers).run(stop)

  wet       rain or snow starts or stops at home (once)
  leave     time to walk to the train (once)
  service   a website or app works again, or goes down (once)
  storm     new official weather warnings for home (always, until cancelled)
  trains    new trouble on their own lines or one line (always, until cancelled)

Things that are watched stand in the reminder list with kind "watch", so they can be listed and cancelled like a reminder.
Nothing is said between 22:30 and 7:00, except what somebody asked for once, and extreme weather that is about to hit.
"""
import asyncio
import datetime as dt
import logging
import re
import time

import mbta
import outlook
import web
from clock import parse_when

log = logging.getLogger("watch")
EVERY = {"wet": 300, "leave": 20, "service": 180, "storm": 300, "trains": 120}      # seconds between two looks
TRAIN = r"\b(trains?|subway|the t|mbta|bus|commuter rail|(?:red|orange|green|blue|silver) lines?|my lines?)\b"
ALWAYS = dt.timedelta(days=3650)


def understand(text):
    """What to keep an eye on, from their own words, or None."""
    low = " ".join(re.sub(r"[^\w\s:/'.-]", " ", text.lower()).split())
    sky = re.search(r"\b(rain\w*|snow\w*|shower\w*|drizzl\w*|storm)\b", low)
    if re.search(r"\b(weather|storm|severe|official|wind|flood|tornado|snow)\b.*\b(warnings?|alerts?)\b|\b(warnings?|alerts?)\b.*\b(weather|storm)\b|\bsevere weather\b", low):
        return {"on": "storm", "told": []}
    if sky and re.search(r"\b(stop\w*|over|end\w*|done|dry|let\w* up|clear\w*|finish\w*)\b", low):
        return {"on": "wet", "want": "stop", "what": "snow" if sky.group(1).startswith("snow") else "rain"}
    if sky and re.search(r"\b(start\w*|begin\w*|begins|coming|comes|about to|going to|before|if it|when it|as soon as)\b", low):
        return {"on": "wet", "want": "start", "what": "snow" if sky.group(1).startswith("snow") else "rain"}
    name = web.service_name(low)
    if name and re.search(r"\b(back|up|works?|working|fixed|online|okay|running)\b", low):
        return {"on": "service", "want": "up", "name": name}
    if name and re.search(r"\b(down|breaks?|broken|offline|problem\w*|trouble)\b", low):
        return {"on": "service", "want": "down", "name": name}
    line = re.search(r"\b(red|orange|green|blue|silver|mattapan) line(?: [bcde]\b)?|\bcommuter rail\b|\bbus \d+\b|\b\d+ bus\b", low)
    if re.search(TRAIN, low) and re.search(r"\b(leave|go|get going|head out|walk|time to|run)\b", low):
        toward = re.search(r"\b(?:trains?|lines?|subway|bus|rail|the t)\b.*?\b(?:to|towards?)\s+(.+)$", low)
        station = re.search(r"\b(?:from|at)\s+([a-z][a-z /]+?)(?=\s+(?:to|towards?)\b|$)", low)
        clock = re.search(r"\b(\d{1,2}(?::\d\d)?\s*(?:am|pm|a\.m\.|p\.m\.)?)\b(?!\s*(?:bus|minutes?))", low)
        return {"on": "leave", "line": line.group(0) if line else "", "toward": toward.group(1) if toward else "", "station": station.group(1) if station else "", "clock": clock.group(1).strip() if clock else ""}
    if re.search(TRAIN, low) and re.search(r"\b(trouble|problems?|delay\w*|alerts?|clos\w+|late|stuck|disrupt\w*|wrong|down|shut\w*|issues?)\b", low):
        return {"on": "trains", "line": line.group(0) if line else "", "told": []}
    return None


def key(w):
    """The same warning keeps its name when the weather service writes it again."""
    return "%s %s" % (w["event"], w["from"].date())


async def start(p, text):
    """Begin to watch. -> what the robot says now, or '' when this is nothing to watch."""
    spec = understand(text)
    if not spec:
        return ""
    now, home, clock = p.store.now(), p.settings.get("home"), p.clock
    if spec["on"] in ("wet", "storm") and not home:
        return "You don't know their town yet. Ask for it, call weather with is_home true, then try this again."
    if spec["on"] == "wet":
        data = await web.forecast(home)
        found = outlook.spells(data)
        raining = found and found[0][0] <= outlook.here(data) + dt.timedelta(minutes=5)
        if spec["want"] == "stop" and not raining:
            return "It is not raining or snowing in %s right now. %s Tell them." % (home["name"], outlook.wet(data))
        if spec["want"] == "start" and raining:
            return "It already does. %s Tell them." % outlook.wet(data)
        clock.watch("tell you when the %s %ss" % (spec["what"], spec["want"]), spec, now + dt.timedelta(hours=36))
        return "You will speak up when that happens. For now: %s Tell them in one short sentence." % outlook.wet(data)
    if spec["on"] == "leave":
        at = parse_when(spec["clock"], now)[0] if spec["clock"] else None
        x = await mbta.catch(p.settings, now, spec["line"], spec["station"], spec["toward"], at)
        spec.update(trip=x["trip"], station=x["station"], route=x["route"], way=x["way"], walk=x["walk"], goes=x["leaves"].isoformat(), name=x["name"])
        clock.watch("tell you when to leave for the %s" % x["name"], spec, x["leaves"] + dt.timedelta(minutes=2))
        return "You will tell them when it is time. The train: %s from %s at %s, so they leave at %s. Tell them both times." % (x["name"], mbta.say(mbta.STATIONS[x["station"]]), mbta.clock(x["leaves"]), mbta.clock(x["leave"]))
    if spec["on"] == "service":
        good, note = await web.service(spec["name"])
        if good == (spec["want"] == "up"):
            return "It already is that way. %s Tell them." % note
        clock.watch("tell you when %s %s" % (spec["name"], "works again" if spec["want"] == "up" else "has problems"), spec, now + dt.timedelta(days=3))
        return "You will speak up when that changes. Right now: %s Tell them in one short sentence." % note
    if spec["on"] == "storm":
        found = await outlook.warnings(home, now)
        spec["told"] = [key(w) for w in found]
        clock.watch("tell you about new weather warnings for %s" % home["name"], spec, now + ALWAYS)
        return "From now on you speak up by yourself when there is a new weather warning for %s. Right now: %s Tell them." % (home["name"], outlook.told(found, now) or "no warnings.")
    lines = mbta.lines_for(spec["line"]) or list(dict.fromkeys(s["route"] for s in p.settings.get("stops") or []))
    if not lines:
        return "%s Then try this again." % mbta.UNKNOWN
    spec["routes"] = lines
    found = [a for a in await mbta.alerts(lines, now) if a["now"] and mbta.touches(a, entries(p, lines))]
    spec["told"] = [a["text"][:80] for a in found]
    clock.watch("tell you about new trouble on %s" % mbta.labels(lines), spec, now + ALWAYS)
    fresh = [a for a in found if not a["old"]]
    return "From now on you speak up by yourself, between 7 in the morning and 10:30 at night, when there is new trouble on %s. Right now: %s Tell them." % (mbta.labels(lines), web.clip(fresh[0]["text"], 200) if fresh else "no trouble.")


def entries(p, lines):
    own = [s for s in p.settings.get("stops") or [] if s["route"] in lines]
    return own or [{"route": r} for r in lines]


class Watcher:
    def __init__(self, powers):
        self.p, self.clock, self.store, self.seen = powers, powers.clock, powers.store, {}

    async def run(self, stop):
        while not stop.is_set():
            for item in [i for i in self.clock.waiting() if i["kind"] == "watch"]:
                on = item["watch"]["on"]
                if time.monotonic() - self.seen.get(item["id"], -1e9) < EVERY.get(on, 300):
                    continue
                self.seen[item["id"]] = time.monotonic()
                try:
                    await asyncio.wait_for(self.look(item), 20)
                except (web.Trouble, asyncio.TimeoutError):
                    continue                                      # the internet is slow: look again next time
                except Exception:
                    log.exception("could not look at %s", on)
            try:
                await asyncio.wait_for(stop.wait(), 5)
            except asyncio.TimeoutError:
                pass

    async def look(self, item):
        text = await getattr(self, "_" + item["watch"]["on"])(item["watch"], self.store.now())
        if not text or item["state"] != "waiting":
            return
        log.info("speaking up about: %s", item["watch"]["on"])
        if item["watch"]["on"] not in ("storm", "trains"):
            item["state"] = "rang"
        self.store.save("reminders")
        self.clock.announce(text)

    def quiet(self, now):
        return not 7 * 60 <= now.hour * 60 + now.minute < 22 * 60 + 30

    async def _wet(self, w, now):
        data = await web.forecast(self.p.settings["home"])
        found, here = outlook.spells(data), outlook.here(data)
        ahead = (found[0][0] - here).total_seconds() / 60 if found else 9999
        if w["want"] == "stop":
            return "" if ahead <= 45 else "It is dry now. %s" % outlook.wet(data)
        if ahead > 20:
            return ""
        return "%s starts in about %d minutes. %s" % (found[0][2].capitalize(), max(5, round(ahead / 5) * 5), "" if ahead < 5 else outlook.wet(data)) if ahead > 0 else "It starts now. " + outlook.wet(data)

    async def _leave(self, w, now):
        try:
            x = await mbta.again(w)
        except web.Trouble:
            x = None                                              # no answer: go by the last time we know
        if x:
            w["goes"] = x["leaves"].isoformat()
        goes = dt.datetime.fromisoformat(w["goes"])
        if goes - now > dt.timedelta(minutes=w["walk"] + 1.5):
            return ""
        left = max(0, round((goes - now).total_seconds() / 60))
        return "Time to go! The %s leaves %s in %d minutes, at %s." % (w["name"], mbta.say(mbta.STATIONS[w["station"]]), left, mbta.clock(goes))

    async def _service(self, w, now):
        good, note = await web.service(w["name"])
        return note if good == (w["want"] == "up") else ""

    async def _storm(self, w, now):
        fresh = [x for x in await outlook.warnings(self.p.settings["home"], now) if key(x) not in w["told"] and x["severity"] in ("Extreme", "Severe", "Moderate")]
        urgent = [x for x in fresh if x["severity"] == "Extreme" and x["urgency"] == "Immediate"]
        tell = urgent if self.quiet(now) else fresh
        w["told"] = (w["told"] + [key(x) for x in tell])[-40:]
        return "Attention, a weather warning. %s%s" % (outlook.told(tell, now), " " + web.clip(tell[0]["do"], 160) if urgent and tell[0]["do"] else "") if tell else ""

    async def _trains(self, w, now):
        if self.quiet(now):
            return ""
        fresh = [a for a in await mbta.alerts(w["routes"], now) if a["now"] and not a["old"] and a["severity"] >= 4 and mbta.touches(a, entries(self.p, w["routes"])) and a["text"][:80] not in w["told"]]
        w["told"] = (w["told"] + [a["text"][:80] for a in fresh])[-40:]
        return "Trouble with your trains. " + " ".join(web.clip(a["text"], 220) for a in fresh[:2]) if fresh else ""
