"""Tests how Boop and his brain are watched (health.py), with a pretend Boop and a clock that runs fast. Silent, no robot. Run: .venv/bin/python tests/test_health.py"""
import asyncio, gzip, json, logging, re, subprocess, threading, time
from pathlib import Path
from pretend import check, done, has
from pretend_boop import FEW, GOOD, NOON, World, talk
import dashboard, health, trials

# ---------------------------------------------------------------- watching
w = World(); w.go(120); v = w.trials.present(); a = health.judge(v)
check("a healthy Boop is good everywhere", all(x[1] == "good" for x in a if x[3]) and health.whole(a) == ("good", 100) and len([x for x in a if x[3]]) == 6, a)
check("what nobody has measured is unknown, not good", "touch" not in v and health.judge({})[0][1] == "unknown" and health.whole(health.judge({})) == ("too early to say", None), v)
text = health.report(w.h, w.trials); check("the report says it in words", has(text, "Boop 1 aaa: good, 100 of 100", "memory", "least free fast memory 40 kB", "No trial is open") and "To make better" not in text, text)
w.on = False; w.go(10); text = health.report(w.h, w.trials); check("silence is never good", has(text, "SILENT since", "alive     unknown"), text)
w.t += 3600; check("and when the brain itself says nothing, that is said, too", has(health.report(w.h, w.trials), "The brain has written nothing"))
w = World(aaa={**FEW, "answer": 143000, "slowest": 339000, "touches": 3}); w.go(60); text = health.report(w.h, w.trials)
check("the worst part decides, and it says where to look", has(text, "bad, 0 of 100 points", "least free fast memory 9 kB (bad)", "a finger's answer 143 ms (watch)", "To make better", "README.md"), text)
check("the worst comes first", text.index("least free fast memory 9 kB, good is 25 kB") < text.index("a finger's answer 143 ms, good is 100 ms"), text)
w = World(aaa={"outside": lambda w: 7_000_000 - w.up * 20}); w.go(300); check("a slow leak is found", 60 < w.number("leak") < 80, w.number("leak"))
w = World(aaa={"stacks": [3000, 3900, 2200, 5000, 0, 700, 300], "dma_low": 1300}); w.go(20); v = w.trials.present(); check("before the voice runs, its tasks say nothing", v["stack"][0] == 2200 and "voice" not in v and v["wire"][0] == 1.27, v)
w.play["stacks"] = [3000, 3900, 2200, 5000, 9000, 700, 300]; w.go(20); v = w.trials.present(); check("M5Stack's tasks are counted apart, so a program that reports more of them does not look worse", v["stack"][0] == 2200 and v["voice"][0] == 300, v)
w = World(aaa={"talk": talk()}); w.go(4); check("48 seconds of his voice say nothing yet", "holes" not in w.trials.present())
w.go(4); v = w.trials.present(); check("a voice without holes is good", (v["holes"], v["reply"], v["call"]) == ((0, 84), (2, 14), (.9, 7)) and dict((a[0], a[1]) for a in health.judge(v))["line"] == "good", v)
w = World(aaa={"talk": talk(holes=1, felt=3000)}); w.go(20); text = health.report(w.h, w.trials); check("a choppy one is not, and it says where to look", w.number("holes") == 5 and has(text, "holes in his voice 5 a minute (bad)", "until he answers 3 s (watch)", "voice.h"), text)
w = World(aaa={"talk": lambda w: talk(holes=2, spoke=2000) if w.n % 10 else talk(spoke=60000)}); w.go(20); check("a hole counts for the time he really spoke, not for each minute the same", 13 < w.number("holes") < 15, w.number("holes"))
w = World(aaa={"talk": dict(talk(), felt=-1, opening=-1, opened=0)}); w.go(20); check("what he could not measure is not zero", "reply" not in w.trials.present() and "call" not in w.trials.present(), w.trials.present())
w = World(aaa={"crash every": 90}); w.go(400); check("crashes are counted, and each only once", w.number("crashes") == w.crashes == 4, (w.crashes, w.number("crashes")))
w = World(); w.go(60); w.t += 7200; w.up = 30; w.go(60); check("switched off for two hours: nobody's fault", w.number("silence") == 0, w.number("silence"))
w = World(); w.go(60); w.on = False; w.go(40); w.on = True; w.go(60); check("his line was away for forty minutes: that counts", 20 < w.number("silence") < 30, w.number("silence"))
w = World(); w.go(60); w.on = False; w.h.note("cloud", "off", None, False); w.go(40); w.on = True; w.go(60); check("the whole house had no internet: that is not his fault", w.number("silence") == 0, w.number("silence"))
w.t += 86400; w.h.clean(); check("the numbers of a day stay, also when its minutes are gone", dict(w.h.ask("select key, value from day where day = '2026-12-28'")).get("least") == 40, w.h.ask("select * from day"))
w.t += 40 * 86400; w.h.clean(); check("after a month the minutes go", not w.h.ask("select count(*) from pulse")[0][0] and w.h.ask("select count(*) from day")[0][0] > 10)
w.h.note("tool", "Weather for Anna, 12 Main St!", 1.2); e = w.h.events(0, None, "tool")[-1]; check("the notebook takes only names of parts", e["name"] == "weather for anna 12 main st" and len(e) == 5, e)
class Powers: listeners = []
class Nerve: listeners = []
c = health.follow(w.h, Powers, Nerve); Powers.listeners[0]("weather", {"place": "Paris"}, "The laptop was too slow this time. Say sorry", 9.1); Powers.listeners[0]("news", {}, "Here they are", .4)
Nerve.listeners[0]("trouble", "Backtrace: 0x42012345:0x3fcaaaa0 0x4201beef:0x3fcaaac0"); Nerve.listeners[0]("heard", "Backtrace: 0x42012345:0x3fcaaaa0")
logging.getLogger("web").error("the secret of the house"); logging.getLogger().removeHandler(c)
got, all_ = [(e["kind"], e["name"], e["good"]) for e in w.h.events(w.t - 1)][1:], str(w.h.ask("select * from event"))
check("tools, crashes and errors are noted, but no words of theirs", got == [("tool", "weather", 0), ("tool", "news", 1), ("crash", "0x42012345 0x4201beef", 0), ("error", "web", 0)] and "secret" not in all_ and "Paris" not in all_, got)
check("only this Mac's user may read the notebook", oct(w.h.path.stat().st_mode)[-3:] == "600")
shelf = w.folder / "shelf"; shelf.mkdir(); tool = shelf / "addr2line"; tool.write_text('#!/bin/sh\nshift 3; for a; do echo "$a: do_it() at /Users/x/homelab/tools/robot/build/boop-src/main/a.cc:7"; done\n'); tool.chmod(0o755)
w.h.pulse(dict(GOOD, at=w.t - 5, build="1 abc", up=9)); check("a crash without the debugging file: the addresses, and what is missing", has(health.where(w.h, shelf, tool), "program 1 abc", "0x42012345 0x4201beef", "abc.elf.gz is not there"), health.where(w.h, shelf, tool))
(shelf / "abc.elf.gz").write_bytes(gzip.compress(b"x")); check("and with it: the lines of the program", has(health.where(w.h, shelf, tool), "0x4201beef: do_it() at boop-src/main/a.cc:7"), health.where(w.h, shelf, tool))
class Broken:
    def note(self, *a): raise OSError("disk full"); calls = 1
c = health.Count(Broken()); logging.getLogger().addHandler(c); logging.getLogger("x").error("one"); logging.getLogger().removeHandler(c); check("a full disk neither stops the brain nor makes an error of an error", True)
w = World(); w.go(5); w.h.db.close(); w.h.path.write_bytes(b"rubbish" * 1000); [Path(str(w.h.path) + x).unlink(missing_ok=True) for x in ("-wal", "-shm")]; h = health.Health(w.folder, now=lambda: NOON)
check("a damaged notebook: a new one, the old one is kept, and the brakes are on", h.last() is None and trials.Trials(h).stopped() and (w.folder / "health.damaged").exists())

# ---------------------------------------------------------------- the page about his health (dashboard.py)
check("every number and every part has words for people", set(dashboard.PLAIN) == set(health.NUMBERS) and list(dashboard.AREAS) == list(dict.fromkeys(n.area for n in health.NUMBERS.values())), set(dashboard.PLAIN) ^ set(health.NUMBERS))
THEIRS = {"stackchan_display.cc", "audio_service.cc", "application.cc"}         # M5Stack's own files, not in our Git
ours = {p.rsplit("/", 1)[-1] for p in subprocess.run(["git", "ls-files"], cwd=Path(health.__file__).parent, capture_output=True, text=True).stdout.split("\n")}
lost = [f for n in health.NUMBERS.values() for f in re.findall(r"\w+\.(?:py|cpp|cc|md)\b", n.where) if f not in ours | THEIRS]
part = lambda *levels: [(a, l, {"good": 100, "bad": 0}.get(l), []) for a, l in zip("abcdef", levels)]
check("right after a start nobody says good: five of six parts are unknown", health.whole(part("unknown", "unknown", "unknown", "unknown", "unknown", "good")) == ("too early to say", None))
check("a bad part counts at once, and one unknown part does no harm", health.whole(part("bad", "unknown", "unknown", "unknown", "unknown", "good")) == ("bad", 0) and health.whole(part("unknown", "good", "good", "good", "good", "good")) == ("good", 100))
check("every file that a number sends somebody to exists", len(ours) > 100 and not lost, lost)
w = World(); d = dashboard.everything(w.trials); check("a Boop nobody has heard yet: it says so, and nothing is made up", d["title"] == "Nothing heard from Boop yet" and d["face"] == "silent" and d["last"] is None and d["points"] is None
      and all(a["level"] == "unknown" and a["points"] is None and not a["numbers"] and a["missing"] for a in d["areas"]) and d["curves"]["at"] == [] and all(x["values"] == [] for x in d["curves"]["lines"]), d)
w.go(120); d = dashboard.everything(w.trials); check("a healthy one feels great", (d["title"], d["face"], d["points"], d["why"]) == ("Boop feels great", "good", 100, "All that could be measured is good."), (d["title"], d["points"], d["why"]))
check("his last report is there", d["last"]["build"] == "1 aaa" and 0 <= d["now"] - d["last"]["at"] <= 60 and d["last"]["mode"] == "awake", d["last"])
w.on = False; w.go(30); d = dashboard.everything(w.trials); check("silent for half an hour: no smile", d["title"] == "Boop is silent" and d["face"] == "silent" and d["why"].startswith("No report for 30 minutes"), (d["title"], d["why"]))
w.on = True; w.go(60); d = dashboard.everything(w.trials, 3); at, wide = d["curves"]["at"], d["curves"]["width"]; jumps = [b - a for a, b in zip(at, at[1:]) if b - a > wide * 2.5]
check("the curves have a hole where he was silent", len(jumps) == 1 and 1700 < jumps[0] < 2100 and all(len(x["values"]) == len(at) == len(d["curves"]["mode"]) for x in d["curves"]["lines"]), jumps)
check("a curve shows what he measured", {x["name"]: x["values"][-1] for x in d["curves"]["lines"]}["free"] == round(GOOD["lowest"] / 1024, 1), [(x["name"], x["values"][-1:]) for x in d["curves"]["lines"]])
w = World(aaa=FEW); w.go(60); d = dashboard.everything(w.trials); a = {x["name"]: x for x in d["areas"]}
check("little memory: he needs care, and the page says which number", d["face"] == "bad" and d["points"] == 0 and d["why"].startswith("Weakest part: memory. Least free fast memory: 9 kB, good from 25 kB."), d["why"])
check("the parts always stand in the same order, the worst number first", [x["name"] for x in d["areas"]] == list(dashboard.AREAS) and a["memory"]["level"] == "bad" and a["memory"]["numbers"][0]["key"] == "least", [x["name"] for x in d["areas"]])
w = World(aaa={**FEW, "crash every": 90}, bbb={}, ccc={"worst": 400000}); w.go(200); w.program("bbb", "least"); w.go(90); d = dashboard.everything(w.trials)
kinds = [m["kind"] for m in d["marks"]]; check("crashes and changes are marked in the curves, each once", kinds == ["crash", "crash", "change"] and d["marks"][-1]["text"] == "New program, for: least free fast memory", d["marks"])
t = d["tried"][0]; check("what was tried, and that it helped", (t["kind"], t["state"], t["word"], t["verdict"]) == ("Boop's program", "kept", "Stays", "better") and "9 kB → 40 kB" in t["note"] and t["why"], t)
w.h.pulse(dict(w.h.last(), at=w.t + 3000, build="1 xyz")); check("a program put on by hand is marked, too", dashboard.everything(w.trials)["marks"][-1]["text"] == "New program, put on by hand", dashboard.everything(w.trials)["marks"][-1])
v = World(aaa=FEW, bbb={"worst": 400000, "lowest": 9000}); v.go(200); v.program("bbb", "least"); v.go(200); d = dashboard.everything(v.trials)
check("taken back: marked as that, and not as a change by hand", [m["kind"] for m in d["marks"]] == ["change", "back"] and d["tried"][0]["word"] == "Taken back" and v.build == "1 aaa", (d["marks"], v.build))
w.trials.stop("three changes failed"); d = dashboard.everything(w.trials); check("when the loop stands still, the page knows why", "three changes failed" in d["loop"]["stopped"]["why"] and d["loop"]["left"][0] == {"kind": "programs", "left": 2, "of": 3}, d["loop"])
w = World(); w.go(60); w.t += 20 * 86400; w.go(600); d = dashboard.everything(w.trials, 720); check("a month is never more than 241 points", 5 <= len(d["curves"]["at"]) <= 241 and len(json.dumps(d)) < 40000, len(d["curves"]["at"]))

# ---------------------------------------------------------------- inside the brain
async def inside():
    """The real loop, with everything around it pretended: does it ask on the brain's own thread, and send what the trials want?"""
    w = World(aaa=dict(lost=9)); w.t = time.time() - 3600; w.h.now = time.time; w.trials = trials.Trials(w.h); sent, here = [], threading.get_ident()
    for i in range(50): w.h.pulse(dict(GOOD, at=time.time() - 60 * (50 - i), build="1 aaa", up=60 * i, crashes=0, why="power", tuned=False, lost=9))
    w.trials.add("setting", "lost", "light=40,120", "inside the brain", "", w.trials.may("setting", "lost", "light=40,120"))
    class Page:
        line = object()
        def line_of_boop(self): return self.line
        def tune(self, m): sent.append((m, threading.get_ident() == here)); return True
    class Item:
        fd, state, wifi = 1, "idle", True
        def waiting(self): return []
    stop, nerve = asyncio.Event(), Item(); step = trials.keeper(w.trials, Page(), nerve, nerve, nerve, logging.getLogger("t")); task = asyncio.create_task(health.watch(w.h, stop, nerve, nerve, step, every=.05)); await asyncio.sleep(.4)
    nerve.wifi = False; await asyncio.sleep(.2); stop.set(); await task; names = [(e["kind"], e["name"].split(" ")[0]) for e in w.h.events(time.time() - 60)]
    check("the setting goes out from the brain's own thread, once", sent == [({"t": "tune", "light": [40, 120]}, True)] and w.trials.open()["state"] == "open", sent)
    check("the brain writes down its start, itself and a line that drops", names[0] == ("brain", "start") and ("brain", "size") in names and ("brain", "disk") in names and ("line", "off") in names and names[-1] == ("brain", "stop"), names)
asyncio.run(inside())

done()
