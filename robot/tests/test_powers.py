"""Tests the robot's tools without sound and without the cloud. "online" asks the real websites once.
Run: ~/homelab/robot/.venv/bin/python tests/test_powers.py [tools] [rings] [patience] [online]"""
import ast, asyncio, datetime as dt, json, os, re, sys, tempfile, tidy, time
from pathlib import Path
os.environ["ROBOT_SILENT"] = "1"
os.environ["ROBOT_DATA"] = tempfile.mkdtemp(prefix="robot-test-")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import audio, clock, powers, room, soul, store, web, words
bad = 0


def check(name, ok, note=""):
    global bad
    bad += not ok
    print(("ok    " if ok else "WRONG ") + name + ((" -> " + str(note)[:260]) if note and not ok else ""))


def build(now=None):
    s = store.Store()
    if now:
        s.now = lambda: now[0]
    r = room.Room(s)
    c = clock.Clock(s, r)
    return s, r, c, powers.Powers(s, r, c, soul.Soul(s))


async def tools():
    now = [dt.datetime(2026, 12, 27, 14, 0, tzinfo=store.ZONE)]
    s, r, c, p = build(now)
    tools_ = p.listing()
    size = len(json.dumps(tools_))
    check("tool list: %d tools, %d bytes" % (len(tools_), size), len(tools_) <= 32 and size < 20000)
    check("every tool and argument is described", all(t["description"] and all(v["description"] != k for k, v in t["inputSchema"]["properties"].items()) for t in tools_), [t["name"] for t in tools_])

    trains = next(t for t in tools_ if t["name"] == "trains")["description"]
    check("a train that the cloud misheard is still a train (4 of 16 times on December 29, and once he only asked back)", all(w in trains for w in ("trade", "trait", "tray")), trains)

    async def say(want, tool, /, **args):
        text = await p.call(tool, args)
        check("%s %s" % (tool, json.dumps(args)[:60]), all(w.lower() in text.lower() for w in want.split("|")) and len(text.encode()) <= 1000, text)
        check("   and it asks for words", powers.TALKS.search(text) and not re.search(r"be quiet|say nothing|stay quiet|let them listen", text), text)
        return text
    await say("Sunday, December 27, 2:00 PM|don't know who", "hello")
    await say("first time", "hello", who="Maria")
    await say("saved", "remember", fact="Maria loves lemon cake", about="Maria")
    await say("saved|date", "remember", fact="Maria's birthday is January 2", about="Maria")
    await say("already knew", "remember", fact="Maria loves lemon cake.")
    await say("password", "remember", fact="my password is hunter2")
    await say("lemon cake", "recall", about="Maria")
    await say("nothing", "recall", about="submarines")
    await say("old friend|lemon cake|in 6 days|New Year's Eve is in 4 days", "hello", who="maria")
    await say("secret|never tell", "remember", fact="The surprise party for Maria is on January 3", about="Maria")
    for tool, args in (("hello", {"who": "Maria"}), ("recall", {"about": "Maria"}), ("recall", {}), ("my_feelings", {"topic": "today"}), ("my_feelings", {"topic": "dream"})):
        text = await p.call(tool, args)
        check("a surprise is never told by %s %s" % (tool, args), "party" not in text.lower(), text)
    await say("promised not to tell", "recall", about="surprise party")
    await say("first time", "hello", who="Peter")
    await say("don't know who", "hello", who="uncertain")
    r.nerve.attached = True
    await say("don't know who", "hello", who="Wilhelmina")
    r.nerve.talk.append((time.time(), "heard", "Hi, I am Wilhelmena."))
    await say("Wilhelmina", "hello", who="Wilhelmina")
    r.nerve.attached = False
    await say("forgotten|lemon", "forget", what="lemon cake")
    await say("back|lemon", "forget", what="undo")
    await say("safe", "message", to="Dad", text="Dinner is at six", sender="Maria")
    await say("message for Dad", "hello")
    await say("still waiting", "message", to="Dad")
    await say("Deliver this message to Dad now|Maria says|Dinner is at six", "hello", who="Dad")
    text = await p.call("hello", {"who": "Dad"})
    check("a message is delivered only once", "Dinner" not in text, text)
    await say("delivered", "message", to="Dad")
    await say("Done|call Mom|in 10 minutes", "remind", what="call Mom", when="in 10 minutes")
    await say("Done|every weekday", "remind", what="take the bins out", when="7 am", repeat="weekdays")
    await say("don't understand", "remind", what="dance", when="blue")
    await say("already passed", "remind", what="dance", when="December 27 at 9 am today")
    await say("call Mom|bins", "reminders")
    await say("which one", "reminders", action="cancel")
    await say("nothing was cancelled|call Mom|bins", "reminders", action="stop")        # nothing rings and no timer runs: a reminder must not go by mistake
    check("and both are still there", len(c.waiting()) == 2, c.waiting())
    await say("cancelled|call mom", "reminders", action="cancel", which="mom")
    await say("Done|timer", "remind", what="timer", when="in 10 minutes")               # "Cancel the timer": the cloud says stop, he answered "Timer cancelled!", and it still ran
    await say("cancelled: timer", "reminders", action="stop")
    check("the timer is really gone, and only the timer", [i["what"] for i in c.waiting()] == ["take the bins out"], c.waiting())
    await say("Done|pasta", "remind", what="pasta", when="in 10 minutes", kind="timer")
    await say("Done|eggs", "remind", what="eggs", when="in 5 minutes", kind="timer")
    await say("which one|pasta|eggs", "reminders", action="stop")
    check("two timers: he asks, and both still run", len(c.waiting()) == 3, c.waiting())
    await say("cancelled|eggs|pasta", "reminders", action="cancel", which="all timers")
    check("all timers: the reminder stays", [i["what"] for i in c.waiting()] == ["take the bins out"], c.waiting())
    await say("found no|bins", "reminders", action="cancel", which="all my alarms")
    check("no alarm there: nothing else goes for it", len(c.waiting()) == 1, c.waiting())
    await say("added|milk|eggs", "lists", action="add", items="milk, some eggs and bread")
    await say("3 things|milk", "lists")
    for word in ("set", "change", "update", "move", "swap"):                             # "set" was close enough to "empty", and the list was gone. "move" and "change" cancelled a reminder
        await say("nothing was changed|3 things|milk", "lists", action=word)
        await say("nothing was changed|bins|cancel it, then remind", "reminders", action=word, which="bins")
        await say("nothing was changed", "logbook", action=word)
    check("and nothing is gone", len(c.waiting()) == 1 and len(s.doc("lists", {})["shopping"]) == 3, (c.waiting(), s.doc("lists", {})))
    await say("3 things|milk", "lists", action="list"); await say("took off: milk", "lists", action="check off", items="milk"); await say("added milk", "lists", action="put", items="milk")
    for word, kind in (("cancelled", "cancel"), ("Removing", "cancel"), ("turn off", "stop"), ("dismiss", "stop"), ("snoozed", "snooze"), ("", "list"), ("show all", "list")):
        got = words.which_action(word, {"list": "read show", "cancel": "delete remove", "snooze": "", "stop": "off end dismiss"})
        check("%r means %s" % (word, kind), got == (kind, ""), got)
    await say("took off: eggs", "lists", action="remove", items="egg")
    await say("empty now", "lists", action="clear", name="grocery list")
    await say("7,006,652", "calculate", question="1234*5678")
    await say("did not work", "calculate", question="hello there")
    await say("exactly this joke|word for word", "joke")
    await say("in Russian", "speak_language", words="Спокойной ночи!", language="Russian")
    await say("own letters", "speak_language", words="Spokoynoy nochi", language="russian")
    await say("in Spanish", "speak_language", words="Buenas noches", language="Spanish")
    await say("no voice for that|russian", "speak_language", words="Nuqneh", language="Klingon")
    check("other letters survive, emoji do not", audio.clean("Привет 😀 नमस्ते 你好! ❤️") == "Привет नमस्ते 你好!", audio.clean("Привет 😀 नमस्ते 你好! ❤️"))
    styles, render = [], audio.render
    audio.render = lambda text, style="beep": styles.append(style) or render(text, style)
    await p.room.say("Hello."); fast = styles[:]; await p.room.say("Hello.\nThere."); audio.render = render
    check("a text with pauses is told in the calm voice, all others in the normal one", fast[0] == "beep" and set(styles[len(fast):]) == {"calm"}, styles)
    plain, slow = (audio.seconds(render(t, "calm")) for t in ("One. Two.", "One.\n\n [[slnc 9000]] \nTwo.")); check("a line break is one short pause, and nobody can order a long one", 0.5 < slow - plain < 1.4, (plain, slow))
    await say("which town", "weather")
    for kind in p.FUN:
        text = await p.call("fun", {"kind": kind})
        check("fun %s" % kind, len(text) > 25 and "wires" not in text, text)
    for topic in ("feeling", "level", "today", "yesterday", "dream", "secret", "how old are you"):
        text = await p.call("my_feelings", {"topic": topic})
        check("myself %s" % topic, len(text) > 25 and "wires" not in text, text)
    check("unknown tool", "no tool" in await p.call("launch_rockets", {}))
    loose = ["%s:%d" % (f.name, n.lineno) for f in sorted(Path(powers.__file__).parent.glob("*.py")) for n in ast.walk(ast.parse(f.read_text("utf-8")))
             if isinstance(n, ast.Expr) and isinstance(n.value, ast.Call) and getattr(n.value.func, "attr", "") in ("ensure_future", "create_task")]
    check("somebody holds on to every job in the background, or Python may forget it", not loose, loose)
    check("odd arguments never crash", "wires" not in await p.call("lists", {"action": 5, "items": ["milk", "tea"], "name": None, "extra": {}}) and "wires" not in await p.call("hello", None))
    from memory import person_name
    check("but a buggy app stays buggy", words.spoken("The app is buggy. Buggy software is no fun.") == "The app is buggy. Buggy software is no fun.", words.spoken("The app is buggy. Buggy software is no fun."))
    text = await p.call("beep", {"message": "Beep, are you awake?"})
    check("beep answers out loud", "Beep answered" in text, text)
    # a second start of the program must remember everything
    s2, r2, c2, p2 = build(now)
    check("memory survives a restart", "lemon cake" in await p2.call("recall", {"about": "Maria"}) and len(c2.waiting()) == 1)


async def sees():
    """The tool for his camera: closed eyes, open eyes, a color, a portrait."""
    from pretend_eyes import Sight
    import eyes, practice
    s, r, c, p = build()
    e, said, drawn = p.eyes, [], []
    ask = lambda what: p.call("look", {"what": what})

    async def say(want, what):
        text = await ask(what)
        check("look %s: %s" % (what, want), all(w.lower() in text.lower() for w in want.split("|")) and len(text.encode()) <= 1000 and powers.TALKS.search(text) and re.search("short|few words", text), text)
    e.missing = True
    await say("don't work here", "see")
    e.missing, e.light, e.heavy, e.show = False, Sight(), Sight(), lambda m: drawn.append(m) or True
    e.watching = True
    p.nerve.talk.append((time.time(), "heard", "Open your eyes, please!"))
    e.able = False
    await say("come with your next program", "open")
    check("his program is older than his eyes: he promises nothing, and nothing is open", not e.may)
    e.able = True
    p.nerve.talk.clear()
    await say("closed|nobody has allowed", "see")
    await say("closed|nobody has allowed", "draw")
    await say("nobody has asked", "open")                    # nothing was heard at all, and the cloud wants it all the same
    p.nerve.talk.append((time.time(), "heard", "What does the weather look like?"))
    await say("nobody has asked", "open")
    check("he does not open his eyes by himself", not e.may)
    p.nerve.talk.append((time.time(), "heard", "Boop, open your eyes!"))
    await say("eyes are open|green dot|none leaves this home", "open")
    check("now they are open", e.may and e.on)
    who = [practice.Person(0, 3, 0.7, smile=1)]

    async def look(want, patience=9.0):                      # as eyes.look does it, without a robot
        if want == "color":
            return {"picture": picture(light), "color": (200, 40, 30)}
        raw = practice.picture(320, 240, who)
        a = {"faces": [], "body": None} if not who else await real.ask(raw, 320, 240, ["faces", "face", "body"], patience=30)
        return a and dict(a, picture=picture(light, raw), mirrored=False)
    picture = lambda light, raw=b"": type("Picture", (), {"w": 320, "h": 240, "raw": raw, "light": light})
    light, e.look = 120, look
    await say("red (red 200, green 40, blue 30)", "color")
    if eyes.HELPER.exists():
        real = eyes.Helper(30)
        await say("drawing them right now|never say how they look|nobody keeps", "draw")
        check("a portrait goes to his screen: %d bytes" % len(json.dumps(drawn[-1:])), len(drawn) == 1 and drawn[0]["t"] == "drawing" and 300 < len(drawn[0]["lines"]) < 1300)
        await say("drawing them", "a portrait of me")
        e.show = lambda m: False
        await say("stays empty", "draw")
        real.close()
    who = []
    await say("no whole face|sit right in front", "draw")
    light = 10
    await say("too dark", "draw")
    await say("too dark", "color")

    async def nothing(want, patience=9.0):
        return None
    e.look = nothing
    await say("no picture came", "draw")
    await say("no picture came", "color")
    p.pulse = {"dark": True}
    await say("in the dark your eyes rest", "color")
    p.pulse = {}
    del e.look                                               # the real one again: no picture comes, and the answer is there before the cloud gives up
    e.watching, begin = True, time.monotonic()
    await say("no picture came", "color")
    check("he does not wait for a picture for ever (%.1f s)" % (time.monotonic() - begin), time.monotonic() - begin < 5.5)
    await say("no picture", "see")
    await say("closed|look at nobody", "close")
    check("and closed again", not e.may)


async def patience():
    s, r, c, p = build()
    begin = time.monotonic()
    text = await p.call("voice", {"line": "Who took my slippers? " * 12, "character": "grandma"})
    check("a long line does not keep the cloud waiting (%.1f s)" % (time.monotonic() - begin), time.monotonic() - begin < p.patience() + 1.5, text)


async def rings():
    s, r, c, p = build()
    stop = asyncio.Event()
    spoken = []

    async def say(text, style="beep", volume=1.0):
        spoken.append(text)
    async def effect(name, volume=0.8, wait=False):
        spoken.append("*%s*" % name)
        return 0.1
    r.say, r.effect = say, effect
    task = asyncio.ensure_future(c.run(stop))
    begin = time.monotonic()
    c.add("pasta", "in 2 seconds", kind="timer")
    c.add("drink water", "in 1 second", kind="reminder")
    while len(spoken) < 4 and time.monotonic() - begin < 6:
        await asyncio.sleep(0.05)
    check("timer and reminder ring in time (%.1f s)" % (time.monotonic() - begin), 1.8 < time.monotonic() - begin < 3.5 and any("pasta" in t for t in spoken) and any("drink water" in t for t in spoken), spoken)
    text = await p.call("reminders", {"action": "stop"})
    await asyncio.sleep(0.2)
    check("stop makes it quiet", "quiet now" in text and not c.ringing, text)
    text = await p.call("reminders", {"action": "snooze", "minutes": 5})
    check("snooze", "in 5 minutes" in text, text)
    stop.set()
    await task


async def online():
    s, r, c, p = build()
    jobs = {"weather": {"place": "Boston", "is_home": True}, "news": {}, "look_up": {"question": "octopus"}, "sports": {"team_or_league": "NHL"}, "house_check": {}}
    out = await asyncio.gather(*(p.call(n, a) for n, a in jobs.items()), p.call("look_up", {"question": "what happened today in history"}), p.call("look_up", {"question": "moon tonight"}))
    for n, text in zip(list(jobs) + ["history", "moon"], out):
        check("online %s (%d bytes)" % (n, len(text.encode())), "did not work" not in text and "wires" not in text and "too slow" not in text, text)
        print("        " + text[:230])
    check("home town is kept", "Boston" in await p.call("weather", {}))


async def main():
    global bad
    parts, asked = {"tools": tools, "sees": sees, "rings": rings, "patience": patience, "online": online}, sys.argv[1:]
    if not asked:                                                                   # everything that needs no internet, side by side: each part waits a lot
        jobs = [await asyncio.create_subprocess_exec(sys.executable, "-u", __file__, name, stdout=-1, stderr=-2) for name in ("tools", "sees", "rings", "patience")]
        for job, (text, _) in zip(jobs, await asyncio.gather(*(j.communicate() for j in jobs))):
            print(text.decode().replace("ALL GOOD\n", ""), end="")
            bad += job.returncode != 0
    for name in asked:
        await parts[name]()
    print("ALL GOOD" if not bad else "%d WRONG" % bad)

asyncio.run(main())
sys.exit(1 if bad else 0)
