"""Tests what Boop's own screen gets to know (panel.py), and plays with the screen program itself. No internet, no sound. Run: .venv/bin/python tests/test_panel.py"""
import asyncio, base64, datetime as dt, json, os, re, shutil, subprocess, tempfile, time
from pathlib import Path
from pretend import NET, brain, check, done, has, sky
import outings, panel, remote, soul

ROOT = Path(__file__).resolve().parent.parent
HOME = {"name": "Boston", "lat": 42.35, "lon": -71.06}
NOW = dt.datetime(2026, 12, 29, 16, 45, tzinfo=dt.timezone(dt.timedelta(hours=-5)))


# ---------------------------------------------------------------- words that fit into the space on the screen
check("short words stay", panel.clip("Oak Grove", 26) == "Oak Grove")
check("long words are cut at a space", panel.clip("Medford and Tufts University Station", 26) == "Medford and Tufts…", panel.clip("Medford and Tufts University Station", 26))
check("letters with accents count as they are stored", all(len(panel.clip(t, 24).encode()) < 24 for t in ("Привет, как дела сегодня", "é" * 40, "“Quoted” words… and more words")))
check("nothing is nothing", panel.clip(None, 10) == "" and panel.clip("  a \n b ", 10) == "a b")

# ---------------------------------------------------------------- the weather
S = lambda **k: panel.sky(dict(sky(NOW, **k), us=True, utc_offset_seconds=-18000), HOME)
check("rain that has begun", S(rain=[(-1, 3)])["say"] == "Rain until about 7:45 PM", S(rain=[(-1, 3)])["say"])
check("rain later", has(S(rain=[(3, 5)])["say"], "Rain from 7:45 to 9:45 PM") and S(rain=[(3, 5)])["brief"] == "Rain from 7:45 PM", S(rain=[(3, 5)]))
check("rain tomorrow says so", S(rain=[(13.25, 19.25)])["say"] == "Rain tomorrow from 6 AM to noon", S(rain=[(13.25, 19.25)])["say"])
W = lambda *spans, at=NOW: panel.wet(dict(sky(at, rain=spans), us=True, utc_offset_seconds=-18000))
check("a long rain gets its real end, with the day", [W((-1, 20)), W((-1, 11)), W((3, 27)), W((-1, 80)), W((8, 80))] == [
    ("Rain until about tomorrow 1 PM", "Rain until tomorrow"), ("Rain until about 4 AM", "Rain until 4 AM"), ("Rain from 7:45 PM to tomorrow 8 PM", "Rain from 7:45 PM"),
    ("Rain all day and all night", "Rain all day"), ("Rain tomorrow from midnight", "Rain from midnight")], [W((-1, 20)), W((-1, 11)), W((3, 27)), W((-1, 80)), W((8, 80))])
check("a rain until the next night", [W((13.25, 34.25))[0], W((-1, 13.25), at=NOW.replace(hour=10))[0], W((3, 12))[0]] == ["Rain tomorrow from 6 AM into the night", "Rain until about midnight", "Rain from 7:45 PM to 5 AM"],
      [W((13.25, 34.25))[0], W((-1, 13.25), at=NOW.replace(hour=10))[0], W((3, 12))[0]])
check("on and off is only in the long text", W((8, 10), (13, 15))[0].startswith("On and off rain") and W((8, 10), (13, 15))[1] == "Rain from midnight", W((8, 10), (13, 15)))
check("every text fits on the small screen", all(len(panel.clip(x, 200)) <= n for spans in ([(1, 3)], [(3, 40)], [(15, 30)], []) for x, n in zip(W(*spans), (40, 24))), [W(*spans) for spans in ([(1, 3)], [(3, 40)], [(15, 30)], [])])
check("umbrella for rain, coat for snow or cold", [S(rain=[(1, 3)])["take"], S(snow=[(1, 3)], temp=30)["take"], S(temp=20)["take"], S(temp=60)["take"]] == ["umbrella", "coat", "coat", ""])
check("a dry evening", S(temp=40)["say"] == "Dry tonight, down to 40°" and S(temp=40)["brief"] == "Cloudy, low 40°", S(temp=40))
check("feels like only when it matters", S(temp=40, feels=30)["more"] == "feels like 30°" and S(temp=40, feels=39)["more"] == "wind 8 mph")
row = S(rain=[(3, 5)])["rows"]
check("six rows, two hours apart, in the right time zone", len(row) == 6 and row[1]["at"] - row[0]["at"] == 7200 and dt.datetime.fromtimestamp(row[0]["at"], NOW.tzinfo).hour == 17, row[:2])

# ---------------------------------------------------------------- trains
t0 = NOW.timestamp()
BOARD = [{"color": "#00843d", "line": "Green Line", "route": "Green-E", "to": "Heath Street", "stops": [{"name": "Park Street", "at": [t0 + 120, t0 + 700], "walk": 5}, {"name": "Copley", "at": [t0 + 600], "walk": 2}]},
         {"color": "#ed8b00", "line": "Orange Line", "route": "Orange", "to": "Oak Grove", "stops": [{"name": "State", "at": [t0 - 100, t0 + 240], "walk": 0}]},
         {"color": "#ffc72c", "line": "Bus 39", "route": "39", "to": "Forest Hills", "stops": [{"name": "Copley", "at": [t0 - 60], "walk": 0}]},
         {"color": "#7c878e", "line": "SL1", "route": "741", "to": "Logan Airport", "stops": [{"name": "South Station", "at": [t0 + 900], "walk": 0}]}]
T = panel.trains(BOARD, {"stops": [1]}, t0)
check("one row for each direction, at the stop they can still reach first", [(r["tag"], r["stop"], len(r["at"])) for r in T["rows"]] == [("E", "Park Street", 1), ("OL", "State", 1), ("SL1", "South Station", 1)], T["rows"])
check("the color of the line goes along as a number", T["rows"][0]["ink"] == 0x00843D)
check("no stops yet: it says what to do", has(panel.trains([], {}, t0)["none"], "Tell me your stops") and panel.trains([], {"stops": [1]}, t0)["none"] == "No trains right now.")
rows = T["rows"] + [{"tag": "OL", "to": "Forest Hills", "stop": "State"}, {"tag": "39", "to": "Forest Hills", "stop": "Copley"}]
A = lambda **given: panel.asked_for(given, rows)
check("the big card shows the train they asked about", [A(line="green line"), A(line="Green Line E"), A(line="E"), A(line="orange", toward="forest hills"), A(line="bus 39"), A(toward="Oak Grove"), A(station="South Station"), A(line="red"), A()]
      == ["Heath Street", "Heath Street", "Heath Street", "Forest Hills", "Forest Hills", "Oak Grove", "Logan Airport", "", ""],
      [A(line="green line"), A(line="Green Line E"), A(line="E"), A(line="orange", toward="forest hills"), A(line="bus 39"), A(toward="Oak Grove"), A(station="South Station"), A(line="red"), A()])
check("a green branch we do not have is not mixed up", A(line="green line b") == "", A(line="green line b"))

# ---------------------------------------------------------------- feelings and screens
F = panel.feeling
check("feelings from the words", [F("Haha, good one!"), F("I love you too."), F("I'm sorry to hear that."), F("Oops, my mistake."), F("Good morning!"), F("The meeting is at 3.")] == ["laughing", "loving", "sad", "embarrassed", "happy", "neutral"],
      [F("Haha, good one!"), F("I love you too."), F("I'm sorry to hear that."), F("Oops, my mistake."), F("Good morning!"), F("The meeting is at 3.")])
P = panel.page_for
check("each tool has its screen", [P("trains", {}), P("weather", {}), P("lists", {}), P("events", {}), P("music", {}), P("my_day", {}), P("calculate", {})] == ["Trains", "Weather", "", "Weekend", "Music", "Today", ""])
check("the restaurant has a screen of its own, also when they ask for it by its name", [P("events", {"what": w}, "Mama Lin's") for w in ("where should we eat?", "the must-try restaurant", "how do we get to Mama Lin's?", "a food festival", None)] == ["Food", "Food", "Food", "Weekend", "Weekend"],
      [P("events", {"what": w}, "Mama Lin's") for w in ("where should we eat?", "the must-try restaurant", "how do we get to Mama Lin's?", "a food festival", None)])
screens = re.findall(r'\{"(\w+)", ICON_', (ROOT / "boop/src/pages.cpp").read_text("utf-8"))
check("every screen that the brain opens is there, and the preview knows them in the same order", {*panel.PAGE_OF.values(), "Food", "Timers", "Today"} <= set(screens) and screens == [*re.findall(r'"(\w+)"', re.search(r"PAGES = \[(.*?)\]", (ROOT / "boop/web/boop.js").read_text("utf-8"))[1]), "Dance", "Drawing"], screens)      # the stage and his paper come last: no finger finds them
check("the first swipe leads to the words for the day", screens[:2] == ["Face", "Words"] and "Glance" not in screens, screens)
check("a timer and a reminder have different screens", [P("remind", {"kind": "timer", "when": "5 minutes"}), P("remind", {"kind": "reminder", "when": "tomorrow at 9"}), P("remind", {"when": "in 10 minutes"}), P("remind", None)] == ["Timers", "Today", "Timers", "Today"],
      [P("remind", {"kind": "timer", "when": "5 minutes"}), P("remind", {"kind": "reminder", "when": "tomorrow at 9"}), P("remind", {"when": "in 10 minutes"}), P("remind", None)])
check("mail shows the first unheard message", panel.mail([{"at": "1", "to": "Sam", "from": "Robin", "text": "Hi", "delivered": True}, {"at": "2", "to": "Robin", "from": "Sam", "text": "Hello"}])["id"] == "2" and panel.mail([]) == {"t": "mail", "id": ""})

# ---------------------------------------------------------------- a few calm words where nothing waits
calm = [panel.calm(NOW + dt.timedelta(hours=h)) for h in range(300)]
check("calm words: every third hour the owner's own, in between other ones, never the same twice in a row", calm.count("Be here now.") == 100 and set(calm) == {"Be here now.", *panel.CALM} and all(a != b for a, b in zip(calm, calm[1:])), calm[:9])

# ---------------------------------------------------------------- this weekend: a list of ideas
OUT, day = outings.Outings({}), lambda n, h, m=0: NOW.replace(hour=h, minute=m) + dt.timedelta(days=n)            # day 0 is Tuesday, December 29; day 3 is Friday
E = lambda kind, title, start, venue="The Blue Door", near="", price="", link="https://example.com/e", address="", **more: dict(outings.row(kind, title, venue, start, near, price, False, link, "wicked", address=address), **more)
L = lambda first, last, *rows, **more: dict({"first": first.date(), "last": last.date(), "hour": 0, "names": [], "style": "", "rest": "", "rows": list(rows), "also": []}, **more)
three = L(day(3, 0), day(5, 0), E("comedy", "Late Laughs", day(4, 20), price="$15", address="40 River Street, Cambridge, MA 02139", way="Central, 6 min"), E("clubbing", "Throwback Night (21+)", day(3, 22), near="Allston"),
          E("music", "Three Bands", day(5, 21), link="https://example.com/" + "long/" * 30, address="88 Elm St, Somerville, MA"))
W3 = panel.out(OUT, three, NOW, None, {"Late Laughs"})
check("the ideas are in order of time, and the free night of the whole town comes first", [(r["kind"], r["title"][:11]) for r in W3["rows"]] == [("fireworks", "First Night"), ("party", "Throwback N"), ("comedy", "Late Laughs"), ("music", "Three Bands")], W3["rows"])
check("a title, and no weather: the owner took it out", W3["title"] == "This weekend" and set(W3) == {"t", "title", "rows", "spot"} and not {"temp", "code"} & set(W3["rows"][0]), W3)
r = W3["rows"][2]
check("everything somebody needs to get there", (r["address"], r["way"], r["price"], r["ages"], r["going"]) == ("40 River Street, Cambridge", "Central, 6 min", "$15", "age limit?", 1) and W3["rows"][1]["ages"] == "21+" and W3["rows"][1]["going"] == 0, r)
r = W3["rows"][3]
check("a link that is too long for a small code becomes a map", W3["rows"][2]["map"] == 0 and r["map"] == 1 and r["link"] == "https://maps.google.com/?q=The+Blue+Door+88+Elm+St+Somerville", r["link"])
check("links lose what only advertisers need", panel.link_of({"link": "https://a.example/e?id=5&utm_source=x&utm_medium=y"}) == ("https://a.example/e?id=5", 0) and panel.link_of({"link": "", "venue": ""}) == ("", 1), panel.link_of({"link": "https://a.example/e?id=5&utm_source=x&utm_medium=y"}))
S1 = panel.show_of
check("the right picture for every kind", [S1("food", "Trivia Tuesday"), S1("clubbing", "Emo Night Karaoke"), S1("food", "South Boston Pub Crawl"), S1("sports", "Skating on the Frog Pond"), S1("music", "Wine Lips"), S1("markets", "SoWa Winter Market"), S1("community", "Something else"), S1("film", "A movie")]
      == ["quiz", "karaoke", "drinks", "sports", "music", "market", "party", "movie"], [S1("food", "Trivia Tuesday"), S1("clubbing", "Emo Night Karaoke"), S1("food", "South Boston Pub Crawl"), S1("sports", "Skating on the Frog Pond"), S1("music", "Wine Lips"), S1("markets", "SoWa Winter Market")])
N = lambda first, last, **more: panel.title_of(L(first, last, **more), NOW)
check("titles", [N(NOW, NOW), N(day(3, 0), day(5, 0)), N(day(10, 0), day(12, 0)), N(day(2, 0), day(2, 0)), N(day(3, 0), day(3, 0), names=["comedy"]), N(NOW, NOW, names=["karaoke"]), N(NOW, day(9, 0))]
      == ["Tonight", "This weekend", "Next weekend", "New Year's Eve", "Comedy Friday", "Karaoke tonight", "Coming up"], [N(NOW, NOW), N(day(3, 0), day(5, 0)), N(day(10, 0), day(12, 0)), N(day(2, 0), day(2, 0)), N(day(3, 0), day(3, 0), names=["comedy"]), N(NOW, NOW, names=["karaoke"]), N(NOW, day(9, 0))])
over = L(NOW, NOW, E("clubbing", "This Afternoon", day(0, 12)), E("clubbing", "Just Begun", NOW - dt.timedelta(minutes=30)), E("clubbing", "Later", day(0, 22)))
check("what is over is gone", [r["title"] for r in panel.out(OUT, over, NOW)["rows"]] == ["Just Begun", "Later"], panel.out(OUT, over, NOW)["rows"])
check("no list is no trouble", panel.out(OUT, None, NOW)["rows"] == [])
sizes = {name: int(n) for name, n in re.findall(r"(\w+)\[(\d+)\]", re.search(r"struct Outing \{(.*?)\}", (ROOT / "boop/src/know.h").read_text("utf-8"))[1])}
huge = L(NOW, NOW, *(E("clubbing", "Ü" * 70 + " long name", day(0, 20 + i), venue="Näme " * 9, near="Neighborhood of many words", price="$10-$1000", link="https://x.example/" + "é" * 90, address="Straße " * 30, way="W" * 90) for i in range(3)))
check("no text is longer than its place on the screen", all(len(str(r[k]).encode()) < n for r in panel.out(OUT, huge, NOW)["rows"] for k, n in sizes.items()) and len(sizes) == 7, [(k, len(str(r[k]).encode()), n) for r in panel.out(OUT, huge, NOW)["rows"][:1] for k, n in sizes.items()])

known = set(re.findall(r"async def do_(\w+)", (ROOT / "remote.py").read_text("utf-8")))
asked = set(re.findall(r'"do\\?": ?\\?"(\w+)', "".join(f.read_text("utf-8") for f in (ROOT / "boop/src").glob("*.cpp"))))
check("the brain knows every button on Boop's screen", len(asked) > 6 and asked <= known, (asked, asked - known))
topics = set(re.findall(r'(?:is\(|!strcmp\(t, )"(\w+)"\)', (ROOT / "boop/src/read.cpp").read_text("utf-8")))                    # the second way is for what has to do with his camera
sends = set(re.findall(r'"t": "(\w+)"', "".join((ROOT / f).read_text("utf-8") for f in ("panel.py", "remote.py", "eyes.py"))))
check("Boop's screen knows every message of the brain", len(sends) > 10 and sends <= topics, sends - topics)

# ---------------------------------------------------------------- what it dreams on its screen it can tell in the morning
drawn = [re.findall(r'"(\w+)"', re.search(pattern, (ROOT / "boop" / file).read_text("utf-8"))[1]) for file, pattern in (("src/sleep.cpp", r"NAMES\[DREAMS\] = \{(.*?)\}"), ("web/boop.js", r"DREAMS = \[(.*?)\]"))]
check("the brain has words for every dream that the screen can show", drawn[0] == drawn[1] == list(soul.PICTURES), (drawn, list(soul.PICTURES)))


async def night():
    now = [NOW.replace(hour=23)]
    p = brain(now)
    page, tell = remote.Remote(p.store, p.room, p.clock, p.soul, p, None), lambda: p.call("my_feelings", {"topic": "dream"})
    before = await tell()
    await page.do_dreamed({"what": "train"}), await page.do_dreamed({"what": "duck"})
    for junk in ({}, {"what": "volcano"}, {"what": ["duck"]}, {"what": None}):
        await page.do_dreamed(junk)
    now[0] += dt.timedelta(hours=9)
    morning = await tell()
    now[0] += dt.timedelta(hours=9)
    return before, morning, await tell()

async def im_in():
    """A tap on "I'm in", another one, and one much too late."""
    now, notes = [NOW], []
    p = brain(now)
    page = remote.Remote(p.store, p.room, p.clock, p.soul, p, None)
    tap = {"on": 1, "at": int(day(4, 20).timestamp()), "title": "Late Laughs"}
    first = await page.do_going(dict(tap))
    await page.do_going(dict(tap))                                              # twice is not two reminders
    made = [(i["what"], p.clock.when(i), i["event"]) for i in p.clock.waiting()]
    p.powers = p
    p.outings.last = dict(three, at=0)
    page.picks = three
    here = lambda: [r["title"] for r in page.weekend(NOW)["rows"] if r["going"]]
    seen = here()
    await page.do_going(dict(tap, on=0))
    gone = [i["what"] for i in p.clock.waiting()] + here()
    await page.do_going(dict(tap)); p.clock.waiting()[0]["state"] = "rang"         # the evening of the show: it has reminded them, now they are on their way
    after = [here(), await page.do_going(dict(tap, on=0)), here()]
    for junk in ({}, {"on": 1}, {"on": 1, "at": "soon", "title": "x"}, {"on": 1, "at": NOW.timestamp() - 60, "title": "Over"}):
        try:
            notes.append(await page.do_going(junk))
        except Exception as e:
            notes.append(type(e).__name__)
    return first, made, seen, gone, notes, after

async def ways():
    """Which T stop is next to it? A place that is known has it from the first moment. The others are looked up one by one, but they go out together."""
    p = brain([NOW])
    page = remote.Remote(p.store, p.room, p.clock, p.soul, p, None)
    page.open = {"his line": "robot"}
    p.outings.last = dict(L(day(3, 0), day(5, 0), E("music", "Known", day(5, 21), at=(42.3884, -71.1191)), *(E("comedy", "Address %d" % n, day(4, 19 + n), address="%d Elm St, Somerville, MA" % n) for n in range(3))), at=time.time())
    now, seen = lambda: [r["way"].replace("\u00a0", " ") for r in page.weekend(NOW)["rows"][1:]], []

    async def stop_of(r):
        seen.append(now())
        return ("Davis", 5) if "0" not in r["address"] else None
    p.outings.stop_of, real, asyncio.sleep = stop_of, asyncio.sleep, lambda seconds: real(0)
    try:
        begin = now()
        page.changed.clear()
        await asyncio.wait_for(page.changed.wait(), 5)
        end, known = now(), {"rows": [E("music", "Known", day(5, 21), at=(42.3884, -71.1191))], "also": []}
        await page._ways(known)
    finally:
        asyncio.sleep = real
    return begin, seen, end, known["rows"][0]["way"]

begin, seen, end, known = asyncio.run(ways())
check("the T stop of a known place is there at once", re.fullmatch(r"Porter, \d min", begin[3]) and begin[:3] == ["", "", ""], begin)
check("the others are looked up one after the other, but Boop gets them all together", len(seen) == 3 and all(s == begin for s in seen) and end == ["", "Davis, 5 min", "Davis, 5 min", begin[3]], (seen, end))
check("nobody is asked for a place that is known", known.startswith("Porter"), known)
check("no byte too many for him", remote.small({"t": "x", "say": "Café, now: 5 €", "n": [1, 2]}) == '{"t":"x","say":"Café, now: 5 €","n":[1,2]}')
first, made, seen, gone, notes, after = asyncio.run(im_in())
late = lambda h, m, d=31: [r["title"][:11] for r in panel.out(outings.Outings({}), three, dt.datetime(2026, 12, d, h, m, tzinfo=NOW.tzinfo) if d == 31 else dt.datetime(2027, 1, d, h, m, tzinfo=NOW.tzinfo))["rows"]]
check("First Night stays until the fireworks at midnight, and not longer", "First Night" in late(21, 40) and "First Night" in late(0, 10, 1) and "First Night" not in late(0, 40, 1), (late(21, 40), late(0, 10, 1), late(0, 40, 1)))
check("I'm in: one reminder, an hour and a quarter before it starts", len(made) == 1 and made[0][1] == day(4, 18, 45) and has(made[0][0], "Late Laughs", "8 PM") and made[0][2] == "Late Laughs", (first, made))
check("the poster knows it, and another tap takes the reminder away", seen == ["Late Laughs"] and gone == [], (seen, gone))
check("the reminder has rung: they are still in, until they say something else", after == [["Late Laughs"], "No reminder any more.", []], after)
check("nonsense makes no reminder", len(notes) == 4 and "I'll remind you." not in notes, notes)

before, morning, evening = asyncio.run(night())
check("in the morning it tells the last dream that was on its screen", has(morning, "Last night you dreamed: A rubber duck", "Before that") and "rubber duck" not in before, (before, morning))
check("in the evening it is old", "rubber duck" not in evening and has(evening, "you dreamed"), evening)

# ---------------------------------------------------------------- the screen program itself, in Node: fingers, petting, broken messages, memory
node = shutil.which("node") or next((str(p) for p in sorted(Path.home().glob(".nvm/versions/node/*/bin/node"))[::-1]), "")
if not node:
    print("ok    (no Node on this computer: the screen program was not played with)")
else:
    P, message = brain([NOW]), Path(tempfile.mkdtemp(prefix="robot-test-")) / "messages.json"
    message.write_text(json.dumps([S(rain=[(1, 3)]), T, W3, panel.mail([{"at": "2", "to": "Robin", "from": "Sam", "text": "Hello"}]), {"t": "hello", "zone": -18000},
                                   {"t": "plans", "rows": []}, {"t": "timers", "rows": []}, panel.music(P.room, P.spotify, NOW), {"t": "cover", "id": "x", "px": base64.b64encode(bytes(18432)).decode()}, {"t": "notices", "rows": []}, {"t": "ring", "id": ""}], ensure_ascii=False))
    run = subprocess.run([node, str(ROOT / "boop/tools/check.mjs"), str(message)], capture_output=True, text=True, timeout=120)
    print("\n".join(line for line in run.stdout.splitlines() if line.startswith(("ok", "WRONG"))))
    check("the screen program passes its own checks", run.returncode == 0, run.stdout[-300:] + run.stderr[-300:])
done()
