"""Tests the music from the Spotify app (spotify.py, cover.py) with a pretend app and a pretend internet: no account, no sound.
Run: .venv/bin/python tests/test_spotify.py"""
import asyncio, base64, contextlib, datetime as dt, json, os, struct, subprocess, sys, tempfile, time, zlib
from pathlib import Path
from pretend import ASKED, NET, brain, check, done, has, store
import cover, panel, powers, remote, room, spotify, web

T = lambda day, hour, minute=0: dt.datetime(2026, 12, day, hour, minute, tzinfo=store.ZONE)
FOLDER = Path(tempfile.mkdtemp(prefix="robot-test-"))


def png(wide, high, color):
    """A small picture without any tools: the left half red, the right half in this color."""
    rows = b"".join(b"\0" + b"\xff\0\0" * (wide // 2) + bytes(color) * (wide - wide // 2) for _ in range(high))
    part = lambda name, data: struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))
    return b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", wide, high, 8, 2, 0, 0, 0)) + part(b"IDAT", zlib.compress(rows)) + part(b"IEND", b"")


# ---------------------------------------------------------------- the pretend internet: Apple's search, Wikidata, ListenBrainz, Spotify's picture server
R = lambda title, artist, album="Album": {"trackName": title, "artistName": artist, "collectionName": album}
APPLE = {"espresso": [R("Espresso (Kidz Bop Version)", "KIDZ BOP Kids", "KIDZ BOP 2025"), R("Espresso", "Sabrina Carpenter", "Short n' Sweet"), R("Espresso (Sped Up)", "Sabrina Carpenter")],
         "coldplay": [R("Clocks", "Coldplay"), R("Yellow", "Coldplay"), R("Coldplay", "Somebody Else")], "don't stop believin'": [R("Don't Stop Believin' (2022 Remaster)", "Journey", "Escape")],
         "something like that tim mcgraw": [R("Something Like That", "Tim McGraw")], "on the": [R("On My Way", "Somebody Else")], "on the radio": [R("On the Radio", "Donna Summer")], "on the donna summer": [R("On the Radio", "Donna Summer")]}
APPLE["clocks coldplay"], APPLE["trouble coldplay"] = [R("Clocks", "Coldplay")], [R("Trouble", "Coldplay")]
APPLE["espresso sabrina carpenter"] = APPLE["similar music to espresso sabrina carpenter"] = APPLE["espresso"]
NET["itunes.apple.com"] = lambda p: {"results": APPLE.get(p["term"].lower(), [])}
NET["wikidata.org"] = lambda p: {"query": {"pages": {"1": {"title": "Q45188", "index": 1}, "2": {"title": "Q9", "index": 2}}}} if p.get("generator") else {"entities": {
    "Q9": {"labels": {"en": {"value": "Coldplay"}}, "claims": {"P1902": [{"mainsnak": {"datavalue": {"value": "WrongBand000000000000A"}}}]}},
    "Q45188": {"labels": {"en": {"value": "Coldplay"}}, "claims": {"P1902": [{"mainsnak": {"datavalue": {"value": "4gzpq5DPGxSnKTe4SA8HAU"}}}], "P31": [], "P136": []}}}}
NET["listenbrainz.org"] = lambda p: [{"spotify_track_ids": ["Espresso00000000000001"] if p["artist_name"] == "Sabrina Carpenter" else ["Journey000000000000001"] if p["artist_name"] == "Journey" else ["Other00000000000000001"] if p["artist_name"] in ("Tim McGraw", "Donna Summer") else []}]
NET["open.spotify.com/oembed"] = lambda p: {"title": "Leg Day <Legends>"} if "7legday" in p["url"] else None
NET["i.scdn.co"] = png(300, 300, (0, 0, 255))


@contextlib.asynccontextmanager
async def app(p, mood="closed"):
    """The brain's Spotify with the pretend app. notes(): the commands that it got."""
    s, file, stop = p.spotify, FOLDER / ("%s-%f" % (mood, time.time())), asyncio.Event()
    s.helper = [sys.executable, "-I", str(Path(__file__).with_name("pretend_spotify.py")), str(file), mood]
    job = asyncio.ensure_future(s.run(stop))
    s.notes = lambda: file.read_text().split("\n")[:-1] if file.exists() else []
    await s.until(lambda: s.app and (mood != "open" or s.volume is not None) and (mood not in ("forbidden", "asking") or s.denied), 5)
    try:
        yield s
    finally:
        stop.set()
        await job


async def soon(test, seconds=2.0):
    end = time.monotonic() + seconds
    while not test() and time.monotonic() < end:
        await asyncio.sleep(0.01)
    return bool(test())


async def finding():
    p = brain([T(28, 8)])
    s, find = p.spotify, p.spotify.find
    kind = lambda hit: (hit or ("", "", ""))[2]
    check("a style is one of Spotify's own playlists", await find("some jazz") == ("spotify:playlist:" + spotify.style("jazz")["id"], "Jazz Classics", "style"), await find("some jazz"))
    check("a mood in their own words", [(await find(w))[1] for w in ("music for cooking", "something to study", "80s hits", "a date night playlist", "chill studying")] == ["Dance Classics", "lofi beats", "All Out 80s", "Dinner with Friends", "lofi beats"],
          [(await find(w))[1] for w in ("music for cooking", "something to study", "80s hits", "a date night playlist", "chill studying")])
    check("a song: the real one, not the children's choir", await find("Espresso") == ("spotify:track:Espresso00000000000001", "Espresso by Sabrina Carpenter", "song"), await find("Espresso"))
    asked = len(ASKED)
    check("asked once more, nobody on the internet is asked again", kind(await find("espresso")) == "song" and len(ASKED) == asked, ASKED[asked:])
    check("a band, and the famous one of two", await find("play something by Coldplay") == ("spotify:artist:4gzpq5DPGxSnKTe4SA8HAU", "Coldplay", "artist"), await find("play something by Coldplay"))
    check("a title that sounds like an order", (await find("Don't Stop Believin'"))[1] == "Don't Stop Believin' (2022 Remaster) by Journey", await find("Don't Stop Believin'"))
    check("nobody knows it: nothing is made up", await find("Zzyzx Blorp Quux") is None)
    names = [(await find(w))[1] for w in ("", "something", "surprise me", "the radio")]
    check("no wish: something for this hour", names == [spotify.style("coffee")["name"]] * 4, names)
    check("a link", await find("https://open.spotify.com/intl-de/track/11dFghVXANMlKmJXsNCbNl?si=x") == ("spotify:track:11dFghVXANMlKmJXsNCbNl", "that link", "saved"), await find("https://open.spotify.com/intl-de/track/11dFghVXANMlKmJXsNCbNl?si=x"))

    radio = {"something like Espresso": "track:Espresso00000000000001", "songs that sound like Coldplay": "artist:4gzpq5DPGxSnKTe4SA8HAU", "Coldplay radio": "artist:4gzpq5DPGxSnKTe4SA8HAU", "similar music to Espresso by Sabrina Carpenter": "track:Espresso00000000000001"}
    got = {w: await find(w) for w in radio}
    check("similar music: the radio of a song or a singer", all(got[w] and got[w][0] == "spotify:station:" + right and got[w][2] == "radio" and got[w][1].startswith("music like ") for w, right in radio.items()), got)
    check("similar to a style: its playlist", kind(await find("something like jazz")) == "style" and kind(await find("jazz radio")) == "style", await find("something like jazz"))
    check("titles that only sound like that are songs", [kind(await find(w)) for w in ("Something Like That by Tim McGraw", "On the Radio")] == ["song", "song"], [await find(w) for w in ("Something Like That by Tim McGraw", "On the Radio")])
    check("more like this, but nothing is on: nothing is made up", await find("more like this") is None)

    problem, title = await s.save("My Gym!", "https://open.spotify.com/playlist/7legday0000000000000AB?si=abc")
    check("their own playlist gets a name", (problem, title) == ("", "Leg Day <Legends>") and s.book["names"] == {"my gym": {"address": "spotify:playlist:7legday0000000000000AB", "title": "Leg Day <Legends>"}}, (problem, title, s.book["names"]))
    check("and wins against the style of the same name", [kind(await find(w)) for w in ("my gym playlist", "gym", "workout")] == ["saved", "saved", "style"], [await find(w) for w in ("my gym playlist", "gym", "workout")])
    problem, title = await s.save("", "spotify:album:4aawyAB9vmqN3uQ7FjRGTy")
    check("no internet and no name: it asks for one", has(problem, "give it a name"), problem)
    check("not a link", has((await s.save("x", "https://example.com/playlist/abc"))[0], "not a Spotify link") and has((await s.save("x", "spotify:playlist:abc\" to quit"))[0], "not a Spotify link"))
    check("forgotten again", s.drop("my gym") and not s.drop("my gym") and not s.book["names"])

    every = [w for style in spotify.STYLES for w in style["say"]]
    check("every style word means one thing", len(every) == len(set(every)), [w for w in every if every.count(w) > 1])
    check("every number of a playlist looks right", all(spotify.address("spotify:playlist:" + x["id"]) for x in spotify.STYLES))
    offered = [(d, h) for d in range(24, 31) for h in range(24) if len(s.picks(T(d, h))) != 6 or not all(spotify.style(w) for w, _ in s.picks(T(d, h)))]
    check("at every hour of the week there are six things to choose from, and all of them exist", not offered, offered)
    check("Friday night is a party, and Monday night is not", s.picks(T(25, 21))[0] == ("party", "Party") and "party" not in dict(s.picks(T(28, 21))))
    s.book["names"].update({"gym": {"address": "a", "title": "A"}, "sunday": {"address": "b", "title": "B"}})
    check("their own playlists come first, the newest before the others", [n for _, n in s.picks(T(28, 8))][:3] == ["Sunday", "Gym", "Coffee"], s.picks(T(28, 8)))


async def playing():
    p = brain([T(25, 21)])
    r, say = p.room, lambda what="", action="play", **more: p.call("music", dict(what=what, action=action, **more))
    async with app(p) as s:
        check("the app is closed: that is fine, it will open", s.app == "closed" and s.ready and not s.hint() and r.on() is None)
        text = await say("rain")
        check("rain is a calm sound, nobody asks Spotify", has(text, "the sound of rain") and r.on() == {"kind": "calm", "name": "rain", "by": "", "playing": True} and s.notes() == [], (text, s.notes()))
        text = await say("Espresso")
        check("a song: it says which one, and the rain ends", has(text, "Espresso by Sabrina Carpenter") and not has(text, "begins with") and r.now is None and r.song["title"] == "Espresso", text)
        check("the song itself is asked for", "track spotify:track:Espresso00000000000001" in s.notes(), s.notes())
        text = await say("jazz")
        check("a style: it says how it begins", has(text, "Jazz Classics", "it begins with Clocks by Coldplay") and "track spotify:playlist:" + spotify.style("jazz")["id"] in s.notes(), (text, s.notes()))
        check("the picture of the album arrives", await soon(lambda: s.picture), s.cover)
        small, first = s.picture["small"], s.picture["id"]
        at = lambda x, y: struct.unpack_from("<H", small, (y * 96 + x) * 2)[0]
        check("96 x 96 points, red on the left and blue on the right", len(small) == 96 * 96 * 2 and at(10, 50) >> 11 > 28 and at(10, 50) & 31 < 4 and at(85, 50) & 31 > 28 and at(85, 50) >> 11 < 4, (len(small), hex(at(10, 50)), hex(at(85, 50))))
        check("and a small JPEG for the phone", s.picture["page"][:3] == b"\xff\xd8\xff" and len(s.picture["page"]) < 40000, len(s.picture["page"]))

        on = r.on()
        check("the screens know everything about the song", on["kind"] == "song" and (on["name"], on["by"], on["length"], on["playing"], on["cover"]) == ("Clocks", "Coldplay", 175, True, first) and abs(on["began"] - time.time()) < 5, on)
        m = panel.music(r, s, T(25, 21))
        check("Boop's screen: song, volume, and what else fits", (m["t"], m["kind"], m["name"], m["by"], m["volume"], m["playing"]) == ("music", "s", "Clocks", "Coldplay", 60, 1) and [x["name"] for x in m["picks"]] == ["Party", "Throwback", "Pop", "Hip hop", "Rain", "Fireplace"], m)
        c = panel.cover(s)
        check("Boop's screen gets the picture as it is", base64.b64decode(c["px"]) == small and c["id"] == first == m["cover"] and len(json.dumps(c)) < 25000, len(json.dumps(c)))

        check("next", has(await say(action="next"), "Now:", "by") and s.now["title"] != "Clocks", s.now)
        check("a new song: the old picture is gone at once", s.picture is None or s.picture["id"] != first)
        before = s.now["id"]
        check("previous: really the one before", has(await say(action="previous"), "Now:") and s.now["id"] != before and s.notes()[-2:] == ["before", "look"], (s.now, s.notes()[-3:]))
        s.now["at"] = 60.0
        check("again: from the beginning, and the clock on the screens knows it", has(await say("play it again"), "From the beginning:") and s.at() < 2 and s.notes()[-1] == "again", (s.at(), s.notes()[-3:]))
        began, s.now["at"] = r.on()["began"], s.now["at"] + 0.4
        s._send("look"), await asyncio.sleep(0.15)
        check("a look while it plays: the clock does not jump about", r.on()["began"] == round(s.since - s.now["at"]) and abs(r.on()["began"] - began) <= 1 and abs(s.now["at"]) > 0.3, (began, r.on()["began"], s.now["at"]))
        s._send("drift 100 44"), await soon(lambda: s.at() > 90)
        check("somebody drags the song and the volume in Spotify's window: the screens follow", s.at() > 99 and s.volume == 44 and r.on()["began"] < time.time() - 98, (s.at(), s.volume))
        s._send("drift 5 60"), await soon(lambda: s.volume == 60)
        text = await say("more like this")
        check("more like this: the radio of the song that is on", has(text, "music like") and any(n.startswith("track spotify:station:track:") for n in s.notes()[-4:]), (text, s.notes()[-4:]))
        text = await say("Espresso")
        again = await asyncio.wait_for(say("Espresso"), 3)
        check("the same song wished twice: it knows that it plays", has(again, "It plays on the laptop now: Espresso"), again)
        await say("jazz")
        check("a song that sounds like an order is a song", has(await say("Don't Stop Believin'"), "Journey") and s.playing, s.notes()[-3:])
        check("what is on", has(await say(action="what's on"), "On now: Clocks by Coldplay, from the album A Rush of Blood"), await say(action="what's on"))
        check("pause, and the song stays where it is", has(await say(action="pause"), "It is quiet now.") and await soon(lambda: not s.playing) and r.song and not r.playing and r.on()["playing"] is False and r.on()["began"] == 0, r.on())
        check("nothing plays: that is said", has(await say(action="stop"), "Nothing was playing."))
        check("go on", has(await say(action="go on"), "Clocks by Coldplay") and s.playing)
        check("the volume is the one of the app", has(await say(action="louder"), "The volume is 87 percent now.") and has(await say("volume 30"), "The volume is 30 percent now.") and await soon(lambda: s.notes()[-1] == "volume 30") and r.level == 0.35, s.notes()[-2:])
        check("a calm sound comes: the song waits", has(await say("ocean waves"), "the sound of ocean") and await soon(lambda: not s.playing) and r.on()["name"] == "ocean" and r.on()["kind"] == "calm", r.on())
        check("then the volume is the one of the calm sound again", has(await say("volume 50"), "The volume is 50 percent now.") and r.level == 0.5 and s.volume == 30)
        await say(action="stop")
        check("no internet: it says so", has(await say("Zzyzx Blorp"), "can't find") and not r.playing)

        room.FADE = 0.4
        await say("jazz")
        text = await say(action="stop", what="in 1 minute")
        check("stop in a while", has(text, "1 minutes") and s.playing and r.bed)
        r.bedtime(0.001)
        begin = len(s.notes())
        check("it gets quieter step by step, then it is paused, and the volume is as before", await soon(lambda: not s.playing) and await soon(lambda: s.notes()[-1] == "part 100"), s.notes()[begin:])
        parts = [int(n.split()[1]) for n in s.notes()[begin:] if n.startswith("part")]
        check("no jump on the way", len(parts) > 8 and all(b <= a for a, b in zip(parts, parts[1:-1])) and parts[-1] == 100, parts)
        room.FADE = 20.0
    check("the end of the brain never stops their music, it only gives the volume back", s.notes()[-1] == "the end" and s.notes()[-2] == "part 100", s.notes()[-3:])


async def stepping_back():
    p = brain([T(28, 20)])
    r, nerve = p.room, p.room.nerve
    async with app(p, "open") as s:
        parts = lambda: [int(n.split()[1]) for n in s.notes() if n.startswith("part")]

        def feel(state, attached=True):
            nerve.attached, nerve.state = attached, state
            for tell in nerve.listeners:
                tell("state", state)
        nerve.attached, nerve.state = True, "idle"
        await p.call("music", {"what": "jazz"})
        await soon(lambda: parts() and parts()[-1] == 100, 5)
        check("the first bars are quiet, so that the robot can finish its sentence", parts()[0] == 25 and parts()[-1] == 100, parts())
        feel("listening"), await asyncio.sleep(.05), feel("speaking"), await asyncio.sleep(.05), feel("idle")
        check("while it listens the music whispers, while it talks it is quiet, then it is back", await soon(lambda: parts()[-3:] == [12, 30, 100]), parts())
        check("the person's volume is never changed by that", s.volume == 60 and not any(n.startswith("volume") for n in s.notes()), s.notes())
        s.pause(), await soon(lambda: not s.playing)
        count = len(parts())
        feel("listening"), feel("idle"), await asyncio.sleep(.1)
        check("nothing plays: nobody touches the volume", len(parts()) == count, parts())
        feel("speaking"), await p.call("music", {"what": "Espresso"}), await asyncio.sleep(.05)
        before = s.notes()[:s.notes().index("track spotify:track:Espresso00000000000001")]
        check("asked while it talks: the song already begins quietly", int([n for n in before if n.startswith("part")][-1].split()[1]) <= 30, s.notes()[-4:])
        feel("idle", False)

        # an alarm with music
        said = await p.call("remind", {"kind": "alarm", "what": "wake up with jazz", "when": "7 am"})
        item = p.clock.waiting()[-1]
        check("wake up with jazz", item["music"] == "jazz" and item["what"] == "wake up" and has(said, "7:00 AM") and not has(said, "Spotify"), (said, item))
        check("a normal alarm has no music", "music" not in (await p.call("remind", {"kind": "alarm", "what": "wake up", "when": "8 am"}) and p.clock.waiting()[-1]))
        check("a reminder about a lunch with somebody is no music", "music" not in (await p.call("remind", {"kind": "reminder", "what": "lunch with Morgan", "when": "noon"}) and [i for i in p.clock.waiting() if "lunch" in i["what"]][0]))
        await r.hush(), await soon(lambda: not s.playing)
        r.quiet_until, begin, heard, slowly = 0, len(s.notes()), asyncio.Event(), r.grow
        r.grow = lambda seconds: slowly(seconds / 10)
        job = asyncio.ensure_future(p.clock._wake_gently(item, heard, "7:00"))
        await soon(lambda: s.playing, 4)
        first = [n for n in s.notes()[begin:] if n.startswith("part")]
        check("it begins very quietly", first and int(first[0].split()[1]) <= 16 and s.notes()[begin:].index(first[0]) < next(i for i, n in enumerate(s.notes()[begin:]) if n.startswith("track")), s.notes()[begin:])
        await asyncio.sleep(1.7)
        grown = [int(n.split()[1]) for n in s.notes()[begin:] if n.startswith("part")]
        heard.set()
        check("and grows", grown == sorted(grown) and len(grown) > 2 and await job is True, grown)
        r.gain = None


async def without():
    p = brain([T(28, 9)])
    say = lambda what="", action="play": p.call("music", {"what": what, "action": action})
    check("a test never reaches the real app", p.spotify.helper == [] and has(await say("jazz"), "not on the laptop yet"))
    async with app(p, "missing") as s:
        check("not installed: it tells what to do, and what works meanwhile", has(await say("jazz"), "install Spotify", "log in", "rain") and has(s.hint(), "Install it on the Mac") and has(await say("rain"), "the sound of rain"))
        m = panel.music(p.room, s, T(28, 9))
        check("then the screens offer the calm sounds", [x["name"] for x in m["picks"]] == ["Rain", "Ocean", "Fireplace", "Night", "Birds", "Train"] and all(x["calm"] for x in m["picks"]) and has(m["hint"], "Spotify"), m)
        said = await p.call("remind", {"kind": "alarm", "what": "get up with some jazz music", "when": "7 am"})
        check("an alarm with music, but no app: the normal alarm rings", has(said, "not on the laptop yet", "normal alarm") and p.clock.waiting()[-1]["music"] == "jazz", said)
        said = await p.call("remind", {"kind": "alarm", "what": "wake up with birds", "when": "7:30 am"})
        check("with birds it needs no app", not has(said, "Spotify") and p.clock.waiting()[-1]["music"] == "birds", (said, p.clock.waiting()[-1]))
    p = brain([T(28, 9)])
    async with app(p, "forbidden") as s:
        text = await p.call("music", {"what": "jazz"})
        check("macOS says no: it tells where to allow it", has(text, "Automation, Beep Robot") and has(s.hint(), "Automation") and not p.room.playing, text)
    p = brain([T(28, 9)])
    async with app(p, "asking") as s:
        check("macOS is still asking: the screens say what to click", has(s.hint(), "Mac asks", "click Allow"), s.hint())
        text = await p.call("music", {"what": "jazz"})
        check("a wish meanwhile: it says so, and that it plays by itself then", has(text, "click Allow", "by itself") and not s.playing, text)
        said = await p.call("remind", {"kind": "alarm", "what": "wake up with jazz", "when": "7 am"}); check("an alarm with music, too, says what is still missing", has(said, "may control Spotify", "normal alarm"), said)
        check("they click Allow: the music begins, and nobody has to ask twice", await s.until(lambda: s.playing and s.volume is not None, 3) and s.hint() == "", (s.now, s.hint()))
    p = brain([T(28, 9)])
    async with app(p, "quiet") as s:
        find = s.find

        async def slowly(said):                                           # so that this check does not wait for fifteen seconds
            return await find(said)
        s.find, play = slowly, s.play
        problem, _ = await play("jazz", seconds=0.1)
        check("nobody is logged in: nothing plays, and it says where to look", has(problem, "logged in") and has(remote._plain(problem), "Is somebody logged in"), problem)
    plain = [remote._plain(x) for x in (spotify.MISSING, spotify.FORBIDDEN, spotify.ASKING, spotify.QUIET, spotify.STARTING, "You can't find that on Spotify. Say so, and offer something close.")]
    check("on a screen nobody reads 'tell them', and two lines are enough", not any(has(x, "tell them") or has(x, "say so") for x in plain) and all(x[-1] in ".?" and len(x) <= 72 for x in plain), plain)
    hard = 0
    for junk in (b"", b"<html>", png(300, 300, (0, 0, 0))[:40]):
        try:
            await cover.make(junk)
        except ValueError:
            hard += 1
    check("a broken picture is no picture", hard == 3, hard)


async def down():
    """ListenBrainz, which knows the numbers of the songs, does not answer. That really happened on the morning of the first trial."""
    p = brain([T(28, 9)])
    say = lambda what="", action="play": p.call("music", {"what": what, "action": action})
    async with app(p, "open") as s:
        async def listen(what):
            await say(what), await asyncio.sleep(0.4)
            s._send("look"), await asyncio.sleep(0.2)                                # the helper does that every ten seconds
        spotify.LISTENED = 0.3
        await listen("Espresso"), await listen("jazz"), await say(action="next")
        known = p.spotify.book["known"]
        check("every song that really played is remembered, by its name only, and a skipped one is not", set(known) == {"espresso|sabrinacarpenter", "clocks|coldplay"} and s.now["title"] == "Dreams" and all(isinstance(v, str) and len(v) >= 20 for v in known.values()), known)
        size = len(known)
        for what in ({"id": "spotify:ad:000000012c603a6600000020316a17a1", "title": "A word from our friends", "artist": "Somebody"}, {"id": "spotify:track:0000000000000000000009", "title": "!!!", "artist": "!!!"}):
            for at in (0, 20):
                s._heard({"state": "playing", "album": "", "length": 30, "at": at, "art": "", "volume": 40, **what})
        check("an advertisement is no song, and a title without a letter is no name", len(known) == size, known)
        good, busy = NET["wikidata.org"], [2]

        def often(q):
            busy[0] -= 1
            return {"error": {"code": "cirrussearch-too-busy-error", "info": "Search is currently too busy."}} if busy[0] >= 0 else good(q)
        NET["wikidata.org"] = often
        web._cache.clear()
        text = await say("Coldplay")
        check("Wikidata is too busy at first: Boop asks again, and never takes that for an answer", has(text, "now: Coldplay") and known.get("@coldplay") == "4gzpq5DPGxSnKTe4SA8HAU", (text, busy, known))
        busy[0] = 99
        s.book["found"].clear()
        check("a singer that was found once needs no Wikidata any more", has(await say("Coldplay"), "now: Coldplay") and busy[0] == 99, busy)
        NET["wikidata.org"] = good
        works, NET["listenbrainz.org"] = NET["listenbrainz.org"], None
        spotify._down["until"], begin = 0.0, len(s.notes())
        s.book["found"].clear()
        text = await say("Espresso by Sabrina Carpenter")
        check("the list of songs is down, but this one played here before", has(text, "Espresso by Sabrina Carpenter") and any(n.startswith("track spotify:track:") for n in s.notes()[begin:]) and spotify._down["until"] == 0, (text, s.notes()[begin:]))
        text = await say("Clocks by Coldplay" if known.pop("clocks|coldplay") else "")
        check("this one did not: it is found in the singer's list", has(text, "Clocks by Coldplay") and not has(text, "looked up") and "hunt spotify:artist:4gzpq5DPGxSnKTe4SA8HAU clocks" in s.notes(), (text, s.notes()[-3:]))
        check("and nobody asks a service that is down again and again", spotify._down["until"] > time.time() + 500)
        text = await say("Trouble by Coldplay")
        check("not in the list: the singer plays, and it says why", has(text, "songs by Coldplay", "can't be looked up") and s.playing and "trouble by coldplay" not in s.book["found"], text)
        check("similar music still works then", (await s.find("something like Trouble by Coldplay"))[:1] == ("spotify:station:artist:4gzpq5DPGxSnKTe4SA8HAU",), await s.find("something like Trouble by Coldplay"))
        NET["listenbrainz.org"], spotify._down["until"] = works, 0.0


def words_or_title():
    """The same words can be an order or the title of a song."""
    orders = {"stop the music": "stop", "turn it off": "stop", "turn it down a little": "quieter", "turn it up": "louder", "next song please": "next", "another one": "next", "play it again": "again", "from the beginning": "again", "previous song": "back", "the last song": "back", "what song is this": "what", "who sings this": "what",
              "volume to 30 percent": "volume", "continue": "play", "mute the music": "pause", "something else": "next"}
    songs = ("Don't Stop Believin'", "Thank U, Next", "Stop in the Name of Love", "Shake It Off", "Turn Down for What", "Another One Bites the Dust", "Back to Black", "What Is Love", "99 Problems", "22", "The Who", "Hold On", "Louder Than Bombs")
    wrong = [w for w, right in orders.items() if powers.order("play", w)[0] != right] + [w for w in songs if powers.order("play", w)[0] != "wish"]
    check("orders are orders, and %d titles that sound like orders are songs" % len(songs), not wrong, wrong)
    calm = {"the sound of rain": "rain", "Purple Rain": "", "a crackling fire": "fireplace", "Set Fire to the Rain": "", "ocean waves": "ocean", "Ocean Eyes": "", "birds": "birds", "Birds of a Feather": "", "heavy rain to sleep": "rain", "Wind of Change": ""}
    check("rain is a sound, and Purple Rain is a song", all(powers.calm_sound(w) == right for w, right in calm.items()), {w: powers.calm_sound(w) for w in calm})
    same = {"Dreams - 2004 Remaster": "dreams", "Good to Me": "goodtome", "(I Can't Get No) Satisfaction - Mono": "icantgetnosatisfaction", "H.O.L.Y.": "holy", "Lil Bit (feat. Florida Georgia Line)": "lilbit", "Déjà Vu": "dejavu", "Sippin\u2019 On Fire": "sippinonfire",
            "Cruise - Remix": "cruiseremix", "Cruise (Remix) [feat. Nelly]": "cruiseremix", "Hotel California - Live On MTV, 1994": "hotelcalifornialive", "Hotel California (Live)": "hotelcalifornialive",
            "Live Forever - Remastered": "liveforever", "Here Comes The Sun - 2019 Mix": "herecomesthesun", "Shake It Off (Taylor\u2019s Version)": "shakeitoff", "Layla - Acoustic; Live at MTV Unplugged; 1992": "laylaacousticliveunplugged",
            "Hoppípolla": "hoppipolla", "Straße": "straße", "Smørrebrød (Sped Up)": "smørrebrødspedup", "99 Luftballons": "99luftballons", "Не отпускай": "неотпускаи", "Город (Live)": "городlive", "!!!": "", "Cover Me Up": "covermeup", "One [Demo] - 2021 Remaster": "onedemo"}
    check("titles are compared by their letters", all(spotify.letters(t) == right for t, right in same.items()) and spotify.key("Calm Down (with Selena Gomez)", "Rema & Selena Gomez") == spotify.key("Calm Down", "Rema"), {t: spotify.letters(t) for t in same})
    if spotify.HELPER.exists() and spotify.HELPER.stat().st_mtime > spotify.HELPER.with_suffix(".swift").stat().st_mtime:
        out = subprocess.run([str(spotify.HELPER), "letters"], input="".join(t + "\n" for t in same), capture_output=True, text=True, timeout=10).stdout.split("\n")[:-1]
        check("and the helper, which is another program, writes them in the same way", out == list(same.values()), [(t, spotify.letters(t), o) for t, o in zip(same, out) if spotify.letters(t) != o])
    else:
        print("      (the helper is not built from the newest source, so nobody compared the two)")
    names = {"Bohemian Rhapsody - Remastered 2011": "Bohemian Rhapsody", "Stay (feat. Mikky Ekko)": "Stay", "All Too Well (10 Minute Version) (Taylor's Version) (From The Vault)": "All Too Well (10 Minute Version) (Taylor's Version)",
             "(I Can't Get No) Satisfaction - Mono": "(I Can't Get No) Satisfaction", "With or Without You": "With or Without You", "1999": "1999", "Hotel California - Live": "Hotel California - Live"}
    check("nobody says 'Remastered 2011' out loud", all(spotify.title_only(t) == right for t, right in names.items()), {t: spotify.title_only(t) for t in names})


async def main():
    words_or_title()
    await finding()
    await asyncio.gather(playing(), stepping_back(), without())
    await down()
    done()

asyncio.run(main())
