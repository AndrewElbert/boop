"""Tests what is going on in town (outings.py) with a pretend internet: days, titles, prices, the choice, "more", details, links. Silent.
Run: .venv/bin/python tests/test_outings.py"""
import asyncio, datetime as dt, json, re, sys
from pretend import ASKED, NET, brain, check, done, has, store, web
import mbta, outings, remote, spots

SUN = dt.datetime(2026, 12, 27, 17, 30, tzinfo=store.ZONE)
D = lambda month, day: dt.date(2027 if month < 12 else 2026, month, day)
at = lambda day, hour, minute=0: dt.datetime.combine(day, dt.time(hour, minute), store.ZONE)


def event(title, day, hour, venue, kind="clubbing", minute=0, **more):
    """One event as the connector sends it."""
    link = "https://www.wickedbostonevents.com/e/%s/" % "".join(c for c in title.lower() if c.isalnum())
    return {"id": title + str(day), "city": "boston", "title": title, "start": at(day, hour, minute).isoformat(), "venue": venue, "area": "boston", "category": kind, "url": link, "source": "test", **more}


EVENTS = [
    event("Unknown Unknown: A Surreal Masquerade", D(12, 31), 21, "The Loov", price="$35\u201345", neighborhood="East Somerville", address="72 Joy St, Somerville"),
    event("CROWN THE COUNTDOWN @ KINGS SEAPORT | BOSTON NEW YEARS EVE 2027 | SEAPORT", D(12, 31), 19, "Kings Dining & Entertainment", price="Free", free=True, neighborhood="Seaport", address="60 Seaport Blvd, Boston"),
    event("First Night Boston 2027", D(12, 31), 10, "Boston City Hall Plaza", "other", price="Free", free=True, neighborhood="Government Center", address="1 City Hall Sq, Boston"),
    event("SWAY @ Estella | 3-Floor THROWBACK Party \U0001faa9", D(1, 2), 22, "Estella", price="$17.49+", neighborhood="Downtown", address="49 Temple Pl, Boston"),
    event("Friday Night BLOCK PARTY ( 18+ )", D(1, 1), 22, "Icon Nightclub", price="$30.50", neighborhood="Theater District", address="100 Warrenton St, Boston"),
    event("Kabir Sen & The Krush Factory", D(1, 2), 21, "Lizard Lounge", "music", price="$15.00", neighborhood="Porter Square", address="1667 Massachusetts Ave, Cambridge"),
    event("Boymom", D(1, 1), 21, "Midway Cafe", "music", 30, price="$10", neighborhood="Jamaica Plain", address="3496 Washington St, Boston"),
    event("Laugh Boston: Chris Tabb", D(1, 1), 19, "Laugh Boston", "comedy", price="$33", neighborhood="Seaport", address="425 Summer St, Boston, MA 02210"),
    event("SoWa Vintage Market", D(1, 3), 11, "SoWa Vintage Market", "markets", price="Free", free=True, neighborhood="South End", address="450 Harrison Ave, Boston"),
    event("Festival of Lights", D(1, 2), 17, "Our Lady of La Salette", "markets", price="Free", free=True, neighborhood="", address="947 Park St, Attleboro"),
    event("Preschool Singalong", D(1, 2), 10, "Boston Public Library", "family", 30, price="Free", free=True, address="700 Boylston St, Boston"),
    event("Westin Copley 30+ Back Bay Ball", D(1, 2), 20, "The Westin Copley Place, Boston", price="$78.96+", address="10 Huntington Ave, Boston"),
    event("Closing Early for Staff Appreciation", D(1, 2), 19, "Aeronaut Brewing", "food", address="14 Tyler St, Somerville"),
    event("Bandit NYE Pop-up", D(1, 2), 21, "Back Bay Social", price="$40+", address="867 Boylston St, Boston"),
    event("Stump! Trivia", D(1, 2), 19, "Puddingstone Tavern", "gaming", price="Free", free=True, address="1601 Tremont St, Boston"),
    event("Secret Rave", D(1, 2), 23, "Please read the bottom of the page for the address", price="$20", url="javascript:alert(1)"),
    event("First Dance w/ Vigro Deep, Boston", D(1, 3), 22, "M\u00e9moire Boston", price="$34.89+", address="1 Broadway, Everett"),
    event("Sunday Night Jam", D(12, 27), 19, "Toad", "music", price="Free", free=True, neighborhood="Porter Square", address="1912 Massachusetts Ave, Cambridge"),
    event("Early Bird Jam", D(12, 27), 15, "Toad", "music", price="Free", free=True, address="1912 Massachusetts Ave, Cambridge"),
    {"title": None}, {"id": "x", "title": "No time", "start": "soon"}, "not an event",
]
SHOWS = {"venues": {"Lizard Lounge": {"city": "Cambridge", "address": "1667 Massachusetts Ave, Cambridge", "lat": 42.3869, "lng": -71.1190, "neighborhood": "Porter Square"},
                    "House of Blues": {"city": "Boston", "address": "15 Lansdowne St, Boston", "lat": 42.3473, "lng": -71.0956, "neighborhood": "Fenway"}, "Midway Cafe": {"city": "Boston", "address": "3496 Washington St, Boston", "neighborhood": "Jamaica Plain"}},
         "events": [{"venue": "Lizard Lounge", "city": "Cambridge", "title": "MC Kabir with Krush Factory", "link": "https://lizardloungeclub.com/x/", "start": "2027-01-02T21:00:00", "price": "$17", "ages": "21+", "genre": "other", "recurring": False},
                    {"venue": "Midway Cafe", "city": "Boston", "title": "Boymom, more", "link": "https://midway.example/x/", "start": "2027-01-01T21:30:00", "price": "$10", "ages": "21+", "genre": "other"},
                    {"venue": "Lizard Lounge", "city": "Cambridge", "title": "Late Trio", "link": "https://lizardloungeclub.com/y/", "start": "2027-01-01T22:30:00", "price": "sold out", "ages": "21+", "genre": "jazz"},
                    {"venue": "House of Blues", "city": "Boston", "title": "Infected Mushroom", "link": "https://tickets.example/im", "start": "2027-01-30T19:00:00", "price": "$45", "ages": "18+", "genre": "other"},
                    {"venue": "House of Blues", "city": "Boston", "title": "Blue Note Night", "link": "http://not-safe.example/", "start": "2027-01-02T20:00:00", "ages": "all ages", "genre": "jazz"}, {"venue": 5}]}


def connector(body):
    """The pretend connector: understands the same limits as the real one."""
    a = body["params"]["arguments"]
    words = a.get("query", "").lower().split()
    found = [e for e in EVENTS if not isinstance(e, dict) or "start" not in e or not e["start"].startswith("20") or (
        a["start_date"] <= e["start"][:10] <= a["end_date"] and a.get("category", e["category"]) == e["category"] and all(w in (e["title"] + " " + e["venue"]).lower() for w in words)
        and (not a.get("free_only") or e.get("free")) and int(e["start"][11:13]) >= a.get("after_hour", 0))]
    data = {"events": found[:a.get("limit", 20)], "total": sum(isinstance(e, dict) and str(e.get("start")).startswith("20") for e in found)}
    if body["params"]["name"] == "events_near":
        data["center"] = {"lat": a.get("lat", 42.387), "lng": a.get("lng", -71.119), "label": a.get("near", "")}
    return {"jsonrpc": "2.0", "id": 1, "result": {"structuredContent": data}}


def questions(tool=None):
    return [b["params"]["arguments"] for u, b in ASKED if "mcp" in u and (not tool or b["params"]["name"] == tool)]


async def main():
    # ---- which days
    WED, FRI, SAT, LATE = dt.datetime(2027, 1, 6, 12, 0, tzinfo=store.ZONE), dt.datetime(2027, 1, 8, 12, 0, tzinfo=store.ZONE), dt.datetime(2027, 1, 9, 12, 0, tzinfo=store.ZONE), dt.datetime(2027, 1, 10, 10, 0, tzinfo=store.ZONE)
    J = lambda a, b=None: (D(1, a), D(1, b or a))
    for now, table in {SUN: {"this weekend": J(1, 3), "this next weekend": J(1, 3), "next weekend": J(1, 3), "the weekend": J(1, 3), "": J(1, 3), "tonight": (D(12, 27),) * 2, "tomorrow night": (D(12, 28),) * 2, "Friday": J(1), "on Saturday night": J(2), "New Year's Eve": (D(12, 31),) * 2,
                             "NYE": (D(12, 31),) * 2, "new years": (D(12, 31),) * 2, "New Year\u2019s Day": J(1), "January 9": J(9), "Friday and Saturday": J(1, 2), "next week": (D(12, 28), D(1, 3)), "in February": (D(2, 1), D(2, 28)), "the next 3 days": (D(12, 27), D(12, 30)), "blah": J(1, 3)},
                       WED: {"this weekend": J(8, 10), "this next weekend": J(8, 10), "next weekend": J(15, 17), "the coming weekend": J(8, 10), "today": J(6), "this week": J(6, 10), "next week": J(11, 17)},
                       FRI: {"this weekend": J(8, 10), "next weekend": J(15, 17), "tonight": J(8), "Friday": J(8)}, SAT: {"this weekend": J(9, 10), "next weekend": J(15, 17), "New Year's Eve": (dt.date(2027, 12, 31),) * 2}, LATE: {"this weekend": J(10), "next weekend": J(15, 17)}}.items():
        for said, want in table.items():
            got = outings.span(said, now); check("%s, '%s'" % (now.strftime("%A"), said), got[:2] == want, got)
    for said, want in {"2027-01-02": J(2), "1/9/2027": J(9), "Jan 2nd": J(2), "Saturday, January 9, 2027": J(9), "2027-01-01 to 2027-01-03": J(1, 3), "Jan 1-3": J(1, 3), "January 1 to January 3": J(1, 3), "Friday to Sunday": J(1, 3), "Saturday or Friday": J(1, 2), "the 31st": (D(12, 31),) * 2,
                       "the weekend of January 9": J(8, 10), "Thanksgiving weekend": (dt.date(2027, 11, 25), dt.date(2027, 11, 28)), "in 3 days": (D(12, 30),) * 2, "2nd of January": J(2), "January 9 at 8 pm": J(9), "February 30": J(1, 3)}.items():
        got = outings.span(said, SUN); check("a date as '%s'" % said, got[:2] == want, got)
    check("after nine", outings.span("Friday after 9", SUN)[:3] == (D(1, 1), D(1, 1), 21), outings.span("Friday after 9", SUN))
    check("only a time names no day", outings.day_in("11 pm", SUN) is None and outings.day_in("", SUN) is None and outings.day_in("Saturday night", SUN) == D(1, 2) and outings.day_in("New Year's Eve", SUN) == D(12, 31))
    check("night means the evening", [outings.span(s, SUN)[2] for s in ("tonight", "Friday", "tomorrow night", "late on Saturday", "New Year's Eve", "New Year's Day")] == [17, 0, 17, 22, 17, 0])
    check("a kind without a day: ten days", outings.span("", SUN, True)[:2] == (D(12, 27), D(1, 5)), outings.span("", SUN, True))
    check("how the days are called", outings.span("this weekend", SUN)[3] == "Friday, January 1 to Sunday, January 3" and outings.span("nye", SUN)[3] == "New Year's Eve, Thursday, December 31" and outings.span("tomorrow", SUN)[3] == "tomorrow, Monday", outings.span("tomorrow", SUN))

    # ---- titles, prices, places
    for (title, venue), want in {("CROWN THE COUNTDOWN @ KINGS SEAPORT | BOSTON NEW YEARS EVE 2027 | SEAPORT", "Kings Dining & Entertainment"): "Crown the Countdown", ("SWAY @ Estella | 3-Floor THROWBACK Party \U0001faa9", "Estella"): "SWAY",
                                 ("All the Feels R&B Fest ( 21+ )", "Big Night Live"): "All the Feels R&B Fest", ("90sPARTY 90s PARTY", "Middlesex Lounge"): "90s Party", ("TCS presents: 100 First Jokes", "The Comedy Studio"): "100 First Jokes", ("Laugh Boston: Chris Tabb", "Laugh Boston"): "Chris Tabb",
                                 ("First Dance w/ Vigro Deep, Boston", "M\u00e9moire Boston"): "First Dance with Vigro Deep", ("Kabir Sen & The Krush Factory", "Lizard Lounge"): "Kabir Sen & The Krush Factory", ("NYE 2027 | Boston at Bootleg Special", "Bootleg Special Bar"): "NYE 2027",
                                 ("Ghost Light Tavern - Saturday, January 2nd", "253 Tremont St"): "Ghost Light Tavern", ("8PM Detention: Standup Comedy Show", "Goofs"): "Detention: Standup Comedy Show"}.items():
        got = outings.clean(title, venue); check("title: %s" % title[:40], got == want, got)
    long = outings.clean("Mighty Mystic, Different Strokez, DJ Maltese, Weepin' & a lot of other bands that nobody can remember", "x"); check("a long title ends at a good place", long == "Mighty Mystic, Different Strokez, DJ Maltese", long)
    check("only signs", outings.clean("\U0001f389\u2728", "x") == "" and outings.clean("", "") == "")
    for text, want in {"$15.00": ("$15", 15.0), "$22.99+": ("from $23", 22.99), "$35\u201345": ("$35 to $45", 35.0), "$10 - $85": ("$10 to $85", 10.0), "From $60": ("from $60", 60.0), "Free": ("free", 0.0), "sold out": ("sold out", None), "": ("", None), "$15 after 10pm": ("$15", 15.0), "$1,250": ("$1250", 1250.0), "ask": ("", None)}.items():
        check("price: %s" % text, outings.price(text) == want, outings.price(text))
    check("places", [outings.house(v) for v in ("Club Caf\u00e9 (Moonshine Room)", "Laugh Boston", "The Grand Boston", "Middle East - Upstairs", "Please read the bottom", "Westin, Boston")] == ["Club Caf\u00e9", "Laugh Boston", "The Grand", "Middle East", "", "Westin"], [outings.house(v) for v in ("Laugh Boston", "The Grand Boston")])
    check("parts of town", [outings.spot(*x) for x in (("Downtown / Faneuil", "", ""), ("", "72 Joy St, Somerville", "somerville"), ("", "1 Main St, Boston, MA 02110", "boston"), ("", "", "cambridge"))] == ["Downtown", "Somerville", "Boston", "Cambridge"])

    # ---- the weekend, as the robot gets it
    NET.update({"mcp.nycfunevents.com": connector, "bostonshows.org": SHOWS})
    now = [SUN]; p = brain(now); p.outings.spots = None; say = lambda **given: p.call("events", given)       # the restaurant comes further down
    text = await say(when="this next weekend")
    check("the weekend", has(text, "Friday, January 1 to Sunday, January 3", "Block Party", "at Icon Nightclub", "18+", "Kabir Sen & The Krush Factory, live music at Lizard Lounge, Porter Square, $15, 21+", "Tell them", "Wicked Boston Events and Boston Shows"), text)
    check("New Year's Eve is close: a hint", has(text, "And New Year's Eve is Thursday: 2 parties, such as"), text)
    check("not for them: children, 30+, closed, over, far away first", not any(w in text for w in ("Preschool", "30+", "Closing", "Bandit", "Late Trio", "sold out", "Festival of Lights")), text)
    check("short enough for the cloud", len(text.encode()) <= 930, len(text.encode()))
    order = [text.find(w) for w in ("1)", "2)", "3)")]; check("numbered, in the order of time", order == sorted(order) and min(order) > 0 and text.find("Fri") < text.find("Sat"), text)
    longest = {"name": "N" * 47, "area": "A" * 27, "order": "O" * 89, "price": "$", "hours": "Mo-Su 11:00-22:00", "address": "1 Main Street, Boston", "license": "x"}       # as long as the screen allows
    p.outings.spots, last = spots.Spots(p.store, [longest]), p.outings.last
    full = await say(when="this next weekend"); check("with the longest restaurant there is still room for events, and for the cloud", has(full, "Must-try restaurant: " + "N" * 47, "1)", "2)", "Tell them") and len(full.encode()) <= 930, (len(full.encode()), full))
    jazz = await say(when="this next weekend", what="jazz"); check("who asks for jazz gets no restaurant", "Must-try" not in jazz, jazz)
    p.outings.spots, p.outings.last = None, last
    shown = [r["title"] for r in p.outings.last["shown"]]; second = await say(what="the second one")
    check("'the second one' is the second", second.startswith(shown[1]), (shown, second))
    more = await say(what="more"); check("more: other ones", more.startswith("More") and not any("%s," % t in more for t in shown), (shown, more))
    for _ in range(4): end = await say(what="more")
    check("until there are no more", "That was all" in end and "ask" in end, end)
    text = await say(what="tell me about the masquerade"); check("one that is not in the list is looked up", has(text, "Unknown Unknown: A Surreal Masquerade", "Thursday, December 31 at 9 PM", "72 Joy St, Somerville", "$35 to $45", "No age limit is listed"), text)
    NET["nominatim"] = [{"lat": "42.3796", "lon": "-71.0868"}]
    text = await say(when="nye", what="details: masquerade"); check("the nearest T stop", has(text, "Nearest T stop: East Somerville, 1 minute walk", "last train home") and not any("mbta" in u for u, _ in ASKED), text)
    text = await say(what="details of the xylophone gala"); check("an unknown name", has(text, "found nothing called", "ask"), text)

    # ---- wishes
    text = await say(when="New Year's Eve", what="festivals"); check("First Night is a festival", has(text, "First Night Boston 2027 at Boston City Hall Plaza", "free"), text)
    ASKED.clear(); text = await say(when="Saturday", what="something free"); check("free", has(text, "free things") and all(q.get("free_only") for q in questions()) and "$" not in text.split("Tell them")[0], text)
    ASKED.clear(); await say(when="Saturday", what="dancing under 20 dollars"); check("a price limit", all(q.get("max_price") == 20 for q in questions()), questions())
    text = await say(when="this weekend", what="I'm 19, bars and live music"); check("nineteen: nothing that is 21+", "21+" not in text.split("Tell them")[0] and "Kabir" not in text and "BLOCK PARTY" in text, text)
    text = await say(when="Saturday", what="trivia"); check("trivia", has(text, "Stump! Trivia", "Puddingstone Tavern", "free") and "Kabir" not in text, text)
    text = await say(when="Saturday", what="jazz"); check("jazz only", has(text, "jazz", "Blue Note Night") and "SWAY" not in text, text)
    text = await say(when="Saturday", what="techno party"); check("nothing says techno: it is honest", has(text, "Nothing says that it is techno", "SWAY"), text)
    text = await say(what="what's at House of Blues"); check("a club by its name, months ahead", has(text, "Infected Mushroom", "Jan 30") and "Kabir" not in text, text)
    text = await say(what="Infected Mushroom"); check("a band by its name", has(text, "Infected Mushroom, live music at House of Blues", "$45", "18+"), text)
    text = await say(when="Saturday", what="xylophone quartet"); check("nothing found", has(text, "found nothing", "offer"), text)
    text = await say(what="New Year's Eve parties"); check("the day among the other words", has(text, "Thursday, December 31", "Crown the Countdown"), text)
    text = await say(when="tonight"); check("tonight: what is over is over", has(text, "Sunday Night Jam") and "Early Bird" not in text, text)
    text = await say(when="Saturday", what="something for the kids"); check("children's things when asked for", "Preschool Singalong" in text, text)
    text = await say(when="yesterday"); check("a strange day still gets an answer", len(text) > 40, text)

    # ---- a day when the whole town is out
    for b in outings.BIG:
        check("the note for %s is complete" % b["day"], dt.date.fromisoformat(b["day"]) and re.compile(b["say"]) and " is " in b["text"] and len(b["text"]) < 260 and len(b["short"]) < 60 and b["from"] and all(u.startswith("https://") for u in b["from"]), b)
    outings.BIG = [{"day": "2026-12-31", "say": "first night|firework", "text": "First Night is free for everybody: fireworks at 7 PM", "short": "free fireworks at 7 PM", "from": ["https://town.example/first-night"]}]
    text = await say(when="New Year's Eve"); check("First Night comes first", has(text, "December 31. First Night is free for everybody: fireworks at 7 PM. 1)", "Tell them about First Night first") and len(text.encode()) <= 930, text)
    page = p.outings.page(); check("the note on the phone page and in the message", page["big"] == {"say": "First Night is free for everybody: fireworks at 7 PM.", "link": "https://town.example/first-night"} and p.outings.note().startswith("First Night is free for everybody: fireworks at 7 PM\nhttps://town.example/first-night\n\n"), (page, p.outings.note()))
    check("and from the laptop's own voice", "fireworks at 7 PM" in await p.by_itself("what's going on on New Year's Eve"))
    p.outings.last = None; text = await say(what="when are the fireworks"); check("'when are the fireworks?', without a day", has(text, "First Night on Thursday, December 31, is free for everybody: fireworks at 7 PM.", "Tell them about First Night first"), text)
    text = await say(when="this weekend"); check("a word about it in the hint", has(text, "such as", "and free fireworks at 7 PM."), text)
    for given in ({"when": "New Year's Eve", "what": "parties"}, {"when": "Saturday"}, {"when": "New Year's Eve", "near": "Cambridge"}, {"when": "New Year's Eve", "what": "jazz"}):
        text = await say(**given); check("not for %s" % given, "First Night is free" not in text and "First Night first" not in text, text)
    now[0] = SUN + dt.timedelta(days=5); text = await say(when="this weekend"); check("when it is over, it is over", "fireworks" not in text and has(text, "today to Sunday, January 3", "Fri 10 PM"), text); now[0] = SUN

    # ---- where, and what leaves the house
    p.settings["stops"] = [{"station": "place-lech", "route": "Green-E", "way": 0}]
    ASKED.clear(); text = await say(when="Saturday", near="near me")
    check("near me: a rounded point, nothing exact", questions("events_near") and all((q["lat"], q["lng"]) == (42.37, -71.08) for q in questions("events_near")) and "72 Joy" not in text and "near their train stops" in text, (questions(), text))
    ASKED.clear(); await say(when="Saturday", near="in Cambridge"); check("a city is an area", all(q.get("area") == "cambridge" for q in questions()), questions())
    ASKED.clear(); text = await say(when="Saturday", near="near Porter Square"); check("a square by its name", all(q["near"] == "Porter Square" for q in questions("events_near")) and "near Porter Square" in text, (questions(), text))
    check("no personal words in any question", not any(w in json.dumps(questions()).lower() for w in ("boop", "lechmere", "@")), questions())

    # ---- the phone page and the message with links
    await say(when="this weekend", what="parties"); page = p.outings.page()
    check("links for the phone page", page["title"].startswith("parties, Friday") and page["rows"] and all(r["link"].startswith("https://") or r["link"] == "" for r in page["rows"]) and any(r["title"] == "Secret Rave" and r["link"] == "" for r in page["rows"]), page)
    check("what was told is marked, in the order of time", any(r["told"] for r in page["rows"]) and [r["at"] for r in page["rows"]] == sorted(r["at"] for r in page["rows"]) and page["from"][0]["link"] == "https://www.wickedbostonevents.com/", page)
    sent = []
    async def send(text, title="", **more): sent.append((title, text))
    p.pocket.send = send
    text = await p.call("to_phone", {"text": "send me the links"}); check("the links as a message", "on their phone now" in text and sent[0][0] == "Going out" and "https://www.wickedbostonevents.com/e/" in sent[0][1] and "From Wicked Boston Events" in sent[0][1], (text, sent))
    text = await p.by_itself("what's going on this weekend"); check("spoken by the laptop when the robot sleeps", has(text, "Friday, January 1 to Sunday, January 3", "Lizard Lounge") and "Tell them" not in text, text)

    class Link: state = "on"
    phone = remote.Remote(p.store, p.room, p.clock, p.soul, p, Link(), None)
    note = await phone.do_events({"when": "New Year's Eve", "what": "parties"}); state = phone.state()
    check("the button on the phone page", note == "" and state["events"]["title"] == "parties, New Year's Eve, Thursday, December 31" and len(state["events"]["rows"]) >= 2, state["events"])
    try: await phone.do_events({"when": "Saturday", "what": "xylophone quartet"}); wrong = "no complaint"
    except remote.Sorry as e: wrong = str(e)
    check("a button that finds nothing says so, and the list stays", "found nothing" in wrong and phone.state()["events"]["rows"], wrong)
    for junk in ({}, {"when": 5, "what": None}, {"when": "x" * 500, "what": "<b>" * 200}):
        try: await phone.do_events(junk)
        except remote.Sorry: pass
    check("junk from a page does no harm", True)

    # ---- one evening in both lists
    one = lambda title, venue, hour, minute=0: {"title": title, "venue": venue, "start": at(D(1, 2), hour, minute)}
    kabir = one("Kabir Sen & The Krush Factory", "Lizard Lounge", 21)
    for name, other, want in (("another title and a bit later", one("MC Kabir with Krush Factory", "The Lizard Lounge", 21, 30), True), ("75 minutes later", one("Krush Factory", "Lizard Lounge", 22, 15), True), ("76 minutes later is another show", one("Krush Factory", "Lizard Lounge", 22, 16), False),
                              ("an hour and a half before", one("Krush Factory", "Lizard Lounge", 19, 30), False), ("the same band in another house", one("Krush Factory", "Midway Cafe", 21), False), ("the same house, somebody else", one("Late Trio", "Lizard Lounge", 21), False),
                              ("two houses that are both a club in Boston", one("Kabir Sen", "The Boston Music Hall Club", 21), False)):
        check("the same event? %s" % name, outings.same(kabir, other) == want == outings.same(other, dict(kabir)))

    # ---- quick: all questions at once, and the long list of concerts is read once for each copy
    real, asked, done_ = web.get, [], []
    async def slow(url, *more, **given):
        asked.append((url, len(done_)))
        await asyncio.sleep(0.02)
        done_.append(url)
        return await real(url, *more, **given)
    NET["bostonshows.org"] = raw = json.dumps(SHOWS).encode(); await outings.book(); web.get = slow
    first = await say(when="this weekend"); web.get = real
    late = [u for u, before in asked if before and "mcp" in u and before > 1]                       # the first question is for the concert halls: is one of them named?
    check("the weekend and the party day next to it are looked up at the same time", "New Year's Eve is Thursday" in p.outings.last["hint"] and not late and len(asked) > 7, asked)
    book = await outings.book(); check("the same copy is read only once", await outings.book() is book)
    jazz = await say(when="Saturday", what="jazz"); check("a question leaves nothing behind in the list", await say(when="this weekend") == first and await say(when="Saturday", what="jazz") == jazz and "score" not in str(book), jazz)
    NET["bostonshows.org"] = raw.replace(b"Blue Note Night", b"Red Note Night"); text = await say(when="Saturday", what="jazz"); check("a new copy is read again", has(text, "Red Note Night") and "Blue Note" in jazz, text)
    NET["bostonshows.org"] = b"<html>sorry"; text = await say(when="this weekend"); check("a list that nobody can read: the other one helps", has(text, "Block Party"), text)
    NET["bostonshows.org"] = SHOWS

    # ---- trouble
    NET["mcp.nycfunevents.com"] = lambda body: ("event: message\ndata: " + json.dumps(connector(body)) + "\n\n").encode()
    text = await say(when="Saturday", what="parties"); check("the answer as a stream", "SWAY" in text, text)
    NET["mcp.nycfunevents.com"] = lambda body: {"jsonrpc": "2.0", "id": 1, "result": {"isError": True, "content": [{"type": "text", "text": "busy"}]}}
    text = await say(when="this weekend"); check("one list is down: the other helps", has(text, "Kabir", "Boston Shows"), text)
    text = await say(when="this weekend", what="comedy"); check("comedy is only in the first list", has(text, "did not work", "can't read"), text)
    NET["bostonshows.org"] = None; text = await say(when="this weekend"); check("both are down", has(text, "did not work"), text)
    NET["mcp.nycfunevents.com"] = connector; text = await say(when="this weekend"); check("only the ages are missing", has(text, "Block Party"), text)


asyncio.run(main())
done()
