"""Tests how the brain lets Boop dance (dance.py) with a pretend Spotify app and pretend screens: no sound, and no steps (those are in boop/tools/checks/dance.mjs).
Run: .venv/bin/python tests/test_dance.py"""
import asyncio, contextlib, datetime as dt, re, sys, tempfile, time
from pathlib import Path
from pretend import NET, brain, check, done, has, store
import dance, panel, remote, soul, spotify

T = dt.datetime(2026, 12, 30, 18, tzinfo=store.ZONE)
FOLDER = Path(tempfile.mkdtemp(prefix="robot-test-"))
HERE = Path(__file__).resolve().parent.parent
NET["itunes.apple.com"] = lambda p: {"results": []}
SHORT = {"id": "renegade", "name": "Renegade", "steps": "Somebody", "song": "spotify:track:Renegade00000000000001", "first": 10, "before": 0.8, "long": 1.4}


@contextlib.asynccontextmanager
async def house(mood="open"):
    """The brain with the pretend app and one screen. got: what the screen heard, each with the moment. notes(): what the app was told."""
    p = brain([T])
    s, d, file, stop = p.spotify, p.dancer, FOLDER / ("%s-%f" % (mood, time.time())), asyncio.Event()
    s.helper = [sys.executable, "-I", str(Path(__file__).with_name("pretend_spotify.py")), str(file), mood]
    job, p.got = asyncio.ensure_future(s.run(stop)), []
    d.show, d.screens = lambda m: p.got.append((time.time(), m)), lambda: ["a screen"]
    p.nerve.attached, p.nerve.state = True, "idle"
    p.notes = lambda: file.read_text().split("\n")[:-1] if file.exists() else []
    await s.until(lambda: s.app and (mood != "open" or s.volume is not None) and (mood != "forbidden" or s.denied), 5)
    try:
        yield p
    finally:
        stop.set()
        await job


async def soon(test, seconds=4.0):
    end = time.monotonic() + seconds
    while not test() and time.monotonic() < end:
        await asyncio.sleep(0.01)
    return bool(test())


def names():
    which = dance.Dancer.which
    check("the names that people say", all((which(w) or {}).get("id") == want for w, want in {"renegade": "renegade", "the Renegade": "renegade", "do the renegade dance, please": "renegade", "Corvette, Corvette": "corvette",
          "the TikTok corvette": "corvette", "corvette corvette": "corvette", "the Soulja Boy": "crank", "do the soulja boy dance": "crank", "Crank That (Soulja Boy)": "crank", "soldier boy": "crank", "crank dat": "crank"}.items()))
    check("hit em with it, and all the ways to say that: Crank That", all((which(w) or {}).get("id") == "crank" for w in ("hit em with it", "Hit 'em with it!", "hit them with it", "hit him with it", "hit em with that", "hit 'em with that, Boop",
          "hit em with it, soulja boy", "hit em", "hit it")), [w for w in ("hit em with it", "hit them with it", "hit him with it", "hit em with that", "hit em", "hit it") if (which(w) or {}).get("id") != "crank"])
    check("but whoever names another dance gets that one", which("hit em with the renegade")["id"] == "renegade" and which("hit em with it, do the corvette")["id"] == "corvette")
    check("and those of other dances", not any(which(w) for w in ("the macarena", "floss", "savage", "", "dance")), [w for w in ("the macarena", "floss", "savage", "", "dance") if which(w)])
    made = {k: (60 / float(bpm), float(ends)) for k, (bpm, ends) in zip(("renegade", "corvette", "crank"), re.findall(r'steps\("[^"]+", (\d+), \w+_KEYS(?:\.k)?, \w+_PARTS, ([\d.]+)f?,', (HERE / "boop/src/dance.cpp").read_text()))}
    check("the brain and the screen agree when a dance is over", len(made) == len(dance.DANCES) and all(abs((made[d["id"]][1] - 1) * made[d["id"]][0] - d["long"]) < 0.05 for d in dance.DANCES), made)
    check("every dance names its song, the song's address and who made up the steps", all(spotify.address(d["song"]) == d["song"] and len(d["steps"]) > 3 and d["title"] and d["artist"] for d in dance.DANCES), dance.DANCES)
    check("the song begins about five seconds before the steps, as the owner wants it, or the steps begin with the song", all(4 <= d["before"] <= 6 and d["before"] <= d["first"] or d["before"] == d["first"] < 0.5 for d in dance.DANCES), dance.DANCES)


async def performs():
    async with house() as p:
        d, began = p.dancer, time.time()
        check("a dance ends well", await d.perform(SHORT) == "")
        first, last, steps = p.got[0][1], p.got[-1][1], [(t, m["at"]) for t, m in p.got[1:-1]]
        check("he goes on stage before the song is there, and leaves it at the end", first == {"t": "dance", "name": "renegade", "at": dance.WAITS} and last["name"] == "" and all(m["name"] == "renegade" for _, m in p.got[:-1]), p.got)
        check("the song begins so many seconds before the first count", p.notes().count("dance spotify:track:Renegade00000000000001 9.20") == 1 and abs(steps[0][1] + .8 - dance.EARLY) < .1, (p.notes(), steps[:2]))
        check("his screen hears again and again at which second the song is", len(steps) >= 5 and all(abs((t - steps[0][0]) - (at - steps[0][1])) < .06 for t, at in steps), steps)
        check("until the last pose", 1.0 < steps[-1][1] <= 1.4 + dance.EARLY + .01 and p.got[-1][0] - steps[-1][0] < 1.6, steps[-1])
        notes = p.notes()
        check("then it gets quiet softly, the song stops, and the volume is what it was", "pause" in notes and [n for n in notes[:notes.index("pause")] if n.startswith("part")][-4:] == ["part 70", "part 45", "part 25", "part 10"]
              and await soon(lambda: p.notes()[-1] == "part 100") and p.room.dim == 1.0 and not p.spotify.playing, notes[-9:])
        check("it begins softly", notes.index("part 30") < notes.index("dance spotify:track:Renegade00000000000001 9.20"), notes[:6])
        check("he can dance once more", not d.busy and d.now is None and d.trouble() == "")


async def before():
    async with house() as p:
        s, d = p.spotify, p.dancer
        problem, _ = await s.play("jazz")
        song, jazz = s.now["id"], s.list
        s.now["at"] = 61.0
        await d.perform(SHORT)
        back = [n for n in p.notes() if n.startswith("dance " + song)]
        check("music was on: it goes on afterwards, in its list and where it was", not problem and jazz.startswith("spotify:playlist:") and len(back) == 1 and back[0].split()[3] == jazz and 60.5 < float(back[0].split()[2]) < 63 and s.playing and p.room.dim == 1.0, (jazz, back))
        p.got.clear()
        job = asyncio.ensure_future(d.perform(SHORT))
        await soon(lambda: len(p.got) > 2)
        check("while he dances nobody else can wish for a dance", has(d.trouble(), "already") and has(await p.call("dance", {"name": "corvette"}), "already"))
        d.over()
        t = time.time()
        await soon(lambda: p.got[-1][1]["name"] == "")
        check("a finger or his name ends it at once", time.time() - t < .3, p.got[-1])
        await job
        check("and the music from before goes on, too", len([n for n in p.notes() if n.startswith("dance " + song)]) == 2 and s.playing)
        p.got.clear()
        job = asyncio.ensure_future(d.perform(dict(SHORT, long=8)))
        await soon(lambda: len(p.got) > 2)
        stopped = await p.call("music", {"action": "stop"})
        await job
        check("somebody wants it quiet: then nothing comes back", has(stopped, "quiet") and not s.playing and len([n for n in p.notes() if n.startswith("dance " + song)]) == 2 and p.got[-1][1]["name"] == "", (stopped, p.notes()[-6:]))
        await p.tune_in("rain")
        await d.perform(SHORT)
        check("a calm sound comes back as well", p.room.now and p.room.now["name"] == "rain" and not s.playing, p.room.now)


async def changes():
    """Somebody wants to hear something else in the middle of a dance, or the song was on already."""
    long = dict(SHORT, long=8)
    async with house() as p:
        s, d = p.spotify, p.dancer
        await s.play("jazz")
        song, dances = s.now["id"], lambda: [n for n in p.notes() if n.startswith("dance")]

        async def dancing():
            p.got.clear()
            job = asyncio.ensure_future(d.perform(long))
            await soon(lambda: len(p.got) > 2)
            return job, len(p.notes())
        job, since = await dancing()
        s.next()                                                                     # in the window of Spotify, or on the phone page
        t = time.time()
        await job
        check("the next song: he stops at once, it plays on, and nothing from before comes back", time.time() - t < .5 and p.got[-1][1]["name"] == "" and s.playing and s.now["title"] in ("Dreams", "Valerie")
              and not [n for n in p.notes()[since:] if n.startswith("dance") or n == "pause"] and await soon(lambda: p.notes()[-1] == "part 100") and p.room.dim == 1.0, p.notes()[since:])
        await s.play("jazz")
        for wish, begins in (("rock", "track spotify:playlist:"), ("rain", None)):
            job, since = await dancing()
            problem, _ = await p.tune_in(wish)
            notes = p.notes()[since:]
            check("they wish for %s: he stops, it is quiet for a moment, and then they get only that" % wish, not problem and job.done() and "pause" in notes and not [n for n in notes if n.startswith("dance")]
                  and (s.playing and [n for n in notes if n.startswith(begins)] and notes.index("pause") < [n.startswith(begins) for n in notes].index(True) if begins else not s.playing and p.room.now["name"] == "rain"), notes)
        await p.room.stop_music()
        await s.play("jazz")
        job, since = await dancing()
        check("they want it quiet: nothing comes back", await p.quiet() and job.done() and not s.playing and not [n for n in p.notes()[since:] if n.startswith("dance")], p.notes()[since:])

        await s.play("jazz")
        song, since = s.now["id"], len(p.notes())
        job = asyncio.ensure_future(d.perform(SHORT))
        await soon(lambda: d.busy and not d.now)
        d.over()                                                                     # his screen says a little late that he has stopped
        await job
        check("a late word of his screen does not keep the music from coming back", s.playing and s.now["id"] == song and p.notes()[-1] == "part 100", p.notes()[since:])
        s.now["id"], since = "spotify:episode:Podcast0000000000001", len(p.notes())
        await d.perform(SHORT)
        check("a podcast comes back as well", [n for n in p.notes()[since:] if n.startswith("dance spotify:episode:Podcast0000000000001 ")], p.notes()[since:])
        s._send("track " + SHORT["song"])
        await s.until(lambda: s.now["id"] == SHORT["song"], 2)
        since = len(p.notes())
        await d.perform(SHORT)
        check("the song of the dance was on already: it plays on", s.playing and len(dances()) and not [n for n in p.notes()[since:] if n == "pause"] and sum(n.startswith("dance") for n in p.notes()[since:]) == 1, p.notes()[since:])


async def too_early():
    """Something happens before the song is there."""
    async with house("quiet") as p:
        s, d = p.spotify, p.dancer
        for what, does in (("a finger, or his name", lambda: d.over()), ("quiet, please", lambda: asyncio.ensure_future(p.quiet()))):
            p.got.clear()
            since, job = len(p.notes()), asyncio.ensure_future(d.perform(SHORT))
            await soon(lambda: "dance" in " ".join(p.notes()[since:]))
            does()
            t = time.time()
            check("%s, before the song is there: he leaves the stage, and it does not begin later" % what, await job == "" and time.time() - t < .5 and p.got[-1][1]["name"] == "" and p.notes()[-1] in ("pause", "part 100")
                  and "pause" in p.notes()[since:] and p.room.dim == 1.0, p.notes()[since:])
    async with house("closed") as p:
        await p.dancer.perform(SHORT)
        check("Spotify is closed: it opens while he is still talking", p.notes()[0] == "open" and [n for n in p.notes() if n.startswith("dance")], p.notes()[:4])
    async with house("closed") as p:
        slow, page = await p.call("dance", {"name": "renegade"}), p.dancer.slowly()
        p.dancer.over()
        await p.dancing
        check("and he tells people that the song needs some seconds", "about ten seconds" in slow and "Watch this" not in slow and "about ten seconds" in page, slow)
        await soon(lambda: p.spotify.app == "open")
        quick = await p.call("dance", {"name": "renegade"})
        p.dancer.over()
        await p.dancing
        check("with an open one nobody has to wait, and he says nothing about it", "Watch this" in quick and "seconds" not in quick and not p.dancer.slowly(), quick)
    async with house() as p:
        n = p.nerve
        n.state = "listening"
        await p.call("dance", {"name": "renegade"})
        await p.call("music", {"what": "jazz"})
        song = p.spotify.now["id"]
        check("the cloud asks for the dance and for music in one breath: the dance is still to come", p.dancer.busy and not p.got)
        n.state = "idle"
        check("and it comes", await soon(lambda: len(p.got) > 2))
        p.dancer.over()
        await p.dancing
        check("and then that music goes on", p.spotify.playing and p.spotify.now["id"] == song, p.spotify.now)
        n.state = "listening"
        await p.call("dance", {"name": "renegade"})
        p.got.clear()
        await asyncio.sleep(.05)
        await p.call("help_now", {"what": "somebody is choking"})
        n.state = "idle"
        check("an emergency: no dance, and no music", await soon(lambda: not p.dancer.busy) and not p.got and not p.spotify.playing, (p.got, p.spotify.now))


async def talks():
    async with house() as p:
        n = p.nerve
        n.state = "listening"
        text = await p.call("dance", {"name": "the renegade"})
        check("the tool: he says a few words, and knows who made up the steps", has(text, "Renegade", "two or three", dance.DANCES[0]["steps"]), text)
        await asyncio.sleep(.3)
        early = list(p.got)
        n.state = "speaking"
        await asyncio.sleep(.4)
        middle = list(p.got)
        n.state = "listening"
        check("the dance waits until he has said his sentence", not early and not middle and await soon(lambda: p.got), (early, middle))
        p.dancer.over()
        await p.dancing
        no = await p.call("dance", {"name": "the macarena"})
        check("another dance: a friendly no that names all three", has(no, "don't know", "Renegade", "Corvette Corvette", "Crank That", "ask"), no)
        n.state, seen = "idle", []
        p.dancer.perform = lambda d: seen.append(d["id"]) or asyncio.sleep(0)
        for words in ("dance", "do the renegade", "dancing the corvette", "Hit 'em with it!"):
            await p.call("fun", {"kind": words})
        for words in ("", "any", "something"):
            await p.call("dance", {"name": words})
        check("the other tool passes a dance on, and without a name he picks one", len(seen) == 7 and seen[1:4] == ["renegade", "corvette", "crank"], seen)
        check("a show: he has none", has(await p.call("fun", {"kind": "magic show"}), "no shows"))
        p.dancer.screens = lambda: []
        check("no screen has a line: he says so", has(await p.call("dance", {"name": "renegade"}), "no line") and len(seen) == 7)
        p.dancer.screens, p.dancer.able = lambda: ["a screen"], False
        old = await p.call("dance", {"name": "crank"})
        for _ in range(12):
            await p.call("dance", {"name": ""})
        check("his program is older than the third dance: he says so, and never picks it by himself", has(old, "next program", "Tell them") and len(seen) == 19 and "crank" not in seen[7:], (old, seen[7:]))


async def trouble():
    async with house("missing") as p:
        text = await p.call("dance", {"name": "corvette"})
        check("Spotify is not there: he says what is the matter, and stays where he is", has(text, "Spotify", "Tell them") and not p.got, text)
    async with house("forbidden") as p:
        text = await p.call("dance", {"name": "corvette"})
        check("nobody has allowed it: the same", has(text, "Spotify", "Tell them") and not p.got, text)
    async with house("quiet") as p:
        real = p.spotify.dance
        p.spotify.dance = lambda *a, **_: real(*a, seconds=.4)
        check("the song does not come: he leaves the stage", has(await p.dancer.perform(SHORT), "did not start") and p.got[-1][1]["name"] == "" and not p.dancer.busy and p.room.dim == 1.0, p.got)
        check("and it must not begin later, out of nowhere", "pause" in p.notes()[[n.startswith("dance") for n in p.notes()].index(True):], p.notes())


async def buttons():
    """The phone page, and what Boop's own screen sends."""
    async with house() as p:
        r = remote.Remote(p.store, p.room, p.clock, p.soul, p, type("Link", (), {"state": "on"}))
        p.dancer.show, p.dancer.screens = lambda m: p.got.append((time.time(), m)), lambda: ["a screen"]

        async def no(**m):
            try:
                await r.do_dance(m)
            except remote.Sorry as e:
                return str(e)
            return ""
        p.nerve.state = "listening"
        check("the page: not while somebody talks to him", has(await no(name="renegade"), "talks to Boop"))
        p.nerve.state = "idle"
        check("and no dance that he does not know", has(await no(name="floss"), "doesn't know"))
        note = await r.do_dance({"name": "corvette"})
        await asyncio.sleep(0)
        check("a button: he dances, and the page says who made up the steps", has(note, "Corvette Corvette", dance.DANCES[1]["steps"], "in a moment") and r.state()["dancing"] == "corvette" and has(await no(name="renegade"), "already"), note)
        check("while he dances his chip gets no other news, except what rings", r._waits("music") and r._waits("weather") and not r._waits("ring") and not r._waits("timers"))
        await soon(lambda: len(p.got) > 3)
        said = []
        dance.log.setLevel("INFO"), dance.log.addFilter(lambda line: said.append(line.getMessage()) or False)
        await r.do_danced({"all": 1})
        check("another screen has danced to the end: this one goes on", not p.dancer.ended.is_set())
        check("and the log says how far its clock and the song were apart", len(said) == 1 and has(said[0], "behind the song") and -20 < float(said[0].split()[-5]) < 0, said)
        await r.do_danced({"all": 0})
        check("somebody has touched him: it is over, and the page knows it", await soon(lambda: not p.dancer.busy) and r.state()["dancing"] == "" and p.got[-1][1]["name"] == "" and not r._waits("music"))
        await r.do_dance({"name": "renegade"})
        await soon(lambda: len(p.got) > 2)
        check("the button again: he stops", await r.do_dance({"act": "stop"}) is None and await soon(lambda: not p.dancer.busy))


async def everything():
    await asyncio.gather(performs(), before(), changes(), too_early(), talks(), trouble(), buttons())           # each in its own house with its own app: nobody waits for anybody

names()
asyncio.run(everything())
done()
