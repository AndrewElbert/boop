"""Tests the words of the day: real quotes, one that fits the day, a goal, the stars, and when the robot tells them. Silent, no internet.
Run: .venv/bin/python tests/test_morning.py"""
import asyncio, collections, datetime as dt, json, re
from pathlib import Path
from pretend import ASKED, NET, brain, check, done, has, sky, store, warning, web
import morning, outlook, panel, quotes, words

HERE = Path(__file__).resolve().parent.parent
T = lambda *a: dt.datetime(*a, tzinfo=store.ZONE)
data = json.loads((HERE / "content" / "mornings.json").read_text("utf-8"))
M = data["mornings"]

# ---- the quotes themselves
check("every quote was compared with its old book since the last change (robot quotes)", quotes.SEAL.exists() and quotes.SEAL.read_text().strip() == quotes.seal(data))
book = quotes.flat("  12. Only that day dawns to which\nwe are awake.[3] There is more day to dawn. The sun is but a morning-star.")
fakes = ["Only that day dawns to which we are asleep.", "Only that day dawns for which we are awake", "nly that day dawns to which we are awa", "The sun is but a morning star. … Only that day dawns", "Go confidently in the direction of your dreams!"]
check("a wrong word, a cut word, a wrong order and a famous fake are caught", all(quotes.missing(f, book) for f in fakes), [f for f in fakes if not quotes.missing(f, book)])
check("the real ones pass", not any(quotes.missing(q, book) for q in ("Only that day dawns to which we are awake. … The sun is but a morning star.", "“There is more day to dawn.”")))
tags = set(morning.DAYS) | morning.ONCE | {"birthday", "fullmoon", "newmoon", "storm", "snow", "fog", "rain", "cold", "heat", "wind", "sunny", "cloud", "stars", "trains", "winter", "spring", "summer", "autumn", "short", "long"} | {p[0] for p in morning.PLANS}
odd = [m["say"][:50] for m in M if set(m) != {"book", "from", "say", "goal", "for", "fits"} or set(m["fits"].split()) - tags or not m["fits"] or m["for"] not in morning.GOOD or m["book"] not in data["books"]]
check("%d quotes, each with a goal, a book and days it fits" % len(M), len(M) >= 400 and not odd, odd[:4])
long = [m["say"][:50] for m in M if len(m["say"]) > 215 or len(m["goal"]) > 104 or m["goal"][-1] not in ".!?”" or len(m["goal"]) < 25]
check("short enough for the screen, whole sentences for the goals", not long, long[:4])
twice = [k for k, n in collections.Counter(quotes.flat(m["say"])[:44] for m in M).items() if n > 1] + [k for k, n in collections.Counter(m["goal"] for m in M).items() if n > 1]
check("no quote and no goal twice", not twice, twice[:4])
drawn = re.search(r'^VERSE = BASIC \+ "([^"]+)"', (HERE / "boop" / "tools" / "make_fonts.py").read_text("utf-8"), re.M)
strange = {c for m in M for k in ("say", "goal", "from") for c in m[k]} | {c for b in data["books"].values() for c in b["by"] + b["note"]}
strange = {c for c in strange if not " " <= c <= "~"} - set(drawn[1] if drawn else "")
check("Boop's screen has a picture for every letter", drawn and not strange, strange)
check("every book has a link to a free library and a note about its voice", all(re.match(r"https://(www\.gutenberg\.org/ebooks/\d+|en\.wikisource\.org/wiki/\S+)$", b["link"]) and b["by"] and len(b["note"]) <= 46 for b in data["books"].values()))
count = collections.Counter(t for m in M for t in m["fits"].split())
check("forty for each day of the week, at least one for every sign", all(count[d] >= 40 for d in morning.DAYS) and all(count[t] for t in tags), {t: count[t] for t in tags if count[t] < 1})

# ---- the calendar of the sky and of the year
near = lambda a, b: abs((a - b + 180) % 360 - 180)
utc = lambda *a: dt.datetime(*a, tzinfo=dt.timezone.utc)
check("the moon is right at known eclipses", all(near(web.moon_angle(t), at) < 1 for t, at in ((utc(2026, 3, 3, 11, 34), 180), (utc(2026, 8, 12, 17, 46), 0), (utc(2026, 8, 28, 4, 13), 180), (utc(2027, 2, 6, 16, 0), 0), (utc(2027, 8, 2, 10, 7), 0), (utc(2024, 4, 8, 18, 18), 0))))
check("the full moon of December 23, 2026 is on that night only", [morning.night_moon(dt.date(2026, 12, d)) for d in (22, 23, 24)] == ["", "fullmoon", ""], [morning.night_moon(dt.date(2026, 12, d)) for d in (22, 23, 24)])
nights = [morning.night_moon(dt.date(2027, 1, 1) + dt.timedelta(days=n)) for n in range(365)]
check("twelve or thirteen of each in a year", {nights.count("fullmoon"), nights.count("newmoon")} <= {12, 13}, (nights.count("fullmoon"), nights.count("newmoon")))
check("the words about the moon tell the same", web.moon(T(2026, 12, 23, 20))[0] == "full moon" and web.moon(T(2026, 12, 27, 20))[2] in (25, 26, 27) and web.moon(T(2027, 1, 7, 15))[0] == "new moon", web.moon(T(2026, 12, 27, 20)))
turn = {d: t for y in (2026, 2027) for d in (dt.date(y, 1, 1) + dt.timedelta(days=n) for n in range(365)) for t, _ in morning.special(d) if t in ("equinox", "longest", "shortest")}
check("spring, summer, fall and winter begin on the right days", sorted(turn.items()) == [(dt.date(2026, 3, 20), "equinox"), (dt.date(2026, 6, 21), "longest"), (dt.date(2026, 9, 22), "equinox"), (dt.date(2026, 12, 21), "shortest"), (dt.date(2027, 3, 20), "equinox"), (dt.date(2027, 6, 21), "longest"), (dt.date(2027, 9, 23), "equinox"), (dt.date(2027, 12, 21), "shortest")], turn)
name = lambda *d: [n for _, n in morning.special(dt.date(*d))]
check("holidays", name(2027, 1, 18) == ["Martin Luther King Day"] and name(2027, 4, 19) == ["Patriots' Day and the marathon"] and name(2027, 11, 25) == ["Thanksgiving"] and name(2026, 12, 31) == ["New Year's Eve"] and name(2027, 3, 28) == ["Easter"] and name(2027, 5, 9) == ["Mother's Day"] and name(2027, 5, 11) == [], name(2027, 4, 19))
check("a season in New England", [t for t, _ in morning.season(dt.date(2026, 12, 28))] == ["winter", "short"] and [t for t, _ in morning.season(dt.date(2027, 6, 20))] == ["summer", "long"] and [t for t, _ in morning.season(dt.date(2027, 10, 9))] == ["autumn"] and morning.season(dt.date(2027, 3, 15)) == [])

# ---- the weather of a day
now = T(2027, 3, 15, 8, 0)                     # a Monday without a season, so the weather can be seen alone
kinds = lambda **w: [t for _, t, _, _ in morning.weather(dict(sky(now, **w), us=True), now)]
check("the weather of the day", kinds(code=0)[:1] == ["sunny"] and "rain" in kinds(rain=[(1, 7)]) and "snow" in kinds(snow=[(1, 7)], temp=28) and "storm" in kinds(gust=55) and kinds(gust=40)[0] == "wind" and "cold" in kinds(temp=15) and "heat" in kinds(temp=95) and "cloud" in kinds(code=3) and "fog" in kinds(code=45) and kinds(code=2) == [], (kinds(code=0), kinds(rain=[(1, 7)]), kinds(code=2)))
check("an hour of rain is not a rainy day", "rain" not in kinds(rain=[(1, 2)]))
check("in the evening it looks at the whole day, not at nothing", isinstance(morning.weather(dict(sky(T(2027, 3, 15, 23, 0), code=0), us=True), T(2027, 3, 15, 23, 0)), list))

# ---- their own plans
plan = lambda *e, at=now: morning.plans([(T(2027, 3, 15, h), whole, t) for h, whole, t in e], at)
check("their plans", plan((10, False, "Bio midterm")) == [("exam", "your midterm at 10 AM")] and plan((14, False, "Dentist")) == [("doctor", "your appointment at 2 PM")] and plan((18, False, "Flight to Denver")) == [("trip", "your flight at 6 PM")] and plan((12, False, "Job interview")) == [("work", "your interview at noon")]
      and plan((0, True, "Moving day")) == [("move", "moving day")] and plan((20, False, "Date with Robin")) == [("date", "your date at 8 PM")] and plan((19, False, "Sam's birthday party")) == [("party", "the party at 7 PM")], plan((10, False, "Bio midterm"), (14, False, "Dentist")))
check("what is over, or means nothing, does not count", plan((6, False, "Exam")) == [] and plan((10, False, "Team sync"), (12, False, "Lunch"), (15, False, "Update the calendar"), (16, False, "Test drive")) == [], plan((10, False, "Team sync"), (16, False, "Test drive")))


async def go():
    t = [T(2026, 12, 27, 23, 10)]
    p = brain(t)
    NET["api.open-meteo.com/v1/forecast"] = lambda q: sky(t[0], code=2)
    m = p.morning
    before = await m.today(); t[0] = T(2026, 12, 28, 7, 30)
    first = await m.today()
    check("somebody looks the evening before: those words are for the evening, the first ones wait", not before["say"].startswith(morning.FIRST), before["say"])
    check("the very first morning begins with its own words", first["say"].startswith(morning.FIRST) and first["why"] == "the first of many mornings", first["say"])
    check("the same words all day long", (await m.today())["id"] == first["id"] and m.due())
    t[0] = T(2026, 12, 29, 1, 0)
    check("at 1 AM it is still that day", m.have()["id"] == first["id"] and not m.due())
    t[0] = T(2026, 12, 29, 8, 0)
    check("at 4 AM a new one begins", m.have() is None and (await m.today())["id"] != first["id"])

    async def on(*when, events=(), **w):
        t[0] = T(*when)
        NET["api.open-meteo.com/v1/forecast"] = lambda q: sky(t[0], **dict({"code": 2}, **w))
        web._cache.clear() if hasattr(web, "_cache") else None
        p.agenda.events = [(b, b + dt.timedelta(hours=1), False, title, "") for b, title in events]
        return await m.today()
    x = await on(2026, 12, 31, 8)
    check("New Year's Eve", x["why"] == "New Year's Eve" and "newyearseve" in x["fits"], x["why"])
    x = await on(2027, 1, 12, 8, events=[(T(2027, 1, 12, 10), "Final exam")])
    check("an exam goes before the weather", x["why"] == "your final at 10 AM" and "exam" in x["fits"], x["why"])
    x = await on(2027, 1, 21, 8)
    check("the full moon", x["why"] == "the full moon tonight" and "fullmoon" in x["fits"], x["why"])
    x = await on(2027, 2, 9, 8, snow=[(0, 9)], temp=27)
    check("a snowy day", x["why"] == "a snowy day" and "snow" in x["fits"], x["why"])
    x = await on(2027, 2, 10, 8, snow=[(0, 9)], temp=27)
    check("snow again: the sign rests", x["why"] != "a snowy day", x["why"])
    x = await on(2027, 3, 15, 8)
    check("a plain Monday", x["why"] == "Monday, a day to begin" and "monday" in x["fits"], x["why"])
    p.memory.add("Robin's birthday is March 23", "Robin")
    x = await on(2027, 3, 23, 8)
    check("a birthday they told the robot about", x["why"] == "Robin's birthday" and "birthday" in x["fits"], x["why"])
    NET["api.open-meteo.com/v1/forecast"] = None
    x = await on(2027, 3, 25, 8)
    t[0] = T(2027, 3, 26, 8); NET["api.open-meteo.com/v1/forecast"] = None
    x = await m.today()
    check("without the internet it is still a Friday", x["why"] == "Friday, a day for each other", x["why"])
    ids = {x["id"]} | {(await m.another())["id"] for _ in range(6)}
    check("another one, and another one", len(ids) == 7, len(ids))

    # ---- the goal and its stars
    n = len(m._book()["stars"])
    check("a goal lived is a star, and only one", (m.lived(), m.lived(), m.have()["done"], len(m.month())) == (n + 1, n + 1, True, 1))
    check("and it can be taken back", m.lived(False) == n and not m.have()["done"])
    m.lived(); old = m.have(); new = await m.another()
    check("another one after that: the star stays, and the new goal is not lived yet", new["goal"] != old["goal"] and not new["done"] and m.page()["stars"] == n + 1)
    check("so that one can become a star, too, and taking it back leaves the first", (m.lived(), m.lived(False), m.lived(False)) == (n + 2, n + 1, n + 1) and m.month()[-1] == old["goal"])
    m._book()["stars"].pop(); m._note(id=old["id"])
    q = lambda wish: p.call("morning_quote", {"wish": wish})
    NET["api.open-meteo.com/v1/forecast"] = lambda q: sky(t[0], code=2)
    t[0] = T(2027, 3, 22, 9)
    a = await q("")
    now_ = m.have()
    check("the quote, the voice and the goal, in this order", has(a, now_["goal"], now_["by"] if now_["by"] != "The Bible" else "the Bible", "exactly") and a.index("exactly") < a.index(now_["goal"][:20]) and not m.due(), a)
    check("what it means", has(await q("what does it mean"), now_["goal"], "Explain"))
    check("the goal alone", has(await q("what's my goal"), now_["goal"], "goal"))
    a = await q("I did it")
    check("done: a star and points", has(a, "star number 1") and p.store.day()[-1]["kind"] == "goal", a)
    check("done twice is no second star", has(await q("done"), "knew it already"))
    check("not done, without pressure", has(await q("I didn\u2019t do it"), "fine") and not m.have()["done"] and has(await q("not done"), "fine") and has(await q("I don't understand it"), "Explain"))
    m.lived()
    check("how many stars", has(await q("how many stars do I have"), "so far: 1", now_["goal"][:20]))
    old = m.have()["id"]
    check("another one by voice", has(await q("another one please"), "exactly") and m.have()["id"] != old)

    # ---- when the robot tells them by itself
    t[0] = T(2027, 3, 23, 7, 45)
    a = await p.call("hello", {"who": ""})
    check("the first good morning brings the words and the goal", has(a, m.have()["goal"], "exactly", "good morning") and not m.due(), a)
    a = await p.call("hello", {"who": ""})
    check("only the first", "WORDS FOR TODAY" not in a, a)
    t[0] = T(2027, 3, 24, 7, 45)
    a = await p.call("my_day", {"moment": "morning"})
    check("the briefing begins with the words", has(a, "WORDS FOR TODAY", "THE DAY:", m.have()["goal"]) and a.index("WORDS") < a.index("THE DAY"), a)
    check("the second briefing is only the day", "WORDS FOR TODAY" not in await p.call("my_day", {"moment": "morning"}))
    t[0] = T(2027, 3, 25, 8, 0)
    a, b = await p.call("calculate", {"question": "2 + 2"}), await p.call("calculate", {"question": "3 + 3"})
    check("another question first: a short offer, once", has(a, "offer them their words") and not has(b, "offer") and m.due(), (a, b))
    check("not when somebody needs help", not has(await p.call("help_now", {"what": "I burned my hand"}), "their words"))
    t[0] = T(2027, 3, 26, 14, 0)
    check("in the afternoon nobody says good morning", not has(await p.call("hello", {"who": ""}), "WORDS FOR TODAY") and not has(await p.call("calculate", {"question": "1 + 1"}), "their words"))
    await m.today()
    t[0] = T(2027, 3, 26, 22, 0)
    now_t = t[0]
    m._note(asked=False); t[0] = (now_t + dt.timedelta(days=1)).replace(hour=0, minute=45)
    check("a late good night, at 12:45 AM: it still asks about the goal", has(await p.call("my_day", {"moment": "good night"}), "without pressure"))
    m._note(asked=False); t[0] = now_t
    a, b = await p.call("my_day", {"moment": "good night"}), await p.call("my_day", {"moment": "good night"})
    check("good night: it asks how the goal went, once", has(a, m.have()["goal"], "without pressure") and not has(b, "without pressure"), (a, b))
    t[0] = T(2027, 3, 27, 9, 0)
    await m.today(); m.lived(); t[0] = T(2027, 3, 27, 22, 0)
    check("no question when the star is there", not has(await p.call("my_day", {"moment": "good night"}), "without pressure"))

    # ---- after the alarm
    said = []
    async def say(text, style="beep", volume=1.0): said.append(text)
    p.room.say = say
    async def quick(*a, **k): return None
    p.room.effect = quick
    real, slept = asyncio.sleep, []
    async def nap(s, r=None):
        slept.append(s); await real(0 if s >= 5 else s); return r
    import clock
    async def alarm(by):
        said.clear()
        item, _ = p.clock.add("wake up", "in 1 minute", kind="alarm")
        t[0] += dt.timedelta(minutes=1)
        stop = asyncio.Event()
        run = asyncio.ensure_future(p.clock.run(stop))
        for _ in range(100):
            await real(0.02)
            if said: break
        asyncio.sleep = nap
        answer = await by()
        for _ in range(20): await real(0.02)
        asyncio.sleep = real
        stop.set(); p.clock.changed.set(); await run
        return answer
    t[0] = T(2027, 3, 29, 6, 59)
    async def button(): p.clock.stop()
    p.last_call = -1e9
    await alarm(button)
    check("alarm off with a button: the Mac says good morning, the words and the goal", len(said) == 2 and has(said[1], "Good morning", m.have()["goal"]) and not m.due(), said)
    t[0] = T(2027, 3, 30, 6, 59)
    a = await alarm(lambda: p.call("reminders", {"action": "stop"}))
    check("alarm off by voice: the robot itself has them in its answer", has(a, "WORDS FOR TODAY", m.have()["goal"]) and len(said) == 1, (a, said))
    check("the Mac alone can tell them, too", has(await p.by_itself("tell me my quote and my goal for the day"), m.have()["goal"]))
    parts = m.alone(m.have()).split("\n")
    check("the Mac takes its time: every part stands alone, with a pause before the next one", parts[0] == "Good morning." and m.have()["goal"] == parts[-1] and len(parts) >= 6 and any(x.startswith("That is from") for x in parts), parts)
    gap = dict(m.have(), say="Do not act as if thou wert going to live ten thousand years. \u2026 Be good."); check("words that are left out are a pause, too", "\u2026" not in m.alone(gap) and "years.\nBe good" in m.alone(gap), m.alone(gap))
    check("a verse is read out in words, never as a time of day", [morning.spoken(x) for x in ("John 1:5", "1 John 4:18", "Psalm 23:4", "Gitanjali 35")] == ["John, chapter 1, verse 5", "First John, chapter 4, verse 18", "Psalm 23, verse 4", "Gitanjali 35"]
          and not [x["from"] for x in m.all if x["by"] == "The Bible" and ":" in m._who(x)], [m._who(x) for x in m.all if x["by"] == "The Bible"][:5])

    # ---- everything fits: the longest words with the longest news
    big = max(m.all, key=lambda x: len(m.words(dict(x, why="Patriots' Day and the marathon"))))
    storms = lambda q: {"features": [warning(t[0], "Blizzard Warning", 1, 20, what="Heavy snow with total accumulations between 14 and 20 inches and winds gusting as high as 60 mph expected along the whole coast and in the city."), warning(t[0], "Coastal Flood Warning", 2, 30)]}
    NET["api.weather.gov/alerts/active"] = storms
    p.memory.add("Sam loves very old trains and hates cilantro more than anything else in the world", "Sam"); p.memory.meet("Sam")
    sizes = {}
    t[0] = T(2027, 4, 2, 8, 0)
    await m.today(); m._note(id=big["id"], told=False)
    a = await p.call("my_day", {"moment": "morning"})
    check("two storm warnings need the room: the day is whole, the words are offered", has(a, "Blizzard", "Coastal Flood", "Wear", "offer them their words") and "WORDS" not in a and m.due(), a)
    for n, (tool, given) in enumerate((("hello", {"who": "Sam"}), ("morning_quote", {"wish": ""}), ("morning_quote", {"wish": "meaning"}))):
        t[0] = T(2027, 4, 5 + n, 8, 0)
        await m.today(); m._note(id=big["id"], told=False); p.store.doc("told", {}).clear()
        a = await p.call(tool, given)
        sizes["%s %s" % (tool, given)] = len(a.encode())
        check("%s with the longest words: nothing is cut (%d bytes)" % (tool, len(a.encode())), len(a.encode()) <= 1000 and big["goal"] in a and quotes.flat(big["say"]).strip() in quotes.flat(a), a)
        if tool == "hello": check("and the storm is told first", has(a, "IMPORTANT", "Blizzard") and a.index("Blizzard") < a.index("WORDS"), a)

    # ---- for the screens
    w = panel.words(m, t[0])
    check("the message for Boop's screen", w["t"] == "words" and w["goal"] == big["goal"] and w["say"] == big["say"] and w["day"] == int(T(2027, 4, 7, 4).timestamp()) and w["good"] in morning.GOOD, w)
    cut = [x["say"][:40] for x in m.all if panel.clip(x["say"], 240) != " ".join(x["say"].split()) or panel.clip(x["goal"], 128) != x["goal"] or panel.clip(x["note"] or x["from"], 52) != (x["note"] or x["from"]) or panel.clip(x["by"], 40) != x["by"]]
    check("no quote, goal or name is cut there", not cut, cut[:4])
    t[0] = T(2027, 4, 20, 9, 0)
    check("nothing chosen yet: an empty message", panel.words(m, t[0]) == {"t": "words", "id": ""})
asyncio.run(go())
done()
