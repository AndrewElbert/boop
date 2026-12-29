"""monitor.py - what the window about Boop says that is always open on this Mac (app/monitor.html, app/monitor.swift).

A designer and a business person agreed on every word in it, and on one rule: A NUMBER NEVER MAKES THE HEADLINE. The two big words, the color, the word in the menu bar and a notification only
say what somebody would find who walks over to him, or that it is their turn. However bad a number is, it stays in the small print, which then begins with "But", and behind one button.

  headline(f)                      f: the facts of this second -> the two words, whose turn it is, the small print, a button, the color, when to call somebody. The first "no" from the top wins
  slow(trials)                     the facts that need the notebook. A few milliseconds, so three times a minute is fine
  story(trials, stretch, part)     the lower half: what happened, the line of the day, the six parts, the curve of one of them, what Claude is doing
  happened(trials, begin)          crashes, silences, new versions and what became of them, the oldest first
  note(trials, f)                  writes down when all six parts became good, and when he began to struggle: nothing else remembers that

Only numbers and names of parts are in the notebook, so nothing that somebody said can end up here.
"""
import statistics
import time

import health
from health import DAY, NUMBERS

HOUR = 3600
SHAKY, MISSING, LONG = 20, 150, 300                         # seconds: a "no" counts after SHAKY, a report is missing after MISSING, and after LONG the owner is called, and a trouble that is over is worth a line
SOON = 300                                                  # a restart that we make ourselves is no trouble for so long
OVER = 1200                                                 # "Crashing" ends so long after the last crash
COMES = ((10, 20), (18, 20))                                # when Claude looks after him every day: the same hours as in the schedule of the Claude app (docs/health.md)
TOOLS = {                                                   # each tool in "Last: ..."
    "hello": "hello", "remember": "a note", "recall": "his memory", "forget": "forgetting", "message": "a message", "remind": "a reminder", "reminders": "reminders", "lists": "your lists",
    "trains": "trains", "weather": "weather", "news": "news", "look_up": "a question", "sports": "scores", "calculate": "a sum", "speak_language": "a language", "music": "music", "sound": "a sound",
    "voice": "his voice", "beep": "Beep", "joke": "a joke", "fun": "something fun", "my_feelings": "his mood", "show": "a show", "house_check": "the house", "my_day": "your day", "logbook": "the logbook",
    "help_now": "first aid", "nearby": "places nearby", "events": "things to do", "to_phone": "your phone", "morning_quote": "words for today",
}
LOOKS = {                                                   # and "Looking up ...", for the ones that look something up
    "trains": "the trains", "weather": "the weather", "news": "the news", "look_up": "an answer", "sports": "the scores", "music": "the music", "my_day": "your day", "logbook": "the logbook",
    "nearby": "places nearby", "events": "things to do", "morning_quote": "the words for today", "help_now": "first aid", "recall": "his notes", "house_check": "the house", "beep": "Beep's opinion",
}


# ---------------------------------------------------------------- words
def clock(at):
    return time.strftime("%I:%M %p", time.localtime(at)).lstrip("0")


def date(at):
    return time.strftime("%b ", time.localtime(at)) + str(time.localtime(at).tm_mday)


def when(at, now):
    """What was: "4:58 PM" today, "Dec 27" on any earlier day."""
    return clock(at) if time.localtime(at)[:3] == time.localtime(now)[:3] else date(at)


def to_come(at, now):
    """What comes: "7:02 PM", "7:02 PM tomorrow", "7:02 PM on Dec 30"."""
    day = time.localtime(at)[:3]
    return clock(at) + ("" if day == time.localtime(now)[:3] else " tomorrow" if day == time.localtime(now + DAY)[:3] else " on " + date(at))


def lasting(seconds):
    """45 seconds, 13 minutes, 2 hours, 3 days: one number is enough. The smaller word stays until there are two of the bigger one, so 83 minutes never become "1 hour"."""
    for size, word in ((DAY, "day"), (HOUR, "hour"), (60, "minute"), (1, "second")):
        if seconds >= size * (2 if size > 60 else 1) or size == 1:
            n = round(seconds / size)
            return "%d %s%s" % (n, word, "" if n == 1 else "s")


def times(n):
    return {1: "once", 2: "twice"}.get(n, "%d times" % n)


def big(text):
    return text[:1].upper() + text[1:]


KINDS_OF = {"program": "New version", "setting": "New setting", "brain": "New brain version"}
GOALS = {"alive": "fewer crashes", "memory": "more free memory", "pictures": "a smoother face", "touch": "faster touches", "line": "a better connection", "brain": "fewer errors"}
SAID = {"alive": "crashed", "memory": "less free memory", "pictures": "slower", "touch": "slower", "line": "worse connection", "brain": "more errors"}


def goal(key):
    """What a change is for, in words that a person would use."""
    return GOALS[NUMBERS[key].area] if key in NUMBERS else "something new"


# ---------------------------------------------------------------- what happened
def happened(trials, begin):
    """[{at, until, kind, text, line}], the oldest first. kind is the sign in front of it: crash, undone, new, ring, dot. line: what the line of the day does meanwhile, "up" when he could not
    do his job, "gap" when nobody knows or we wanted it. A trouble that is over counts only when it took five minutes. A crash always counts."""
    h, now = trials.h, trials.now()
    pulses, events, out = h.pulses(begin - HOUR), h.events(begin - HOUR), []
    add = lambda at, kind, text, until=None, line="", what="": out.append({"at": round(at), "until": round(until or at), "kind": kind, "text": text, "line": line, "what": what})
    known = []                                              # the restarts that we made ourselves
    for t in trials.table("ended is null or ended > ?", begin - HOUR):
        what = KINDS_OF[t["kind"]]
        if t["kind"] == "program":
            known += [(t["at"] - 60, t["begun"] + 900)] + ([(t["ended"] - 900, t["ended"] + 900)] if t["ended"] else [])
        if t["state"] != "new":
            add(t["begun"], "new", "%s, for %s." % (what, goal(t["goal"])))
        if t["ended"] and t["state"] == "undone":
            add(t["ended"], "undone", "%s %s." % (what.replace("New", "The new"), "went back by itself" if t["verdict"] != "by hand" else "was taken back by hand"))
        elif t["ended"]:
            add(t["ended"], "dot", "%s stays." % what.replace("New", "The new"))
    offs = [e["at"] for e in events if e["kind"] == "boop" and e["name"] == "off"]
    falls = []
    for a, b in zip(pulses, pulses[1:] + [None]):
        a_end = a["at"] + 60
        if b is None:                                       # and since then?
            away = now - a["at"]
            if away > LONG:
                mine = [x for x in offs if x > a["at"]]
                add(*((mine[-1], "dot", "Switched off by you.", now, "gap", "off") if mine else (a_end, "ring", "No word from him.", now, "up", "away")))
            break
        away, new, why = b["at"] - a["at"], b.get("up", 0) < a.get("up", 0), b.get("why")
        ours, start = any(x < b["at"] and a["at"] < y for x, y in known), b["at"] - b.get("up", 0)
        if b.get("crashes", 0) > (a.get("crashes", 0) if a["build"] == b["build"] else 0) or new and why in ("crash", "stuck"):
            falls.append((start, b["at"], away))
        elif new and why in ("power", "button") and away <= LONG:                  # a new version starts him through the cable, so this was somebody else
            add(start, "ring", "Started again after losing power." if why == "power" else "Somebody switched him off and on.", b["at"])
        elif away > MISSING and ours:
            add(a_end, "", "", b["at"], "gap")
        elif away > LONG:
            inside = [e for e in events if a["at"] < e["at"] <= b["at"]]
            if [x for x in offs if a["at"] < x < b["at"]]:
                add(a_end, "dot", "Switched off by you for %s." % lasting(away), b["at"], "gap", "off")
            elif away > 900 and not any(e["kind"] == "brain" and e["value"] is not None and e["at"] < b["at"] - 90 for e in inside):
                if any(e["kind"] == "brain" and e["name"].startswith("start") for e in inside):
                    add(a_end, "ring", "His brain was off for %s." % lasting(away), b["at"], "up", "brain")
                else:                                       # the brain was there before and after, and did not count its own minutes: this Mac slept, and the brain with it
                    add(a_end, "dot", "This Mac slept for %s." % lasting(away), b["at"], "gap", "mac")
            else:
                add(a_end, "ring", "He was off for %s." % lasting(away) if new and why in ("power", "button") else "No word from him for %s." % lasting(away), b["at"], "up", "away")
        elif new and not ours and why not in ("restart", "crash", "stuck", "power", "button"):
            add(start, "ring", "Started again, reason unknown.", b["at"])
        if b.get("battery") is not None and b["battery"] < 20 and not b.get("plugged") and not (a.get("battery") is not None and a["battery"] < 20 and not a.get("plugged")):
            add(b["at"], "dot", "Battery low, %d%% left." % b["battery"])
    while falls:                                            # three within an hour are one line, not three
        n = max(1, sum(x[0] <= falls[0][0] + HOUR for x in falls))
        while n >= 3 and n < len(falls) and falls[n][0] - falls[n - 3 + 1][0] <= HOUR:
            n += 1
        some, falls = falls[:n if n >= 3 else 1], falls[n if n >= 3 else 1:]
        if len(some) > 2:
            span = some[-1][0] - some[0][0]
            add(some[0][0], "crash", "Crashed %d times in %s." % (len(some), "one hour" if span <= HOUR else lasting(span)), some[-1][1], "up", "crash")
        else:
            start, back, away = some[0]
            add(start, "crash", "Crashed, back after %s." % lasting(max(10, away - 60) if away > 90 else 20), back, "", "crash")
        out[-1]["n"] = len(some)
    gone = None
    for e in [e for e in events if e["kind"] == "cloud"] + [None]:
        if e is None and gone and now - gone > SHAKY:
            add(gone, "ring", "He can't talk.", now, "up", "cloud")
        elif e and not e["good"]:
            gone = gone or e["at"]
        elif e and gone:
            if e["at"] - gone >= LONG:
                add(gone, "ring", "He couldn't talk for %s." % lasting(e["at"] - gone), e["at"], "up", "cloud")
            gone = None
    bad = None
    for e in [e for e in events if e["kind"] == "boop" and e["name"] in ("struggles", "is fine")] + [None]:
        if e is None and bad:
            add(bad, "ring", "He is struggling.", now, "up", "rough")
        elif e and e["name"] == "struggles":
            bad = bad or e["at"]
        elif e and bad:
            if e["at"] - bad >= LONG:
                add(bad, "ring", "Struggled for %s." % lasting(e["at"] - bad), e["at"], "up", "rough")
            bad = None
    if s := trials.stopped():
        add(s["at"], "dot", "Claude stopped after 3 failed tries.")
    if pulses and not h.ask("select 1 from pulse where at < ? limit 1", pulses[0]["at"] - 1):
        add(pulses[0]["at"], "dot", "His record began.")
    return sorted((e for e in out if e["until"] >= begin - 1), key=lambda e: e["at"])


# ---------------------------------------------------------------- his six parts
RANK = {"bad": 0, "watch": 1, "good": 2, "unknown": 3}
KEYS = {a: tuple(k for k, n in NUMBERS.items() if n.area == a) for a in ("memory", "brain", "touch")}


def parts(trials, every=None, silent=False, values=None):
    """Steady, Connection, Brain, Memory, Smooth, Touch: how good, in a word; the small print that it deserves; and feel, when it is so bad that everybody notices it.
    The limits are the ones of health.py. The window adds none."""
    h, now, values, out = trials.h, trials.now(), values or trials.present(), []
    every = happened(trials, now - DAY) if every is None else every
    begin, hour = this_version(h), h.pulses(now - HOUR)
    later = visits(trials)

    def worst(keys):
        have = sorted(((RANK[health.level(k, values[k][0])[0]], health.level(k, values[k][0])[1], k) for k in keys if k in values))
        return (next(w for w, r in RANK.items() if r == have[0][0]), have[0][2]) if have else ("unknown", "")

    def put(name, title, level, words, but="", then=None, at=0, feel=""):             # words: for good, for "could be better", for bad
        word = "unknown" if level == "unknown" else words if isinstance(words, str) else words[2 - RANK[level]]
        out.append({"name": name, "title": title, "level": level, "word": word, "but": "" if level in ("good", "unknown") else but, "then": later if then is None else then, "since": round(at or begin), "feel": feel})

    # Steady: does he crash, or was he gone?
    falls, gone = [e for e in every if e["kind"] == "crash"], [e for e in every if e["what"] in ("away", "cloud") and e["until"] < now - 60]
    n, soon = sum(e["n"] for e in falls), health.crashes(hour)
    if soon >= 3 and now - falls[-1]["until"] < OVER:
        put("alive", "Steady", "bad", "%d in one hour" % soon)
    elif n:
        put("alive", "Steady", "watch", "%d crash%s" % (n, "" if n == 1 else "es"), "But he crashed at %s." % clock(falls[-1]["at"]) if n == 1 else "But he crashed %d times, the last at %s." % (n, clock(falls[-1]["until"])),
            "He was%s" % falls[-1]["text"].split(",")[-1] if n == 1 else None, falls[-1]["at"])
    elif gone:
        e = gone[-1]
        put("alive", "Steady", "watch", "gone %s" % times(len(gone)), "But he %s for %s." % ("couldn't talk" if e["what"] == "cloud" else "was gone", lasting(e["until"] - e["at"])), "He has been back since %s." % clock(e["until"]), e["until"])
    else:
        put("alive", "Steady", "good" if hour else "unknown", "no crash")

    # Connection: how well does he hear the router now, and does his line hold?
    some = [p["wifi"] for p in hour if p.get("wifi", 0) < 0][-10:]
    wifi, limit = statistics.median(some) if some else 0, NUMBERS["wifi"]
    broke = drops(h, now)                                   # the notebook knows only limits for a whole day, so for one hour they stand here: from 2, from 4, and 6 are a struggle
    lines, feel = "bad" if len(broke) >= 4 else "watch" if len(broke) >= 2 else "good", ""
    if len(broke) >= 6 and now - broke[-1] < 600:
        feel = "His connection dropped %d times in the last hour." % len(broke)
    if not some:
        put("line", "Connection", "unknown", "")
    elif RANK[lines] < RANK[health.level("wifi", wifi)[0]]:
        far = statistics.median([p["wifi"] for p in hour if p.get("wifi", 0) < 0 and broke[0] - 120 < p["at"] < broke[-1] + 120] or [wifi])       # when it is strong again, moving him would not help
        put("line", "Connection", lines, ("", "drops at times", "drops a lot"), "But his connection dropped %d times in the last hour." % len(broke),
            "The last time was at %s, his Wi-Fi was weak then." % clock(broke[-1]) if far < limit.good else None, broke[0], feel)
    else:
        at = now
        for p in reversed(h.pulses(now - DAY)):
            if p.get("wifi", 0) >= limit.good:
                break
            at = p["at"] - 60
        put("line", "Connection", health.level("wifi", wifi)[0], strength(wifi), "But his Wi-Fi has been %s since %s." % (strength(wifi), when(at, now)), "If you like, move him closer to the router.", at, feel)

    # Brain: do his lookups work, and is the program on this Mac well?
    calls = [e["good"] for e in h.events(now - DAY, None, "tool")][-10:]
    lost, (lev, key) = calls.count(False), worst(KEYS["brain"])
    but = {"slow": "But his lookups have been slow since %s." % when(trials.stretch("brain")["begin"], now), "disk": "But this Mac is running out of room.", "errors": "But his brain made some errors today."}.get(key) or (
        "But %d of his last %d lookups failed." % (lost, len(calls)) if key == "faults" and lost else "But some of his lookups failed today." if key == "faults" else "But his brain on this Mac is slow today.")
    recent = [e["good"] for e in h.events(now - HOUR, None, "tool")][-10:]
    put("brain", "Brain", lev, ("answers", "some errors" if key in ("faults", "errors") else "a bit slow", "many errors" if key in ("faults", "errors") else "very slow"), but,
        feel="%d of his last %d lookups failed." % (recent.count(False), len(recent)) if len(recent) > 3 and recent.count(False) * 2 >= len(recent) else "")

    lev, _ = worst(KEYS["memory"])
    at = begin if lev in ("good", "unknown") else since(trials, KEYS["memory"])
    put("memory", "Memory", lev, ("enough room", "getting tight", "nearly full"), "But his memory has been %s since %s." % ("tight" if lev == "watch" else "nearly full", when(at, now)), at=at)

    # Smooth and Touch: what one sees and feels. The other numbers of health.py about pictures are for whoever repairs them
    fresh = [p for p in hour if p["at"] > now - 600 and health.mode(p) != "asleep" and p.get("up", 0) > health.CALM]
    slow_ = [p.get("worst", 0) / 1e6 for p in fresh if p.get("worst", 0) / 1000 >= NUMBERS["worst"].bad]
    lev, _ = worst(("worst",))
    at = begin if lev in ("good", "unknown") else since(trials, ("worst",))
    put("pictures", "Smooth", lev, ("no stutter", "stutters a little", "stutters a lot"), "But his face has stuttered %s since %s." % ("a little" if lev == "watch" else "a lot", when(at, now)), at=at,
        feel="His face freezes for up to %.1f seconds at a time." % max(slow_) if len(fresh) > 4 and len(slow_) * 2 > len(fresh) else "")
    waits = [p for p in fresh if p.get("touches")]
    late = [p for p in waits if p.get("answer", 0) / 1000 >= NUMBERS["touch"].bad]
    lev = worst(KEYS["touch"])[0] if "touch" in values else "unknown"        # nobody has touched him ten times yet: nobody knows
    at = begin if lev in ("good", "unknown") else since(trials, KEYS["touch"])
    put("touch", "Touch", lev, ("quick", "a bit slow", "very slow"), "But touches have been %s since %s." % ("a bit slow" if lev == "watch" else "very slow", when(at, now)), at=at,
        feel="He takes up to %.1f seconds to answer a touch." % (max(p.get("slowest", 0) or p["answer"] for p in late) / 1e6) if len(late) > 2 and len(late) * 2 > len(waits) else "")
    if silent:
        out = [dict(p, level="unknown", word="unknown", but="", feel="") for p in out]
    return out


def this_version(h):
    """Since when the program runs that he has now."""
    last = h.last()
    if not last:
        return h.now()
    other = h.ask("select max(at) from pulse where build != ?", last["build"])[0][0] or 0
    begin = h.ask("select min(at) from pulse where at > ?", other)[0][0]
    return begin - min(90, h.pulses(begin, begin + .001)[0].get("up", 0))


def since(trials, keys):
    """Since when one of these numbers has not been good. A version that ran in between and was good in it ends the search, so "since 3:11 PM" is never said about a bad hour that was over."""
    h, now = trials.h, trials.now()
    begin, end, build = this_version(h), None, None
    for _ in range(8):                                      # one version after the other, back in time
        row = h.ask("select at, build from pulse where at < ? order by at desc limit 1", begin)
        if not row or now - row[0][0] > 7 * DAY:
            break
        end, build = row[0][0] + 1, row[0][1]
        other = h.ask("select max(at) from pulse where at < ? and build != ?", end, build)[0][0] or 0
        first = max(h.ask("select min(at) from pulse where at > ?", other)[0][0], now - 7 * DAY)
        was = h.measure(max(first, end - DAY), end)
        if end - first > 600 and not any(k in was and health.level(k, was[k][0])[0] in ("watch", "bad") for k in keys):
            break
        begin = first
    return begin


def drops(h, now):
    """When his line broke in the last hour. When this brain stops, it hangs up by itself: that is not his fault."""
    events = h.events(now - HOUR)
    stops = [e["at"] for e in events if e["kind"] == "brain" and e["name"] == "stop"]
    return [e["at"] for e in events if e["kind"] == "line" and not e["good"] and not any(abs(e["at"] - s) < 10 for s in stops)]


def strength(dbm):
    """How well he hears the router. Good and bad are the limits of health.py."""
    return "strong" if dbm >= -55 else "medium" if dbm >= NUMBERS["wifi"].good else "weak" if dbm > NUMBERS["wifi"].bad else "very weak"


def named(six):
    """The part that the small print speaks about: the one that everybody notices, else the connection when it is not good, because only the owner can change that, else the worst."""
    bad = [p for p in six if p["level"] in ("bad", "watch")]
    return next((p for p in six if p["feel"]), None) or next((p for p in bad if p["name"] == "line"), None) or (min(bad, key=lambda p: RANK[p["level"]]) if bad else None)


# ---------------------------------------------------------------- the facts from the notebook
def slow(trials):
    """What the headline has to know from the notebook."""
    h, now = trials.h, trials.now()
    hour, last, t = h.pulses(now - HOUR), h.last() or {}, trials.open()
    every = happened(trials, now - DAY)
    six = parts(trials, every, not last or now - last["at"] > health.QUIET)
    mode, since = "", 0
    for p in reversed(h.pulses(now - DAY)):
        if mode and health.mode(p) != mode:
            break
        mode, since = health.mode(p), p["at"] - 60
    ended = trials.table("kind = 'program' and ended > ?", now - SOON)
    soon = "He is getting a new version." if t and t["state"] == "new" and t["kind"] == "program" and now - t["at"] < SOON or t and t["kind"] == "program" and now - t["begun"] < SOON / 2 else \
           "He is getting his old version back." if t and t["state"] == "back" and t["kind"] == "program" and now - t["tried"] < SOON or ended and ended[-1]["state"] == "undone" else ""
    stop, falls = trials.stopped(), [e for e in every if e["kind"] == "crash"]
    first = h.ask("select min(at) from pulse")[0][0] or now
    fell = h.events(now - 30 * DAY, None, "crash")          # the days before today: his program tells where it fell
    good = [e for e in h.events(now - 30 * DAY, None, "boop") if e["name"] in ("all good", "not all good")]
    did = h.ask("select name, value, good, at from event where kind = 'tool' order by at desc, rowid desc limit 1")
    fallen = falls[-1]["until"] if falls else 0
    return {"six": six, "crashes": health.crashes(hour) if now - fallen < OVER and fallen >= this_version(h) else 0, "crashed": fallen, "battery": last.get("battery"), "plugged": last.get("plugged", True), "mode": mode, "since": since,
            "heard": last.get("at", 0), "soon": soon, "stopped": bool(stop) and said(h, "leave") < stop["at"], "off": off(h), "feel": next((p["feel"] for p in six if p["feel"]), ""),
            "good": good[-1]["at"] if good and good[-1]["name"] == "all good" else 0, "calm": max([first] + [e["at"] for e in fell] + [e["until"] for e in falls]),
            "did": {"name": did[0][0], "took": round(did[0][1] or 0, 1), "good": bool(did[0][2]), "at": round(did[0][3])} if did else None, "talked": h.ask("select max(at) from pulse where mode = 'talk'")[0][0] or 0}


def whole(f):
    """Are all six parts good? What nobody could measure yet (nobody has touched him) does not count against him."""
    return sum(p["level"] == "good" for p in f["six"]) > 3 and not any(p["level"] in ("bad", "watch") for p in f["six"])


def note(trials, f):
    """Writes into the notebook when all six parts became good, and when he began to struggle. Gives back the facts with it."""
    if f["six"][0]["level"] == "unknown":
        return f
    if whole(f) != bool(f["good"]):
        trials.h.note("boop", "all good" if whole(f) else "not all good")
        f = dict(f, good=trials.now() if whole(f) else 0)
    was = [e["name"] for e in trials.h.events(trials.now() - 30 * DAY, None, "boop") if e["name"] in ("struggles", "is fine")]
    if bool(f["feel"]) != (was[-1:] == ["struggles"]):
        trials.h.note("boop", "struggles" if f["feel"] else "is fine")
    return f


def said(h, word):
    """When the owner has clicked a button in the window for the last time."""
    return max([e["at"] for e in h.events(h.now() - 30 * DAY, None, "boop") if e["name"] == word] or [0])


def off(h):
    """Since when he is switched off, if the owner has said so. It ends with his next report."""
    at, last = said(h, "off"), h.last()
    return at if at and (not last or last["at"] < at) else 0


# ---------------------------------------------------------------- the two words
def headline(f):
    """f: what slow() says, and of this second: now, line and cloud (0: there, or since when it is gone), here (since when his line is there), what (he does), busy, last (the last tool).
    The first "no" from the top wins: one cause, one alarm, and the one closest to this Mac comes first. What only the page can know ("Brain off", this Mac without Wi-Fi) stands in the page."""
    now, line, cloud = f["now"], f["line"], f["cloud"]
    gone, mute = now - line if line else 0, now - cloud if cloud else 0

    def say(two, act="Nothing for you to do.", why="", turn=False, sign="", button=None, call=False, smile=False, news=True):
        return {"two": two, "act": act, "why": why, "turn": turn, "sign": sign, "button": button, "call": {"title": sign, "text": (act + " " + why.split("\n")[0]).strip()} if call else None, "smile": smile,
                "eyes": eyes(f) if news else "empty", "beside": beside(f) if news else ["No news", "since %s" % when(line or f["heard"] or now, now)]}
    if gone > SHAKY and f["off"]:
        return say("Switched off", why="You switched him off at %s." % clock(f["off"]) if when(f["off"], now) == clock(f["off"]) else "You switched him off on %s." % date(f["off"]), news=False)
    if gone > 2 and f["soon"]:
        return say("One moment", why=f["soon"], news=False)
    if gone > LONG:
        return say("Offline", "Go and look at him.", "No word from him since %s.\nFace dark? Plug him in. Face lit? Switch him off and on." % when(line, now), True, "Offline", {"press": "off", "text": "I switched him off"}, True, news=False)
    if gone > SHAKY:
        return say("Offline", "Just wait.", "No word from him since %s.\nHe may come back by himself." % when(line, now), sign="Offline", button={"press": "off", "text": "I switched him off"}, news=False)
    talk = f["last"]["at"] if f["last"] else 0              # who talks is well, even when his numbers are missing
    if not line and f["heard"] and now - max(f["heard"], f["here"], talk) > LONG:
        return say("Unknown", "Say something to him.", "He is connected, but silent since %s.\nNo answer? Switch him off and on." % when(f["heard"], now), news=False)
    if f["crashes"] >= 3:
        return say("Crashing", "Tell Claude: Boop keeps crashing.", "%d crashes in one hour, the last at %s.\nThe button copies the facts for the Claude app." % (f["crashes"], clock(f["crashed"] or now)), True, "Crashing",
                   {"press": "copy", "text": "Copy for Claude"}, True)
    if (f["battery"] if f["battery"] is not None else 100) < 20 and not f["plugged"]:
        return say("Low battery", "Plug him in.", "%d%% left, and he is not on the cable." % f["battery"], True, "Low battery", call=True)
    if mute > SHAKY:
        return say("Can't talk", "Just wait.", "His cloud has not answered since %s.\nHe talks again when it is back." % when(cloud, now), sign="Can't talk")
    if f["feel"]:
        out = say("Struggling", why=f["feel"], sign="Struggling")
    elif f["good"] and now - f["good"] >= HOUR:
        out = say("All good", why="No crash in %s." % lasting(now - f["calm"]) if now - f["calm"] > 2 * DAY else "No crash today.", smile=True)
    else:
        p = named(f["six"])
        out = say("Works fine", why="But his last numbers are from %s." % clock(f["heard"]) if f["heard"] and now - max(f["heard"], f["here"]) > LONG else
                  "\n".join(x for x in (p["but"], p["then"]) if x) if p else "All six parts have been good since %s." % clock(f["good"]) if f["good"] else "")
    if f["stopped"]:                                        # he works, and still somebody has to decide: the two words stay
        out.update(act="Your call, no rush.", why="3 tries failed, so Claude has stopped.\nAsk Claude why, then say \"go on\". Or leave him as he is.", sign="Your call",
                   call={"title": "Your call", "text": "No rush. 3 tries failed, so Claude has stopped."})
    return out


def eyes(f):
    """What the window and the menu bar draw. The shape says it, never a color."""
    if f["line"]:
        return "empty"
    return f["what"] if f["what"] in ("listening", "thinking", "speaking") else "asleep" if f["mode"] == "asleep" else "open"


def beside(f):
    """Two short lines next to his eyes: what he does."""
    now, last, looks = f["now"], f["last"], f["busy"]
    if f["line"]:
        return ["No news", "since %s" % when(f["line"], now)]
    name = TOOLS.get(last["name"], last["name"].replace("_", " ")) if last else ""
    before = "Last: a talk, %s" % when(f["talked"], now) if f["talked"] > (last["at"] if last else 0) + 120 else "Last: %s%s, %s" % (name, "" if last["good"] else " failed", when(last["at"], now)) if last else "Nobody has talked to him yet"
    if f["what"] == "listening":
        return ["Listening", "Stop: the button on his screen"]
    if f["what"] == "thinking" or looks:
        return ["Thinking", "Looking up " + LOOKS[looks] if looks in LOOKS else "Looking something up" if looks == "" or looks not in TOOLS else "Working on " + TOOLS[looks]]
    if f["what"] == "speaking":
        return ["Talking", "" if not last or now - last["at"] > 120 else "%s did not answer" % big(LOOKS.get(last["name"], name)) if not last["good"] else
                "%s, found in %s" % (big(name), lasting(max(1, last["took"]))) if last["name"] in LOOKS else "%s, done" % big(name)]
    if f["mode"] == "asleep":
        return ["Asleep", "since %s" % when(f["since"], now)]
    return ["Awake", before]


# ---------------------------------------------------------------- the lower half
CURVES = {                                                  # of each part: its name, how one piece of the time is counted, the unit, how it is drawn, the scale (always the same, so a height always means the same), what is good
    "alive": ("Hours since he last started", "max(json_extract(data, '$.up')) / 3600.0", "hours", "line", None, "longer is better"),
    "line": ("Strength of his Wi-Fi", "avg(json_extract(data, '$.wifi'))", "wifi", "line", (-90, -40), "medium or better is good"),
    "brain": ("Failed lookups per hour", None, "", "bars", (0, 10), "0 is good"),
    "memory": ("Lowest free memory", "min(json_extract(data, '$.lowest')) / 1024.0", "kB", "line", (0, 60), "25 kB or more is good"),
    "pictures": ("Slowest picture each minute", "avg(case when json_extract(data, '$.up') > 100 and coalesce(json_extract(data, '$.mode'), '') != 'asleep' then json_extract(data, '$.worst') end) / 1000000.0",
                 "seconds", "line", (0, .3), "up to 0.1 seconds is good"),
    "touch": ("How long a touch waits", "sum(json_extract(data, '$.answer') * json_extract(data, '$.touches')) / 1000000.0 / nullif(sum(json_extract(data, '$.touches')), 0)", "seconds", "dots", (0, .3),
              "up to 0.1 seconds is good"),
}
LIMIT = {"line": NUMBERS["wifi"].good, "memory": NUMBERS["least"].good, "pictures": NUMBERS["worst"].good / 1000, "touch": NUMBERS["touch"].good / 1000}
POINTS = 96


def curve(trials, name, begin, now, begun, have):
    """One part over the whole time, as at most 96 points. What it is now stands beside it in words."""
    h, (title, count, unit, how, scale, wish) = trials.h, CURVES[name]
    width = max(60, (now - begin) / POINTS)

    def points(a, b):
        if count:
            return [(slot, v) for slot, v in h.ask("select cast((at - ?) / ? as integer) as slot, %s from pulse where at >= ? and at < ? group by slot order by slot" % count, a, width, a, b) if v is not None]
        calls = {}
        for e in h.events(a, b, "tool"):
            calls.setdefault(int((e["at"] - a) / HOUR), []).append(e["good"])
        return [(slot, some.count(False)) for slot, some in sorted(calls.items())]
    mine, about = points(begin, now + 1), "since %s" % when(begun, now)
    if now - begin > 2 * DAY and name != "alive" and mine:                          # a week, a month: better than the one before?
        old = points(begin - (now - begin), begin)
        if len(old) * 2 > len(mine):
            a, b = statistics.mean(v for _, v in old), statistics.mean(v for _, v in mine)
            same = abs(b - a) <= .15 * max(abs(a), abs(b), 1e-9) if name != "line" else abs(b - a) < 4
            about = "%s the %s before" % ("Like" if same else "Better than" if (b > a) == (name in ("line", "memory")) else "Worse than", "week" if now - begin < 10 * DAY else "month")
    step = HOUR if name == "brain" else width
    if name in ("memory", "pictures", "touch"):             # the number that the word above comes from, not the last little point
        key, less = {"memory": ("least", 1), "pictures": ("worst", 1000), "touch": ("touch", 1000)}[name]
        value = have[key][0] / less if key in have else None
    elif name == "line":
        some = [p["wifi"] for p in h.pulses(now - HOUR) if p.get("wifi", 0) < 0][-10:]
        value = statistics.median(some) if some else None
    elif name == "brain":
        value = sum(not e["good"] for e in h.events(now - HOUR, None, "tool"))
    else:
        value = mine[-1][1] if mine else None
    return {"name": name, "title": title, "about": about, "unit": unit, "how": how, "scale": scale, "wish": wish, "limit": LIMIT.get(name), "more": name in ("line", "memory"), "value": None if value is None else round(value, 3), "width": round(step, 1),
            "points": [[round(begin + (slot + .5) * step), round(v, 3)] for slot, v in mine]}


# ---------------------------------------------------------------- what Claude is doing
def visits(trials):
    """When Claude looks after him the next time. Only a promise when it was kept lately."""
    now, last = trials.now(), trials.h.ask("select max(at) from helper")[0][0]
    if not last or now - last > 1.5 * DAY:
        return ""
    day = time.localtime(now)
    at = min(t for d in (0, 1) for t in (time.mktime((day.tm_year, day.tm_mon, day.tm_mday + d, hour, minute, 0, 0, 0, -1)) for hour, minute in COMES) if t > now)
    return "Claude checks on him %sat %s." % ("" if time.localtime(at)[:3] == day[:3] else "tomorrow ", clock(at))


def next_try(trials):
    """From when on the brakes allow another program."""
    from trials import KINDS, PUT
    now, k = trials.now(), KINDS["program"]
    mine = trials.table("kind = 'program' and at > ?", now - DAY)
    at = max([now] + [t["ended"] + k.pause for t in trials.table("kind = 'program' and ended > ?", now - k.pause)] + ([mine[-k.a_day]["at"] + DAY] if len(mine) >= k.a_day else []))
    day = time.localtime(at)
    if not PUT[0] <= day.tm_hour < PUT[1]:
        at = time.mktime((day.tm_year, day.tm_mon, day.tm_mday + (day.tm_hour >= PUT[1]), PUT[0], 0, 0, 0, 0, -1))
    return at


def numbers(trials, t, values=None):
    """More free memory: 9 kB before, 33 now. 25 is enough."""
    n, old = NUMBERS.get(t["goal"]), t["before"].get("numbers", {}).get(t["goal"])
    if not n or not old:
        return "It brings %s." % goal(t["goal"])
    short, new = lambda v: ("%.0f" if abs(v) >= 10 else "%.1f") % v, (values or trials.present()).get(t["goal"])
    short_ = lambda v: short(v).replace(".0", "")
    first = "%s: %s%s before, " % (big(goal(t["goal"])), short_(old[0]), "%" if n.unit == "%" else " " + n.unit if n.unit else "")
    return first + ("now not known yet." if not new else "%s now. %s is enough." % (short_(new[0]), short_(n.good)))


def repairs(trials):
    """The last block: the version on trial, or what became of the last one."""
    from trials import IN_ALL, KINDS, WRONG
    h, now, t = trials.h, trials.now(), trials.open()
    names = KINDS_OF
    last = (trials.table("ended is not null") or [None])[-1]
    change = "Last change: %s, %s." % ("kept" if last["state"] == "kept" else "taken back", date(last["ended"])) if last else "No change so far."
    block = lambda title, one, two, button=None: {"title": title, "lines": [x for x in (one, two) if x], "button": button}
    wrong = [t for t in trials.failures(now - 7 * DAY) if WRONG in t["note"]]
    if s := trials.stopped():
        left = said(h, "leave")
        if left >= s["at"]:
            return block("Claude has stopped", "You left him as he is on %s. To go on, tell Claude." % date(left), change)
        return block("Claude has stopped. Your call", "3 tries failed%s, so nobody changes him now." % (", one because the test was wrong" if wrong else ""), "Ask Claude why, then say \"go on\". Or leave him as he is.", {"press": "leave", "text": "Leave him as he is"})
    if t and t["state"] == "new":
        return block("%s is on its way" % names[t["kind"]], "It brings %s." % goal(t["goal"]), "He starts again once. That takes about two minutes.")
    if t and t["state"] == "back":
        return block("The new version has to go", "The test said: %s." % reason(t), "The old version comes back when nobody needs him.")
    if t:
        k = KINDS[t["kind"]]
        return block("%s on trial since %s" % (names[t["kind"]], when(t["begun"], now)), numbers(trials, t), "Too early to say. Answer by %s at the latest." % to_come(t["begun"] + (2 * k.least + 900 if t["goal"] == "new" else k.most), now))
    lost = len(trials.failures(now - DAY))
    if last and last["state"] == "undone" and now - last["ended"] < DAY:
        return block("%s taken back at %s" % (names[last["kind"]], clock(last["ended"])), "Somebody took it back by hand." if last["verdict"] == "by hand" else "The test said: %s%s" % (reason(last), ", but the test was wrong." if WRONG in last["note"] else ". The old version runs again."),
                     "Next version after %s. Failed tries: %d of %d." % (to_come(next_try(trials), now), lost, IN_ALL) if next_try(trials) > now else "Failed tries: %d of %d." % (lost, IN_ALL))
    if last and last["state"] == "kept" and now - last["ended"] < DAY:
        return block("%s kept at %s" % (names[last["kind"]], clock(last["ended"])), numbers(trials, last), "The test said: %s. This version stays." % ("better" if last["verdict"] == "better" else "nothing got worse"))
    return block("No new version on trial", visits(trials), change)


def reason(t):
    """Why a change went back, in one or two words. The numbers stand in "All numbers"."""
    if t["verdict"] == "worse":
        got = [n for n in NUMBERS.values() if n.words + ":" in t["note"] and n.words != getattr(NUMBERS.get(t["goal"]), "words", "")]
        return SAID[got[0].area] if got else "worse"
    return {"silent": "he went silent", "no better": "no better", "not proven": "no difference", "broken": "it did not start"}.get(t["verdict"], t["verdict"] or "worse")


def story(trials, stretch="day", part=None):
    """Everything below the two words: since when, what happened, the line of the day, the six parts, the curve of one of them, what Claude does."""
    h, now = trials.h, trials.now()
    first, last = h.ask("select min(at) from pulse")[0][0] or now, h.last()
    begin = max(first, now - {"week": 7, "month": 30}.get(stretch, 1) * DAY)
    every, values = happened(trials, max(first, now - DAY)), trials.present()
    six = parts(trials, every, not last or now - last["at"] > health.QUIET, values)
    stretch, chosen = stretch if stretch in ("week", "month") else "day", part if isinstance(part, str) and part in CURVES else (named(six) or six[0])["name"]
    line = [[max(round(begin), e["at"]), e["until"], e["line"]] for e in every if e["line"]]
    return {"type": "story", "stretch": stretch, "first": round(first), "begin": round(begin), "now": round(now), "title": "Since %s" % when(first, now) if now - first < DAY else "Last 24 hours", "days": round((now - first) / DAY, 2),
            "line": line, "events": [{k: e[k] for k in ("at", "kind", "text")} for e in every if e["text"]][-60:], "parts": [{k: p[k] for k in ("name", "title", "level", "word")} for p in six], "chosen": chosen,
            "curve": curve(trials, chosen, begin, now, next(p["since"] for p in six if p["name"] == chosen), values), "claude": repairs(trials)}
