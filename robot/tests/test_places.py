"""Tests places and opening hours, bikes, the emergency guide, airports, the calendar and messages to the phone. No sound, no internet.
Run: ~/homelab/robot/.venv/bin/python tests/test_places.py"""
import asyncio, datetime as dt, json, os, re, tempfile
from pathlib import Path
from pretend import ASKED, NET, brain, check, done, has, store, web
import agenda, guide, nearby, pocket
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


print("-- hours"); hours()
for part in (places, help_, airports, calendar, phone):
    print("--", part.__name__)
    NET.clear(); asyncio.run(part())
done()
