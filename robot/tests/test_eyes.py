"""Tests what Boop makes of what he sees (eyes.py), with a person made of numbers (practice.py) and a pretend robot who turns his head. No camera, no real picture, and nothing to be heard.
Run: .venv/bin/python tests/test_eyes.py"""
import asyncio, json, math, os, random, re, subprocess, sys, tempfile, time, types
from pathlib import Path
from pretend import check, done, store
from pretend_eyes import Robot, Sight, card, hand, mouth
import eyes, practice

P = practice.Person
HERE = Path(__file__).resolve().parent.parent


async def main():
    # ---------------------------------------------------------------- he only looks when somebody has allowed it
    now = 1000000.0
    said = lambda *lines: [(now - 3 * (len(lines) - i), "said" if t.startswith("-") else "heard", t.lstrip("- ")) for i, t in enumerate(lines)]                  # with a dash: his own words
    wants = ["Open your eyes!", "Boop, open your eyes, please.", "Can you open your eyes?", "Open your ice.", "Eyes open!", "Turn on your camera.", "Use your eyes.", "Look at me!", "Hey, look at us.", "Look over here, Boop!",
             "Can you see me?", "Do you see anyone?", "What do you see?", "Can you see this, Boop?", "Look at this!", "Watch me!", "Why don't you open your eyes?", "Why not look at me?", "You can look now.", "Wake up your eyes",
             "Start looking around.", "Okay, open your eyes again please"]
    check("%d ways to ask him to look" % len(wants), all(eyes.asked(said(t), now) for t in wants), [t for t in wants if not eyes.asked(said(t), now)])
    other = ["What does the weather look like?", "See you later!", "I see.", "Look up the Celtics.", "What should we watch this weekend?", "Can you see what the weather is like tomorrow?", "Please play some jazz.", "Yes.", "Sure, a joke!",
             "Okay.", "Don't open your eyes!", "Close your eyes.", "Don't look at me.", "Stop looking at me.", "No.", "Turn off your camera.", "Never open your eyes again.", "Is the frog pond open for ice skating?",
             "Let's see what's on tonight.", "It looks like rain.", "Open the window.", ""]
    check("%d ways to say something else: his eyes stay closed" % len(other), not any(eyes.asked(said(t), now) for t in other), [t for t in other if eyes.asked(said(t), now)])
    check("nobody has said anything: the cloud's word is not enough", not eyes.asked([], now) and not eyes.asked(said("- Shall I open my eyes?"), now))
    check("a yes counts when he has asked about his eyes", eyes.asked(said("Draw me!", "- My eyes are closed.", "- May I open them?", "Yes, please."), now) and eyes.asked(said("- Shall I take a peek?", "Go ahead."), now))
    check("  and not when he has asked about something else", not eyes.asked(said("- My eyes are closed.", "Okay.", "- Do you want to hear a joke?", "Yes!"), now))
    check("  nor when it was no yes", not eyes.asked(said("- May I open my eyes?", "No, thanks."), now) and not eyes.asked(said("- May I open my eyes?", "What time is it?"), now))
    check("only the last thing that somebody said counts, and not for long", not eyes.asked(said("Look at me!", "- Hello!", "What time is it?"), now) and not eyes.asked(said("Open your eyes!"), now + 100))
    s = Sight()
    r = Robot(s, lambda t: [P(10, 12)])
    e = r.eyes
    check("nobody has allowed it: his camera rests", not e.on and e.rules()["on"] == 0)
    await r.look()
    check("a picture that comes anyway is not looked at, and he is told to stop", not s.asked and r.said[-1][1] == e.rules() and e.last is None, r.said)
    r.said.clear()
    e.let(True)
    check("now he may, and that is remembered", r.on and e.may and json.loads((e.store.folder / "eyes.json").read_text())["may"] is True)
    await r.lives(2)
    check("a face was found", e.people and s.asked.count(("faces",)) + s.asked.count(("faces", "smile")) == e.looks > 1, (e.people, e.looks, s.asked))
    e.let(False)
    check("and when somebody says no, everything he knew is gone", not r.on and not e.people and e.last is None and "closed" in s.asked)
    kept = "".join(f.read_text("utf-8", "replace") for f in e.store.folder.rglob("*.json"))
    check("what stays on the disk are a few numbers", len(kept) < 900, len(kept))

    # ---------------------------------------------------------------- he learns by himself which way is which
    for mirrored, lens in ((False, 47.0), (True, 47.0), (False, 66.0), (True, 66.0)):
        practice.WIDE = lens
        s = Sight()
        r = Robot(s, lambda t: [P(16, 12)], mirrored=mirrored, real=True)
        r.eyes.let(True)
        before = [m for _, m in r.said if "yaw" in m]
        await r.lives(45)
        k, true = r.eyes.book.get("scale"), practice.scale(160) * (-1 if mirrored else 1)
        check("a %s picture, a lens of %d degrees: he turned his head and found out how it moves: %s, true is %.2f and %.2f" % ("mirrored" if mirrored else "straight", lens, k, true, practice.scale(160)),
              k and abs(k[0] - true) < 0.35 and abs(k[1] - practice.scale(160)) < 0.35, r.eyes.book)
        check("and then he looks at the person: %.0f to the side and %.0f up, they are at 16 and 12" % (r.yaw, r.pitch), abs(r.yaw - 16) < 5 and abs(r.pitch - 12) < 5 and not before)

    practice.WIDE = 47.0

    # ---------------------------------------------------------------- somebody comes, moves about and leaves
    s = Sight()
    walk = practice.Walk()
    r = Robot(s, walk.at)
    r.eyes.book["scale"] = [practice.scale(160)] * 2
    told = []
    r.eyes.listeners.append(lambda what, more: told.append((round(r.t - r.began, 1), what)))
    s.missing = 7                                            # now and then a look finds nobody
    r.eyes.let(True)
    worst, off = 0, []
    for _ in range(60 * 2):
        await r.lives(0.5)
        t = r.t - r.began
        if 12 < t < 45 and r.eyes.people:
            who = walk.at(t)[0]
            off.append(abs(r.eyes.people[0].yaw - who.yaw))
    check("while they sway from side to side he knows where they are: %.1f degrees off, at the most %.1f" % (sum(off) / len(off), max(off)), sum(off) / len(off) < 3 and max(off) < 9)
    check("one hello, and no second one: %s" % r.signs(), r.signs().count("hello") == 1)
    check("he smiled back once: %s" % r.signs(), r.signs().count("smile") == 1)
    check("they came and they left: %s" % told, [w for _, w in told if w in ("came", "left")] == ["came", "left"] and 56 < told[-1][0] < 64)
    looks = r.eyes.looks
    check("%d looks in a minute, and never more than four a second" % looks, 60 < looks < 240)
    sharp = sum(1 for _, m in r.said if m["t"] == "sees" and m["want"][0] in (eyes.SHARP, eyes.TALL))
    check("many of them only around the person, twice as sharp (%d). The others are for hands, because somebody has just come" % sharp, sharp > looks / 4)
    r.said.clear()
    await r.lives(30)                                        # they are back after some seconds
    check("whoever was only gone for a moment is not greeted again", "hello" not in r.signs() and r.eyes.people, (r.signs(), r.eyes.people, [m for _, m in r.said][-6:]))
    r.who = lambda t: []
    await r.lives(20)
    n = r.eyes.looks
    await r.lives(20)
    check("and nobody at all: he turns to where somebody usually sits (%s)" % (r.eyes.seat,), abs(r.yaw - r.eyes.seat[0]) < 5 and abs(r.pitch - r.eyes.seat[1]) < 5 and abs(r.eyes.seat[0] - 8) < 9, (r.yaw, r.pitch))
    check("nobody there: one look a second", 14 <= r.eyes.looks - n <= 21 and not r.eyes.people, r.eyes.looks - n)

    # ---------------------------------------------------------------- two people, and a curtain
    s = Sight()
    r = Robot(s, lambda t: [P(-15, 12, 0.7), P(18, 12, 0.8)])
    r.eyes.book["scale"] = [practice.scale(160)] * 2
    r.eyes.let(True)
    await r.lives(6)
    first = r.eyes.people[0].yaw
    ways = [m["yaw"] for _, m in r.said if m.get("yaw") is not None]
    check("two people: he stays with one of them (%.0f)" % first, len(r.eyes.people) == 2 and max(ways[3:]) - min(ways[3:]) < 6, ways)
    s = Sight()
    r = Robot(s, lambda t: [P(5, 5)] if int(t * 4) % 23 == 0 else [])
    r.eyes.let(True)
    await r.lives(20)
    check("a face that is there for one look only is nobody", not r.signs(), r.signs())

    # ---------------------------------------------------------------- hands
    for shape, want in (("TIMRL-up", "palm"), ("IMRL-up", "palm"), ("-up", ""), ("T-up", "up"), ("T-down", "down"), ("IM-up", "victory"), ("I-up", ""), ("IL-up", "rock"), ("TIMRL-side", ""), ("TIMRL-down", ""), ("IMR-up", "")):
        check("a hand: %-10s is %r" % (shape, want), eyes.sign(hand(shape)) == want, eyes.sign(hand(shape)))
    blurred = [[x, y, 0.1] for x, y, _ in hand("TIMRL-up")]
    check("a hand he can't see well says nothing", eyes.sign(blurred) == "")
    def says(looks, faces=(), least=0.08):
        h = eyes.Hands()
        return [h.saw(at, [hand(*a)] if a else [], faces, least) for at, *a in looks]
    palm = [(i * 0.4, "TIMRL-up") for i in range(6)]
    check("two looks at a palm are not enough, the third one is, and then it has been said", says(palm) == ["", "", "palm", "", "", ""], says(palm))
    check("a hand in front of a face says nothing", not any(says(palm, [(0.5, 0.1, 0.3, 0.4)])))
    check("a hand that is too small says nothing", not any(says(palm, least=0.3)))
    waves = says([(i * 0.3, "TIMRL-up", 0.5 + 0.1 * (-1) ** i) for i in range(6)])
    check("a palm that goes back and forth waves", [x for x in waves if x] == ["wave"], waves)
    slow = says([(i * 0.4, "TIMRL-up", 0.3 + 0.06 * i) for i in range(6)])
    check("a palm that goes past says nothing", not any(slow), slow)
    ups = says([(i * 0.4, "T-up") for i in range(8)] + [(3.2 + i * 0.4, "IM-up") for i in range(4)] + [(6, )] + [(6.4 + i * 0.4, "IM-up") for i in range(4)])
    check("thumbs up is believed the third time. Whatever comes right after it without a pause is not", ups[:13] == ["", "", "up"] + [""] * 10 and [x for x in ups[13:] if x] == ["victory"], ups)
    again = lambda *shapes: [x for x in says([(i * 0.34, s) if s else (i * 0.34,) for i, s in enumerate(shapes)]) if x]
    up, lies = ["TIMRL-up"] * 6, ["TIMRL-side"] * 4
    check("a palm that he can't read for a moment is no second palm: %s" % again(*up, *lies, *up), again(*up, *lies, *up) == ["palm"])
    check("but one that was away and comes back is one: %s" % again(*up, *[None] * 5, *up), again(*up, *[None] * 5, *up) == ["palm", "palm"])
    left, right = hand("TIMRL-up", 0.4), hand("TIMRL-up", 0.6)
    left[8], right[8], left[4], right[4] = [0.49, 0.2, 0.9], [0.51, 0.2, 0.9], [0.49, 0.45, 0.9], [0.51, 0.45, 0.9]
    check("two hands make a heart", eyes.heart(left, right) and not eyes.heart(hand("TIMRL-up", 0.3), hand("TIMRL-up", 0.7)))

    # ---------------------------------------------------------------- at a desk: 50 cm away
    for near in (0.8, 0.65, 0.5, 0.35):
        s = Sight()
        r = Robot(s, lambda t: [P(5, 8, near, smile=1.0 if 20 < t < 26 else 0.0)])
        r.eyes.book["scale"] = [practice.scale(160)] * 2
        r.gap = 0.25                                         # so long it takes on the real robot
        r.eyes.let(True)
        misses, large = 0, 0
        for _ in range(140):
            await r.lives(0.25)
            misses += r.t - r.began > 4 and bool(r.eyes.people and r.eyes.people[0].missed)
        want = [m["want"][0] for t, m in r.said if m["t"] == "sees" and t > 27]
        check("%.0f cm away: never lost, and he smiles back once" % (near * 100), r.eyes.people and not misses and r.signs().count("smile") == 1, (misses, r.signs()))
        check("the large picture comes every other time at the most, and only for somebody near: %d of %d" % (want.count(eyes.FULL), len(want)), want.count(eyes.FULL) <= (len(want) + 1) / 2 and (near < 0.7) == bool(want.count(eyes.FULL)), want)
    r.eyes.talks, r.said = lambda: True, []
    await r.lives(10)
    check("and never while somebody talks with him", len(r.said) > 5 and not any(m["want"][0] == eyes.FULL for _, m in r.said[1:] if m["t"] == "sees"), r.said)

    # ---------------------------------------------------------------- mouths
    def smiles(looks, **how):
        q, dice = eyes.Smile(), random.Random(3)
        return [i for i, much in enumerate(looks) if q.saw(mouth(0.5, 0.5, 0.4, 0.6, much + dice.uniform(-0.3, 0.3), **{k: f(i) for k, f in how.items()}), i * 0.5)]
    still, on = [0] * 20, [1] * 6
    check("a mouth that does nothing does not smile", smiles(still * 20) == [])
    check("a smile is seen once, after three looks", smiles(still + on + still + on) == [22, 48], smiles(still + on + still + on))
    check("a smile that is there from the beginning is no mistake for ever", len(smiles([1] * 90 + still + on)) <= 2, smiles([1] * 90 + still + on))
    check("a big smile counts from the first look on, before he knows the mouth", smiles([1.7] * 6) == [2], smiles([1.7] * 6))
    talks, nods, looks_up = lambda i: abs(math.sin(i * 1.7)), lambda i: 12 * math.sin(i / 9), lambda i: 0 if i % 60 > 40 else -12
    check("somebody who talks, nods, or looks up from their screen does not smile", not smiles(still * 20, talk=talks) and not smiles(still * 20, nod=nods) and not smiles(still * 20, nod=looks_up),
          (smiles(still * 20, talk=talks), smiles(still * 20, nod=nods), smiles(still * 20, nod=looks_up)))
    check("and when they smile meanwhile, he sees it", smiles(still + on + still, talk=talks) and smiles(still + on + still, nod=nods), (smiles(still + on + still, talk=talks), smiles(still + on + still, nod=nods)))
    lean = mouth(0.5, 0.5, 0.4, 0.6, 1)
    a, turn = eyes.grin(lean), math.radians(20)
    lean = {k: [[0.5 + ((x - 0.5) * 4 / 3 * math.cos(turn) - (y - 0.5) * math.sin(turn)) * 3 / 4, 0.5 + (x - 0.5) * 4 / 3 * math.sin(turn) + (y - 0.5) * math.cos(turn)] for x, y in v] for k, v in lean.items()}
    check("a head that leans smiles as well (%.2f and %.2f)" % (a, eyes.grin(lean)), abs(a - eyes.grin(lean)) < 0.02)

    # ---------------------------------------------------------------- the expensive helper only works when a hand may say something
    s, big = Sight(), Sight()
    r = Robot(s, lambda t: [P(0, 5, 0.6)])
    r.eyes.heavy, big.robot = big, r
    r.eyes.book["scale"] = [practice.scale(160)] * 2
    r.eyes.seen_at = r.t - 60                                # they were here a minute ago
    r.eyes.let(True)
    await r.lives(10)
    check("somebody works at the desk and moves: nobody looks for hands", not big.asked, big.asked)
    r.eyes.stop_wanted = lambda: True
    r.change = 0
    await r.lives(5)
    check("something rings, but nothing moves: still not", not big.asked)
    r.change, big.hand = 40, hand("TIMRL-up", 0.85, 0.6, 0.17)
    await r.lives(3)
    check("something rings and a palm comes up: %s" % r.signs(), r.signs() == ["palm"])
    eyes.tight, was = lambda: True, eyes.tight
    r.eyes.pressed_at, big.asked = -99, []
    await r.lives(3)
    check("this Mac has no memory to spare: then he does without", big.asked and set(big.asked) == {"closed"})
    eyes.tight = was
    level = subprocess.run(["/usr/sbin/sysctl", "-n", "kern.memorystatus_vm_pressure_level"], capture_output=True, text=True).stdout.strip() if sys.platform == "darwin" else "1"
    begin = time.monotonic(); short = [eyes.tight() for _ in range(20)][0]; took = (time.monotonic() - begin) / 20 * 1000
    check("he asks this Mac how much room it has without stopping for it: %.2f ms" % took, short == (level not in ("", "1")) and took < 2, (level, short))
    r.eyes.stop_wanted, big.hand, big.asked, looks = lambda: False, hand("I-up", 0.85, 0.6, 0.17), [], r.eyes.looks         # a hand with a cup, or under a chin
    r.eyes.hands_at = r.eyes.pressed_at = -99
    r.eyes.lively = lambda: r.t < quiet
    quiet = r.t + 5
    await r.lives(5); fast = len(big.asked)
    await r.lives(15); big.asked, looks = [], r.eyes.looks
    await r.lives(60)
    check("a hand that only is there does not keep him busy: %d questions about hands at the beginning, %d in the last minute, %.1f looks a second" % (fast, len(big.asked), (r.eyes.looks - looks) / 60), fast > 3 and not big.asked and (r.eyes.looks - looks) / 60 < 2)
    r.eyes.lively = lambda: True
    await r.lives(20); r.said.clear(); big.hand, begin = hand("TIMRL-up", 0.85, 0.6, 0.17), r.t
    while "palm" not in r.signs() and r.t < begin + 9:
        await r.lives(0.1)
    check("music plays, and the hand that was there all the time says stop: understood after %.1f s" % (r.t - begin), r.signs() == ["palm"] and r.t - begin < 3.5, r.signs())

    # ---------------------------------------------------------------- one good look for a question
    s = Sight()
    r = Robot(s, lambda t: [P(0, 5, 0.6)])
    check("he may not look: then there is no answer", await r.eyes.look("color") is None)
    r.eyes.let(True)
    begin = time.monotonic(); a = await r.eyes.look("color", patience=0.1)
    check("no picture comes: he says so, and does not keep the wish for later", a is None and time.monotonic() - begin < 1 and r.eyes.wish is None)
    await r.lives(1)
    one, two = asyncio.ensure_future(r.eyes.look("color", 2)), asyncio.ensure_future(r.eyes.look("color", 2))
    for _ in range(40):
        await asyncio.sleep(0)
        await r.lives(0 if one.done() and two.done() else 0.1)
    check("two questions at the same time: the second one gets its answer", (await one) is None and (await two or {}).get("color"), two.result())
    async def asks(want):
        job = asyncio.ensure_future(r.eyes.look(want))
        for _ in range(40):
            await asyncio.sleep(0)
            if not job.done():
                await r.lives(0.1)
        return await job
    a = await asks("draw")
    check("a question: he takes one large picture, and then small ones again", a and a["picture"].how == eyes.FULL and len(a["picture"].raw) == 320 * 240 and r.how != eyes.FULL and ("faces", "face", "body") in s.asked)
    a = await asks("color")
    red, green, blue = a["color"]
    check("a color: %s" % (a["color"],), red > 180 and green < 110 and blue < 80)
    names = {"red": (200, 40, 30), "orange": (235, 130, 30), "yellow": (240, 210, 40), "green": (40, 160, 60), "dark green": (20, 70, 30), "turquoise": (30, 180, 170), "blue": (40, 90, 220), "light blue": (150, 190, 240),
             "purple": (130, 60, 190), "pink": (240, 130, 170), "brown": (110, 65, 35), "beige": (220, 195, 160), "white": (245, 243, 238), "gray": (125, 125, 128), "black": (18, 18, 20)}
    said = {name: eyes.color_name(rgb) for name, rgb in names.items()}
    check("colors have the names that people use", all(k == v for k, v in said.items()), {k: v for k, v in said.items() if k != v})

    # ---------------------------------------------------------------- who is there, in words for the AI
    r = Robot(Sight(), lambda t: [P(0, 5, 0.6)] if t < 20 else [P(-10, 5, 0.8), P(16, 5, 1.6)] if t < 40 else [])
    check("he has not looked yet: he sees nothing, and says so", eyes.Eyes.who(r.eyes).startswith("No picture"), r.eyes.who())
    r.eyes.let(True)
    await r.lives(12); one = r.eyes.who()
    await r.lives(20); two = r.eyes.who()
    await r.lives(25); none = r.eyes.who()
    check("one person, two people, nobody", one.startswith("You see one person. They are about ") and two.startswith("You see 2 people. The nearest one is about ") and none == "You see nobody right now.", (one, two, none))
    away = [float(w) / 100 if "centi" in t else float(w) for t in (one, two) for w in [t.split("about ")[1].split()[0]]]
    check("and about how far away: %s" % away, abs(away[0] - 0.6) < 0.15 and abs(away[1] - 0.8) < 0.2, (one, two))

    # ---------------------------------------------------------------- nothing of a picture stays, and no file says when somebody was here
    r = Robot(Sight(), lambda t: [P(10, 12)] if t < 90 or t > 3700 else [], real=True)
    e, saves, told = r.eyes, [], []
    save, e.store.save = e.store.save, lambda name: (saves.append(round(r.t - r.began)), save(name))
    e.let(True); e.listeners.append(lambda what, more: told.append(what))
    await r.lives(80)
    held = lambda: [k for k, v in vars(e).items() if isinstance(getattr(v, "raw", v), (bytes, bytearray))]
    check("he has learned how his pictures move, and then no picture stays with him", e.book.get("scale") and isinstance(e.last, tuple) and e.before is None and not held(), (e.book.get("scale"), held()))
    n = len(saves); await r.lives(30)
    check("they leave, and nothing is written", "left" in told and len(saves) == n, (told, saves[n:]))
    r = Robot(Sight(), lambda t: [P(5, 10, 0.7)])
    e, told = r.eyes, []
    e.book["scale"] = [practice.scale(160)] * 2; e.let(True); await r.lives(30); e.listeners.append(lambda what, more: told.append(what)); r.said.clear()
    r.on = False; r.t += 3600; r.on, r.next = True, r.t      # he slept for an hour, and in the first picture somebody is there
    await r.lives(8)
    check("whoever is there after an hour without a picture has just come: %s %s" % (told, r.signs()), told == ["left", "came"] and r.signs() == ["hello"])

    # ---------------------------------------------------------------- a helper that is broken
    h, pictures = eyes.Helper(180, ["/usr/bin/false"]), 0
    real, started = asyncio.create_subprocess_exec, []
    async def counts(*a, **k):
        started.append(a); return await real(*a, **k)
    asyncio.create_subprocess_exec = counts
    try:
        for _ in range(30):
            a = await h.ask(bytes(19200), 160, 120, ["faces"]); pictures += 1
    finally:
        asyncio.create_subprocess_exec = real
    check("a helper that always crashes is left alone for longer and longer: %d pictures, %d new programs" % (pictures, len(started)), a == {} and len(started) == 1 and h.fails == 1 and 1 < h.again - time.monotonic() <= 2, (len(started), h.fails))
    h.again, h.fails = 0, 9; await h.ask(bytes(19200), 160, 120, ["faces"])
    check("but never for longer than a minute", 58 < h.again - time.monotonic() <= 60, h.again - time.monotonic())
    h = eyes.Helper(180, ["/bin/sleep", "9"])
    job = asyncio.ensure_future(h.ask(bytes(19200), 160, 120, ["faces"])); await asyncio.sleep(0); h.close()
    check("'close your eyes' while it starts: it does not stay", await job == {} and h.process is None and h.fails == 0)

    # ---------------------------------------------------------------- the practice minute: his camera paints a test card, and this Mac draws the person
    ways = [(how, at) for how in (eyes.WIDE, eyes.FULL) for at in ((0, 0),)] + [(how, at) for how in (eyes.SHARP, eyes.TALL) for at in ((0, 0), (80, 40), (160, 80 if how == eyes.TALL else 120))]
    shown = lambda how, raw: eyes.painted(types.SimpleNamespace(raw=raw, w=eyes.SIZES[how][0], h=eyes.SIZES[how][1]))
    check("he knows the test card of his camera, all of it and every part", all(shown(how, card(how, at)) for how, at in ways), [(w, shown(w[0], card(*w))) for w in ways])
    rooms = [practice.picture(*eyes.SIZES[how], who, (yaw, 10), light=light) for how, _ in ways for who in ([], [P(10, 12)]) for yaw in (0, 30) for light in (1.0, 0.25)]
    check("and no room looks like it, bright or dark, with somebody in it or not", not any(shown(ways[i // 8][0], raw) for i, raw in enumerate(rooms)))
    walk = practice.Walk()
    s = Sight()
    r = Robot(s, walk.at)
    kept = dict(r.eyes.book)
    job = asyncio.ensure_future(r.eyes.rehearse(58))
    await asyncio.sleep(0)
    check("his eyes are closed, and he can practice all the same: with a test picture", r.on and r.bars and not r.eyes.may)
    while not job.done():
        await r.lives(1)
        if r.t - r.began > 58:
            await asyncio.sleep(0.05)
    told = job.result()
    heads = [m["yaw"] for _, m in r.said if m.get("t") == "sees" and "yaw" in m]
    check("he follows somebody who is not there, sees them smile, and they leave: %d looks" % told["looks"], told["looks"] > 60 and not told["stopped"] and max(heads) > 15 and min(heads) < 0 and "smile" in r.signs() and "hello" in r.signs(), (told, r.signs()))
    check("afterwards his eyes are closed again, and he has learned nothing from it", not r.on and not r.eyes.may and not r.eyes.people and dict(r.eyes.book) == kept, r.eyes.book)
    r = Robot(Sight(), walk.at)
    r.broken = True
    job = asyncio.ensure_future(r.eyes.rehearse(58))
    await asyncio.sleep(0)
    await r.lives(5)
    await asyncio.sleep(0.3)
    check("a camera that shows the room instead of its card: nobody looks at it, and the practice is over at once", job.done() and job.result()["stopped"] and not r.eyes.light.asked[:-1] and not r.on, (job.done() and job.result(), r.eyes.light.asked))

    r = Robot(Sight(), walk.at)
    r.eyes.let(True); await r.lives(2); r.eyes.light.asked = []
    job = asyncio.ensure_future(r.eyes.rehearse(58)); await asyncio.sleep(0)
    r.bars = False; await r.look(); r.bars, seen = True, list(r.eyes.light.asked)             # his eyes were open, and one real picture was on its way already
    await asyncio.sleep(0.3)
    check("a real picture that was on its way when the practice began: nobody looks at it, and he goes on", not seen and not job.done() and await r.eyes.look("color") is None, (seen, job.done() and job.result()))
    r.eyes.practice = None; await job

    # ---------------------------------------------------------------- strange things on the line
    e, n = r.eyes, r.eyes.looks
    for raw in (b"", b"E", bytes(24), eyes.HEAD.pack(0x45, 0, 1, 160, 120, 19200, 0, 0, 0, 0, 0, 0, 0) + b"x", eyes.HEAD.pack(0x45, 9, 1, 160, 120, 0, 0, 0, 0, 0, 0, 0, 0) + b"x",
                eyes.HEAD.pack(0x45, 0, 1, 65535, 65535, 0, 0, 0, 0, 0, 0, 0, 0) + b"x", eyes.HEAD.pack(0x45, 0, 7, 160, 120, 7680, 0, 0, 0, 0, 0, 0, 0) + bytes(7680)):
        e.piece(raw)
    check("strange bytes start no look and no trouble", e.looks == n and not e.jobs and e.part is None)

    head = re.search(r"struct __attribute__\(\(packed\)\) Head \{(.*?)\};", (HERE / "boop/firmware/robot/eyes.cc").read_text("utf-8"), re.S)[1]
    code = "".join({"uint8_t": "B", "uint16_t": "H", "uint32_t": "I", "int16_t": "h"}[kind] * (names.count(",") + 1) for kind, names in re.findall(r"^ +(u?int\d+_t) ([^;]+);", head, re.M))
    check("his chip and this Mac mean the same 24 bytes in front of a picture: %s" % code, eyes.HEAD.format == "<" + code and eyes.HEAD.size == 24, eyes.HEAD.format)

    # ---------------------------------------------------------------- the two parts on his chip: one makes a small picture out of a large one (sight.h), the other says when he looks and sends it (eyes.cc)
    with tempfile.TemporaryDirectory(prefix="robot-test-") as folder:
        for name in ("cJSON.h", "driver/i2c_master.h", "esp_heap_caps.h", "esp_log.h", "esp_timer.h", "hal/board/hal_bridge.h", "hal/board/stackchan_camera.h", "line.h"):
            (Path(folder) / name).parent.mkdir(parents=True, exist_ok=True)
            (Path(folder) / name).touch()                                                # eyes.cc asks for them. What stands in them is in eyes_line.cpp
        for name, what, least in (("sight", "his chip makes the small pictures right", 30), ("line", "he looks only when he may, and his pictures never crowd his voice", 34)):
            out = Path(folder) / name
            made = subprocess.run(["clang++", "-std=c++20", "-O1", "-g", "-Wall", "-Wextra", "-Werror", "-Wno-unused-function", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-I", folder,
                                   "-I", str(HERE / "boop/firmware/robot"), str(HERE / ("tests/eyes_%s.cpp" % name)), "-o", str(out)], capture_output=True, text=True)
            ran = subprocess.run([str(out)], capture_output=True, text=True) if made.returncode == 0 else made
            good, bad = [[l for l in ran.stdout.splitlines() if l.startswith(w)] for w in ("ok", "WRONG")]
            check("%s: %d checks" % (what, len(good)), ran.returncode == 0 and len(good) > least and not bad, bad or ran.stderr[-900:])

    # ---------------------------------------------------------------- the real helper, when it is built
    if eyes.HELPER.exists() and sys.platform == "darwin":
        h = eyes.Helper(60)
        found, t = [], time.monotonic()
        for people in ([], [P(12, 0, 0.7)], [P(-14, 2, 0.8)]):
            a = await h.ask(practice.picture(160, 120, people), 160, 120, ["faces"])
            found.append([(round(f["x"] + f["w"] / 2, 2), round(f["y"] + f["h"] / 2, 2)) for f in a["faces"]])
        want = [practice.place(P(y, p, n), (0, 0), 160, 120)[0] / 160 for y, p, n in ((12, 0, 0.7), (-14, 2, 0.8))]
        check("the real helper sees nobody, somebody on the left, somebody on the right: %s (%.1f s)" % (found, time.monotonic() - t),
              found[0] == [] and all(len(f) == 1 and abs(f[0][0] - w) < 0.05 for f, w in zip(found[1:], want)), want)
        check("a look costs %.0f ms" % h.ms[-1], h.ms[-1] < 900)
        pid = h.process.pid
        h.close()
        await asyncio.sleep(0.8)
        try:
            os.kill(pid, 0); gone = False
        except OSError:
            gone = True
        check("and it goes when nobody needs it", gone)


asyncio.run(main())
done()
