"""dashboard.py - everything that the page about Boop's health shows (app/health.html), in one message and in plain words. remote.py sends it to the page that asks.

  everything(trials, hours)        how he is now, part by part; the curves of the last hours; what was tried, and what became of it
"""
import health
from health import DAY, NUMBERS, amount
from trials import IN_ALL, KINDS, VISIT

SLOTS = 240                                                 # so many points has a curve at most
AREAS = {                                                   # like on a watch for people: what it is called there, and what it means
    "alive": ("Steady", "Does he crash, or go silent?"),
    "memory": ("Memory", "Is there room left to work in?"),
    "pictures": ("Smoothness", "Do his pictures flow?"),
    "touch": ("Reflexes", "How fast does he answer a finger?"),
    "line": ("Connection", "Wi-Fi at home, and the cloud he talks through."),
    "brain": ("Brain on the Mac", "The part that thinks and looks things up."),
}
PLAIN = {                                                   # what each number means for somebody who never saw the program
    "crashes": "So often his program fell over and started again.",
    "silence": "Part of the time in which he should have reported, but did not.",
    "least": "The least fast memory that was free since he started. Long talks and big pictures need it.",
    "block": "The largest piece of it in one place. Many small pieces are no use for big things.",
    "wire": "The part of it that is quick enough for the Wi-Fi and the display. They need it to work at all.",
    "leak": "Memory that he takes and never gives back. A little is normal, a lot ends in a crash.",
    "stack": "Every task in him has a notepad of its own. This much is still empty in the fullest one.",
    "voice": "The same for the tasks that listen and talk. M5Stack chose these sizes.",
    "saves": "Free places in the little book where he keeps his settings.",
    "asleep": "Work for one picture while he sleeps. His dreams are drawn, too.",
    "awake": "Work for one picture while he is awake.",
    "worst": "The slowest pictures. You see these as a little stutter.",
    "touch": "From your finger on the glass until something moves.",
    "slowest": "The slowest tenth of these answers.",
    "lost": "Messages between his two halves that got lost.",
    "wifi": "How well he hears the router. Closer to zero is better.",
    "drops": "So often his own line to this Mac broke.",
    "cloud": "So often the line to the cloud broke. Often that is the cloud itself.",
    "holes": "So often his voice broke off in the middle of a sentence, for every minute he spoke.",
    "reply": "From your last word to his first one: his line, the cloud that thinks, and the tools on this Mac.",
    "call": "After his name: so long until the cloud is there. He listens from the first moment anyway.",
    "faults": "So many of his tools (weather, trains, timers ...) had to give up.",
    "slow": "The slowest tenth of these tools.",
    "errors": "Errors that the brain wrote into its log.",
    "ram": "What the brain takes of this Mac's memory.",
    "cpu": "What the brain takes of this Mac's power.",
    "lag": "The longest time in which the brain could not listen.",
    "disk": "Free space on this Mac.",
}
FACE = {"good": ("Boop feels great", "good"), "watch": ("Boop is okay", "watch"), "bad": ("Boop needs care", "bad")}
CURVES = (                                                  # name, title, what it says, unit, the number whose "good" is drawn as a line, how a slot is counted
    ("free", "Free memory", "the least since he started", "kB", "least", "min(json_extract(data, '$.lowest')) / 1024.0"),
    ("flow", "Pictures per second", "more is smoother", "", None, "sum(json_extract(data, '$.pictures')) * 1.0 / nullif(sum(json_extract(data, '$.seconds')), 0)"),
    ("stutter", "Slowest picture", "in every minute", "ms", "worst", "max(case when json_extract(data, '$.up') > 100 then json_extract(data, '$.worst') end) / 1000.0"),
    ("finger", "Answer to a finger", "only when somebody touches him", "ms", "touch", "sum(json_extract(data, '$.answer') * json_extract(data, '$.touches')) / 1000.0 / nullif(sum(json_extract(data, '$.touches')), 0)"),
    ("voice", "Holes in his voice", "only when he talks", "a minute", "holes", "sum(json_extract(data, '$.talk.holes')) * 60000.0 / nullif(sum(json_extract(data, '$.talk.spoke')), 0)"),
    ("wifi", "Wi-Fi", "closer to zero is better", "dBm", "wifi", "avg(json_extract(data, '$.wifi'))"),
    ("battery", "Battery", "", "%", None, "min(json_extract(data, '$.battery'))"),
)


def everything(trials, hours=24):
    h, now = trials.h, trials.now()
    last, values = h.last(), trials.present()
    silent = not last or now - last["at"] > health.QUIET
    areas = health.judge(values, silent)
    how, points = health.whole(areas)
    title, face = ("Nothing heard from Boop yet", "silent") if not last else ("Boop is silent", "silent") if silent else FACE.get(how, ("Too early to say", "watch"))
    return {"type": "health", "now": now, "hours": hours, "title": title, "face": face, "points": points, "why": why(last, silent, areas, now),
            "last": last and {"at": last["at"], "build": last["build"], "up": last.get("up", 0), "mode": last["mode"], "battery": last.get("battery"), "plugged": last.get("plugged")},
            "areas": [{"name": a, "title": AREAS[a][0], "about": AREAS[a][1], "level": lev, "points": p, "numbers": [number(k, v, l, p_, values[k][1]) for k, v, l, p_ in rows],
                       "missing": [NUMBERS[k].words for k in NUMBERS if NUMBERS[k].area == a and k not in values]} for a, lev, p, rows in sorted(areas, key=lambda x: list(AREAS).index(x[0]))],
            "curves": curves(h, now, hours), "marks": marks(trials, now - hours * 3600), "tried": tried(trials), "loop": loop(trials, now)}


def number(key, value, level, points, behind):
    n = NUMBERS[key]
    return {"key": key, "words": n.words, "text": amount(key, value), "level": level, "points": points, "good": "good %s %s" % ("from" if n.more else "up to", amount(key, n.good)), "plain": PLAIN[key], "behind": behind}


def why(last, silent, areas, now):
    """One sentence under the big one."""
    if not last:
        return "Only his own program reports, once a minute. Is it on him, and is the brain running?"
    if silent:
        return "No report for %s. Is he switched on, and in the Wi-Fi?" % ago(now - last["at"])
    worst = next((a for a in areas if a[2] is not None), None)
    if not worst or worst[1] == "good":
        return "All that could be measured is good."
    key, value = worst[3][0][:2]
    others = [AREAS[a[0]][0].lower() for a in areas[1:] if a[1] in ("watch", "bad")]
    return "Weakest part: %s. %s: %s, %s.%s" % (AREAS[worst[0]][0].lower(), NUMBERS[key].words.capitalize(), amount(key, value), number(key, value, "", 0, 0)["good"], " Worth a look, too: %s." % " and ".join(others) if others else "")


def ago(seconds):
    n, word = next((seconds / s, w) for s, w in ((DAY, "day"), (3600, "hour"), (60, "minute")) if seconds >= s * 1.5 or w == "minute")
    return "%d %s%s" % (round(n), word, "" if round(n) == 1 else "s")


def curves(h, now, hours):
    """The minutes put together in slots. The database counts, so a month does not have to be unpacked."""
    begin, width = now - hours * 3600, max(60.0, hours * 3600 / SLOTS)
    rows = h.ask("select cast((at - ?) / ? as integer) as slot, max(mode), %s from pulse where at >= ? group by slot order by slot" % ", ".join(c[5] for c in CURVES), begin, width, begin)
    at = [round(begin + (r[0] + .5) * width) for r in rows]
    out = {"at": at, "mode": [r[1] for r in rows], "width": width, "begin": begin, "end": now, "lines": []}
    for i, (name, title, about, unit, key, _) in enumerate(CURVES):
        line = [None if r[i + 2] is None else round(r[i + 2], 1) for r in rows]
        out["lines"].append({"name": name, "title": title, "about": about, "unit": unit, "good": NUMBERS[key].good if key else None, "more": NUMBERS[key].more if key else True, "values": line})
    return out


def marks(trials, begin):
    """What happened when: the upright lines in all curves."""
    h, out = trials.h, []
    mine = trials.table("kind = 'program'")
    known = [(t["at"] - 60, (t["begun"] or t["at"]) + 900) for t in mine] + [((t["ended"] or trials.now()) - 1800, (t["ended"] or trials.now()) + 900) for t in mine if t["state"] in ("back", "undone")]
    names = {"program": "New program", "setting": "New setting", "brain": "New brain"}
    for t in trials.table("ended is null or ended > ? or begun > ?", begin, begin):
        if t["begun"] > begin:
            out.append({"at": t["begun"], "kind": "change", "text": "%s, for: %s" % (names[t["kind"]], goal(t["goal"]))})
        if t["state"] == "undone" and t["ended"] > begin:
            out.append({"at": t["ended"], "kind": "back", "text": "Taken back: %s" % t["verdict"]})
    for at, build, old in h.ask("select at, build, old from (select at, build, lag(build) over (order by at) as old from pulse where at > ?) where build != old", begin):
        if not any(a <= at <= b for a, b in known):
            out.append({"at": at, "kind": "change", "text": "New program, put on by hand"})
    for at, in h.ask("select at from (select at, json_extract(data, '$.crashes') as n, lag(json_extract(data, '$.crashes')) over (order by at) as old from pulse where at > ?) where n > old", begin):
        out.append({"at": at, "kind": "crash", "text": "A crash. He started again by himself"})
    return sorted(out, key=lambda m: m["at"])[-40:]


def goal(key):
    return "something new" if key == "new" else NUMBERS[key].words


def tried(trials):
    words = {"new": "Being put on", "open": "Being watched", "back": "Going back", "kept": "Stays", "undone": "Taken back"}
    out = []
    for t in trials.table()[-12:][::-1]:
        note = t["note"] or (trials.verdict(t, False)[2] if t["state"] == "open" else "")
        out.append({"at": t["at"], "kind": {"program": "Boop's program", "setting": "A setting", "brain": "The brain on the Mac"}[t["kind"]], "what": t["what"], "goal": goal(t["goal"]), "why": t["why"],
                    "state": t["state"], "word": words[t["state"]], "verdict": t["verdict"] or "", "note": note.replace("->", "→")})
    return out


def loop(trials, now):
    """The brakes: what is left of the budget, and whether everything stands still."""
    left = trials.left()
    rows = trials.h.ask("select at, ended, note from helper order by id desc limit 5")
    return {"stopped": trials.stopped(), "failures": len(trials.failures(now - DAY)), "limit": IN_ALL,
            "left": [{"kind": {"program": "programs", "brain": "brain changes", "setting": "settings"}[k], "left": left[k], "of": KINDS[k].a_day} for k in KINDS],
            "visits": [{"at": at, "note": note if ended else "is at work right now" if at > now - VISIT else "never came back"} for at, ended, note in rows]}
