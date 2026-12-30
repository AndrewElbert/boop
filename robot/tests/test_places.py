"""Tests places and opening hours, bikes, the emergency guide, airports, the calendar and messages to the phone. And how web.py asks the internet: lines that stay open,
one question for two who ask the same, what happens on a bad day, and how old a fact may be before nobody tells it any more. No sound, no internet.
Run: ~/homelab/robot/.venv/bin/python tests/test_places.py"""
import asyncio, datetime as dt, json, os, re, tempfile, time
from pathlib import Path
from pretend import ASKED, NET, REAL, brain, check, done, has, sky, store, warning, web
from pretend import HOME as TOWN
from pretend_web import HOME, SPOT, House
import agenda, guide, nearby, outings, outlook, pocket
T = lambda *a: dt.datetime(*a, tzinfo=store.ZONE)
NOW = T(2027, 1, 11, 14, 0)                                      # a Monday


def hours():
    monday, saturday, sunday = NOW.date(), dt.date(2027, 1, 16), dt.date(2027, 1, 17)
    for text, date, want in (("24/7", monday, [(0, 1440)]), ("Mo-Fr 08:00-21:00; Sa,Su 10:00-18:00", monday, [(480, 1260)]), ("Mo-Fr 08:00-21:00; Sa,Su 10:00-18:00", sunday, [(600, 1080)]), ("Mo-Sa 09:00-17:00; Su off", sunday, []),
                             ("Mo-Fr 08:00-12:00,13:00-17:00", monday, [(480, 720), (780, 1020)]), ("08:00-22:00", saturday, [(480, 1320)]), ("Fr-Mo 18:00-02:00", monday, [(1080, 1560)]), ("Mo-Fr 09:00-17:00; PH off", dt.date(2026, 12, 25), []),
                             ("Mo-Su 07:00-23:00; Dec 25 off", monday, None), ("sunrise-sunset", monday, None), ("Mo-Fr 09:00-17:00", saturday, []), ("Mo 10:00-20:00, Tu-Fr 10:00-18:00", monday, [(600, 1200)]), ("Mo-Su,PH 06:00-24:00", dt.date(2026, 12, 25), [(360, 1440)]), ('Mo-Fr 09:00-17:00 "by appointment"', monday, [(540, 1020)])):
        check("hours: %s" % text, nearby.hours_on(text, date) == want, (date, nearby.hours_on(text, date)))
    for text, now, want in (("Mo-Fr 08:00-21:00", NOW, (True, "open until 9 PM")), ("Mo-Fr 08:00-12:00,15:00-19:00", NOW, (False, "closed, opens at 3 PM")), ("Mo-Fr 08:00-13:00", NOW, (False, "closed, opens tomorrow at 8 AM")), ("Sa 10:00-14:00", NOW, (False, "closed, opens Saturday at 10 AM")),
                            ("24/7", NOW, (True, "open around the clock")), ("Su 18:00-02:00", T(2027, 1, 11, 1, 0), (True, "open until 2 AM")), ("", NOW, (None, "hours unknown")), ("Mo-Fr 08:00-24:00", NOW, (True, "open until midnight"))):
        check("open now: %s" % (text or "nothing known"), nearby.open_now(text, now) == want, nearby.open_now(text, now))


async def places():
    p = brain([NOW])
    p.settings["stops"] = [{"station": "place-lech", "route": "Green-E", "way": 0}, {"station": "place-north", "route": "Orange", "way": None}]
    shop = lambda name, lat, lon, **tags: {"type": "node", "lat": lat, "lon": lon, "tags": dict({"name": name}, **{k.replace("__", ":"): v for k, v in tags.items()})}
    found = [shop("Far Drugs", 42.3760, -71.0690, opening_hours="24/7"), shop("Near Drugs", 42.3682, -71.0690, opening_hours="Mo-Fr 08:00-12:00", addr__street="Cambridge Street", addr__housenumber="7"), shop("Odd Drugs", 42.3700, -71.0690)]
    NET["overpass-api.de"] = {"elements": found}
    text = await p.call("nearby", {"what": "the nearest pharmacy"})
    check("the nearest comes first, with street, minutes and hours", re.search(r"Pharmacies near their train stops: Near Drugs at 7 Cambridge Street, \d+ minutes? on foot, closed, opens tomorrow at 8 AM; Odd Drugs, \d+ minutes on foot, hours unknown; Far Drugs", text), text)
    asked = next(q for u, q in reversed(ASKED) if "overpass" in u)["data"]
    check("the question holds only the middle of the stops", "42.3686,-71.0689" in asked and "amenity" in asked and not any("mbta" in u for u, _ in ASKED), asked)
    text = await p.call("nearby", {"what": "pharmacy open now"})
    check("open now means open now", has(text, "Far Drugs", "open around the clock") and "Near Drugs" not in text, text)
    web._cache.clear(); NET["overpass"] = NET["overpass-api.de"] = None
    NET["nominatim"] = lambda q: [{"lat": "42.3685", "lon": "-71.0692", "name": "Reserve Pharmacy", "address": {"road": "Main Street", "house_number": "9"}, "extratags": {"opening_hours": "Mo-Su 08:00-22:00"}}] if q["q"] == "[amenity=pharmacy]" else []
    text = await p.call("nearby", {"what": "pharmacy"})
    check("busy map servers: the reserve answers", has(text, "Reserve Pharmacy at 9 Main Street", "open until 10 PM"), text)
    check("nothing there: it says so", has(await p.call("nearby", {"what": "a violin maker"}), "The map shows no", "another station"), await p.call("nearby", {"what": "a violin maker"}))
    NET["nominatim"] = None
    check("no internet: a sentence, no crash", "It did not work" in await p.call("nearby", {"what": "pizza"}))
    NET["overpass-api.de"] = lambda q: {"elements": [shop("Slice", 42.3735, -71.1190, cuisine="pizza")] if "pizza" in q["data"] else []}
    text = await p.call("nearby", {"what": "pizza", "near": "Harvard"})
    check("near a station", has(text, "Pizza restaurants near Harvard", "Slice, 1 minutes on foot"), text)
    for said, want in (("Harvard station", "Harvard"), ("the North Station stop", "North Station")):
        check("the right station: " + said, (await nearby.center(p.settings, said))[1] == want, await nearby.center(p.settings, said))
    for said, kind in (("ATM", "cash machines"), ("a hardware store", "hardware stores"), ("urgent care", "urgent care clinics"), ("where can I get coffee", "coffee shops"), ("bagels", "bakeries"), ("somewhere to print", "copy shops"), ("bike shop", "bike shops"), ("a bar", "bars"), ("my dog needs a vet", "vets")):
        check("kind: " + said, next((t for t, pattern, _ in nearby.KINDS if re.search(pattern, said.lower())), None) == kind, next((t for t, pattern, _ in nearby.KINDS if re.search(pattern, said.lower())), None))
    base = {"is_installed": 1, "num_ebikes_available": 1}
    NET["station_information"] = {"data": {"stations": [{"station_id": "a", "name": "Empty Square", "lat": 42.3681, "lon": -71.0690}, {"station_id": "b", "name": "Full Street", "lat": 42.3690, "lon": -71.0690}]}}
    NET["station_status"] = {"data": {"stations": [dict(base, station_id="a", num_bikes_available=0, num_docks_available=11), dict(base, station_id="b", num_bikes_available=15, num_docks_available=0)]}}
    text = await p.call("nearby", {"what": "a bike"}); check("bikes: only stations that have one", has(text, "Full Street", "15 bikes (1 electric)") and "Empty Square" not in text, text)
    text = await p.call("nearby", {"what": "where can I return my bike"}); check("docks: only stations with a free one", has(text, "Empty Square", "11 free docks") and "Full Street" not in text, text)
    p.settings["stops"] = []; check("no stops: the middle of the town", (await nearby.center(p.settings, "me"))[1] == "the middle of Boston")


async def help_():
    p = brain([NOW]); quiet = []
    async def hush(): quiet.append(1)
    p.room.hush = hush
    for e in guide.entries():
        text = guide.answer(e["name"])[0]
        check("guide: %s" % e["name"], guide.find(e["name"]) is not None and guide.find(e["name"])["name"] == e["name"] and len(text.encode()) < 900 and e["from"] and all(u.startswith("https://") for u in e["from"]), (guide.find(e["name"]) or {}).get("name"))
    for said, want in {"my grandma is choking": "choking", "the baby is choking on a grape": "a choking baby", "he's not breathing": "CPR", "he won't wake up": "CPR", "cut my finger": "a small cut", "cut my finger and it's bleeding a lot": "heavy bleeding", "my nose is bleeding": "a nosebleed", "I burned my hand on the stove": "a burn",
                       "the pan is on fire": "a pan on fire", "I smell something burning": "a fire", "I smell gas": "a gas smell", "the carbon monoxide alarm is going off": "a carbon monoxide alarm", "smoke detector chirps": "a chirping alarm", "bee sting and my throat is swelling": "a severe allergy", "chest pain": "a possible heart attack",
                       "his face is drooping": "a possible stroke", "she took too many pills": "poison", "my dog ate chocolate": "a pet that ate something bad", "I want to die": "a hard time", "I can't go on": "a hard time", "I'm having a hard time": "a rough time", "I am going through a really rough time right now": "a rough time", "I feel so lonely": "a rough time", "my brother is depressed": "a rough time", "I'm not okay": "a rough time",
                       "I'm not okay, the carbon monoxide alarm is beeping": "a carbon monoxide alarm", "I feel numb on one side of my face": "a possible stroke", "my left arm suddenly feels weak": "a possible stroke", "she suddenly can't speak right": "a possible stroke", "half of his face is numb": "a possible stroke", "the power is out": "a power cut", "is the food in the fridge okay, the power was off": "food after a power cut", "a pipe burst": "a water leak",
                       "the pipes are frozen": "frozen pipes", "how hot must chicken be": "safe cooking temperatures", "is the pizza from Tuesday still good": "leftovers", "my car was towed": "a towed car", "someone from the bank is calling, is it a scam": "a possible scam", "where is my phone": "a lost phone", "I fell down the stairs": "a broken bone or a bad fall"}.items():
        got = guide.find(said); check("help: " + said, got and got["name"] == want, got and got["name"])
    for said in ("how do I fold a shirt", "what is a normal blood pressure", "tell me a joke", "I am bored", "I'm having a hard time opening this jar", "I have a hard time with the new door", "I had a hard time finding you", "I'm not okay with pineapple on pizza", "the battery feels empty", "the signal is weak in half of the house", "the wifi is weak on this side", "my leg fell asleep", "I can't go on vacation this year"):
        check("no wrong help: " + said, guide.find(said) is None, (guide.find(said) or {}).get("name"))
    text = await p.call("help_now", {"what": "I feel strange"}); check("nothing fits: it is honest, and names 911", has(text, "no checked steps", "911", "never make up"), text)
    played = []
    async def play(*a): played.append(a); return ""
    real, p.room.play = asyncio.sleep, play
    asyncio.sleep = lambda s: real(0)
    try:
        text = await p.call("help_now", {"what": "she collapsed and is not breathing"}); await p.beating
    finally:
        asyncio.sleep = real
    check("CPR: steps first, everything else quiet, then the beat", has(text, "EMERGENCY", "Call 911 now", "at least 2 inches", "ticks") and quiet and played and "CPR" in played[0][1] and len(text.encode()) < 1000, (len(text.encode()), played, text))
    n = len(quiet); await p.call("help_now", {"what": "a small cut"}); check("a small cut does not stop the rain", len(quiet) == n)


async def airports():
    NET["nasstatus"] = """<AIRPORT_STATUS_INFORMATION><Delay_type><Name>Ground Delay Programs</Name><Ground_Delay_List><Ground_Delay><ARPT>SFO</ARPT><Reason>low ceilings</Reason><Avg>54 minutes</Avg><Max>3 hours</Max></Ground_Delay></Ground_Delay_List></Delay_type>
      <Delay_type><Name>General Arrival/Departure Delay Info</Name><Arrival_Departure_Delay_List><Delay><ARPT>BOS</ARPT><Reason>WX:Wind</Reason><Arrival_Departure Type="Departure"><Min>31 minutes</Min><Max>45 minutes</Max><Trend>Increasing</Trend></Arrival_Departure></Delay></Arrival_Departure_Delay_List></Delay_type>
      <Delay_type><Name>Airport Closures</Name><Airport_Closure_List><Airport><ARPT>SAN</ARPT><Reason>!SAN SAN AD AP CLSD TO NON SKED TRANSIENT GA ACFT EXC PPR</Reason></Airport><Airport><ARPT>TEX</ARPT><Reason>snow removal</Reason><Reopen>6 PM</Reopen></Airport></Airport_Closure_List></Delay_type></AIRPORT_STATUS_INFORMATION>"""
    p = brain([NOW])
    for said, *want in (("delays at Logan airport", "Logan airport: departures are 31 minutes to 45 minutes late", "wind"), ("is my flight to San Francisco late", "54 minutes on average", "low ceilings"), ("SAN airport", "San Diego airport: no general delays"), ("TEX airport", "closed because of snow removal", "6 PM"), ("are there airport delays", "Logan airport"), ("Aspen airport", "only know the big airports")):
        text = await p.call("look_up", {"question": said}); check("airport: " + said, has(text, *want) and "San Diego" not in text or said.startswith("SAN") and has(text, *want), text)


ICS = """BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//test//test//EN\r\n%s\r\nEND:VCALENDAR\r\n"""
def event(uid, title, start, end="", more=""):
    return "\r\n".join(l for l in ("BEGIN:VEVENT", "UID:%s" % uid, "DTSTAMP:20260101T000000Z", start, end, "SUMMARY:%s" % title, more, "END:VEVENT") if l)


async def calendar():
    folder = Path(tempfile.mkdtemp(prefix="robot-test-")); now = [NOW]
    p = brain(now); me = p.agenda = agenda.Agenda(p.store, folder / "calendars.txt")
    check("nothing connected: silent in the plan, and it says how", await me.day(NOW.date(), NOW) == "" and "robot calendar" in await me.find("dentist", NOW))
    text = ICS % "\r\n".join((
        event("1", "Dentist", "DTSTART;TZID=America/New_York:20270111T153000", "DTEND;TZID=America/New_York:20270111T161500", "LOCATION:7 Main Street\\, Boston\\, MA"), event("2", "Standup", "DTSTART;TZID=America/New_York:20260901T090000", "DTEND;TZID=America/New_York:20260901T091500", "RRULE:FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR\r\nLOCATION:https://zoom.us/j/1"),
        event("3", "Mom's birthday", "DTSTART;VALUE=DATE:20270111", "DTEND;VALUE=DATE:20270112"), event("4", "Old thing", "DTSTART:20200101T100000Z", "DTEND:20200101T110000Z"), event("5", "Called off", "DTSTART:20270111T220000Z", "DTEND:20270111T230000Z", "STATUS:CANCELLED"),
        event("6", "Flight to Denver", "DTSTART:20270215T140000Z", "DTEND:20270215T183000Z"), event("7", "Trip", "DTSTART;VALUE=DATE:20270109", "DTEND;VALUE=DATE:20270114"), event("8", "Ended series", "DTSTART:20200101T100000Z", "DTEND:20200101T110000Z", "RRULE:FREQ=DAILY;UNTIL=20210101T000000Z")))
    short = agenda.slim(text, NOW.date()); check("old dates are left out before reading", "Old thing" not in short and "Ended series" not in short and "Standup" in short and "END:VCALENDAR" in short)
    links = {"https://calendar.example.com/private/one.ics": text}; real = agenda._fetch
    def fetch(link):
        if links[link] is None: raise OSError(link)
        return links[link]
    agenda._fetch = fetch
    try:
        (folder / "calendars.txt").write_text("https://calendar.example.com/private/one.ics\n")
        text = await me.day(NOW.date(), NOW)
        check("today: what is over is gone, the place is short, all day comes along", text == "Calendar: all day: Trip; all day: Mom's birthday; 3:30 PM: Dentist (7 Main Street)." or has(text, "all day: Trip", "all day: Mom's birthday", "3:30 PM: Dentist (7 Main Street)") and not has(text, "Standup") and "Called off" not in text, text)
        text = await me.day(NOW.date() + dt.timedelta(days=1), NOW); check("tomorrow: the weekly date, online", has(text, "9 AM: Standup (online)", "Trip") and "Dentist" not in text, text)
        text = await me.day(dt.date(2027, 1, 16), NOW); check("an empty day", text == "The calendar is empty.", text)
        text = await p.call("my_day", {"appointment": "dentist"}); check("find a date", has(text, "3:30 PM: Dentist") and "Standup" not in text, text)
        text = await p.call("my_day", {"appointment": "my flight"}); check("find one far ahead, in local time", has(text, "Monday, February 15, 9 AM: Flight to Denver"), text)
        check("find nothing", "nothing like that" in await p.call("my_day", {"appointment": "haircut"}))
        text = await p.call("my_day", {"which_day": "tomorrow"}); check("the day plan has the calendar", has(text, "Standup"), text)
        links["https://calendar.example.com/private/one.ics"] = None; await me.refresh()
        check("the calendar's server is down: old dates stay, and no log knows the link", has(await me.day(NOW.date(), NOW), "Dentist") and "example" not in me.problem, me.problem)
    finally:
        agenda._fetch = real
    for said, want in ((" webcal://p1.icloud.com/x/abc \n", "https://p1.icloud.com/x/abc"), ("<https://calendar.google.com/calendar/ical/a/private-1/basic.ics>", "https://calendar.google.com/calendar/ical/a/private-1/basic.ics"), ("hello", None), ("http://unsafe.example.com/a.ics", None)):
        check("link: %r" % said.strip()[:30], agenda.clean_link(said) == want, agenda.clean_link(said))


async def phone():
    p = brain([NOW]); me, sent = p.pocket, []
    names = lambda: [t["name"] for t in p.listing()]
    check("not connected: the robot does not know the tool", "to_phone" not in names() and not me.ready and str(me.file).startswith(str(p.store.folder)), me.file)
    check("not connected: it says how", has(await p.call("to_phone", {"text": "hi"}), "robot phone-alerts") and not await me.missed("x"))
    me.file.write_text("robot-abcde-fghjk\n"); me._post = sent.append
    check("connected: now it does", "to_phone" in names())
    await p.call("lists", {"action": "add", "items": "milk, eggs"})
    text = await p.call("to_phone", {"text": "my shopping list"}); check("a whole list", has(text, "shopping list, 2 things") and sent[-1]["message"] == "- milk\n- eggs" and sent[-1]["title"] == "Shopping list", (text, sent))
    text = await p.call("to_phone", {"text": "The dentist is at 7 Main Street."}); check("a text", sent[-1]["message"] == "The dentist is at 7 Main Street." and "robot-abcde" not in text, (text, sent[-1]))
    real = asyncio.sleep; asyncio.sleep = lambda s: real(0); sent.clear()
    try:
        text = await p.call("to_phone", {"ring": True}); await p.ringing_phone
    finally:
        asyncio.sleep = real
    check("ring: six loud messages", len(sent) == 6 and all(m["priority"] == 5 for m in sent) and "android.com" in text, (len(sent), text))
    check("a missed reminder", await p.clock.away("Here is your reminder: tea.") and sent[-1]["message"] == "Here is your reminder: tea.")
    def broken(body): raise OSError("robot-abcde-fghjk")
    me._post = broken; text = await p.call("to_phone", {"text": "hi"}); check("no internet: a sentence without the channel's name", has(text, "did not get out") and "abcde" not in text, text)


# ---------------------------------------------------------------- how the brain asks the internet
def fresh():
    """Nothing is remembered, and no line is open."""
    web._cache.clear()
    for _, _, line in web._lines.pop(SPOT, []):
        line.close()
    House.seen, House.lines, House.slow = [], 0, 0.3


async def ask(name, **more):
    """-> the answer, or what the robot would say about the trouble"""
    try:
        return (await web.get(HOME + name, **{"keep": 0, **more})).decode()
    except web.Trouble as e:
        return "TROUBLE " + str(e)


async def lines():
    fresh()
    got = [await ask(n) for n in ("plain", "packed", "pieces", "moved", "404", "plain")]
    check("the answers are right, packed or in pieces", got[:3] == ["hello", "x" * 5000, "hello there"], got)
    check("it asks for packed answers", House.packs)
    check("somebody who moved is found again", got[3] == "hello" and ("plain", 1) in House.seen, House.seen)
    check("all of that went over one line, also after an error", House.lines == 1 and "404" in got[4] and got[5] == "hello", (House.lines, got[4:]))
    await asyncio.gather(*(ask("slow", params={"n": n}) for n in range(3)))
    check("three questions at once take three lines", House.lines == 3, House.lines)
    await asyncio.gather(*(ask("slow", params={"n": n}) for n in range(3, 6)))
    check("the next three take the same ones", House.lines == 3, House.lines)

    fresh()
    await ask("bye"), await ask("bye")
    check("who says that he hangs up gets a new line next time", House.lines == 2 and not web._lines.get(SPOT), House.lines)
    fresh()
    await ask("hangup"); await asyncio.sleep(0.1)
    check("who hangs up without a word, too", await ask("plain") == "hello" and House.lines == 2, House.lines)
    fresh()
    got = [await ask("rude"), await ask("rude")]
    check("hung up in the very moment of the question: it is asked once more", got == ["hello", "hello"] and [n for _, n in House.seen] == [1, 1, 2], House.seen)

    for name, change in {"a line that was quiet for too long is not used": lambda at, clock, line: (at - web.IDLE - 1, clock - web.IDLE - 1, line),
                         "a line from before the Mac slept is not used": lambda at, clock, line: (at, clock - 30, line)}.items():
        fresh()
        await ask("plain")
        web._lines[SPOT] = [change(*x) for x in web._lines[SPOT]]
        check(name, await ask("plain") == "hello" and House.lines == 2, House.lines)
    fresh()
    await ask("plain")
    old = web._lines[SPOT][0][2]
    web._lines[("http", "elsewhere", 80)] = [(time.monotonic() - web.IDLE - 1, time.time(), old)]
    web._lines[SPOT] = []
    await ask("plain")
    check("lines that nobody wants any more are hung up", not web._lines[("http", "elsewhere", 80)] and old.sock is None)
    fresh()
    check("a question with a body", (await ask("post", body={"a": 1})) == 'application/json {"a": 1}')


async def bad_days():
    fresh()
    for name, what in {"half": "half an answer", "torn": "a packed answer without its end", "circle": "somebody who sends us in circles"}.items():
        got = await ask(name, keep=600)
        check(what + " is no answer, and nobody remembers it", got.startswith("TROUBLE I can't reach") and not web._cache, got[:80])
    check("a small packet that becomes huge is cut", len(await web.get(HOME + "bomb", keep=0)) == web.MOST)
    check("too many questions", "too often" in await ask("429"))

    fresh()
    key = HOME + "slow"
    remember = lambda age: web._cache.__setitem__(key, (time.time() - age, b"old"))
    remember(700)
    House.slow, web.PATIENCE, begin = 0.6, 0.2, time.monotonic()
    got, took = await ask("slow", keep=600), time.monotonic() - begin
    check("a slow day: the older answer comes after a short wait", got == "old" and took < 0.5, (got, took))
    await asyncio.sleep(0.6)
    check("and the new one is there for the next question", (await ask("slow", keep=600)).startswith("late") and len(House.seen) == 1, House.seen)
    remember(700)
    check("where an older answer is not allowed, it waits", (await ask("slow", keep=600, old_ok=False)).startswith("late"))
    remember(700)
    check("nor when it is older than allowed", (await ask("slow", keep=600, old_ok=650)).startswith("late"))
    remember(700)
    check("but a bit younger it is", await ask("slow", keep=600, old_ok=750) == "old")
    await asyncio.sleep(0.6)

    for name, want in {"503": "old", "429": "old", "404": "TROUBLE That website said no, with error 404."}.items():
        web._cache[HOME + name] = (time.time() - 700, b"old")
        got = await ask(name, keep=600)
        check("an older answer when they say %s: %s" % (name, "yes" if want == "old" else "no, the question was wrong"), got == want, got)
    web._cache[HOME + "503"] = (time.time() - 700, b"old")
    check("trains and warnings never get an old answer", "error 503" in await ask("503", keep=600, old_ok=False))


async def together():
    fresh()
    got = await asyncio.gather(*(ask("slow", keep=600) for _ in range(5)))
    check("five who ask the same at the same moment: one question", len(House.seen) == 1 and got == ["late 1"] * 5, (House.seen, got))
    fresh()
    first, second = asyncio.ensure_future(ask("slow", keep=600)), asyncio.ensure_future(ask("slow", keep=600))
    await asyncio.sleep(0.1)
    first.cancel()
    check("one of them gives up, the other still gets it", await second == "late 1", House.seen)
    fresh()
    try:
        await asyncio.wait_for(ask("slow", keep=600), 0.1)
    except asyncio.TimeoutError:
        pass
    await asyncio.sleep(0.4)
    check("all give up: the answer waits for the next one who asks", await ask("slow", keep=600) == "late 1" and len(House.seen) == 1, House.seen)

    fresh()
    web._cache[HOME + "plain"] = (time.time() - 400, b"old")
    check("an answer in its second half is still good", await ask("plain", keep=600) == "old")

    async def ahead():
        web.EARLY.set(True)
        return await ask("plain", keep=600)
    check("who fetches ahead renews it", await asyncio.ensure_future(ahead()) == "hello" and not web.EARLY.get())

    fresh()
    House.slow = 0.8
    jobs = [asyncio.ensure_future(ask("slow", params={"n": n})) for n in range(20)]
    await asyncio.sleep(0.2)
    begin = time.monotonic()
    await asyncio.to_thread(time.sleep, 0)
    check("twenty slow websites do not hold up the other threads of the brain", time.monotonic() - begin < 0.3, time.monotonic() - begin)
    await asyncio.gather(*jobs)


TODAY, PAUSE, CALLS = dt.datetime.now(store.ZONE), [0.0], []
game = {"strHomeTeam": "Boston Celtics", "strAwayTeam": "Miami Heat", "intHomeScore": "99", "intAwayScore": "98", "strStatus": "FT", "strTimestamp": "2026-12-27T23:00:00"}
NEWS = "<rss>%s</rss>" % "".join("<item><title>%s - The Paper</title></item>" % x for x in ("Celtics beat Heat in a wild last minute", "Tatum returns and scores forty points", "Who can stop this Boston team now"))
WORLD = {"open-meteo.com/v1/forecast": sky(TODAY), "api.weather.gov": {"features": [warning(TODAY, "Wind Advisory", -1, 9)]}, "nhle.com": {"games": [
             {"awayTeam": {"name": {"default": "Bruins"}, "score": 2}, "homeTeam": {"name": {"default": "Kraken"}, "score": 1}, "startTimeUTC": "2026-12-28T00:00:00Z", "gameState": "LIVE"}]},
         "searchteams": {"teams": [{"strTeam": "Boston Celtics", "idTeam": "1"}]}, "eventslast": {"results": [game]}, "eventsnext": {"events": []}, "eventsday": {"events": [game]}, "news.google": NEWS,
         "satellites/25544": {"latitude": -35.2, "longitude": -120.4, "altitude": 420, "velocity": 27600}, "coordinates/": {"country_code": "??"}, "mbta.com/alerts": {"data": []}, "nycfunevents": {"result": {"structuredContent": {"events": []}}},
         "mbta.com/predictions": {"data": [{"attributes": {"direction_id": way, "departure_time": (TODAY + dt.timedelta(minutes=9 + way)).isoformat()}, "relationships": {"route": {"data": {"id": "Orange"}}, "stop": {"data": {"id": "place-north"}},
                                            "trip": {"data": {"id": to}}}} for way, to in enumerate(("Forest Hills", "Oak Grove"))], "included": [{"type": "trip", "id": to, "attributes": {"headsign": to}} for to in ("Forest Hills", "Oak Grove")]}}


def pretended(url, seconds, body=None):
    """Instead of web._get: an answer from WORLD after a pause. None: this service is down."""
    part = next(p for p in WORLD if p in url)
    CALLS.append(part)
    time.sleep(PAUSE[0] if not callable(WORLD[part]) else 0)
    answer = WORLD[part]() if callable(WORLD[part]) else WORLD[part]
    if answer is None:
        raise OSError("down")
    return answer.encode() if isinstance(answer, str) else json.dumps(answer).encode()


async def timed(work):
    web._cache.clear(); CALLS.clear()
    begin = time.monotonic()
    return await work, time.monotonic() - begin


async def ages():
    """A service is down. How old may its last answer be?"""
    for name, limit, ask_it in (("storm warnings", 900, lambda: outlook.warnings(TOWN, TODAY)), ("the weather now", 3600, lambda: web.weather(TOWN)), ("a game that is still playing", 300, lambda: web.sports("nhl", store.ZONE)),
                                ("where the space station is", 5, web.space_station), ("the list of events, by its owner's rules", 900, lambda: outings.ask("search_events"))):
        told = []
        for age in (limit - 1, limit + 1):
            web._cache.clear()
            await ask_it()
            good = dict(WORLD)
            WORLD.update(dict.fromkeys(WORLD))
            web._cache.update({k: (at - age, v) for k, (at, v) in web._cache.items()})
            try:
                told.append(bool(await ask_it()))
            except web.Trouble:
                told.append(False)
            WORLD.update(good)
        check("%s: not older than %d seconds" % (name, limit), told == [True, False], told)


async def side_by_side():
    """Questions to different houses do not wait for each other."""
    PAUSE[0] = 0.2
    text, took = await timed(web.sports("celtics", store.ZONE))
    check("a team: the headlines come while the games are looked up", took < 0.55 and has(text, "Boston Celtics 99", "Celtics beat Heat"), (took, text))
    text, took = await timed(web.sports("nba", store.ZONE))
    check("a league: today, yesterday and the headlines at once", took < 0.35 and len(CALLS) == 3 and text.count("Boston Celtics 99") == 2, (took, CALLS, text))
    PAUSE[0] = 0.0

    text, _ = await timed(web.space_station())
    check("the space station over the ocean", has(text, "is over the ocean right now", "35 degrees south", "120 degrees west"), text)
    WORLD["coordinates/"] = {"country_code": "CL"}
    check("over a country", has((await timed(web.space_station()))[0], "over country code CL right now"))
    WORLD["coordinates/"] = None
    text, _ = await timed(web.space_station())
    check("nobody knows what is below it: then it does not talk of an ocean", has(text, "is right now, at 35") and "over" not in text, text)
    WORLD["satellites/25544"], WORLD["coordinates/"] = (lambda position: lambda: time.sleep(0.4) or position)(WORLD["satellites/25544"]), lambda: time.sleep(1.5)
    text, took = await timed(web.space_station(1))
    check("a slow day: so many seconds, not longer", 0.9 < took < 1.4 and "over" not in text, (took, text))


async def ahead():
    """He wakes up, and what people ask most is fetched while they still speak."""
    COMMON = ["api.weather.gov", "mbta.com/alerts", "mbta.com/predictions", "open-meteo.com/v1/forecast"]
    p = brain([TODAY]); p.settings["stops"] = [{"station": "place-north", "route": "Orange", "way": None}]
    web._cache.clear(); CALLS.clear(); PAUSE[0] = 0.3
    p.nerve.tell("woke"); p.nerve.tell("state", "connecting"); p.nerve.tell("state", "listening")
    await asyncio.sleep(0.5)                                         # nobody asks faster than that
    check("he wakes up: the weather, warnings, their trains and the news about them are fetched, all at once and only once", sorted(CALLS) == COMMON and p.ahead.done(), CALLS)
    CALLS.clear(); begin, told = time.monotonic(), []
    for tool, given in (("weather", {}), ("trains", {}), ("trains", {"what": "alerts"}), ("hello", {}), ("my_day", {"moment": "leaving"})):
        told.append(await p.call(tool, given))
    took = time.monotonic() - begin
    check("then weather, trains, hello and my_day wait for nobody", not CALLS and took < 0.25 and has(told[0], "Wind Advisory") and has(told[1], "Forest Hills", "in 9 minutes") and has(told[2], "no delays"), (took, CALLS, told[:3]))
    older = lambda s: web._cache.update({k: (at - s, v) for k, (at, v) in web._cache.items()})
    older(7); p.nerve.tell("state", "speaking"); p.nerve.tell("state", "listening"); await asyncio.sleep(0.4)
    check("the talk goes on: not again within half a minute", not CALLS, CALLS)
    p.ahead_at -= 31; p.nerve.tell("heard", "hello"); p.nerve.tell("state", "speaking"); p.nerve.tell("state", "idle"); await asyncio.sleep(0.1)
    check("and only when somebody can ask", not CALLS, CALLS)
    p.nerve.tell("state", "listening"); await asyncio.sleep(0.4)
    check("later only what has lived for half of its time: the trains", CALLS == ["mbta.com/predictions"], CALLS)
    older(301); CALLS.clear(); p.ahead_at -= 31; p.nerve.tell("woke"); await asyncio.sleep(0.4)
    check("after five minutes all of it", sorted(CALLS) == COMMON, CALLS)

    good = dict(WORLD); WORLD.update(dict.fromkeys(WORLD)); web._cache.clear(); p.ahead_at = -1e9; PAUSE[0] = 0
    p.nerve.tell("woke"); await asyncio.sleep(0.1)
    check("no internet: nothing breaks", p.ahead.done() and not p.ahead.exception() and "It did not work" in await p.call("trains", {}))
    WORLD.update(good); CALLS.clear()
    empty = brain([TODAY], home=None); empty.nerve.tell("woke"); await asyncio.sleep(0.1)
    check("no town and no stops are known: nobody is asked", not CALLS and empty.ahead.done() and not empty.ahead.exception(), CALLS)


TOWNS = {"Concord": [("California", "US", 128667, 37.98, -122.03), ("North Carolina", "US", 87696, 35.41, -80.58), ("New Hampshire", "US", 43976, 43.21, -71.54), ("Massachusetts", "US", 16810, 42.46, -71.35)],
         "Quincy": [("Illinois", "US", 40780, 39.94, -91.41), ("Massachusetts", "US", 93618, 42.25, -71.00)], "Salem": [("Tamil Nadu", "IN", 917414, 11.65, 78.16), ("Oregon", "US", 175535, 44.94, -123.04), ("Massachusetts", "US", 42869, 42.52, -70.90)],
         "Berlin": [("State of Berlin", "DE", 3426354, 52.52, 13.41), ("New Hampshire", "US", 9367, 44.47, -71.19), ("Massachusetts", "US", 2422, 42.38, -71.64)],
         "Springfield": [("Missouri", "US", 170188, 37.22, -93.30), ("Illinois", "US", 114394, 39.80, -89.64), ("Massachusetts", "US", 154341, 42.10, -72.59)], "Boston": [("Massachusetts", "US", 653833, 42.36, -71.06), ("New York", "US", 8049, 42.63, -78.74)]}


async def next_door():
    """Which town do they mean? Names, sizes and places as Open-Meteo told them on 2026-12-29. Asked aloud "What's the weather?" that day, he told it for a town 700 miles away with the same name."""
    asked = []

    def towns(url, seconds, body=None):
        if "geocoding" not in url: return pretended(url, seconds, body)
        name = next((n for n in TOWNS if "name=%s&" % n in url), ""); asked.append(url)
        return json.dumps({"results": [{"name": name, "admin1": a, "country_code": c, "population": p, "latitude": y, "longitude": x, "timezone": "America/New_York"} for a, c, p, y, x in TOWNS.get(name, [])]}).encode()
    web._get = towns; web._cache.clear(); PAUSE[0] = 0
    here = {n: (s["region"], s["others"]) for n, s in [(n, await web.find_place(n, TOWN)) for n in TOWNS]}
    check("without a state it is the town next door, and nobody asks back", [here[n] for n in ("Concord", "Quincy", "Salem", "Boston")] == [("Massachusetts", [])] * 4, here)
    check("  but Berlin stays in Germany", here["Berlin"][0] == "State of Berlin", here["Berlin"])
    check("  two hours away it is still the nearer one, and he asks whether that is right", here["Springfield"] == ("Massachusetts", ["Missouri", "Illinois"]), here["Springfield"])
    check("  whoever says the state gets that one", [(await web.find_place(w, TOWN))["region"] for w in ("Concord, California", "Concord CA", "Salem, Oregon")] == ["California", "California", "Oregon"])
    check("  and while no home is known, the service decides", (await web.find_place("Concord"))["region"] == "California" and all("count=100" in u for u in asked), asked[:2])
    p = brain([TODAY]); CALLS.clear()
    text = await p.call("weather", {"place": "Concord"})
    check("the weather of the town next door, without a question back", has(text, "Concord, Massachusetts") and "towns with that name" not in text, text)
    web._cache.clear(); CALLS.clear(); p.nerve.tell("woke"); await asyncio.sleep(0.1)
    check("  the next time he hears his name it is looked up with the one at home", CALLS.count("open-meteo.com/v1/forecast") == 2, CALLS)
    CALLS.clear(); await p.call("weather", {"place": "Concord"})
    check("  so the answer waits for nobody", not CALLS, CALLS)
    p.town = p.town[0], p.town[1] - 90000; web._cache.clear(); p.ahead_at = -1e9; p.nerve.tell("woke"); await asyncio.sleep(0.1)
    check("  and a day later only the one at home", CALLS.count("open-meteo.com/v1/forecast") == 1, CALLS)
    await p.call("weather", {"place": "Boston"}); check("  home by its name is home", p.town[1] < time.monotonic() - 86400 and CALLS.count("open-meteo.com/v1/forecast") == 1, CALLS)
    web._get = pretended


print("-- hours"); hours()
for part in (places, help_, airports, calendar, phone):
    print("--", part.__name__)
    NET.clear(); asyncio.run(part())
web.get = REAL
for part in (lines, bad_days, together):
    print("--", part.__name__)
    asyncio.run(part())
web._get, web.PATIENCE = pretended, 1.5
for part in (ages, side_by_side, ahead, next_door):
    print("--", part.__name__)
    asyncio.run(part())
done()
