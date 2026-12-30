"""Tests the trains (mbta.py) with a pretend MBTA: no internet needed. "online" asks the real one once.
Run: ~/homelab/robot/.venv/bin/python tests/test_mbta.py [online]"""
import asyncio, datetime as dt, json, os, sys, tempfile, tidy, urllib.error, urllib.parse
from pathlib import Path
os.environ["ROBOT_SILENT"] = "1"
os.environ["ROBOT_DATA"] = tempfile.mkdtemp(prefix="robot-test-")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import clock, mbta, powers, room, soul, store, web
bad, NOW = 0, dt.datetime(2027, 1, 4, 17, 0, tzinfo=store.ZONE)
FAKE = {"predictions": [], "schedules": [], "alerts": [], "down": 0, "asked": []}
OWN = {"stops": [{"station": "place-lech", "route": "Green-E", "way": 0}, {"station": "place-north", "route": "Orange", "way": None}, {"station": "place-haecl", "route": "Orange", "way": None}]}


def check(name, ok, note=""):
    global bad
    bad += not ok
    print(("ok    " if ok else "WRONG ") + name + ((" -> " + str(note)[:420]) if note and not ok else ""))


def train(station, route, way, to, minutes, **more):
    """One row of the pretend service. minutes None: it ends here."""
    t = None if minutes is None else (NOW + dt.timedelta(minutes=minutes)).isoformat()
    return {"station": station, "route": route, "way": way, "to": to, "arrival_time": t or NOW.isoformat(), "departure_time": t, **more}


def answer(url, seconds, body=None):
    kind, ask = urllib.parse.urlsplit(url).path.strip("/"), dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
    FAKE["asked"].append((kind, ask))
    if FAKE["down"]:
        raise urllib.error.HTTPError(url, FAKE["down"], "no", {}, None) if FAKE["down"] > 1 else OSError("no internet")
    if kind == "alerts":
        return json.dumps({"data": [{"attributes": a} for a in FAKE["alerts"]]}).encode()
    data, more = [], {}
    for n, r in enumerate(FAKE[kind]):
        if r["station"] in ask["filter[stop]"].split(",") and r["route"] in ask["filter[route]"].split(",") and (kind != "schedules" or (dt.datetime.fromisoformat(r["departure_time"] or r["arrival_time"]) - dt.timedelta(hours=3)).date().isoformat() == ask["filter[date]"]):
            trip = r.get("trip", "t%d" % n)
            data.append({"attributes": {k: v for k, v in r.items() if k not in ("station", "route", "way", "to", "live")} | {"direction_id": r["way"]},
                         "relationships": {"route": {"data": {"id": r["route"]}}, "stop": {"data": {"id": "p" + r["station"]}}, "trip": {"data": {"id": trip}}, "prediction": {"data": {"id": "x" + trip} if "live" in r else None}}})
            more["stop", "p" + r["station"]] = {"relationships": {"parent_station": {"data": {"id": r["station"]}}}}
            more["trip", trip] = {"attributes": {"headsign": r["to"]}}
            if "live" in r:
                more["prediction", "x" + trip] = {"attributes": r["live"]}
    return json.dumps({"data": data, "included": [{"type": t, "id": i, **v} for (t, i), v in more.items()]}).encode()


def alert(effect, header, routes, start, end=None, severity=7, way=None, stops=()):
    span = lambda h: None if h is None else (NOW + dt.timedelta(hours=h)).isoformat()
    return {"effect": effect, "header": header, "short_header": "", "severity": severity, "active_period": [{"start": span(start), "end": span(end)}],
            "informed_entity": [{"route": r, "direction_id": way, "stop": s} for r in routes for s in stops or [None]]}


async def ask(settings=OWN, now=NOW, **given):
    web._cache.clear()
    try:
        text = (await mbta.answer(settings, now, given.pop("what", "next"), **given))[0]
    except web.Trouble as e:
        text = "TROUBLE " + str(e)
    return text


async def main():
    name = lambda said, rail=False: mbta.STATIONS.get(mbta.find(said, rail))
    for said, want in {"Mass Ave": "Massachusetts Avenue", "the Pru": "Prudential", "prudential station": "Prudential", "back bay": "Back Bay", "Medford Tufts": "Medford/Tufts", "Tufts Medical": "Tufts Medical Center", "Harvard Square": "Harvard",
                       "Harvard Ave": "Harvard Avenue", "North Station": "North Station", "south station": "South Station", "JFK": "JFK/UMass", "Kendall": "Kendall/MIT", "Lechmier": "Lechmere", "Logan Airport": "Airport", "Framingham": "Framingham", "Atlantis": None}.items():
        check("station: %s" % said, name(said) == want, name(said))
    for said, want in {"": [], "the T": [], "orange line": ["Orange"], "Green Line E": ["Green-E"], "the E branch": ["Green-E"], "green": mbta.GREEN, "red and blue": ["Red", "Blue"], "39 bus": ["39"], "Silver Line 4": ["751"], "SL1": ["741"], "Worcester Line": ["CR-Worcester"], "purple": None}.items():
        got = mbta.lines_for(said); check("line: %s" % said, got == (list(mbta.RAIL) if want is None else want), got)
    check("an unknown line", mbta.lines_for("yellow line") is None)
    for (route, station, toward), want in {("Orange", "place-bbsta", "Oak Grove"): (1, None), ("Orange", "place-bbsta", "to Forest Hills"): (0, None), ("Orange", "place-bbsta", "inbound"): (1, None), ("Orange", "place-bbsta", "outbound"): (0, None),
                                           ("Orange", "place-north", "downtown"): (0, None), ("Orange", "place-bbsta", "northbound"): (1, None), ("Orange", "place-bbsta", "North Station"): (1, None), ("Red", "place-andrw", "South Station"): (1, None),
                                           ("Red", "place-pktrm", "Braintree"): (0, {"Braintree"}), ("Red", "place-pktrm", "JFK"): (0, None), ("Green-E", "place-prmnl", "Medford"): (1, None), ("Orange", "place-bbsta", "Harvard"): None}.items():
        got = mbta.heading(route, station, toward); check("direction: %s from %s to %s" % (route, mbta.STATIONS[station], toward), got == want, got)

    # ---- the next trains
    FAKE["predictions"] = [train("place-lech", "Green-E", 0, "Heath Street", 4), train("place-lech", "Green-E", 0, "Heath Street", 12), train("place-lech", "Green-E", 1, "Medford/Tufts", 2), train("place-north", "Orange", 0, "Forest Hills", 7),
                           train("place-north", "Orange", 0, "Forest Hills", 15), train("place-haecl", "Orange", 0, "Forest Hills", 9), train("place-haecl", "Orange", 1, "Oak Grove", 0.3), train("place-haecl", "Orange", 1, "Oak Grove", 8.2),
                           train("place-north", "Orange", 1, "Oak Grove", 3, schedule_relationship="CANCELLED"), train("place-north", "Orange", 1, "Oak Grove", 10.6), train("place-north", "Orange", 1, "Oak Grove", -1), train("place-north", "Orange", 1, "Oak Grove", None)]
    want = "Green Line to Heath Street: Lechmere in 4 and 12 minutes. Orange Line to Oak Grove: Haymarket now and in 8 minutes, North Station in 11 minutes. Orange Line to Forest Hills: North Station in 7 minutes, Haymarket in 9 minutes."
    text = await ask(); check("their own stops, in the order of the ride", want in text and "timetable" not in text, text)
    check("one question to the MBTA for all stops", [k for k, _ in FAKE["asked"]].count("predictions") == 1, FAKE["asked"])
    web._cache.clear(); rows = await mbta.wall(dict(OWN, walk={"place-north": 7}), NOW)
    check("the board for the pages", [(r["line"], r["to"], [(s["name"], len(s["at"]), s["walk"]) for s in r["stops"]]) for r in rows] == [("Green Line", "Heath Street", [("Lechmere", 2, 0)]), ("Orange Line", "Oak Grove", [("Haymarket", 2, 0), ("North Station", 1, 7)]), ("Orange Line", "Forest Hills", [("North Station", 2, 7), ("Haymarket", 1, 0)])]
          and rows[0]["stops"][0]["at"][0] == (NOW + dt.timedelta(minutes=4)).timestamp() and len({r["color"] for r in rows}) == 2, rows)
    check("no stops, no board", await mbta.wall({}, NOW) == [])
    text = await ask(line="orange", toward="Forest Hills"); check("one line, one direction", "Orange Line to Forest Hills: North Station in 7 and 15 minutes, Haymarket in 9 minutes." in text and "Oak Grove" not in text, text)
    text = await ask(line="green"); check("one line, more times", "Lechmere in 4 and 12 minutes" in text and "Orange" not in text and "Medford" not in text, text)
    text = await ask(line="green", toward="Medford"); check("the other direction when they ask for it", "Green Line to Medford Tufts: Lechmere in 2 minutes" in text and "Heath" not in text, text)
    text = await ask(station="my nearest stops", toward="both ways"); check("'nearest' means their own", want in text, text)
    text = await ask(station="Haymarket and North Station"); check("two stations at once", "Haymarket now" in text and "North Station in 7" in text and "Lechmere" not in text, text)
    text = await ask(toward="Harvard"); check("another line: where to change", "Orange Line to Forest Hills" in text and "change at Downtown Crossing to the Red Line" in text and "change at Park Street to the Red Line" in text and "Oak Grove" not in text, text)
    text = await ask(settings=dict(OWN, walk={"place-lech": 6, "place-north": 7, "place-haecl": 9}))
    check("walking: only trains they can catch", "Lechmere in 12 minutes (leave in 6)" in text and "North Station in 7 minutes (leave now)" in text and "Haymarket in 9 minutes (leave now)" in text and "4 and" not in text, text)
    check("a line none of their stops has", "TROUBLE None of their own stops is on the Red Line" in await ask(line="red"), await ask(line="red"))
    check("a station that is not there", "TROUBLE I don't know a station called Atlantis" in await ask(station="Atlantis"))
    check("no stops yet", "what=save" in await ask(settings={}))
    FAKE["predictions"] = [train("place-pktrm", r, w, to, m) for r, w, to, m in (("Red", 0, "Ashmont", 3), ("Red", 0, "Braintree", 5), ("Red", 1, "Alewife", 1), ("Green-B", 0, "Boston College", 2), ("Green-C", 0, "Cleveland Circle", 4), ("Green-D", 0, "Riverside", 6), ("Green-E", 0, "Heath Street", 20))]
    text = await ask(station="Park Street"); check("a big station: the first ones", "Alewife" in text and "Heath" not in text and "ask which one" in text, text)
    text = await ask(station="Park Street", toward="Braintree"); check("a line with two ends", "to Braintree" in text and "Ashmont" not in text, text)
    text = await ask(station="Park Street", line="green"); check("letters when there are several branches", "Green Line B to Boston College" in text and "Red" not in text, text)

    # ---- night, trouble, commuter rail
    FAKE["predictions"], night = [], dt.datetime(2027, 1, 5, 1, 30, tzinfo=store.ZONE)
    FAKE["schedules"] = [train("place-lech", "Green-E", 0, "Heath Street", 12 * 60 + 11), train("place-lech", "Green-E", 0, "Heath Street", 12 * 60 + 25), train("place-north", "Orange", 1, "Oak Grove", 12 * 60 + 20)]
    text = await ask(now=night); check("at night: the first trains", "No trains are coming there right now" in text and "Lechmere at 5:11 AM." in text and "North Station at 5:20 AM" in text, text)
    days = sorted((a["filter[date]"], a["filter[min_time]"]) for k, a in FAKE["asked"][-4:] if k == "schedules"); check("the MBTA's day ends at 3", days == [("2027-01-04", "25:30"), ("2027-01-05", "03:00")], days)
    FAKE["schedules"], FAKE["asked"] = [], []
    check("nothing at all", "no trains there right now" in await ask())
    FAKE["schedules"] = [train("place-bbsta", "CR-Worcester", 0, "Worcester", 30, trip="a", live={"departure_time": (NOW + dt.timedelta(minutes=36)).isoformat()}), train("place-WML-0214", "CR-Worcester", 0, "Worcester", 70, trip="a"),
                         train("place-bbsta", "CR-Worcester", 1, "South Station", 20, trip="b"), train("place-WML-0214", "CR-Worcester", 1, "South Station", -20, trip="b"), train("place-bbsta", "CR-Needham", 0, "Needham Heights", 40, trip="c")]
    text = await ask(line="commuter rail", station="Back Bay", toward="Framingham")
    check("commuter rail, live and with the arrival", "5:36 PM from Back Bay to Worcester on the Framingham Worcester Line, there at 6:10 PM (6 minutes late)" in text and "Needham" not in text and "South Station" not in text, text)

    # ---- whole trips, with the arrival
    ride = lambda trip, route, way, to, *stops, **more: [train(station, route, way, to, minutes, trip=trip, **more) for station, minutes in stops]
    orange = lambda trip, at, **more: ride(trip, "Orange", 0, "Forest Hills", ("place-haecl", at), ("place-dwnxg", at + 3), **more)
    red = lambda trip, at: ride(trip, "Red", 1, "Alewife", ("place-dwnxg", at), ("place-davis", at + 17))
    FAKE["alerts"], FAKE["schedules"] = [], orange("o1", 5) + orange("o2", 15) + orange("o3", 25) + red("r1", 9) + red("r2", 14) + red("r3", 24) + red("r4", 33)
    text = await ask(what="trip", toward="Davis"); check("with a change, and enough time for it", "The Orange Line to Forest Hills leaves Haymarket at 5:05 PM, change at Downtown Crossing to the Red Line at 5:14 PM. They are at Davis at 5:31 PM, 26 minutes in all." in text, text)
    text = await ask(what="how do I get there", toward="Davis", by=NOW + dt.timedelta(minutes=55)); check("to be there in time: the last one that works", "leaves Haymarket at 5:25 PM" in text and "at Davis at 5:50 PM" in text and "remind them when to leave" in text, text)
    text = await ask(what="trip", toward="Davis", settings=dict(OWN, walk={"place-haecl": 8})); check("with the way to the station", text.startswith("Leave at 5:07 PM, walk 8 minutes, the Orange Line") and "at Davis at 5:41 PM, 34 minutes in all" in text, text)
    FAKE["schedules"] = orange("o1", 5, live={"departure_time": None, "schedule_relationship": "CANCELLED"}) + orange("o2", 15)
    text = await ask(what="trip", toward="Downtown Crossing"); check("direct, and never a cancelled train", "leaves Haymarket at 5:15 PM. They are at Downtown Crossing at 5:18 PM" in text and "change" not in text, text)
    check("too late to be there in time", "TROUBLE I find no train that gets them to Downtown Crossing by 5:06 PM" in await ask(what="trip", toward="Downtown Crossing", by=NOW + dt.timedelta(minutes=6)), await ask(what="trip", toward="Downtown Crossing", by=NOW + dt.timedelta(minutes=6)))
    check("already there", "Haymarket is where they get on" in await ask(what="trip", toward="Haymarket"))
    FAKE["schedules"] = ride("w1", "CR-Worcester", 0, "Worcester", ("place-bbsta", 40), ("place-WML-0442", 110))
    back_bay = {"stops": [{"station": "place-bbsta", "route": "Orange", "way": None}]}
    text = await ask(what="trip", toward="Worcester", settings=back_bay); check("far away: the commuter rail", "leaves Back Bay at 5:40 PM. They are at Worcester at 6:50 PM" in text, text)
    check("no commuter rail at their stop", "commuter rail" in await ask(what="trip", toward="Worcester", settings={"stops": [{"station": "place-lech", "route": "Green-E", "way": 0}]}))
    FAKE["schedules"] = []

    # ---- alerts
    delay = alert("DELAY", "Orange Line: Delays of about 15 minutes due to a disabled train at Ruggles.", ["Orange"], -0.5, severity=4)
    plan = alert("SUSPENSION", "Green Line: No trains between Lechmere & Copley on January 9 - 10. Use shuttle buses from Babcock St.", ["Green-D", "Green-E"], 24 * 4 + 10, 24 * 6, stops=("place-lech", "place-coecl"))
    old = alert("STATION_CLOSURE", "Green Line E Branch: Symphony station is closed.", ["Green-E"], -24 * 200, stops=("place-symcl",))
    small = [alert("NOTICE", "Oak Grove: Premium parking is available.", ["Orange"], -100, severity=1), alert("ELEVATOR_CLOSURE", "Haymarket elevator is closed.", ["Orange"], -1, severity=5)]
    other = alert("SHUTTLE", "Red Line: Shuttle buses replace trains.", ["Red"], -2)
    FAKE["alerts"] = [old, plan, *small]
    text = await ask(what="alerts"); check("no trouble, but planned work", "no delays or closures on the Green Line and the Orange Line" in text and "Planned: Green Line: No trains between Lechmere and Copley on January 9 to 10." in text and "Babcock Street" in text, text)
    check("it names their own stop", "This includes their stop Lechmere." in text, text)
    check("old news is marked, small things are left out", "only if they want more: Green Line E Branch: Symphony" in text and "parking" not in text and "elevator" not in text, text)
    FAKE["alerts"] = [old, plan, delay, other]
    text = await ask(what="alerts"); check("trouble right now comes first", text.index("Right now: Orange Line: Delays of about 15 minutes") < text.index("Planned:") and "Other lines with trouble right now: the Red Line." in text, text)
    text = await ask(what="any delays?", line="red"); check("one line only", "Shuttle buses replace trains" in text and "Orange" not in text, text)
    FAKE["predictions"] = [train("place-north", "Orange", 1, "Oak Grove", 5)]; FAKE["schedules"] = []
    text = await ask(line="orange", toward="Oak Grove"); check("trouble is told with the train times", "North Station in 5 minutes" in text and "Important: Orange Line: Delays" in text, text)
    FAKE["alerts"] = [alert("DELAY", "Green Line E: Delays eastbound.", ["Green-E"], -1, way=1, severity=4)]
    check("a delay in the direction they never take", "no delays" in await ask(what="alerts"), await ask(what="alerts"))

    # ---- a word with the weather
    async def brief(alerts, now=NOW, settings=OWN):
        web._cache.clear(); FAKE["alerts"] = alerts; return await mbta.brief(settings, now)
    check("weather: all fine", "no alerts on the Green Line and the Orange Line" in await brief([old, plan]), await brief([old, plan]))
    check("weather: a delay", "Delays of about 15 minutes" in await brief([old, delay]))
    check("weather: work that starts tomorrow", "No trains between Lechmere" in await brief([plan], NOW + dt.timedelta(days=3)))
    check("weather: no stops, no word", await brief([delay], settings={}) == "")
    FAKE["down"] = 1; check("weather: the MBTA is silent", await brief([delay]) == "")
    check("no internet: no old times", "TROUBLE I can't reach" in await ask(), await ask())
    FAKE["down"] = 429; check("asked too often", "TROUBLE That service is busy" in await ask(), await ask()); FAKE["down"] = 0

    # ---- the last train home
    ride = lambda trip, route, way, to, *calls: [train(st, route, way, to, minutes, trip=trip) for st, minutes in calls]
    FAKE["alerts"] = []; FAKE["schedules"] = ride("o1", "Orange", 0, "Forest Hills", ("place-north", 390), ("place-haecl", 392)) + ride("o2", "Orange", 0, "Forest Hills", ("place-north", 460), ("place-haecl", 462)) + ride("e1", "Green-E", 0, "Heath Street", ("place-lech", 440))
    text = await ask(what="last"); check("the last ones at their own stops", "North Station, Orange Line to Forest Hills at 12:40 AM" in text and "Lechmere, Green Line to Heath Street at 12:20 AM" in text and "11:30 PM" not in text and "tonight" in text, text)
    FAKE["schedules"] = (ride("r1", "Red", 0, "Ashmont", ("place-davis", 425), ("place-dwnxg", 442)) + ride("r2", "Red", 0, "Braintree", ("place-davis", 445), ("place-dwnxg", 462))
                         + ride("o3", "Orange", 1, "Oak Grove", ("place-dwnxg", 450), ("place-haecl", 453), ("place-north", 455)) + ride("o4", "Orange", 1, "Oak Grove", ("place-dwnxg", 443), ("place-haecl", 446)))
    text = await ask(what="last", station="Davis"); check("the last one that still catches the other", "Red Line to Ashmont at 12:05 AM, change at Downtown Crossing to the Orange Line to Oak Grove at 12:30 AM. They are at Haymarket at 12:33 AM" in text and "ten minutes early" in text, text)
    text = await ask(what="last", station="Davis", now=NOW + dt.timedelta(minutes=430)); check("at ten past midnight it is gone", "TROUBLE I find no train home from Davis" in text, text)
    FAKE["schedules"] = ride("o5", "Orange", 1, "Oak Grove", ("place-bbsta", 445), ("place-haecl", 455)) + ride("o6", "Orange", 1, "Oak Grove", ("place-bbsta", 400), ("place-haecl", 410))
    text = await ask(what="last", station="Back Bay"); check("without a change", "from Back Bay tonight: the Orange Line to Oak Grove at 12:25 AM. They are at Haymarket at 12:35 AM" in text, text)
    FAKE["asked"].clear(); text = await ask(what="last", station="Back Bay", day=dt.date(2027, 1, 9)); check("another night", "TROUBLE" in text and {a["filter[date]"] for k, a in FAKE["asked"] if k == "schedules"} == {"2027-01-09"}, (text, FAKE["asked"]))
    check("the commuter rail, an unknown place, no stops", "commuter rail" in await ask(what="last", station="Salem") and "don't know a station" in await ask(what="last", station="Atlantis") and "Ask which station" in await ask({}, what="last"))
    FAKE["alerts"] = [alert("SHUTTLE", "Shuttle buses replace Orange Line trains between Back Bay and North Station tonight.", ["Orange"], -1, 12)]
    text = await ask(what="last", station="Back Bay"); check("a shuttle bus instead: it says so", "Important: Shuttle buses replace" in text, text); FAKE["alerts"], FAKE["schedules"] = [], []

    # ---- the tools, as the cloud calls them
    s = store.Store(); s.now = lambda: NOW
    r = room.Room(s); p = powers.Powers(s, r, clock.Clock(s, r), soul.Soul(s))
    async def sunny(spot, when=""): return "%s now: 40 degrees, sunny." % spot["name"]
    web.weather = sunny; FAKE["alerts"] = [delay]; web._cache.clear()
    text = await p.call("trains", {}); check("no stops: it asks", "Ask which station" in text or "ask which" in text.lower(), text)
    text = await p.call("trains", {"what": "save", "station": "Davis", "toward": "Alewife", "walk": "6"}); check("a stop by voice", "Davis, Red Line towards Alewife" in text and "6 minutes on foot to Davis" in text and p.settings["stops"] == [{"station": "place-davis", "route": "Red", "way": 1}] and p.settings["walk"] == {"place-davis": 6}, (text, p.settings))
    text = await p.call("trains", {"what": "save", "station": "Back Bay", "line": "orange"}); check("both ways", p.settings["stops"][1:] == [{"station": "place-bbsta", "route": "Orange", "way": None}], p.settings)
    text = await p.call("trains", {"walk": "Davis 7 minutes, Back Bay 5"}); check("walking times for several", p.settings["walk"] == {"place-davis": 7, "place-bbsta": 5}, (text, p.settings))
    p.settings["home"] = {"name": "Boston", "region": "Massachusetts", "country": "US", "lat": 42.36, "lon": -71.06, "zone": "America/New_York"}
    text = await p.call("weather", {}); check("the weather at home tells about the trains", "40 degrees" in text and "Delays of about 15 minutes" in text, text)
    text = await p.call("weather", {"when": "weekend"}); check("but not for the weekend", "Delays" not in text, text)
    FAKE["schedules"] = orange("o3", 25); p.settings["stops"].append({"station": "place-haecl", "route": "Orange", "way": None}); web._cache.clear()
    text = await p.call("trains", {"what": "trip", "toward": "Downtown Crossing", "by": "by 6 pm"}); check("a trip by voice", "leaves Haymarket at 5:25 PM" in text and "at 5:28 PM" in text, text)
    FAKE["asked"].clear(); text = await p.call("trains", {"what": "last", "station": "Davis", "by": "New Year's Eve"}); check("the last train on a holiday, by voice", {a["filter[date]"] for k, a in FAKE["asked"] if k == "schedules"} == {"2027-12-31"}, (text, FAKE["asked"]))
    p.settings["stops"].pop(); FAKE["schedules"] = []
    text = await p.call("trains", {"what": "remove", "station": "Davis"}); check("a stop can go", len(p.settings["stops"]) == 1 and "place-davis" not in p.settings["walk"], (text, p.settings))
    saved = json.loads((Path(os.environ["ROBOT_DATA"]) / "settings.json").read_text()); check("it is written down", saved["stops"][0]["station"] == "place-bbsta", saved)
    FAKE["alerts"] = [dict(a, header=a["header"] + " Riders should allow extra time and listen for announcements at every station along the line." * 4) for a in (delay, plan, other, delay, plan)]; web._cache.clear(); p.settings["stops"] = list(OWN["stops"])
    text = await p.call("trains", {"what": "alerts"}); check("never too long for the cloud", len(text.encode()) <= 1000 and "with the exact dates" in text and "Planned:" in text and text.count("Delays of about") == 2, (len(text.encode()), text))
    if "online" in sys.argv:
        web._get = REAL; web._cache.clear()
        for given in ({}, {"what": "alerts"}):
            text = (await mbta.answer(OWN, store.Store().now(), **given))[0]; check("the real MBTA %s" % given, "MBTA" in text and len(text) > 100, text); print("      " + text)


REAL, web._get = web._get, answer
asyncio.run(main())
print("ALL GOOD" if not bad else "%d WRONG" % bad)
sys.exit(bool(bad))
