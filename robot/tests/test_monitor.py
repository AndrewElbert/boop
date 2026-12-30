"""Tests what the window about Boop says (monitor.py), with a pretend Boop and a fast clock: the two big words in every situation, and everything below them.
The sentences are the ones that a designer and a business person agreed on, word by word. Silent, no robot, no window. Run: .venv/bin/python tests/test_monitor.py"""
import datetime as dt
import re
import time
from pretend import brain, check, done
from pretend_boop import FEW, NOON, World, talk
import monitor
import trials

def told(w, hours=24): return [(e["kind"], e["text"]) for e in monitor.happened(w.trials, w.t - hours * 3600) if e["text"]]
def line(w): return [(e["line"], round((e["until"] - e["at"]) / 60)) for e in monitor.happened(w.trials, w.t - 86400) if e["line"]]
def old(made={}, **be):
    """His record began long ago. The same long day is played once and then copied."""
    key = repr(be.get("aaa"))
    if key not in made: made[key] = World(now=NOON - 90000, aaa=be.get("aaa", {})); made[key].go(1500, 60)
    first = made[key]; w = World(now=first.t, **be); first.h.db.backup(w.h.db); w.up, w.n = first.up, first.n
    return w
def at(t): return time.strftime("%I:%M %p", time.localtime(t)).lstrip("0")

# ---------------------------------------------------------------- what happened: one plain sentence each
w = old(); w.go(300, 60); check("a quiet day has nothing to tell", told(w) == [] and line(w) == [], told(w))
w = World(); w.go(60); check("the first day begins with his record", told(w) == [("dot", "His record began.")], told(w))
w = old(); w.on = False; w.go(12); w.on = True; w.go(30); check("he was silent for a while: with its length, and the line is up", told(w) == [("ring", "No word from him for 13 minutes.")] and line(w) == [("up", 12)], (told(w), line(w)))
w = old(); w.on = False; w.go(4); w.on = True; w.go(30); check("a few minutes are nobody's business", told(w) == [], told(w))
w = old(); w.on = False; w.go(12); check("he is silent right now", told(w) == [("ring", "No word from him.")] and line(w) == [("up", 11)], (told(w), line(w)))
w.h.note("boop", "off"); check("and the owner says that he is off: a gap in the line, no trouble", told(w) == [("dot", "Switched off by you.")] and [x[0] for x in line(w)] == ["gap"], (told(w), line(w)))
w.go(60); w.on, w.up, w.why = True, 30, "power"; w.go(9); check("when he is back it is over", told(w) == [("dot", "Switched off by you for 73 minutes.")] and [x[0] for x in line(w)] == ["gap"], (told(w), line(w)))
w = old(); w.on = False; w.go(2); w.on, w.up, w.why = True, 30, "power"; w.go(20); check("the plug fell out", told(w) == [("ring", "Started again after losing power.")] and line(w) == [], told(w))
w = old(); w.on = False; w.go(40); w.on, w.up, w.why = True, 30, "power"; w.go(20); check("somebody had him off for a while", told(w) == [("ring", "He was off for 41 minutes.")], told(w))
w = old(); w.t += 7 * 3600; w.up += 7 * 3600; w.start_brain("c0"); w.go(5); check("the brain was off", told(w) == [("ring", "His brain was off for 7 hours.")] and line(w)[0][0] == "up", (told(w), line(w)))
w = old(); w.t += 7200; w.up += 7200; w.go(5); check("nobody wrote anything and nobody started anew: this Mac has slept", told(w) == [("dot", "This Mac slept for 2 hours.")] and line(w)[0][0] == "gap", (told(w), line(w)))
w = old(); w.be["1 aaa"] = {"crash every": 90}; w.go(200, 60); n = [x for x in told(w) if x[0] == "crash"]; check("crashes are told one by one", len(n) > 1 and all(re.fullmatch(r"Crashed, back after \d+ (seconds|minutes?)\.", x[1]) for x in n), told(w))
w = old(); w.be["1 aaa"] = {"crash every": 15}; w.go(50, 60); check("three in an hour are one line", len(told(w)) == 1 and re.fullmatch(r"Crashed \d times in one hour\.", told(w)[0][1]) and line(w)[0][0] == "up", (told(w), line(w)))
w = old(aaa=FEW, bbb={"lowest": 38 * 1024}); w.program("bbb", "least"); w.go(80); check("a new version that stays", told(w) == [("new", "New version, for more free memory."), ("dot", "The new version stays.")], told(w))
check("our own restart is a gap, not a trouble", all(x[0] == "gap" for x in line(w)), line(w))
w = old(aaa=FEW, bbb={"lowest": 38 * 1024, "crash every": 4}); w.program("bbb", "least"); w.go(40); check("a new version that crashes goes back by itself", told(w)[0] == ("new", "New version, for more free memory.") and told(w)[-1] == ("undone", "The new version went back by itself."), told(w))
w = old(); w.h.note("cloud", "off", None, False); w.go(3); w.h.note("cloud", "on"); w.go(30); w.h.note("cloud", "off", None, False); w.go(20); w.h.note("cloud", "on"); w.go(9)
check("the voice cloud was gone: only when it lasted", told(w) == [("ring", "He couldn't talk for 20 minutes.")] and line(w) == [("up", 20)], (told(w), line(w)))
w = old(); w.play = {"battery": 18, "plugged": False}; w.go(20); check("the battery, once", told(w) == [("dot", "Battery low, 18% left.")] and line(w) == [], told(w))
w = World(now=NOON - 4 * 86400); w.go(60, 60); w.on = False; w.go(20); w.on = True; w.go(26 * 60, 600); check("what is over since yesterday is not told any more", told(w) == [] and [x[0] for x in told(w, 48)] == ["dot", "ring"], (told(w), told(w, 48)))

# ---------------------------------------------------------------- the two words: only what somebody would find who walks over to him
def says(w, **live): f = dict(monitor.note(w.trials, monitor.slow(w.trials)), line=0, cloud=0, here=w.t - 99999, what="here", busy="", last=None, now=w.t); return monitor.headline(f | live)
def two(w, **live): h = says(w, **live); return h["two"], h["act"], h["turn"], h["sign"], bool(h["call"]), (h["button"] or {}).get("press")
NOTHING, CALM = "Nothing for you to do.", ("Works fine", "Nothing for you to do.", False, "", False, None)

w = old(aaa=FEW)
check("9 kB of free memory: he works, so nobody is called. The number is in the small print only", two(w) == CALM and says(w)["why"].startswith("But his memory has been nearly full since "), says(w))
check("his line has just gone: his eyes say it at once, the words wait", two(w, line=w.t - 10) == CALM and says(w, line=w.t - 10)["eyes"] == "empty" and says(w, line=w.t - 10)["beside"] == ["No news", "since " + at(w.t - 10)], says(w, line=w.t - 10))
h = says(w, line=w.t - 40); check("gone for 40 seconds: just wait. Who has switched him off can say so before the alarm", two(w, line=w.t - 40) == ("Offline", "Just wait.", False, "Offline", False, "off") and h["why"] == "No word from him since %s.\nHe may come back by himself." % at(w.t - 40), h)
h = says(w, line=w.t - 360); check("gone for six minutes: now somebody has to look", two(w, line=w.t - 360) == ("Offline", "Go and look at him.", True, "Offline", True, "off") and h["why"] == "No word from him since %s.\nFace dark? Plug him in. Face lit? Switch him off and on." % at(w.t - 360)
      and h["call"] == {"title": "Offline", "text": "Go and look at him. No word from him since %s." % at(w.t - 360)}, h)
h = says(w, cloud=w.t - 3600); check("his cloud is gone: just wait, and nobody is called, not even after an hour", two(w, cloud=w.t - 3600) == ("Can't talk", "Just wait.", False, "Can't talk", False, None) and h["why"] == "His cloud has not answered since %s.\nHe talks again when it is back." % at(w.t - 3600), h)
check("one cause, one alarm: without his line nobody speaks about the cloud", two(w, line=w.t - 360, cloud=w.t - 360)[0] == "Offline")
t = w.t; w.on = False; w.go(6); w.h.note("boop", "off"); h = says(w, line=t)
check("the owner has switched him off: silence until he is back", two(w, line=t) == ("Switched off", NOTHING, False, "", False, None) and h["why"] == "You switched him off at %s." % at(w.t), h)
w.on = True; w.go(3); check("and then it is forgotten", monitor.off(w.h) == 0 and two(w, line=w.t - 360)[0] == "Offline")
w = old(); w.on = False; w.go(7); h = says(w, here=w.t - 400); check("his line is there, but he says nothing: only a word to him can tell", two(w, here=w.t - 400)[:4] == ("Unknown", "Say something to him.", False, "") and h["why"] == "He is connected, but silent since %s.\nNo answer? Switch him off and on." % at(w.t - 420), h)
h = says(w, here=w.t - 400, last={"name": "weather", "took": 1, "good": True, "at": w.t - 60}); check("but whoever talks is well", h["two"] == "Works fine" and h["why"] == "But his last numbers are from %s." % at(w.t - 420), h)
check("he has just come back: his first report is on its way", two(w, here=w.t - 30)[0] == "Works fine", two(w, here=w.t - 30))

w = World(aaa={"crash every": 15}); w.go(65); h = says(w); check("he crashes again and again", two(w) == ("Crashing", "Tell Claude: Boop keeps crashing.", True, "Crashing", True, "copy") and re.fullmatch(r"\d crashes in one hour, the last at .*\.\nThe button copies the facts for the Claude app\.", h["why"]), h)
w.be["1 aaa"] = {}; w.go(21); h = says(w); check("20 minutes after the last crash it is over", h["two"] == "Works fine" and re.match(r"But he crashed \d times, the last at ", h["why"]), h)
w = World(aaa={"crash every": 200}); w.go(230, 60); h = says(w); check("one crash calls nobody", h["two"] == "Works fine" and re.fullmatch(r"But he crashed at .*\.\nHe was back after \d+ (seconds|minutes?)\.", h["why"]), h)
w = World(); w.go(60); w.play = {"battery": 15, "plugged": False}; w.go(2); h = says(w); check("15% and no cable", two(w) == ("Low battery", "Plug him in.", True, "Low battery", True, None) and h["why"] == "15% left, and he is not on the cable.", h)
w.play = {"battery": 15, "plugged": True}; w.go(2); check("on the cable a low battery is nothing", two(w)[0] == "Works fine", two(w))

w = World(); w.go(50); check("all six parts are good, but not for an hour yet", two(w) == CALM and says(w)["why"].startswith("All six parts have been good since "), says(w))
w.go(65); h = says(w); check("one good hour: he smiles", two(w) == ("All good", NOTHING, False, "", False, None) and h["smile"] and h["why"] == "No crash today.", h)
w = old(); says(w); w.go(26 * 60, 600); h = says(w); check("and after some days it says so", h["two"] == "All good" and h["why"] == "No crash in 2 days.", h)
w.trials.stop("three failed"); h = says(w); check("three tries failed: the two words stay, but it is their call", two(w) == ("All good", "Your call, no rush.", False, "Your call", True, None) and h["why"] == "3 tries failed, so Claude has stopped.\nAsk Claude why, then say \"go on\". Or leave him as he is.", h)
check("his alarm comes first", two(w, line=w.t - 400)[:2] == ("Offline", "Go and look at him."), two(w, line=w.t - 400))
c = monitor.repairs(w.trials); check("the button stands at the bottom", c["title"] == "Claude has stopped. Your call" and c["button"] == {"press": "leave", "text": "Leave him as he is"} and c["lines"][0] == "3 tries failed, so nobody changes him now.", c)
w.h.note("boop", "leave"); c = monitor.repairs(w.trials); check("after a click there nobody asks again", two(w)[1] == NOTHING and c["title"] == "Claude has stopped" and c["lines"][0].startswith("You left him as he is on ") and not c["button"], c)

w = World(aaa={"worst": 700000}); w.go(60); w.play = {"touches": 3}; w.go(12); h = says(w); check("he stutters so much that everybody sees it: a word, but nothing to do", two(w) == ("Struggling", NOTHING, False, "Struggling", False, None) and h["why"] == "His face freezes for up to 0.7 seconds at a time.", h)
w.go(20); w.play = {}; w.be["1 aaa"] = {}; w.go(20); check("it is written down, with its length", ("ring", "He is struggling.") not in told(w) or says(w) and [x[1] for x in told(w)][-1].startswith("Struggled for "), told(w))
w = old(aaa=FEW, bbb={"lowest": 38 * 1024}); w.program("bbb", "least"); h = says(w, line=w.t - 40); check("we put a new version on him: no false alarm", h["two"] == "One moment" and h["why"] == "He is getting a new version." and not h["sign"], h)
w.go(80); check("and when that is long over, the same silence counts again", two(w, line=w.t - 360)[0] == "Offline", two(w, line=w.t - 360))

# ---------------------------------------------------------------- beside his eyes
w = old(); check("his eyes show what he does", [says(w, what=x)["eyes"] for x in ("here", "listening", "thinking", "speaking")] == ["open", "listening", "thinking", "speaking"])
did = {"name": "weather", "took": 2.1, "good": True, "at": w.t - 1700}; lost = dict(did, good=False)
for name, live, want in (("nobody yet", {}, ["Awake", "Nobody has talked to him yet"]), ("the last tool", {"last": did}, ["Awake", "Last: weather, " + at(did["at"])]), ("it failed", {"last": lost}, ["Awake", "Last: weather failed, " + at(did["at"])]),
                         ("yesterday", {"last": dict(did, at=w.t - 90000)}, ["Awake", "Last: weather, " + time.strftime("%b ", time.localtime(w.t - 90000)) + str(time.localtime(w.t - 90000).tm_mday)]),
                         ("he listens: how to stop him", {"what": "listening"}, ["Listening", "Stop: the button on his screen"]), ("he looks something up", {"what": "thinking", "busy": "trains"}, ["Thinking", "Looking up the trains"]),
                         ("he thinks", {"what": "thinking"}, ["Thinking", "Looking something up"]), ("he works on something", {"what": "thinking", "busy": "remind"}, ["Thinking", "Working on a reminder"]),
                         ("he answers", {"what": "speaking", "last": dict(did, at=w.t - 3)}, ["Talking", "Weather, found in 2 seconds"]), ("nothing was found", {"what": "speaking", "last": dict(lost, at=w.t - 3)}, ["Talking", "The weather did not answer"]),
                         ("it is done", {"what": "speaking", "last": dict(did, name="remind", at=w.t - 3)}, ["Talking", "A reminder, done"]), ("he just talks", {"what": "speaking", "last": did}, ["Talking", ""])):
    check("beside his eyes: " + name, says(w, **live)["beside"] == want, says(w, **live)["beside"])
w.h.note("tool", "sports", 3.2); check("after a restart of the brain the notebook knows whom he helped last", monitor.slow(w.trials)["did"] == {"name": "sports", "took": 3.2, "good": True, "at": round(w.t)}, monitor.slow(w.trials)["did"])
w.play = {"mode": "talk"}; w.go(3); w.play = {}; w.go(9); check("a talk in which he looked nothing up", says(w, last=did)["beside"] == ["Awake", "Last: a talk, " + at(w.t - 540)], says(w, last=did)["beside"])
w.play = {"dark": True, "mode": "asleep"}; w.go(30); check("asleep, since when", says(w)["beside"][0] == "Asleep" and re.match(r"since \d+:\d\d [AP]M$", says(w)["beside"][1]) and says(w)["eyes"] == "asleep", says(w)["beside"])
every = [says(World(), **x) for x in ({}, {"line": 1}, {"cloud": 1}, {"what": "speaking"})]; check("an empty notebook on the first minute breaks nothing", all(x["two"] for x in every), every)

# ---------------------------------------------------------------- his six parts
def part(w, name): return next(p for p in monitor.parts(w.trials) if p["name"] == name)
w = old(); check("six good parts, in words", [(p["title"], p["word"]) for p in monitor.parts(w.trials)][:5] == [("Steady", "no crash"), ("Connection", "strong"), ("Brain", "answers"), ("Memory", "enough room"), ("Smooth", "no stutter")], monitor.parts(w.trials))
check("nobody has touched him: nobody knows, and that does not count against him", part(w, "touch")["word"] == "unknown" and monitor.whole(monitor.slow(w.trials)))
w.be["1 aaa"] = {"wifi": -76}; w.go(30); p = part(w, "line"); check("weak Wi-Fi: only the owner can change that", p["word"] == "weak" and re.fullmatch(r"But his Wi-Fi has been weak since .*\.", p["but"]) and p["then"] == "If you like, move him closer to the router." and says(w)["why"] == p["but"] + "\n" + p["then"], p)
w.be["1 aaa"] = {}
for _ in range(3): w.go(4); w.h.note("line", "off", None, False); w.go(1); w.h.note("line", "on")
w.go(12); p = part(w, "line"); check("his line broke three times", p["word"] == "drops at times" and p["but"] == "But his connection dropped 3 times in the last hour." and not p["feel"], p)
for _ in range(4): w.go(2); w.h.note("line", "off", None, False); w.go(1); w.h.note("line", "on")
p = part(w, "line"); check("seven times is a struggle", p["feel"] == "His connection dropped 7 times in the last hour." and says(w)["two"] == "Struggling" and says(w)["why"] == p["feel"], p)
w.go(12); check("which is over ten minutes after the last one", says(w)["two"] == "Works fine", says(w))
w = old(); w.play = {"talk": talk(holes=1)}; w.go(20); w.play = {}; w.go(20); p = part(w, "line"); check("strong Wi-Fi, but a choppy voice: people hear that, so it says so", p["word"] == "voice breaks up" and p["level"] == "bad" and p["but"] == "But his voice broke off 20 times today."
      and p["then"] == "The last time was at %s." % at(w.t - 20 * 60) and says(w)["two"] == "Works fine", p)
w = old(); w.play = {"talk": talk()}; w.go(20); check("his voice is whole: no word about it", part(w, "line")["word"] == "strong", part(w, "line"))
w = old(); w.h.note("line", "off", None, False); w.h.note("brain", "stop"); w.go(1); check("when we restart the brain, that is no broken line", monitor.drops(w.h, w.t) == [], monitor.drops(w.h, w.t))
w = old(aaa=FEW, bbb={"lowest": 38 * 1024}, ccc=FEW); t = w.t; w.build = "1 bbb"; w.go(60); w.build = "1 ccc"; b = w.t; w.go(30); p = part(w, "memory"); check("a version in between was good: since then, not since yesterday", abs(p["since"] - b) < 200, (p, at(b)))
w = old(aaa=FEW, bbb=FEW); w.build = "1 bbb"; w.go(60); p = part(w, "memory"); check("it was no better before: then since that time", w.t - p["since"] > 20 * 3600, (p, at(p["since"])))

# ---------------------------------------------------------------- the lower half
w = World(aaa=FEW); w.go(90); w.on = False; w.go(20); w.on = True; w.play = {"touches": 2, "answer": 60000}; w.go(200, 60); w.h.note("tool", "weather", 2.0); w.h.note("tool", "news", 5.0, False); w.go(2)
s = monitor.story(w.trials); check("the day: since when, what happened, the line", s["title"] == "Since " + at(s["first"]) and [e["kind"] for e in s["events"]] == ["dot", "ring"] and [x[2] for x in s["line"]] == ["up"], (s["title"], s["events"], s["line"]))
check("chosen is the part in the small print", s["chosen"] == s["curve"]["name"] == "memory" and s["curve"]["value"] == 9 and s["curve"]["limit"] == 25, {k: v for k, v in s["curve"].items() if k != "points"})
for name in monitor.CURVES:
    c = monitor.story(w.trials, "day", name)["curve"]; check("the curve of " + name, c["points"] and len(c["points"]) <= monitor.POINTS + 1 and all(len(x) == 2 for x in c["points"]) and c["title"] and c["value"] is not None and c["wish"] and c["about"].startswith("since "), c)
check("a week when there is only an afternoon starts with the first report", monitor.story(w.trials, "week")["begin"] == s["begin"], (monitor.story(w.trials, "week")["begin"], s["begin"]))
w = World(now=NOON - 12 * 86400, aaa={"worst": 200000}); w.go(5 * 1440, 1440); w.be["1 aaa"] = {}; w.go(7 * 1440, 1440); s = monitor.story(w.trials, "week", "pictures")
check("a week next to the one before", s["title"] == "Last 24 hours" and s["days"] > 11 and s["curve"]["about"] == "Better than the week before" and len(s["curve"]["points"]) <= 97, s["curve"]["about"])
check("and like it, when nothing changed", monitor.story(w.trials, "week", "line")["curve"]["about"] == "Like the week before", monitor.story(w.trials, "week", "line")["curve"]["about"])

# ---------------------------------------------------------------- what Claude does
w = old(); check("nothing open", monitor.repairs(w.trials) == {"title": "No new version on trial", "lines": ["No change so far."], "button": None}, monitor.repairs(w.trials))
w.h.ask("insert into helper(at, ended, note) values(?,?,'')", w.t - 3600, w.t - 3000); check("he has been here: when he comes again", re.fullmatch(r"Claude checks on him (tomorrow )?at (10|6):20 [AP]M\.", monitor.repairs(w.trials)["lines"][0]), monitor.repairs(w.trials))
w = old(aaa=FEW, bbb={"lowest": 33 * 1024}); w.program("bbb", "least"); w.go(20); c = monitor.repairs(w.trials)
check("on trial", c["title"].startswith("New version on trial since ") and c["lines"][0] == "More free memory: 9 kB before, 33 now. 25 is enough." and re.fullmatch(r"Too early to say\. Answer by .* tomorrow at the latest\.", c["lines"][1]), c)
w.go(60); c = monitor.repairs(w.trials); check("kept", c["title"].startswith("New version kept at ") and c["lines"] == ["More free memory: 9 kB before, 33 now. 25 is enough.", "The test said: better. This version stays."], c)
w = old(aaa=FEW, bbb={"lowest": 38 * 1024, "crash every": 4}); w.program("bbb", "least"); w.go(40); c = monitor.repairs(w.trials)
check("taken back", c["title"].startswith("New version taken back at ") and c["lines"][0] == "The test said: crashed. The old version runs again." and c["lines"][1] == "Failed tries: 1 of 3.", c)
last = w.trials.table("state = 'undone'")[-1]; w.trials.change(last, note=last["note"] + "; " + trials.WRONG); c = monitor.repairs(w.trials)
check("the test was wrong: the words say it, the count stays", c["lines"][0] == "The test said: crashed, but the test was wrong." and c["lines"][1].endswith("Failed tries: 1 of 3.") and len(w.trials.failures(w.t - 86400)) == 1, c)

# ---------------------------------------------------------------- words
tools = brain([dt.datetime(2026, 12, 28, 17)]).tools; check("every tool has a name that a person would use", not set(tools) - set(monitor.TOOLS), set(tools) - set(monitor.TOOLS))
check("and nothing in the list is gone", not (set(monitor.TOOLS) | set(monitor.LOOKS)) - set(tools), (set(monitor.TOOLS) | set(monitor.LOOKS)) - set(tools))
check("times as people say them", [monitor.lasting(x) for x in (1, 45, 60, 100, 3600, 5000, 7200, 90000, 200000)] == ["1 second", "45 seconds", "1 minute", "2 minutes", "60 minutes", "83 minutes", "2 hours", "25 hours", "2 days"], [monitor.lasting(x) for x in (1, 45, 60, 100, 3600, 5000, 7200, 90000, 200000)])
check("the hours of Claude's visits are the ones in the guide", all("%d:%02d %s" % (h % 12 or 12, m, "AM" if h < 12 else "PM") in open(monitor.__file__.replace("monitor.py", "docs/health.md")).read() for h, m in monitor.COMES))
done()
