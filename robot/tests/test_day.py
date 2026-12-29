"""Tests the weather that matters, the day plan and the greeting. No sound, no internet.
Run: ~/homelab/robot/.venv/bin/python tests/test_day.py"""
import asyncio, datetime as dt
from pretend import ASKED, HOME, NET, brain, check, done, has, sky, store, warning, web
import day, outlook
T = lambda *a: dt.datetime(*a, tzinfo=store.ZONE)
data = lambda now, **k: dict(sky(now, **k), us=True)


async def weather():
    now = T(2027, 1, 11, 14, 0)
    for name, d, *want in (
            ("dry", data(now), "no rain or snow"),
            ("rain now, stops tonight", data(now, rain=[(-1, 3)]), "there is rain now", "until about 5 PM"),
            ("rain later", data(now, rain=[(2.5, 5)]), "rain starts around 4:30 PM", "until about 7 PM"),
            ("a short break is not an end", data(now, rain=[(-1, 1), (1.75, 3)]), "until about 5 PM"),
            ("two rounds", data(now, rain=[(-1, 1), (4, 5)]), "until about 3 PM", "more rain from about 6 PM"),
            ("snow tomorrow", data(now, snow=[(20, 24)]), "snow starts tomorrow around 10 AM", "until about"),
            ("rain for days", data(now, rain=[(-1, 60)]), "more than a day"),
            ("freezing rain", data(now, rain=[(8, 11)], icy=True), "freezing rain starts")):
        check("wet: " + name, has(outlook.wet(d), *want), outlook.wet(d))
    for name, d, *want in (
            ("bitter cold", data(now, temp=5), "warmest coat", "cover your face"), ("cold", data(now, temp=25), "winter coat, hat and gloves"), ("mild", data(now, temp=58), "light jacket"), ("hot", data(now, temp=85, uv=8), "T-shirt", "sunscreen"),
            ("rain", data(now, temp=45, rain=[(1, 4)]), "warm jacket", "an umbrella"), ("storm", data(now, temp=45, rain=[(1, 4)], gust=45), "rain jacket", "umbrella would break"),
            ("snow", data(now, temp=30, snow=[(1, 4)]), "boots"), ("ice", data(now, temp=29, rain=[(1, 4)], icy=True), "icy"), ("big change", data(now, temp=lambda t: 40 if t.hour < 18 else 66), "layers")):
        check("clothes: " + name, has(outlook.clothes(d), *want), outlook.clothes(d))
    check("clothes for tomorrow look at tomorrow", has(outlook.clothes(data(now, temp=lambda t: 60 if t.day == 11 else 20), True), "gloves"))
    check("the best time to go out avoids the rain", has(outlook.outside(data(now, temp=60, rain=[(0, 1)])), "today is 3 PM to 5 PM", "dry"), outlook.outside(data(now, temp=60, rain=[(0, 1)])))
    check("the rain chance is the one of that hour", has(outlook.outside(data(now, temp=60, rain=[(1, 3)])), "2 PM to 4 PM", "90 percent") or "tomorrow" in outlook.outside(data(now, temp=60, rain=[(1, 3)])), outlook.outside(data(now, temp=60, rain=[(1, 3)])))
    check("at night it means tomorrow", "tomorrow" in outlook.outside(data(T(2027, 1, 11, 21, 0), temp=60)))
    check("sun: before sunset", has(outlook.sun(data(now)), "sunset is at 4:18 PM", "2 hours and 18 minutes"), outlook.sun(data(now)))
    check("sun: after sunset", has(outlook.sun(data(T(2027, 1, 11, 20, 0))), "set at 4:18 PM", "tomorrow"))

    storm = [warning(now, "Flood Watch", 16, 41), warning(now, "High Wind Warning", 20, 32), warning(now, "Wind Advisory", -3, -1, "Minor"), warning(now, "Dense Fog Advisory", 90, 95, "Minor"),
                                           warning(now, "Old Warning", -5, 5, messageType="Cancel"), warning(now, "Test Warning", 0, 5, status="Test")]
    NET["api.weather.gov"] = {"features": storm}
    found = await outlook.warnings(HOME, now)
    check("only what is still true and near, worst first", [w["event"] for w in found] == ["High Wind Warning", "Flood Watch"], [w["event"] for w in found])
    text = outlook.told(found, now)
    check("a warning in plain words", has(text, "High Wind Warning tomorrow from 10 AM to 10 PM: east winds 25 to 35 with gusts up to 60 miles an hour.", "Flood Watch tomorrow from 6 AM until Wednesday 7 AM") and "mph" not in text, text)
    asked = [p for u, p in ASKED if "api.weather.gov" in u][-1]
    check("only a rough position leaves the house", asked == {"point": "42.36,-71.06"}, asked)
    at = lambda h: (now + dt.timedelta(hours=h)).isoformat()
    river = dict(what="Moderate flooding is forecast.\n\n* WHEN...From this evening until further\nnotice.", ends=None)
    for name, sent, want in (("a flood without an end that starts later", [warning(now, "Flood Warning", 26, 0, expires=at(10), **river)], "Flood Warning tomorrow from 4 PM until further notice: moderate flooding is forecast."),
                             ("a flood without an end that has begun", [warning(now, "Flood Warning", -3, 0, expires=at(10), **river)], "Flood Warning until further notice: moderate flooding is forecast."),
                             ("two floods, one without an end", [warning(now, "Flood Warning", 26, 30, what="Minor flooding."), warning(now, "Flood Warning", 28, 0, expires=at(10), **river)], "Flood Warning tomorrow from 4 PM until further notice: minor flooding."),
                             ("a short notice ends with its message", [warning(now, "Special Weather Statement", 0, 0, "Moderate", "Snow showers.", ends=None, expires=at(2))], "Special Weather Statement until 4 PM: snow showers."),
                             ("an outdated message is not told", [warning(now, "Flood Warning", -9, 0, expires=at(-1), **river)], "")):
        NET["api.weather.gov"] = {"features": sent}
        text = outlook.told(await outlook.warnings(HOME, now), now)
        check(name, text == want, text)
    NET["api.weather.gov"] = {"features": storm}
    check("no warnings outside of the US", await outlook.warnings(dict(HOME, country="RU"), now) == [])
    NET["air-quality-api"] = {"current": {"us_aqi": 160, "uv_index": 1.2}}
    NET["api.open-meteo.com/v1/forecast"] = sky(now, rain=[(2, 4)])
    for when, *want in (("any storm warnings?", "Official warnings for Boston", "Expect this: Power outages", "Advice: Stay inside"), ("will it rain", "rain starts around 4 PM"), ("what should I wear tomorrow", "Boston tomorrow", "Wear"), ("best time for a run", "best time"),
                        ("when is sunset", "4:18 PM"), ("is the air okay", "160", "unhealthy")):
        text = await outlook.special(HOME, when, now)
        check("asked: " + when, has(text, *want), text)
    check("a plain question is not special", await outlook.special(HOME, "this weekend", now) == "")
    p = brain([now])
    text = await p.call("weather", {})
    check("the weather tool tells warnings first", text.startswith("Official warnings, tell them first: High Wind Warning") and has(text, "Now 42 degrees", "rain starts around 4 PM") and len(text.encode()) < 1000, (len(text.encode()), text))


async def plan():
    for said, hour, want in (("morning", 8, "morning"), ("I'm leaving", 8, "leaving"), ("heading out", 12, "leaving"), ("off to work", 8, "leaving"), ("I'm home", 18, "home"), ("we got back", 18, "home"), ("good night", 23, "night"), ("bedtime", 22, "night"),
                             ("", 7, "morning"), ("", 14, "day"), ("", 22, "night"), ("my day", 12, "day"), ("morning briefing", 6, "morning")):
        check("moment: %r at %d" % (said, hour), day.moment_of(said, T(2027, 1, 11, hour, 0)) == want, day.moment_of(said, T(2027, 1, 11, hour, 0)))
    now = T(2027, 1, 11, 8, 0)                                   # a Monday
    for said, want in (("", 11), ("today", 11), ("tomorrow", 12), ("Friday", 15), ("on Friday", 15), ("January 20", 20), ("this evening", 11)):
        check("day: %r" % said, day.which_day(said, now) == dt.date(2027, 1, want), day.which_day(said, now))

    clock_ = [now]
    p = brain(clock_)
    NET["api.weather.gov"], NET["api.open-meteo.com/v1/forecast"] = {"features": []}, sky(now, temp=40, rain=[(3, 6)])
    await p.call("remind", {"what": "call the landlord", "when": "at 5 pm"})
    await p.call("remind", {"what": "wake up", "when": "tomorrow at 7 am", "kind": "alarm"})
    await p.call("logbook", {"action": "every", "what": "water the plants", "days": 7})
    await p.call("lists", {"action": "add", "items": "milk, eggs, coffee"})
    await p.call("lists", {"action": "add", "items": "umbrella, laptop", "name": "leaving"})
    text = await p.call("my_day", {"moment": "good morning"})
    check("the first briefing of the day begins with its words", has(text, "WORDS FOR TODAY", "THE DAY:"), text)
    check("morning: weather, clothes, reminders, chores", has(text, "40 degrees", "rain starts around 11 AM", "Wear", "call the landlord at 5:00 PM", "water the plants", "briefing"), text)
    check("morning: tomorrow's alarm and the shopping list stay out", not has(text, "wake up") and "milk" not in text, text)
    text = await p.call("my_day", {"moment": "I'm leaving"})
    check("leaving: clothes and what to take along", has(text, "umbrella, laptop", "milk, eggs, coffee", "Wear", "good trip"), text)
    clock_[0] = T(2027, 1, 11, 22, 30)
    NET["api.open-meteo.com/v1/forecast"] = sky(clock_[0], temp=20)
    web._cache.clear()
    text = await p.call("my_day", {"moment": "good night"})
    check("good night: tomorrow and the alarm", has(text, "Tomorrow", "alarm is set for 7:00 AM", "Say good night".lower()) and "Ask if they want an alarm" not in text, text)
    p.clock.cancel(p.clock.waiting())
    check("good night: no alarm is noticed", has(await p.call("my_day", {"moment": "good night"}), "No alarm", "Ask if they want an alarm"))
    check("an empty day in another week", has(await p.call("my_day", {"which_day": "February 20"}), "Saturday, February 20", "Nothing is planned"), await p.call("my_day", {"which_day": "February 20"}))
    NET.clear()
    text = await p.call("my_day", {"moment": "morning"})
    check("without internet the plan still comes", "Tell them" in text and "It did not work" not in text, text)
    check("a slow part is left out", await day.soon(asyncio.sleep(3, "late"), 0.05) == "")
    p.settings.pop("home")
    check("no town yet: it asks for it", has(await p.call("my_day", {}), "don't know their town"))
    check("no calendar yet: it says how", has(await p.call("my_day", {"which_day": "what's on my calendar"}), "robot calendar"))


async def hello():
    now = [T(2027, 1, 11, 9, 0)]
    p = brain(now)
    NET["api.weather.gov"] = {"features": [warning(now[0], "Blizzard Warning", 5, 20)]}
    text = await p.call("hello", {})
    check("hello: a storm comes first", has(text, "IMPORTANT", "Blizzard Warning", "tell them the IMPORTANT thing"), text)
    check("hello: only once in six hours", "IMPORTANT" not in await p.call("hello", {}))
    now[0] += dt.timedelta(hours=7)
    NET["api.weather.gov"] = {"features": [warning(now[0], "Blizzard Warning", -2, 13)]}
    check("hello: again later", "IMPORTANT" in await p.call("hello", {}))
    NET["api.weather.gov"] = {"features": [warning(now[0], "Wind Advisory", 1, 5, "Minor")]}
    now[0] += dt.timedelta(hours=7)
    check("hello: small things are not important", "IMPORTANT" not in await p.call("hello", {}))
    NET["api.weather.gov"] = None
    check("hello: works without internet", "It did not work" not in await p.call("hello", {}))
    NET["api.open-meteo.com/v1/forecast"] = sky(now[0], rain=[(1, 3)])
    check("the Mac tells the weather alone", has(await p.by_itself("What is the weather like?"), "rain starts"), await p.by_itself("What is the weather like?"))
    check("the Mac leaves other questions to the robot", await p.by_itself("Tell me a joke") == "")

for part in (weather, plan, hello):
    print("--", part.__name__)
    asyncio.run(part())
done()
