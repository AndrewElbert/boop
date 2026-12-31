"""trials.py - nobody changes the running Boop, or his brain, without an end and a way back. Every change is a trial: for one reason, with one number that has to get better.

The brakes, so that a helper who means well can't run in circles:

  1. one change at a time, and only with numbers from before it. What is good already is left alone
  2. nobody waits who works with the owner: no budget, no pause, no closing time (their word, December 29, 2026). The next program takes the place of one that is still being watched. It is
     compared with the last one that proved itself, and that is also where the way back leads: many quick steps never lead away from what was good
  3. worse, silent, or a crash: it is taken back, without asking anybody
  4. no better: taken back as well, or changes pile up that nobody needed
  5. a helper who comes by alone (robot trial begin) has to wait: in 24 hours 3 programs, 4 changes of the brain, 6 settings, a pause after each, no program at night, and what failed twice rests for a week
  6. three failures in 24 hours, three changes in a row that prove nothing, or a way back that fails: everything stands still until a person says "robot trial go on"
  7. the same change twice, or back and forth: refused
  8. untested, or not in Git: refused
  9. a helper only repairs. New things are for the owner to ask for, and the brakes themselves are not for helpers to change

  robot trial                                                    the open one, the last ones, how many tries have failed
  robot trial program --for least --why "JPEG code in the flash" puts the program that was built last onto Boop
  robot trial brain --for faults --why "..."                     starts the brain with the last commit, after all tests
  robot trial setting light=40,120 --for lost --why "..."        numbers that Boop can change while he runs
  robot trial undo --why "..."                                   takes the open one back now
  robot trial wrong 1a2b3c4 --why "..."                          the test was at fault, not the change: the window says so. The try still counts
  robot trial begin | end "what I did"                           a helper comes and goes, only one at a time (docs/health.md)
  robot trial go on                                              only a person at a keyboard

--for is a number of health.py, or "new" for something new: then nothing may get worse. The verdict comes from the brain (step, once a minute), not from whoever made the change.
"""
import argparse
import asyncio
import gzip
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path
from typing import NamedTuple

import health
from health import DAY, NUMBERS, amount, say

HERE = Path(__file__).resolve().parent
TOOLS = Path.home() / "homelab/tools"
BUILT, SHELF = TOOLS / "robot/build/boop/stack-chan.bin", TOOLS / "robot/builds"
HOUR = 3600


class Kind(NamedTuple):
    a_day: int                                              # so many in 24 hours, for a helper who comes by alone
    pause: float                                            # and for it so long after one, before the next of its kind
    least: float                                            # nobody says "better" earlier
    most: float                                             # and nobody waits longer
    can: frozenset                                          # the numbers that such a change can move. For the others it gets neither praise nor blame


BOOPS = frozenset(k for k, n in NUMBERS.items() if n.area in ("alive", "memory", "pictures", "touch")) | {"drops", "holes", "reply", "call"}
WRONG = "the test was wrong"                                # in the note of a failed try: the judge was at fault, not the change (robot trial wrong)
KINDS = {"program": Kind(3, 2 * HOUR, 45 * 60, DAY, BOOPS),
         "brain": Kind(4, HOUR, HOUR, 3 * DAY, frozenset(("crashes", "silence", "drops", "cloud", "faults", "slow", "errors", "ram", "cpu", "lag"))),
         "setting": Kind(6, 20 * 60, 20 * 60, 6 * HOUR, BOOPS)}
EARLY = 15 * 60                                             # so long even "worse" needs, unless he crashed
SILENT = 10 * 60                                            # on the cable, with internet, and no report for so long: something is broken
REST, FOR_ONE, IN_ALL, UNPROVEN = 7 * DAY, 2, 3, 3
LEFT = ("least", "block", "wire", "stack", "voice")          # what is left since his start
MIXED = 90                                                  # the report after a change still tells about the time before it
PUT, BACK = (8, 20), (8, 22)                                # the hours in which Boop gets another program while nobody is there: a new one from a helper who comes by alone, the old one because it was better
VISIT, VISITS = 3 * HOUR, 6                                 # a helper who has not come back for so long is gone; so many visits in 24 hours
BRAKES = ("trials.py", "health.py", "tests/test_health.py", "tests/test_trials.py", "tests/pretend_boop.py", "docs/health.md", "robot", "boop/firmware/install.py", "boop/firmware/robot/guard.cc", "boop/firmware/components/safe_start",
          "boop/firmware/simulator/boot_test.py", "boop/firmware/simulator/install_test.py")
SETTINGS = {                                                # what can be changed without a new program, with its limits. The chip has the same limits
    "light": [(5, 400), (10, 1000)],                        # below the first it is dark, above the second it is not
    "share": [(30, 80), (20, 60), (40, 95)],                # percent of the time for pictures: usually, in a talk, while a page moves
    "step": [(20, 100), (15, 50), (30, 200)],               # milliseconds from picture to picture: usually, under a finger, asleep
    "patience": [(300, 3000), (0, 12), (0, 1)],             # after so many ms without a word he believes that somebody has finished; then he sends the cloud so many pieces of silence in advance; 1: he tells it in words
}


class No(Exception):
    """The reason why something may not be done, in one sentence."""


def setting(text):
    """'light=40,120' -> ('light', [40, 120])"""
    m = re.fullmatch(r"\s*(\w+)\s*=\s*([\d\s,]+)", text)
    if not m or m[1] not in SETTINGS:
        raise No("There are these settings: %s. For example: light=50,150" % ", ".join(SETTINGS))
    values = [int(v) for v in re.findall(r"\d+", m[2])]
    if len(values) != len(SETTINGS[m[1]]):
        raise No("%s has %d numbers." % (m[1], len(SETTINGS[m[1]])))
    if not all(low <= v <= high for v, (low, high) in zip(values, SETTINGS[m[1]])):
        raise No("That is outside of what is safe for %s: %s." % (m[1], ", ".join("%d to %d" % l for l in SETTINGS[m[1]])))
    if m[1] == "light" and values[1] < 2 * values[0]:
        raise No("The second number of light has to be at least twice the first, or he blinks between day and night.")
    return m[1], values


class Trials:
    def __init__(self, tracker):
        self.h, self.now, self.old = tracker, lambda: tracker.now(), {}
        self.h.ask("create table if not exists trial(id integer primary key, at real, kind text, goal text, what text, why text, back text, before text, state text, begun real, ended real, verdict text, note text, tries integer default 0, tried real default 0)")
        self.h.ask("create table if not exists setting(name text primary key, value text)")
        self.h.ask("create table if not exists helper(id integer primary key, at real, ended real, note text)")

    # ---------------------------------------------------------------- the notebook
    NAMES = ("id", "at", "kind", "goal", "what", "why", "back", "before", "state", "begun", "ended", "verdict", "note", "tries", "tried")

    def table(self, where="1", *given):
        return [dict(zip(self.NAMES, r), before=json.loads(r[7] or "{}")) for r in self.h.ask("select %s from trial where %s order by id" % (", ".join(self.NAMES), where), *given)]

    def open(self):
        """The trial that is not over: new (being put on), open (being watched) or back (has to go)."""
        rows = self.table("state in ('new', 'open', 'back')")
        return rows[-1] if rows else None

    def change(self, t, **more):
        self.h.ask("update trial set %s where id = ?" % ", ".join(k + " = ?" for k in more), *more.values(), t["id"])
        t.update(more)

    def end(self, t, state, verdict, note=""):
        self.change(t, state=state, verdict=verdict, note=(note or "")[:300], ended=self.now())
        now, lost = self.now(), self.failures(self.now() - DAY)
        if len(lost) >= IN_ALL:
            self.stop("%d changes in 24 hours failed: %s" % (len(lost), "; ".join("%s for %s" % (x["what"], x["goal"]) for x in lost[-3:])))
        last = self.table("state in ('kept', 'undone') and ended > ?", now - REST)[-UNPROVEN:]
        if len(last) == UNPROVEN and all(x["verdict"] == "not proven" for x in last):
            self.stop("%d changes in a row proved nothing: somebody is flying blind" % UNPROVEN)

    def failures(self, since, goal=None):
        return [t for t in self.table("state = 'undone' and ended > ? and verdict != 'by hand'", since) if goal is None or t["goal"] == goal]

    def stopped(self):
        rows = self.h.ask("select at, why from stopped")
        return {"at": rows[0][0], "why": rows[0][1]} if rows else None

    def stop(self, why):
        if not self.stopped():
            self.h.ask("insert into stopped values(1, ?, ?)", self.now(), why[:300])

    def go_on(self):
        """A person has looked at everything: the count begins again."""
        self.h.ask("update trial set verdict = 'by hand' where state = 'undone' or verdict = 'not proven'")
        self.h.ask("delete from stopped")

    def visit(self):
        rows = self.h.ask("select id, at from helper where ended is null and at > ?", self.now() - VISIT)
        return rows[0][1] if rows else None

    # ---------------------------------------------------------------- how things are now
    def stretch(self, kind, most=DAY):
        """The time that shows things as they are now, without the minutes from before the last change."""
        now = self.now()
        begin = now - most
        if kind == "brain":
            starts = [(name.split(" ")[1], at) for name, at in self.h.ask("select name, at from event where kind = 'brain' and name like 'start %' and at >= ? order by at, rowid", now - 30 * DAY)]
            same = [at for i, (name, at) in enumerate(starts) if all(n == name for n, _ in starts[i:])]
            return {"begin": max([begin] + same[:1]), "end": now, "build": None}
        last = self.h.last()
        changes = [(t["begun"] if t["state"] == "kept" else t["ended"]) + MIXED for t in self.table("kind = 'setting' and state in ('kept', 'undone') and ended > ?", begin)]
        return {"begin": max([begin] + changes), "end": now, "build": last and last["build"]}

    def present(self, most=DAY):
        """All numbers as they are now: Boop's since his last change, the brain's since its last one."""
        mine, brains = self.h.measure(**self.stretch("setting", most)), self.h.measure(**self.stretch("brain", most))
        return {k: v for k, v in mine.items() if NUMBERS[k].area not in ("brain", "line") or k == "wifi"} | {k: v for k, v in brains.items() if NUMBERS[k].area in ("brain", "line") and k != "wifi"}

    # ---------------------------------------------------------------- may it be done?
    def may(self, kind, goal, what):
        """Raises No with the reason, or gives back the stretch of time that the change is compared with. Only a helper who comes by alone ever has to wait."""
        now, k, alone = self.now(), KINDS[kind], self.visit()
        if s := self.stopped():
            raise No("Everything stands still since %s: %s. Only a person can say: robot trial go on" % (stamp(s["at"]), s["why"]))
        if (first := self.open()) and not self.makes_room(first, kind):
            raise No("One at a time. This one is still open: %s, for %s, since %s.%s" % (first["what"], first["goal"], stamp(first["at"]), "" if alone else " To go on at once: robot trial undo --why \"...\""))
        if goal == "new":
            if alone:
                raise No("A helper repairs what is not good. New things are for the owner to ask for.")
        elif goal not in NUMBERS:
            raise No("--for has to be one of: %s, or new." % ", ".join(NUMBERS))
        elif goal not in k.can:
            raise No("A change of this kind (%s) can't move %s. Look at: %s" % (kind, NUMBERS[goal].words, NUMBERS[goal].where))
        lost = self.failures(now - REST, goal)
        if alone and len(lost) >= FOR_ONE:
            raise No("%s has failed %d times this week (%s). It rests until %s. Think of something else, or tell the owner." % (
                goal, len(lost), "; ".join(t["what"] for t in lost), stamp(lost[-FOR_ONE]["ended"] + REST)))
        mine = self.table("kind = ? and at > ?", kind, now - DAY)
        if alone and len(mine) >= k.a_day:
            raise No("The budget is used up: %d of kind %s in 24 hours. The next one from %s." % (k.a_day, kind, stamp(mine[-k.a_day]["at"] + DAY)))
        if alone and (over := self.table("kind = ? and ended > ?", kind, now - k.pause)):
            raise No("A pause first: the next one from %s." % stamp(over[-1]["ended"] + k.pause))
        for t in self.table("kind = ? and at > ?", kind, now - 30 * DAY):
            if t["what"] == what and t["state"] == "undone" and t["verdict"] != "by hand":
                raise No("That was tried on %s and taken back: %s. The same change does not get better by itself." % (stamp(t["at"]), t["verdict"]))
            if t["back"] and t["back"] == what and t["state"] == "kept":
                raise No("That is where it came from: %s was better than %s on %s. Back and forth helps nobody." % (t["what"], t["back"], stamp(t["at"])))
        last = self.h.last()
        if not last or now - last["at"] > health.QUIET:
            raise No("Boop says nothing at the moment, so nobody could see if the change helps.")
        if kind == "setting" and "tuned" not in last:
            raise No("The program on Boop is too old to change settings while it runs.")
        before = {x: first["before"][x] for x in ("begin", "end", "build")} if first else self.stretch(kind)
        values = self.h.measure(**before)
        if len(self.h.pulses(**before)) < 15 or goal != "new" and goal not in values:
            raise No("There are too few numbers from before: %s. Wait a little." % ("it takes 15 minutes" if goal == "new" else "%s needs %d minutes, taps or calls" % (goal, NUMBERS[goal].need)))
        if goal != "new" and health.level(goal, values[goal][0])[0] == "good":
            raise No("%s is good already. Nothing to repair there." % say(goal, values[goal][0]))
        return dict(before, numbers={k: v for k, v in values.items() if k in KINDS[kind].can})

    def makes_room(self, t, kind):
        """A program that is still being watched goes when the next one is ready, unless something speaks against it already: then it has to go back first, and that counts."""
        return t["kind"] == kind == "program" and t["state"] == "open" and not self.visit() and self.verdict(t)[0] != "back"

    def proven(self, runs):
        """The last program that proved itself: the one that runs, or, while that one is still being watched, the one before it."""
        t = self.open()
        return t["back"] if t and t["kind"] == "program" else runs

    def add(self, kind, goal, what, why, back, before):
        now = self.now()
        if t := self.open():
            self.end(t, "undone", "by hand", "%s took its place" % what)
        self.h.ask("insert into trial(at, kind, goal, what, why, back, before, state, begun) values(?,?,?,?,?,?,?,'new',?)", now, kind, goal, what, why[:300], back, json.dumps(before), now)
        return self.open()

    # ---------------------------------------------------------------- how does it go?
    def verdict(self, t, there=True):
        """('' for waiting, 'keep' or 'back'; the verdict in a word or two; the numbers). there: he is on the cable and the house has internet, so if he says nothing, something is wrong."""
        now, k, goal, begun = self.now(), KINDS[t["kind"]], t["goal"], t["begun"]
        all_ = self.h.pulses(begun, now + 1, t["what"] if t["kind"] == "program" else None)
        pulses = [p for p in all_ if p["at"] > begun + MIXED and (t["kind"] != "setting" or p.get("tuned"))]
        age = 60 * len(pulses) if t["kind"] != "brain" else health.LOOK * sum(e["name"] == "size" for e in self.h.events(begun, None, "brain"))      # only the time counts in which somebody could see how it goes
        old, span = t["before"].get("numbers", {}).get("crashes", (0, 1440))
        span *= 60
        first = all_[0] if all_ else {}
        crashes = max(health.crashes(all_), first.get("why") in ("crash", "stuck") and first["at"] - first.get("up", 0) > begun - 5, len(self.h.events(begun, None, "crash")))
        if crashes and (t["kind"] == "program" or crashes > 2 * old * (now - begun) / span):         # a program that crashes goes. The other kinds are not to blame for what he did before
            return "back", "crashed", "he crashed within %s" % ago(now - begun)
        last = max([begun] + [p["at"] for p in all_])
        if there and now - last > SILENT:
            return "back", "silent", "no report since %s" % stamp(last)
        if now - begun > REST:
            return "back" if t["kind"] == "setting" else "keep", "not proven", "he was away most of the week"
        if age < EARLY:
            return "", "", "too early to say"
        a, b, lucky = self.versus(t, pulses, now)
        change = {x: 0 if x in lucky else v for x, v in health.compare(a, b).items()}
        words = "; ".join("%s: %s -> %s" % (NUMBERS[x].words, amount(x, a[x][0]), amount(x, b[x][0])) for x in sorted(change, key=lambda x: (x != goal, change[x] == 0)) if change[x] or x == goal)
        if any(v < 0 for v in change.values()):
            return "back", "worse", words
        if goal == "new":
            return ("keep", "nothing got worse", words) if age > 2 * k.least else ("", "", words or "so far nothing got worse")
        if goal == "crashes":                               # three times as long as he usually stayed up: then it is hardly luck any more
            enough = min(3 * DAY, max(k.least, 3 * span / max(1, old)))
            return ("keep", "better", "no crash for %s" % ago(age)) if age > enough else ("", "", "no crash for %s, %s are needed" % (ago(age), ago(enough)))
        if change.get(goal, 0) > 0 and age > k.least:
            return "keep", "better", words
        if age < k.most:
            return "", "", words or "too few numbers"
        return ("back", "no better", words) if goal in change else ("back" if t["kind"] == "setting" else "keep", "not proven", "%s could not be measured" % NUMBERS[goal].words)

    def versus(self, t, pulses, now):
        """The numbers before and after, and which of the differences may be luck. Pictures and fingers depend on what he does, so health.alike compares them. It looks after 15 minutes, after the least
        time, and then whenever there is twice as much to see: whoever looks every minute sees bad luck sooner or later. The room that is left gets less with every hour since his start,
        so before counts only up to the same age."""
        before, k = t["before"], KINDS[t["kind"]]
        a = self.h.pulses(before["begin"], before["end"], before["build"])
        look = max([EARLY] + [k.least * 2 ** i for i in range(12) if k.least * 2 ** i <= 60 * len(pulses)]) // 60
        if (t["id"], look) not in self.old:
            self.old = {(t["id"], look): (health.measure(a, self.h.events(before["begin"], before["end"])), health.alike(a, pulses[:int(look)]))}
        old, (x, y, lucky) = self.old[t["id"], look]
        young, new = max((p.get("up", 0) for p in pulses), default=0), health.measure(pulses, self.h.events(t["begun"] + MIXED, now))
        old = old | {n: v for n, v in health.measure([p for p in a if p.get("up", 0) <= young], []).items() if n in LEFT}
        mine = lambda every, some: {n: v for n, v in every.items() if n in k.can and n not in health.ALIKE} | {n: v for n, v in some.items() if n in k.can}
        return mine(old, x), mine(new, y), lucky

    # ---------------------------------------------------------------- once a minute, inside the brain
    def step(self, send, start_back, quiet=lambda t: True, there=True):
        """send(message) gives Boop a setting, start_back(trial) starts the way back in a process of its own. Returns what happened, for the log."""
        t, now = self.open(), self.now()
        if not t:
            return ""
        if t["kind"] == "setting":
            if t["state"] == "new" and send(self.message(t["what"])):
                self.change(t, state="open", begun=now)
                return "trial: %s, for %s" % (t["what"], t["goal"])
        else:
            brain, last = self.h.brain(), self.h.last()
            runs, since = (brain or (None, 0)) if t["kind"] == "brain" else (last["build"], last["at"]) if last else (None, 0)
            if t["state"] == "new":                         # it is being put on. If that takes too long, whoever did it is gone
                if now - t["at"] < 900:
                    return ""
                if runs == t["what"] and since > t["at"]:
                    self.change(t, state="open", begun=t["at"] + 300)
                    return "trial: %s is running, although nobody said so" % t["what"]
                self.end(t, "undone", "broken", "it never started, and whoever put it on is gone")
                return "trial: %s never started" % t["what"]
            if runs != t["what"] and since > t["begun"] + 30:
                self.end(t, "undone", t["verdict"] if t["state"] == "back" else "by hand", t["note"] if t["state"] == "back" else "%s took its place" % runs)
                return "trial: %s is over, %s runs now" % (t["what"], runs)
        if t["state"] == "open":
            do, verdict, words = self.verdict(t, there)
            if not do:
                return ""
            if do == "keep":
                if t["kind"] == "setting":
                    self.h.ask("insert or replace into setting values(?, ?)", t["what"].split("=")[0], t["what"])
                self.end(t, "kept", verdict, words)
                return "trial: %s stays, %s. %s" % (t["what"], verdict, words)
            self.change(t, state="back", verdict=verdict, note=words[:300])
        if t["state"] == "back" and t["kind"] == "setting" and send(self.settings() or {"t": "tune"}):
            self.end(t, "undone", t["verdict"], t["note"])
            return "trial: %s is taken back, %s. %s" % (t["what"], t["verdict"], t["note"])
        if t["state"] == "back" and t["kind"] != "setting" and now - t["tried"] > 900 and quiet(t):
            if t["tries"] >= 2:
                self.end(t, "undone", t["verdict"], t["note"])
                self.stop("%s should be taken back, but that does not work" % t["what"])
                return "trial: the way back from %s does not work" % t["what"]
            self.change(t, tries=t["tries"] + 1, tried=now)
            start_back(t)
            return "trial: %s has to go, %s. %s" % (t["what"], t["verdict"], t["note"])
        return ""

    def sneaked(self):
        """During a visit something was changed without a trial? Then the brakes were off, and nobody goes on."""
        at = self.visit()
        if not at or self.stopped():
            return
        last, brain = self.h.last(), self.h.brain()
        was = self.h.ask("select build from pulse where at < ? order by at desc limit 1", at), self.h.ask("select name from event where kind = 'brain' and name like 'start %' and at < ? order by at desc limit 1", at)
        for kind, now, old in (("program", last and last["build"], was[0] and was[0][0][0]), ("brain", brain and brain[0], was[1] and was[1][0][0].split(" ")[1])):
            if now and old and now != old and not self.table("kind = ? and (at >= ? or ended >= ?)", kind, at, at):
                self.stop("a helper changed the %s (%s, before: %s) without a trial" % (kind, now, old))

    @staticmethod
    def message(what):
        name, values = setting(what)
        return {"t": "tune", name: values}

    def settings(self):
        """Everything he has to know after a start: the settings that stayed, and the open one. None: what is built in."""
        out, t = {"t": "tune"}, self.open()
        for text in [v for _, v in self.h.ask("select name, value from setting")] + ([t["what"]] if t and t["kind"] == "setting" and t["state"] == "open" else []):
            out.update(self.message(text))
        return out if len(out) > 1 else None

    # ---------------------------------------------------------------- helpers come and go
    def begin(self):
        if s := self.stopped():
            raise No("Everything stands still since %s: %s. Look and tell the owner, change nothing." % (stamp(s["at"]), s["why"]))
        if at := self.visit():
            raise No("Somebody is at work since %s. One is enough." % stamp(at))
        if len(self.h.ask("select id from helper where at > ?", self.now() - DAY)) >= VISITS:
            raise No("%d visits in 24 hours are enough. The brain goes on watching by itself." % VISITS)
        self.h.ask("insert into helper(at) values(?)", self.now())

    def finish(self, note):
        self.h.ask("update helper set ended = ?, note = ? where ended is null", self.now(), note[:500])

    # ---------------------------------------------------------------- words
    def short(self):
        t, s = self.open(), self.stopped()
        if s:
            return "STOPPED since %s: %s. A person looks at it, then: robot trial go on" % (stamp(s["at"]), s["why"])
        if not t:
            return "No trial is open."
        how = {"new": "It is just being put on", "back": "It has to go (%s): %s" % (t["verdict"], t["note"])}.get(t["state"]) or "So far: " + self.verdict(t, False)[2]
        return "A trial is open since %s: %s, for %s (%s). %s." % (stamp(t["at"]), t["what"], t["goal"], t["why"], how)

    def left(self):
        now = self.now()
        return {k: max(0, v.a_day - len(self.table("kind = ? and at > ?", k, now - DAY))) for k, v in KINDS.items()}

    def words(self):
        now, lines, names = self.now(), [self.short()], {"program": "programs", "brain": "changes of the brain", "setting": "settings"}
        lines.append("Failures in 24 hours: %d of %d. Whoever works with the owner never waits. For a helper who comes by alone there are left: %s." % (
            len(self.failures(now - DAY)), IN_ALL, ", ".join("%d of %d %s" % (v, KINDS[k].a_day, names[k]) for k, v in self.left().items())))
        if kept := [v for _, v in self.h.ask("select name, value from setting")]:
            lines.append("Settings that stayed: %s" % ", ".join(kept))
        for t in self.table("state in ('kept', 'undone')")[-8:]:
            lines.append("  %s  %-7s %-16s for %-8s %-6s %s. %s" % (stamp(t["at"]), t["kind"], t["what"], t["goal"], t["state"], t["verdict"], t["note"] or t["why"]))
        for at, ended, note in self.h.ask("select at, ended, note from helper order by id desc limit 5"):
            lines.append("  %s  a helper %s" % (stamp(at), "said: %s" % note if ended else "is at work" if at > now - VISIT else "never came back"))
        return "\n".join(lines)


def stamp(at):
    return time.strftime("%b %d, %I:%M %p", time.localtime(at)).replace(" 0", " ")


def ago(seconds):
    return "%d minutes" % (seconds / 60) if seconds < 5400 else "%d hours" % round(seconds / HOUR)


def quiet_moment(status, tracker, kind="program", hours=None, urgent=False):
    """Raises No when somebody needs Boop right now. hours: only between them, and long after the last touch, for what nobody waits for: a helper who comes by alone, the way back.
    urgent: he crashes, so he is no help to anybody anyway."""
    now = tracker.now()
    if status.get("robot") in ("listening", "speaking"):
        raise No("He is talking with somebody.")
    if status.get("next") and 0 < status["next"] - now < (900 if kind == "program" else 120):
        raise No("Something rings in a few minutes.")
    if kind == "program" and not urgent:
        if hours and not hours[0] <= time.localtime(now).tm_hour < hours[1]:
            raise No("It is late. Boop is left alone until %d AM." % hours[0])
        if any(p.get("touches") for p in tracker.pulses(now - (600 if hours else 60))):
            raise No("Somebody has touched him in the last ten minutes." if hours else "Somebody touches him right now. Try again in a minute.")


# ---------------------------------------------------------------- programs
def git(*words, **more):
    return subprocess.run(["git", "-C", str(HERE), *words], capture_output=True, text=True, timeout=60, **more)


def mark(path):
    """'BOOP 1 8c772e9' stands at a fixed place in every program of ours -> '1 8c772e9'"""
    with open(path, "rb") as f:
        f.seek(288)
        text = f.read(64).split(b"\0")[0].decode("ascii", "replace")
    if not text.startswith("BOOP "):
        raise No("%s is not a program for Boop." % path)
    return text[5:]


def tree(commit="HEAD"):
    """A number for everything that gets into the program or tests it, without the pages. The same number means: the same program."""
    lines = [l for l in git("ls-tree", "-r", commit, "--", "boop").stdout.splitlines() if not l.endswith(".md")]
    return git("hash-object", "--stdin", input="\n".join(lines)).stdout.strip()[:12] if lines else ""


TESTS = ("simulate", "alive", "boot", "install", "camera")             # the simulated chip has no camera, and a program that nobody had tried with one crashed after a second (December 31, 2026)


def tested(name, folder=SHELF):
    """The tests of his program call this when all is good. It counts only for what is in Git."""
    if git("status", "--porcelain", "--", "boop").stdout.strip():
        return print("(not noted as tested: robot/boop has changes that are not in Git)")
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "tested.json"
    have = json.loads(path.read_text()) if path.exists() else {}
    have.setdefault(tree(), {})[name] = round(time.time())
    path.write_text(json.dumps(dict(list(have.items())[-20:]), indent=1))


def hands_off(trials, since):
    """A helper may not loosen the brakes that hold it."""
    if trials.visit() and (names := git("diff", "--name-only", since, "HEAD", "--", *BRAKES).stdout.split()):
        raise No("This changes the brakes or the way back (%s). That is for a session with the owner." % ", ".join(names))


def ready(program=BUILT, folder=SHELF):
    """Is the program that was built last what stands in Git, and is it tested? Gives back its mark."""
    m = mark(program)
    commit = m.split(" ")[-1]
    if commit.endswith("+"):
        raise No("%s was built while something was not in Git. Commit, then build again: boop/firmware/build.sh" % m)
    if git("status", "--porcelain", "--", "boop").stdout.strip():
        raise No("robot/boop has changes that are not in Git. Commit or remove them, then build and test again.")
    if not tree(commit) or tree(commit) != tree():
        raise No("The program is older than the sources (%s). Build again: boop/firmware/build.sh" % m)
    path = folder / "tested.json"
    have = (json.loads(path.read_text()) if path.exists() else {}).get(tree(), {})
    if missing := [t for t in TESTS if t not in have]:
        raise No("Not tested yet: %s. The commands are in docs/health.md, Before a program goes on." % ", ".join(missing))
    return m


def shelve(program, folder=SHELF, back=""):
    """Keeps a program and its debugging file, so there is a way back, and a crash can be read. The last six, and the one that the way back needs, however old it is."""
    folder.mkdir(parents=True, exist_ok=True)
    to = folder / (mark(program).split(" ")[-1] + ".bin")
    if not to.exists():
        shutil.copy2(program, to)
        elf = Path(program).with_suffix(".elf")
        if elf.exists():
            with open(elf, "rb") as f, gzip.open(to.with_suffix(".elf.gz"), "wb", 4) as g:
                shutil.copyfileobj(f, g, 1 << 20)
    for old in sorted((p for p in folder.glob("*.bin") if p.stem != back.split(" ")[-1]), key=lambda p: p.stat().st_mtime)[:-6]:
        old.unlink()
        old.with_suffix(".elf.gz").unlink(missing_ok=True)
    return to


def run(*words, patience=900):
    """Runs a program with its words in data/install.log. True when it went well."""
    with open(HERE / "data" / "install.log", "a") as f:
        f.write("\n%s %s\n" % (stamp(time.time()), " ".join(map(str, words))))
        f.flush()
        try:
            return subprocess.run(list(map(str, words)), stdout=f, stderr=f, stdin=subprocess.DEVNULL, timeout=patience, env={**os.environ, "BOOP_TRIAL": "1"}).returncode == 0
        except subprocess.TimeoutExpired:
            f.write("It took longer than %d seconds.\n" % patience)
            return False


def install(program=None):
    """Writes a program with install.py, which checks everything once more. Without one: M5Stack's program starts again. True when it stays."""
    return run(TOOLS / "esptool/.venv/bin/python", "-u", "-I", HERE / "boop/firmware/install.py", *(["put", "--yes", "--program", program] if program else ["back"]))


def program_back(t, put=install, folder=SHELF):
    """The old program again. When that fails there is still M5Stack's: safe, but not what we wanted, so a person has to look."""
    old = folder / ((t["back"] or "none").split(" ")[-1] + ".bin")
    if old.exists() and put(old):
        return True
    put(None)
    return False


# ---------------------------------------------------------------- the brain
def brain_ready(trials):
    """The brain gets exactly one new commit, or nobody knows what helped, and the way back would take other people's work along. Gives back (the commit, the one before)."""
    if git("status", "--porcelain", "--untracked-files=no", "--", ".", ":!boop/firmware").stdout.strip():
        raise No("Something in robot/ is not in Git. Commit it, or let whoever works on it finish.")
    head, *parents = git("log", "-1", "--format=%h %p").stdout.split()
    runs = (trials.h.brain() or ("nothing",))[0]
    if len(parents) != 1:
        raise No("The last commit is a merge. A trial takes one plain commit: rebase, then merge with --ff-only.")
    if runs == head:
        raise No("The brain runs with %s already." % head)
    if runs.endswith("+") or git("diff", "--quiet", runs, parents[0], "--", ".", ":!boop/firmware", ":!docs", ":!*.md").returncode:
        raise No("The brain runs with %s, but the new commit stands on %s. First: robot again. Then wait until there are numbers, then the trial." % (runs, parents[0]))
    hands_off(trials, parents[0])
    print("All tests first ...", flush=True)
    r = subprocess.run([str(HERE / "robot"), "test", "quiet"], capture_output=True, text=True, timeout=600)
    if r.returncode:
        raise No("The tests don't pass, so nothing was changed. robot test quiet says: %s" % " ".join(r.stdout.split()[-40:]))
    return head, parents[0]


def brain_runs(tracker, commit, since, patience=90):
    """True when the brain has started with that commit, writes its notebook and reaches the cloud."""
    end = time.time() + patience
    while time.time() < end:
        time.sleep(1)
        try:
            status = json.loads((tracker.path.parent / "status.json").read_text())
        except (OSError, ValueError):
            continue
        name, at = tracker.brain() or ("", 0)
        if name == commit and at > since and status["at"] > at + 5 and status.get("link") == "on":
            return True
    return False


def again():
    return run(HERE / "robot", "again", patience=60)


def brain_back(tracker, t, restart=again):
    """Takes that one commit out again with a commit of its own. What others have done since stays."""
    since = time.time()
    if git("revert", "--no-edit", t["what"]).returncode:
        git("revert", "--abort")
        return False
    return restart() and brain_runs(tracker, git("rev-parse", "--short", "HEAD").stdout.strip(), since)


def take_back(trials, t):
    """Called by the brain in a process of its own, or by hand."""
    good = brain_back(trials.h, t) if t["kind"] == "brain" else program_back(t)
    trials.end(t, "undone", t["verdict"] or "by hand", t["note"])
    if not good:
        trials.stop("%s should come back, but that did not work. %s" % (t["back"] or "what was before", "robot status, robot log" if t["kind"] == "brain" else "Boop has M5Stack's program now, or needs a look"))
    return good


# ---------------------------------------------------------------- the command
def main(words):
    p = argparse.ArgumentParser(prog="robot trial", description=__doc__.split("\n\n")[0])
    p.add_argument("do", nargs="?", default="", choices=["", *KINDS, "undo", "back", "begin", "end", "go", "tested", "wrong"])
    p.add_argument("what", nargs="*")
    p.add_argument("--for", dest="goal", default="")
    p.add_argument("--why", default="")
    a = p.parse_args(words)
    if a.do == "tested":
        return tested(a.what[0]) if a.what and a.what[0] in TESTS else 1
    tracker = health.Health()
    trials = Trials(tracker)
    status = lambda: json.loads((tracker.path.parent / "status.json").read_text())
    try:
        if a.do in KINDS and not (a.goal and len(a.why) > 9):
            raise No("Say what it is for and why: --for least --why \"JPEG code in the flash instead of the fast memory\"")
        if a.do == "":
            print(trials.words())
        elif a.do == "begin":
            trials.begin()
            print("Go ahead. When you are done: robot trial end \"what you did\"\n" + trials.words())
        elif a.do == "end":
            trials.finish(" ".join(a.what) or "nothing")
        elif a.do == "go":
            if not sys.stdin.isatty() or input("Has a person looked at what went wrong? Type: go on\n").strip() != "go on":
                raise No("Only a person at a keyboard can do that.")
            trials.go_on()
            print("The trials may go on.")
        elif a.do == "wrong":                               # the owner reads it in the window. It gives no try back: who drives does not let go of the brakes
            t = next((t for t in reversed(trials.table("state = 'undone'")) if a.what and t["what"].endswith(a.what[-1])), None)
            if not t or trials.visit():
                raise No("Not during a visit." if t else "Which one? What was tried stands in: robot trial")
            trials.change(t, note=t["note"].split("; " + WRONG)[0] + "; " + WRONG + (": " + a.why if a.why else ""))
            print("The window says it now. The try still counts as failed.")
        elif a.do == "setting":
            name, values = setting(" ".join(a.what))
            text = "%s=%s" % (name, ",".join(map(str, values)))
            before = trials.may("setting", a.goal, text)
            trials.add("setting", a.goal, text, a.why, dict(tracker.ask("select name, value from setting")).get(name, ""), before)
            print("Boop gets it within a minute. The verdict comes by itself, after %s at the earliest: robot trial" % ago(KINDS["setting"].least))
        elif a.do == "program":
            m, last = ready(), tracker.last()
            before = trials.may("program", a.goal, m)
            hands_off(trials, last["build"].split(" ")[-1])
            quiet_moment(status(), tracker, hours=PUT if trials.visit() else None)
            if last["build"] == m:
                raise No("He has %s already." % m)
            back = trials.proven(last["build"])
            if not (SHELF / (back.split(" ")[-1] + ".bin")).exists():
                raise No("There is no way back: %s.bin is missing in %s." % (back.split(" ")[-1], SHELF))
            new = shelve(BUILT, back=back)
            t = trials.add("program", a.goal, m, a.why, back, before)
            print("Boop gets %s instead of %s. About two minutes ..." % (m, last["build"]), flush=True)
            good = install(new)
            return started(trials, t, good, "see data/install.log")
        elif a.do == "brain":
            m, parent = brain_ready(trials)
            before = trials.may("brain", a.goal, m)
            quiet_moment(status(), tracker, "brain")
            t, since = trials.add("brain", a.goal, m, a.why, parent, before), time.time()
            print("The brain starts again with %s ..." % m, flush=True)
            return started(trials, t, again() and brain_runs(tracker, m, since), "it did not come up: robot log")
        elif a.do in ("undo", "back"):                      # back: called by the brain, which has decided already
            t = trials.open()
            if not t or a.do == "back" and t["state"] != "back":
                raise No("Nothing has to be taken back.")
            if a.do == "undo" and t["state"] != "back":     # a helper who gives up before the verdict has failed as well
                trials.change(t, state="back", verdict="given up" if trials.visit() else "by hand", note=a.why)
            if t["kind"] == "setting":
                print("The brain takes it back within a minute.")
            elif not take_back(trials, t):
                raise No("What was before did not come back: robot status, then tell the owner.")
            else:
                print("What was before is back: %s" % t["back"])
    except No as e:
        print("NO: %s" % e)
        return 1
    return 0


def started(trials, t, good, trouble):
    if good:
        trials.change(t, state="open", begun=time.time())
        print("It runs. The verdict comes by itself, after %s at the earliest: robot trial" % ago(KINDS[t["kind"]].least))
        return 0
    trials.change(t, state="back", verdict="broken", note=trouble)
    raise No("It did not stay, %s. %s" % (trouble, "What was before is back." if take_back(trials, t) else "And what was before did not come back: robot status, then tell the owner."))


# ---------------------------------------------------------------- the part of service.py
def keeper(trials, page, nerve, link, clock, log):
    """step() for health.watch, once a minute. It asks the brain first, then thinks and writes in a thread of its own, and sends at the end."""
    def start_back(t):                                      # it stops this brain and starts it again, so it must not be our child
        with open(HERE / "data" / "install.log", "a") as f:
            subprocess.Popen([str(HERE / "robot"), "trial", "back"], stdout=f, stderr=f, stdin=subprocess.DEVNULL, start_new_session=True, cwd="/")

    def look(status, there, line):
        out = []

        def send(m):
            if line:
                out.append(m)
            return line

        def quiet(t):
            try:
                quiet_moment(status, trials.h, t["kind"], BACK, t["verdict"] == "crashed")
                return True
            except No:
                return False
        trials.sneaked()
        what = trials.step(send, start_back, quiet, there)
        last, want = trials.h.last(), trials.settings()
        if not out and last and "tuned" in last and trials.now() - last["at"] < 90 and last["tuned"] != bool(want):                  # he started again and has forgotten it, or a message got lost
            send(want or {"t": "tune"})
        return what, out

    async def step():
        waiting = clock.waiting()
        status = {"robot": nerve.state, "next": clock.when(waiting[0]).timestamp() if waiting else None}
        what, out = await asyncio.to_thread(look, status, nerve.fd is not None and link.state == "on", page is not None and page.line_of_boop() is not None)
        for m in out:
            page.tune(m)
        if what:
            log.info(what)
    return step


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
