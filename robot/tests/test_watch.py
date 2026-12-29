"""Tests "tell me when ...": what is understood, when the laptop speaks up and when it keeps quiet; the news, the alarm with music, the phone. No sound, no internet.
Run: ~/homelab/robot/.venv/bin/python tests/test_watch.py"""
import asyncio, datetime as dt
from pretend import NET, brain, check, done, has, sky, store, warning, web
import mbta, watch
T = lambda *a: dt.datetime(*a, tzinfo=store.ZONE)
NOW = T(2027, 1, 11, 14, 0)


def words():
    for said, want in {"when the rain stops": ("wet", "stop"), "once it's done snowing": ("wet", "stop"), "as soon as the snow is over": ("wet", "stop"), "when it starts to rain": ("wet", "start"), "before it starts raining": ("wet", "start"), "if it starts snowing": ("wet", "start"),
                       "when there is a weather warning": ("storm",), "new storm warnings": ("storm",), "severe weather": ("storm",), "when GitHub works again": ("service", "up"), "when chat gpt is back": ("service", "up"), "if GitHub goes down": ("service", "down"),
                       "when I have to leave for the train to Harvard": ("leave",), "when to go for the 8:15 orange line": ("leave",), "time to walk to the bus 39": ("leave",), "when there is trouble on the red line": ("trains",), "whenever my lines have delays": ("trains",), "train alerts": ("trains",),
                       "when the pasta is done": None, "call mom": None, "when I get home": None, "at 5 pm": None, "in 10 minutes": None, "take out the trash": None, "when the game starts": None}.items():
        got = watch.understand(said)
        check("understands: " + said, (got is None) if want is None else got and got["on"] == want[0] and (len(want) == 1 or got.get("want") == want[1]), got)
    got = watch.understand("when I must leave for the 8:15 green line e to Medford")
    check("the parts of a train", got["line"] == "green line e" and got["clock"] == "8:15" and "medford" in got["toward"], got)
    got = watch.understand("time to go from Back Bay to Forest Hills with the orange line")
    check("from one station", got["on"] == "leave" and got["station"] == "back bay", got)


async def look(p, now, minutes=0):
    """What the laptop would say now, or ''."""
    now[0] += dt.timedelta(minutes=minutes)
    web._cache.clear()
    said, w = [], watch.Watcher(p)
    p.clock.announce = said.append
    for i in [i for i in p.clock.waiting() if i["kind"] == "watch"]:
        await w.look(i)
    return " / ".join(said)


async def weather():
    now = [NOW]; p = brain(now)
    NET["open-meteo.com/v1/forecast"] = lambda q: sky(now[0], rain=[((NOW - now[0]).total_seconds() / 3600 - 1, (NOW - now[0]).total_seconds() / 3600 + 2)])
    text = await p.call("remind", {"what": "rain stops", "when": "when the rain stops"})
    check("rain: it promises to speak up", has(text, "You will speak up", "until about 4 PM"), text)
    check("rain: quiet while it rains", await look(p, now, 30) == "" and await look(p, now, 45) == "")
    text = await look(p, now, 50)
    check("rain: speaks up when it is dry", has(text, "It is dry now"), text)
    check("rain: only once", await look(p, now, 10) == "" and not p.clock.waiting())
    now[0] = NOW
    NET["open-meteo.com/v1/forecast"] = lambda q: sky(now[0], rain=[((NOW - now[0]).total_seconds() / 3600 + 2, (NOW - now[0]).total_seconds() / 3600 + 4)])
    text = await p.call("remind", {"what": "tell me", "when": "before it starts to rain"})
    check("start: promises", has(text, "speak up", "rain starts around 4 PM"), text)
    check("start: too early", await look(p, now, 60) == "")
    text = await look(p, now, 45)
    check("start: a quarter of an hour before", has(text, "Rain starts in about 15 minutes"), text)
    text = await p.call("remind", {"what": "rain", "when": "when the rain stops"})
    check("stop, but it is dry: it says so and doesn't watch", has(text, "not raining") and not p.clock.waiting(), text)

    now[0] = NOW
    NET["api.weather.gov"] = {"features": [warning(NOW, "Wind Advisory", 1, 9, "Moderate")]}
    text = await p.call("remind", {"what": "weather warnings", "when": "whenever there is a new one"})
    check("storm: says what is on now", has(text, "Wind Advisory", "From now on"), text)
    check("storm: nothing new, nothing said", await look(p, now, 5) == "")
    NET["api.weather.gov"] = {"features": [warning(NOW, "Wind Advisory", 1, 9, "Moderate"), warning(NOW, "Blizzard Warning", 6, 20)]}
    text = await look(p, now, 5)
    check("storm: only the new one", has(text, "Attention", "Blizzard Warning") and "Advisory" not in text, text)
    check("storm: told once, and it keeps watching", await look(p, now, 5) == "" and len(p.clock.waiting()) == 1)
    now[0] = T(2027, 1, 12, 2, 0)
    NET["api.weather.gov"] = {"features": [warning(now[0], "Flood Warning", 1, 9)]}
    check("storm: never at night", await look(p, now) == "")
    now[0] = T(2027, 1, 12, 7, 5)
    check("storm: in the morning it is told", has(await look(p, now), "Flood Warning"))
    now[0] = T(2027, 1, 13, 3, 0)
    NET["api.weather.gov"] = {"features": [warning(now[0], "Tornado Warning", 0, 1, "Extreme", urgency="Immediate", do="Go to the basement now.")]}
    text = await look(p, now)
    check("storm: but a tornado wakes everybody", has(text, "Tornado Warning", "Go to the basement now"), text)


async def service():
    now = [NOW]; p = brain(now)
    page = {"status": {"indicator": "none"}, "incidents": [], "components": []}
    NET["githubstatus.com"] = page
    check("a website that works is not watched", has(await p.call("remind", {"what": "GitHub", "when": "when it works again"}), "already") and not p.clock.waiting())
    page["status"]["indicator"], page["incidents"] = "major", [{"name": "Pushes are failing"}]
    web._cache.clear()
    text = await p.call("remind", {"what": "GitHub", "when": "when GitHub works again"})
    check("a broken one is", has(text, "speak up", "big problems", "Pushes are failing"), text)
    check("still broken: quiet", await look(p, now, 5) == "")
    page["status"]["indicator"] = "none"
    check("works again: said once", has(await look(p, now, 5), "GitHub works") and await look(p, now, 5) == "")
    check("house check knows it too", has(await p.call("house_check", {"what": "is git hub down?"}), "GitHub works"))


async def trains():
    now = [NOW]; p = brain(now)
    p.settings["stops"] = [{"station": "place-lech", "route": "Green-E", "way": 0}]
    train = {"trip": "t1", "station": "place-lech", "route": "Green-E", "way": 0, "to": "Heath Street", "leaves": NOW + dt.timedelta(minutes=25), "gone": False, "at": NOW + dt.timedelta(minutes=25)}
    first = dict(train, trip="t0", leaves=NOW + dt.timedelta(minutes=6), at=NOW + dt.timedelta(minutes=6))
    live, alerts, real = [first, train], [], (mbta.live, mbta.alerts)

    async def pretend_live(stations, routes): return [x for x in live if x["station"] in stations and x["route"] in routes]
    async def pretend_alerts(routes, at): return alerts
    mbta.live, mbta.alerts = pretend_live, pretend_alerts
    try:
        text = await p.call("remind", {"what": "leave", "when": "when I have to leave for the green line"})
        check("leave: first it needs the walking time", has(text, "how many minutes they walk"), text)
        await p.call("trains", {"what": "save", "walk": "8"})
        text = await p.call("remind", {"what": "leave", "when": "when I have to leave for the green line"})
        check("leave: a train they can catch", has(text, "Lechmere at 2:25 PM", "leave at 2:16 PM"), text)
        check("leave: too early", await look(p, now, 10) == "")
        train["leaves"] += dt.timedelta(minutes=4)
        check("leave: the train is late, so it waits", await look(p, now, 7) == "")
        text = await look(p, now, 3)
        check("leave: now", has(text, "Time to go", "2:29 PM", "in 9 minutes"), text)
        check("leave: once", await look(p, now, 1) == "" and not p.clock.waiting())
        now[0] = NOW
        alert = lambda text, severity=7, old=False: {"text": text, "now": True, "old": old, "severity": severity, "effect": "DELAY", "ways": [], "stops": [], "routes": ["Green-E"], "from": NOW, "to": None}
        alerts.append(alert("Green Line: old news", old=True))
        real_touch, mbta.touches = mbta.touches, lambda a, own: True
        text = await p.call("remind", {"what": "trouble with my trains", "when": "whenever"})
        check("trouble: watches the own line", has(text, "Green Line", "no trouble"), text)
        check("trouble: quiet", await look(p, now, 5) == "")
        alerts.append(alert("Green Line: delays of 20 minutes at Park Street")); alerts.append(alert("Green Line: an elevator is closed", 2))
        text = await look(p, now, 5)
        check("trouble: said, without the small things", has(text, "Trouble with your trains", "20 minutes") and "elevator" not in text and "old news" not in text, text)
        check("trouble: once", await look(p, now, 5) == "")
        now[0] = T(2027, 1, 11, 23, 0); alerts.append(alert("Green Line: no trains tonight"))
        check("trouble: never at night", await look(p, now) == "")
        mbta.touches = real_touch
    finally:
        mbta.live, mbta.alerts = real


async def ringing():
    now = [NOW]; p = brain(now); c, said = p.clock, []
    async def say(text, style="beep", volume=1.0): said.append(text)
    async def effect(*a, **k): return 0
    p.room.say, p.room.effect = say, effect
    c.watch("tell you when the rain stops", {"on": "wet", "want": "stop"}, NOW + dt.timedelta(hours=1))
    await p.call("remind", {"what": "tea", "when": "in 2 hours"})
    text = await p.call("reminders", {})
    check("list: a watch has no clock time", has(text, "tell you when the rain stops;", "tea today at 4:00 PM"), text)
    check("hello does not mention it as an appointment", "rain stops" not in await p.call("hello", {}))
    stop = asyncio.Event(); job = asyncio.ensure_future(c.run(stop))
    now[0] += dt.timedelta(minutes=61); c.changed.set(); await asyncio.sleep(0.1)
    check("a watch that never came true ends without a sound", not said and len(c.waiting()) == 1, said)
    c.announce("It is dry now."); await asyncio.sleep(0.2)
    check("news is said at once", said == ["It is dry now."], said)
    c.stop(); await asyncio.sleep(0.1)
    check("and somebody heard it", not c.unheard() and not c.ringing)

    away = []
    async def phone(text): away.append(text); return True
    c.away, before = phone, asyncio.wait_for
    async def quick(job, seconds): return await before(job, min(seconds, 0.02))
    asyncio.wait_for = quick
    try:
        item = {"id": 99, "what": "call the landlord", "kind": "reminder", "state": "waiting", "at": now[0].isoformat()}
        await c._ring(item, asyncio.Event(), False)
        check("nobody home: it goes to the phone", away == ["Here is your reminder: call the landlord."] and not item["unheard"], (away, item))
        c.away = None
        await c._ring(item, asyncio.Event(), False)
        check("no phone: it is told at the next hello", item["unheard"])
    finally:
        asyncio.wait_for = before

    said.clear(); tuned, grown = [], []
    async def tune(what): tuned.append(what); return "", "Jazz"
    c.tune, p.room.grow = tune, grown.append
    text = await p.call("remind", {"what": "wake up", "when": "tomorrow at 7 am", "kind": "alarm"})
    item = next(i for i in c.waiting() if i["kind"] == "alarm"); item["music"] = "jazz"
    heard = asyncio.Event(); heard.set()
    await c._ring(item, heard, False)
    check("it begins with quiet music, and no siren when they wake up", tuned == ["jazz"] and grown == [60] and not said, (tuned, said))
    async def broken(what): return "no sound", ""
    c.tune = broken; heard = asyncio.Event(); ring = asyncio.ensure_future(c._ring(item, heard, False)); await asyncio.sleep(0.2); heard.set(); await ring
    check("no music: the normal alarm rings", said and "It's" in said[0], said)
    text = await p.call("remind", {"what": "close the blinds", "when": "at sunset"})
    NET["open-meteo.com/v1/forecast"] = sky(now[0])
    web._cache.clear()
    text = await p.call("remind", {"what": "close the blinds", "when": "20 minutes before sunset"})
    check("before sunset", has(text, "3:58 PM"), text)
    async def noise(request): return False
    async def alone(request): return "Rain starts at 4."
    p.room.call_robot, c.alone = noise, alone; said.clear()
    item = {"id": 100, "what": "What's my day?", "kind": "chat", "state": "waiting", "at": now[0].isoformat()}
    await c._ring(item, asyncio.Event(), False)
    check("the robot sleeps: the Mac answers alone", said == ["Rain starts at 4."] and not item["unheard"], said)
    stop.set(); c.changed.set(); await job


print("-- words"); words()
for part in (weather, service, trains, ringing):
    print("--", part.__name__)
    asyncio.run(part())
done()
