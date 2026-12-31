"""Tests how changes to Boop and his brain are kept on a leash (trials.py), with a pretend Boop and a clock that runs fast. Among the visitors is a helper who means well and makes
everything worse, for two weeks. Silent, no robot. Run: .venv/bin/python tests/test_trials.py"""
import contextlib, io, json, os, random, subprocess, sys, tempfile, time
from pathlib import Path
from pretend import check, done, has
from pretend_boop import FEW, NOON, World
import health, trials

# ---------------------------------------------------------------- a change that helps, and others that don't
w = World(aaa=FEW, bbb={"lowest": 38 * 1024}); w.go(60); w.program("bbb", "least"); w.go(40); check("nobody says 'better' too early", w.trials.open() and has(w.trials.short(), "A trial is open", "So far: least free fast memory: 9 kB -> 38 kB"), w.trials.short())
w.go(10); t = w.last(); check("better: it stays", t["state"] == "kept" and t["verdict"] == "better" and w.build == "1 bbb" and has(t["note"], "9 kB -> 38 kB"), (t, w.log))
w = World(aaa=FEW, bbb=FEW); w.go(60); w.program("bbb", "least"); w.go(23 * 60, 30); check("no change: it still waits before the day is over", w.trials.open() is not None); w.go(120); t = w.last()
check("no better: it goes, although it did no harm", t["state"] == "undone" and t["verdict"] == "no better" and w.build == "1 aaa", (t, w.log))
w = World(aaa=FEW, bbb={"lowest": 38 * 1024, "work": 70000}); w.go(60); w.program("bbb", "least"); w.go(30); t = w.last()
check("more memory, but the pictures became slow: that is worse, and it goes soon", t["state"] == "undone" and t["verdict"] == "worse" and w.build == "1 aaa" and has(t["note"], "work for a picture"), (t, w.log))
w = World(aaa=FEW, bbb={"lowest": 38 * 1024, "crash every": 4}); w.go(60); w.program("bbb", "least"); w.go(7, 1); t = w.last(); check("a crash: it goes at once", t["state"] == "undone" and t["verdict"] == "crashed" and w.build == "1 aaa", (t, w.log))
w = World(aaa=FEW, bbb={"lowest": 38 * 1024}); w.go(60); w.program("bbb", "least"); w.on = False; w.go(15); t = w.last(); check("on the cable, with internet, but silent: it goes", t["verdict"] == "silent" and w.build == "1 aaa", (t, w.log))
w = World(aaa=FEW, bbb={"lowest": 38 * 1024}); w.go(60); w.program("bbb", "least"); w.on = w.there = False; w.go(60); w.skip(2 * 24 * 60); mid = w.trials.open(); w.on = w.there = True; w.go(60)
check("carried away for two days: that is no failure, and the verdict comes later", mid and w.last()["verdict"] == "better", (mid, w.last()))
w = World(aaa=FEW, bbb={"lowest": 38 * 1024, "crash every": 4}); w.go(60); w.program("bbb", "least"); w.quiet = False; w.go(40); mid = w.last(); w.quiet = True; w.go(5)
check("he is never pulled out of a talk: the way back waits for a quiet moment", mid["state"] == "back" and w.last()["state"] == "undone", (mid["state"], w.last()["state"]))
w = World(aaa=dict(FEW, **{"crash every": 200}), bbb=dict(FEW, **{"crash every": 200})); w.go(1000, 30); w.program("bbb", "crashes"); w.go(300, 30); check("against crashes: he crashed again, so it goes", w.last()["verdict"] == "crashed", w.last())
w = World(aaa=dict(FEW, **{"crash every": 200}), bbb={}); w.go(1000, 30); w.program("bbb", "crashes"); w.go(240); mid = w.trials.open(); w.go(12 * 60, 30); check("four quiet hours are no proof against a crash every three hours, twelve are", mid and w.last()["verdict"] == "better" and w.last()["ended"] - w.last()["begun"] > 9 * 3600, (mid, w.last()))
w = World(aaa=FEW, bbb={"lowest": 38 * 1024}); w.go(60); w.play = {"page": 6, "worst": 260000, "touches": 5, "answer": 140000, "slowest": 330000}; w.program("bbb", "least"); w.go(60)
check("somebody plays with the slow page after the change: pages are compared only with themselves", w.last()["verdict"] == "better", w.last())
w = World(aaa=FEW, bbb={"lowest": 38 * 1024}); w.go(60); w.program("bbb", "least"); w.go(20); w.trials = trials.Trials(health.Health(w.folder, now=lambda: w.t)); w.go(40); check("the brain starts again in the middle of a trial and goes on where it was", w.last()["verdict"] == "better", w.last())
w = World(aaa=FEW, bbb={}, ccc={}); w.go(60); w.program("bbb", "least"); w.go(20); w.install("ccc.bin"); w.go(5); check("the owner puts something else on: the trial is over, and nobody is to blame", w.last()["verdict"] == "by hand" and w.build == "1 ccc" and not w.trials.failures(0), w.last())
w = World(aaa=FEW, bbb={}); w.go(60); w.program("bbb", "new"); w.go(80); mid = w.trials.open(); w.go(20); check("something new: it stays when nothing got worse for twice as long", mid and w.last()["verdict"] == "nothing got worse", w.last())

# ---------------------------------------------------------------- what he does makes him slow or fast, and luck does, too
def day(*parts):
    """What happens to him, piece by piece: asleep in the dark, awake and alone, or somebody plays with him. As on December 28, with all its ups and downs."""
    dice = random.Random(3); wave = lambda low, high: lambda w: int(1000 * dice.uniform(low, high) * w.be[w.build].get("slower", 1))
    kinds = {"asleep": {"mode": "asleep", "dark": True, "light": 0, "worst": wave(130, 165), "work": wave(55, 61)}, "alone": {"worst": wave(100, 125), "work": wave(21, 24)},
             "play": {"touches": 12, "worst": wave(150, 250), "work": wave(22, 30), "answer": wave(95, 115), "slowest": wave(250, 380)}}
    for kind, minutes in parts: yield kinds[kind], minutes
def live(w, *parts, every=1):
    for w.play, minutes in day(*parts): w.go(minutes, every)
    w.play = {}
w = World(aaa=FEW, bbb={"lowest": 33 * 1024}); live(w, ("play", 4), ("asleep", 55), ("alone", 9), ("play", 4)); w.program("bbb", "least"); live(w, ("asleep", 4), ("alone", 14), ("play", 8), ("alone", 25)); t = w.last()
check("he slept before, and is played with after: that does not make a program worse (December 28, 4:55 PM)", t["state"] == "kept" and t["verdict"] == "better", (t, w.log))
w = World(aaa=FEW, bbb={"lowest": 33 * 1024, "slower": 1.3}); live(w, ("play", 30), ("alone", 25), ("asleep", 10)); w.program("bbb", "least"); live(w, ("play", 3), ("alone", 4), ("asleep", 40)); t = w.last()
check("and the other way round: sleep does not hide a program that is slower", t["state"] == "undone" and t["verdict"] == "worse" and w.build == "1 aaa", (t, w.log))
w = World(aaa=FEW, bbb=FEW); live(w, ("asleep", 30), ("alone", 30), ("play", 15)); w.program("bbb", "least"); live(w, *[("asleep", 60), ("alone", 40), ("play", 10)] * 14, every=10); t = w.last()
check("a whole day of ups and downs with the same program: never worse, only no better", t["verdict"] == "no better", (t, w.log))
w = World(aaa=dict(FEW, lowest=lambda w: 34000 - w.up / 3)); w.up = 100; w.go(1300, 60); w.be["1 bbb"] = w.be["1 aaa"]; w.program("bbb", "least"); w.go(60); check("less room is left with every hour: a program that has just started does not look better for that", w.trials.open() and w.trials.verdict(w.trials.open())[0] == "", w.last())

# ---------------------------------------------------------------- the brakes
ask = lambda w, name, goal: w.refused(w.trials.may, "program", goal, "1 " + name)
def alone(w, name, goal):
    """What a helper hears who comes by on a schedule, while nobody is there."""
    w.trials.begin(); said = ask(w, name, goal); w.trials.finish(""); return said
w = World(aaa=FEW, bbb=FEW); check("no numbers from before: refused", has(w.refused(w.program, "bbb", "least"), "says nothing")); w.go(8); check("too few numbers: refused", has(w.refused(w.program, "bbb", "least"), "too few numbers"))
w.go(60); check("what is good already is left alone", has(w.refused(w.program, "bbb", "awake"), "good already"), w.refused(w.program, "bbb", "awake"))
check("a goal that does not exist, or that a program can't move", has(w.refused(w.program, "bbb", "beauty"), "one of: crashes") and has(w.refused(w.program, "bbb", "wifi"), "can't move", "A program can't help") and has(w.refused(w.program, "bbb", "faults"), "can't move"))
w.program("bbb", "least"); check("one at a time", has(w.refused(w.setting, "light=40,120", "least"), "One at a time"))
w.go(24 * 60 + 5, 30); check("a helper alone waits after each, also after one that took a whole day. With the owner nobody waits", has(alone(w, "ccc", "least"), "A pause first") and ask(w, "ccc", "least") == "", (alone(w, "ccc", "least"), ask(w, "ccc", "least")))
w.go(130); check("the same change twice: refused", has(w.refused(w.program, "bbb", "least"), "tried on", "does not get better by itself"), w.refused(w.program, "bbb", "least"))
w.be["1 ccc"] = dict(FEW, **{"crash every": 3}); w.program("ccc", "least"); w.go(200); check("two failures for one number: a helper alone leaves it for a week, with the owner it goes on", has(alone(w, "ddd", "least"), "has failed 2 times", "rests until", "tell the owner") and ask(w, "ddd", "least") == "", (alone(w, "ddd", "least"), ask(w, "ddd", "least")))
w.skip(6 * 24 * 60); mid = alone(w, "ddd", "least"); w.skip(24 * 60); check("and afterwards it may try again", "rests" in mid and alone(w, "ddd", "least") == "", (mid, alone(w, "ddd", "least")))
w = World(aaa=dict(FEW, work=80000, saves=40, lost=9), **{b: dict(FEW, **{"crash every": 3}) for b in ("bbb", "ccc", "ddd")}); w.go(60)
for b, goal in (("bbb", "least"), ("ccc", "awake"), ("ddd", "saves")): w.program(b, goal); w.go(140)
said = w.refused(w.program, "eee", "lost"); check("three failures in a day: everything stands still", w.trials.stopped() and has(said, "stands still", "Only a person") and has(w.trials.short(), "STOPPED"), said)
w.skip(3 * 24 * 60); check("and time alone does not change that", has(w.refused(w.program, "eee", "lost"), "stands still") and has(w.refused(w.trials.begin), "change nothing"))
r = subprocess.run([sys.executable, str(trials.HERE / "trials.py"), "go", "on"], input="go on\n", capture_output=True, text=True, env={**os.environ, "ROBOT_DATA": str(w.folder)})
check("a program can't say 'go on', only a person at a keyboard", r.returncode == 1 and "Only a person" in r.stdout and w.trials.stopped(), r.stdout + r.stderr)
w.trials.go_on(); check("a person can, and then the count begins again", not w.trials.stopped() and not w.trials.failures(0) and w.refused(w.program, "eee", "lost") == "" or w.be.setdefault("1 eee", {}) is None, w.trials.words())
w = World(aaa=FEW, bbb={"lowest": 38 * 1024}); w.go(60); w.program("bbb", "least"); w.go(20); w.works = False; w.be["1 bbb"]["crash every"] = 1; w.go(10)
check("the way back fails: M5Stack's program, and everything stops", w.trials.stopped() and w.backs == ["aaa", None], (w.backs, w.trials.stopped()))
w = World(aaa=FEW, bbb={"lowest": 38 * 1024}); w.go(60); w.trials.add("program", "least", "1 bbb", "the helper dies while it writes", "1 aaa", w.trials.may("program", "least", "1 bbb")); w.go(20); check("whoever installs it dies, and nothing was written: closed as broken", w.last()["verdict"] == "broken", w.last())
w = World(aaa=FEW, bbb={"lowest": 38 * 1024}); w.go(60); w.trials.add("program", "least", "1 bbb", "the helper dies after it was written", "1 aaa", w.trials.may("program", "least", "1 bbb")); w.install(Path("bbb.bin")); w.go(70); check("whoever installs it dies, but it runs: the trial goes on without them", w.last()["verdict"] == "better", w.last())
w = World(aaa=FEW, bbb={"lowest": 38 * 1024, "crash every": 2}); w.go(60); w.program("bbb", "least"); calls = []; w.back = calls.append; w.go(90, 1); check("the way back never even starts: two tries, a quarter of an hour apart, then a person has to look", len(calls) == 2 and w.trials.stopped() and w.last()["state"] == "undone", (len(calls), w.trials.stopped()))

# ---------------------------------------------------------------- building together with the owner: at once, and never away from what was good
steps = {"s%d" % i: {"lowest": 30 * 1024} for i in range(7)}
w = World(aaa=FEW, **steps); w.go(60)
for name in steps: w.program(name, "new"); w.go(8)
t = w.last(); check("seven programs in an hour: nobody waits, nothing counts as failed, and the way back still leads to the one that proved itself",
                    w.build == "1 s6" and w.trials.open() and t["back"] == t["before"]["build"] == "1 aaa" and not w.trials.failures(0) and [x["verdict"] for x in w.trials.table()[:-1]] == ["by hand"] * 6 and has(w.trials.table()[0]["note"], "1 s1 took its place"), w.trials.words())
check("a helper alone neither pushes it aside nor comes after so many", has(alone(w, "ccc", "least"), "One at a time")); w.go(90); check("the last step gets its verdict like any other", w.last()["verdict"] == "nothing got worse" and has(alone(w, "ccc", "awake"), "budget is used up"), (w.last(), alone(w, "ccc", "awake")))
w = World(aaa={}, **{"s%d" % i: {"work": int(20000 * 1.09 ** (i + 1))} for i in range(6)}); w.go(60)
for i in range(6): w.program("s%d" % i, "new"); w.go(12)
w.go(20); check("six steps, each only a little slower than the one before: together they are worse, and the one that was good comes back", w.last()["verdict"] == "worse" and w.build == "1 aaa", (w.last(), w.log))
w = World(aaa=FEW, bbb={"lowest": 38 * 1024}, ccc={"lowest": 38 * 1024, "crash every": 4}); w.go(60); w.program("bbb", "least"); w.go(5); w.program("ccc", "least"); w.go(7, 1); t = w.last()
check("a quick step crashes: back to the one that proved itself, not to the step before", t["verdict"] == "crashed" and w.build == "1 aaa" and len(w.trials.failures(0)) == 1, (t, w.log))
w = World(aaa=FEW, bbb={"crash every": 4}, ccc={}); w.go(60); w.program("bbb", "new"); w.go(3, 1); w.up += 300; w.t += 60; w.report(); mid = ask(w, "ccc", "new"); w.go(2, 1)
check("he has just crashed and nobody has judged it yet: the next one can't hide that", has(mid, "One at a time", "robot trial undo") and w.last()["verdict"] == "crashed" and len(w.trials.failures(0)) == 1 and ask(w, "ccc", "new") == "", (mid, w.last(), ask(w, "ccc", "new")))
w = World(aaa=FEW, bbb={}); w.go(60); w.setting("light=40,120", "least"); w.go(3, 1); check("a setting is on trial: a program does not push it aside, or nobody knows which of them did it", has(ask(w, "bbb", "new"), "One at a time", "robot trial undo"), ask(w, "bbb", "new"))

# ---------------------------------------------------------------- settings
w = World(aaa=dict(lost=9)); w.be["light=40,120"] = {"lost": 0}; w.be["light=30,90"] = {"lost": 12}; w.go(90); w.setting("light=40,120", "lost"); w.go(2, 1); check("a setting reaches him within a minute or two", w.tuned == {"light": [40, 120]}, (w.tuned, w.log))
w.go(60); check("better: it stays", w.last()["state"] == "kept" and w.trials.settings() == {"t": "tune", "light": [40, 120]}, w.last())
check("what became good is left alone, although it was bad an hour ago", has(w.refused(w.setting, "light=30,90", "lost"), "good already"), w.refused(w.setting, "light=30,90", "lost"))
w.be["light=40,120"]["lost"] = 12; w.go(24 * 60, 30); w.setting("light=30,90", "lost"); w.go(7 * 60, 10); t = w.last(); check("no better: the setting from before comes back, not the built-in one", t["state"] == "undone" and w.tuned == {"light": [40, 120]}, (t, w.tuned))
w.go(70); check("the same setting twice: refused", has(w.refused(w.setting, "light=30,90", "lost"), "tried on"), w.refused(w.setting, "light=30,90", "lost"))
w.trials.change({"id": 1}, back="light=50,150"); check("back to where it came from: refused", has(w.refused(w.setting, "light=50,150", "lost"), "Back and forth"), w.refused(w.setting, "light=50,150", "lost"))
w = World(aaa=dict(lost=9, **{"crash every": 50})); w.go(500, 30); w.up = 0; w.setting("light=40,120", "lost"); w.be["light=40,120"] = {"lost": 0}; w.go(25, 1); check("he crashed before as well: the setting is not to blame for one more", w.last()["verdict"] == "better" or w.trials.open(), w.last())
w = World(aaa=dict(lost=9)); w.why = "crash"; w.go(60); w.be["light=40,120"] = {"lost": 0}; w.setting("light=40,120", "lost"); w.go(40); check("a crash from yesterday is not a crash of today", w.last()["verdict"] == "better", w.last())
w = World(aaa=dict(lost=9)); w.be["light=40,120"] = {"crash every": 3}; w.go(60); w.up = 0; w.setting("light=40,120", "lost"); w.go(8, 1); check("a setting that makes him crash goes at once", w.last()["verdict"] == "crashed" and w.trials.settings() is None, w.last())
for text, why in (("light=2,900", "outside of what is safe"), ("light=100,120", "at least twice"), ("volume=9", "There are these settings"), ("share=50", "has 3 numbers"), ("patience=100,8,0", "outside of what is safe"), ("patience=600,30,0", "outside of what is safe"), ("patience=600,0,2", "outside of what is safe"), ("patience=600,8", "has 3 numbers"), ("light=50,150; rm", "There are these settings")): check("refused: %s" % text, has(w.refused(trials.setting, text), why), w.refused(trials.setting, text))

# ---------------------------------------------------------------- the brain's own changes
w = World(); w.brain = {"c0": (40, .5), "c1": (0, .5), "c2": (40, 9)}; w.go(120); check("tools that fail are found", w.trials.present()["faults"][0] > 30 and has(w.refused(w.program, "bbb", "faults"), "can't move"), w.trials.present()["faults"])
w.brains("c2", "faults"); w.go(4 * 60); t = w.last(); check("the brain got slower: the old one comes back", t["verdict"] == "worse" and w.commit == "c0", (t, w.log)); w.go(120); w.brains("c1", "faults"); w.go(90); t = w.last(); check("the tools work: it stays", t["verdict"] == "better" and w.commit == "c1", t)
check("after the change the old failures don't count any more", w.trials.present()["faults"][0] == 0, w.trials.present()["faults"])
w = World(); w.brain = {"c0": (40, .5), "c1": (40, .5)}; w.go(120); w.brains("c1", "faults"); w.works = False; w.play = {"wifi": -50}; w.on = False; w.go(30); check("the brain can't hear him any more, and the way back fails: everything stops", w.last()["verdict"] == "silent" and w.trials.stopped(), (w.last(), w.trials.stopped()))
repo = Path(tempfile.mkdtemp(prefix="robot-test-")) / "robot"; (repo / "data").mkdir(parents=True); real = trials.HERE; trials.HERE = repo
run = lambda *a: subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *a], capture_output=True, text=True)
def save(name, text, what): (repo / name).write_text(text); run("add", "-A"); run("commit", "-qm", what); return run("rev-parse", "--short", "HEAD").stdout.strip()
run("init", "-q"); run("config", "user.name", "t"); run("config", "user.email", "t@t"); (repo / ".gitignore").write_text("data\n"); (repo / "robot").write_text("#!/bin/sh\ncd \"$(dirname \"$0\")\"\necho \"$@\" >> data/called\nexit $(cat data/exit)\n"); (repo / "robot").chmod(0o755); (repo / "data/exit").write_text("0")
one = save("web.py", "a = 1\n", "one"); w = World(); w.start_brain(one); two = save("web.py", "a = 2\n", "two")
check("one plain commit on top of what runs, and all tests: ready", w.refused(trials.brain_ready, w.trials) == "" and trials.brain_ready(w.trials) == (two, one) and "test quiet" in (repo / "data/called").read_text())
(repo / "data/exit").write_text("1"); check("the tests fail: refused", has(w.refused(trials.brain_ready, w.trials), "tests don't pass")); (repo / "data/exit").write_text("0")
(repo / "web.py").write_text("a = 3\n"); check("something is not in Git: refused", has(w.refused(trials.brain_ready, w.trials), "not in Git")); run("checkout", "-q", "web.py")
three = save("other.py", "b = 1\n", "three"); check("two commits at once: refused, or the way back would take other people's work along", has(w.refused(trials.brain_ready, w.trials), "robot again"), w.refused(trials.brain_ready, w.trials))
w.start_brain(three); t = {"what": two, "back": one, "kind": "brain"}; started = []; ok = trials.brain_back(w.h, t, lambda: started.append(1) and False)
check("the way back takes out that one commit, and what others did since stays", (repo / "web.py").read_text() == "a = 1\n" and (repo / "other.py").exists() and started and run("status", "--porcelain").stdout == "" and "Revert" in run("log", "-1", "--format=%s").stdout, run("log", "--oneline").stdout)
save("web.py", "a = 9\n", "four"); check("somebody has changed the same line since: nothing is touched", trials.brain_back(w.h, t, lambda: True) is False and (repo / "web.py").read_text() == "a = 9\n" and run("status", "--porcelain").stdout == "")
w.start_brain(run("rev-parse", "--short", "HEAD").stdout.strip()); save("trials.py", "no brakes\n", "loosen the brakes"); w.trials.begin(); check("a helper may not loosen its own brakes", has(w.refused(trials.brain_ready, w.trials), "changes the brakes", "trials.py"), w.refused(trials.brain_ready, w.trials)); w.trials.finish("")
check("a session with the owner may", w.refused(trials.brain_ready, w.trials) == "", w.refused(trials.brain_ready, w.trials)); trials.HERE = real

# ---------------------------------------------------------------- quiet moments, visitors, programs
w = World(); w.go(30); base = w.t; q = lambda at=0, kind="program", urgent=False, hours=trials.PUT, **s: (setattr(w, "t", base + at), w.refused(trials.quiet_moment, s, w.h, kind, hours, urgent), setattr(w, "t", base))[1]
check("a quiet moment", q() == ""); check("not at night, but the brain may, and a Boop who crashes, too", has(q(10 * 3600), "It is late") and q(10 * 3600, "brain") == "" and q(10 * 3600, urgent=True) == ""); check("with the owner also at night", q(10 * 3600, hours=None) == ""); check("not in a talk, never", has(q(robot="listening", urgent=True), "talking") and has(q(robot="listening", hours=None), "talking"))
check("not just before an alarm", has(q(next=w.t + 300), "rings") and q(next=w.t + 3600) == "" and q(next=w.t + 300, kind="brain") == ""); w.play = {"touches": 2}; w.go(1); base = w.t; check("not under somebody's fingers", has(q(), "touched him") and has(q(hours=None), "right now"))
w.play = {}; w.go(2); base = w.t; check("a minute later whoever works with the owner goes on, a helper alone waits for ten", has(q(), "ten minutes") and q(hours=None) == "", (q(), q(hours=None)))
w.trials.begin(); check("one visitor at a time", has(w.refused(w.trials.begin), "Somebody is at work")); check("a visitor adds nothing new", has(w.refused(w.trials.may, "program", "new", "1 x"), "A helper repairs"))
w.trials.finish("looked, all good"); check("the next one may come, and reads what the last one did", w.refused(w.trials.begin) == "" and "looked, all good" in w.trials.words(), w.trials.words())
w.t += 4 * 3600; check("a visitor who never came back does not block the door for ever", w.refused(w.trials.begin) == "" and "never came back" in w.trials.words()); w.trials.finish("")
for _ in range(3): w.trials.begin(); w.trials.finish("again")
check("six visits a day are enough", has(w.refused(w.trials.begin), "enough"), w.refused(w.trials.begin))
w = World(aaa=FEW, bbb={}); w.go(60); w.trials.begin(); w.go(5); w.trials.sneaked(); mid = w.trials.stopped(); w.install("bbb.bin"); w.go(2); w.trials.sneaked(); check("a visitor puts something on without a trial: everything stops", not mid and has(str(w.trials.stopped()), "without a trial"), w.trials.stopped())
w = World(aaa=FEW, bbb={"lowest": 38 * 1024}); w.go(60); w.trials.begin(); w.program("bbb", "least"); w.go(10); w.trials.sneaked(); check("with a trial it is fine", not w.trials.stopped()); w.trials.change(w.trials.open(), state="back", verdict="given up"); w.go(2, 1); check("giving up is a failure, too", len(w.trials.failures(0)) == 1 and w.build == "1 aaa", w.last())
folder = w.folder / "programs"; built = w.folder / "stack-chan.bin"
def make(text): built.write_bytes(b"\0" * 288 + text.encode().ljust(64, b"\0") + b"x" * 100); built.with_suffix(".elf").write_bytes(b"elf")
make("BOOP 1 abc+"); check("a program with something that is not in Git: refused", has(w.refused(trials.ready, built, folder), "not in Git")); make("M5Stack"); check("somebody else's program: refused", has(w.refused(trials.ready, built, folder), "not a program for Boop"))
head = trials.git("rev-parse", "--short", "HEAD").stdout.strip(); real_git, dirty = trials.git, [""]; trials.git = lambda *a, **k: subprocess.CompletedProcess(a, 0, dirty[0], "") if a[0] == "status" else real_git(*a, **k)
make("BOOP 1 " + head); check("a program that nobody has tested: refused, and it says what is missing", has(w.refused(trials.ready, built, folder), "Not tested yet: simulate, alive, boot, install, camera"), w.refused(trials.ready, built, folder))
for name in trials.TESTS: trials.tested(name, folder)
check("in Git and tested: ready", trials.ready(built, folder) == "1 " + head); dirty[0] = " M boop/src/face.cpp"; check("changed since then: refused", has(w.refused(trials.ready, built, folder), "Commit or remove")); trials.git = real_git
for i in range(8): make("BOOP 1 v%d" % i); p = trials.shelve(built, folder); os.utime(p, (NOON + i, NOON + i))
check("the last six programs are kept, each with its debugging file", sorted(p.name for p in folder.glob("v*")) == sorted("v%d%s" % (i, s) for i in range(2, 8) for s in (".bin", ".elf.gz")), sorted(p.name for p in folder.glob("v*")))
for i in range(8, 18): make("BOOP 1 v%d" % i); p = trials.shelve(built, folder, back="1 v2"); os.utime(p, (NOON + i, NOON + i))
check("and the one that the way back needs stays, whatever came after it", sorted(p.name for p in folder.glob("v*.bin")) == sorted("v%d.bin" % i for i in (2, *range(12, 18))) and (folder / "v2.elf.gz").exists(), sorted(p.name for p in folder.glob("v*")))

# the command itself, with a pretend Boop who lives now. PUT is closed all day, so it does not matter when the test runs
w = World(time.time() - 3660, aaa=FEW, bbb={}); w.go(60); (w.folder / "status.json").write_text(json.dumps({"robot": "ready", "next": None})); shelf = w.folder / "shelf"; shelf.mkdir(); (shelf / "aaa.bin").write_bytes(b""); put = []
real, had = {n: getattr(trials, n) for n in ("ready", "install", "shelve", "SHELF", "PUT")}, os.environ.get("ROBOT_DATA"); os.environ["ROBOT_DATA"] = str(w.folder)
trials.ready, trials.install, trials.shelve, trials.SHELF, trials.PUT = lambda: name, lambda new: put.append(new) or True, lambda program, back="": (name, back), shelf, (0, 0)
def types(*words):
    with contextlib.redirect_stdout(io.StringIO()) as said: code = trials.main(list(words))
    return code, said.getvalue()
name = "1 bbb"; w.trials.begin(); late = types("program", "--for", "least", "--why", "because the test says so"); w.trials.finish(""); now = types("program", "--for", "new", "--why", "because the test says so")
check("robot trial program: a helper alone hears that it is late, with the owner it goes on at once", late[0] == 1 and has(late[1], "It is late") and now[0] == 0 and put == [("1 bbb", "1 aaa")] and w.last()["state"] == "open", (late, now, put))
w.build, w.up, w.t = "1 bbb", 60, time.time(); w.report(); name = "1 ccc"; now = types("program", "--for", "new", "--why", "because the test says so"); check("and the next one, too: its way back is the one that proved itself, and that stays on the shelf", now[0] == 0 and put[1:] == [("1 ccc", "1 aaa")] and w.last()["back"] == "1 aaa", (now, put, w.last()))
for n, v in real.items(): setattr(trials, n, v)
os.environ.pop("ROBOT_DATA") if had is None else os.environ.__setitem__("ROBOT_DATA", had)

# ---------------------------------------------------------------- the helper who means well
def helper(seed, days=14, by_itself=True):
    """Tries something every hour when it may, day and night. Seven of ten ideas make it worse, two change nothing, one helps. Everything it wants to repair is really broken.
    by_itself: it comes when no trial is open, and after three failures it is over. Otherwise the owner is there, wants something new every hour and says "go on" every time, so nothing holds them but the judge."""
    r = random.Random(seed); w = World(aaa=dict(lowest=9 * 1024, work=70000, saves=35)); w.go(60); start, installs, broken = dict(w.be["1 aaa"]), 0, 0
    for n in range(days * 24):
        name, luck, old, goal = "x%d" % n, r.random(), dict(w.be[w.build]), r.choice(["least", "awake", "saves"]); field, better = {"least": ("lowest", 40 * 1024), "awake": ("work", 20000), "saves": ("saves", 250)}[goal]
        w.be["1 " + name] = {**old, field: better} if luck > .9 else old if luck > .7 else {**old, "crash every": 5} if luck > .4 else {**old, "work": old["work"] + 20000} if luck > .2 else {**old, "lowest": old["lowest"] - 4096}
        if not by_itself: installs += not w.refused(w.program, name, "new")
        elif not w.trials.open() and not w.refused(w.trials.begin): installs += not w.refused(w.program, name, goal); w.trials.finish("")
        w.go(60, 15); broken += "crash every" in w.be[w.build]
        if w.trials.stopped() and not w.trials.open():
            if by_itself: break                                                                       # nothing can happen any more
            w.trials.go_on()
    if not by_itself: w.go(25 * 60, 15)                                                               # the last one gets its verdict, too
    now = w.be[w.build]
    return installs, broken, w.trials.stopped(), all((now[k] <= start[k]) if k == "work" else (now[k] >= start[k]) for k in start) and "crash every" not in now, n // 24
w = World(aaa=FEW, bbb={"lowest": 38 * 1024, "crash every": 4}); w.go(60); w.program("bbb", "least"); w.go(40); os.environ["ROBOT_DATA"] = str(w.folder)
code = trials.main(["wrong", "bbb", "--why", "it compared sleeping with playing"]), trials.main(["wrong", "bbb", "--why", "said twice"]), trials.main(["wrong", "zzz"]); t = w.trials.table("state = 'undone'")[-1]
check("the test was wrong: a remark for the owner, said once, and the try still counts", code[0] in (0, None) and code[2] and t["note"].endswith("; the test was wrong: said twice") and t["note"].count(trials.WRONG) == 1 and len(w.trials.failures(w.t - 86400)) == 1, (code, t["note"]))
res = [helper(s) for s in range(4)]; print("      (seed: changes, hours broken, stopped, not worse, days)", res)
check("a helper who makes it worse, for two weeks: Boop is never worse at the end than at the start", all(r[3] for r in res), res)
check("it got to change him only a few times, then the brakes held it", all(r[0] <= 12 for r in res) and sum(bool(r[2]) for r in res) >= 3, res)
check("and he was never left broken for more than an hour at a time", all(r[1] <= r[0] for r in res), res)
res = [helper(s, 2, False) for s in range(2)]; print("      (with the owner, who always says go on)", res)
check("something new every hour for two days and nights, most of it bad: nobody waits, and the judge alone keeps Boop from getting worse", all(r[3] and r[0] > 40 for r in res), res)
done()
