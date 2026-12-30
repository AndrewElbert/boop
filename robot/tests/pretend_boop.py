"""A pretend Boop for the tests of health.py and trials.py, with a clock that runs as fast as the computer can."""
import datetime as dt, tempfile
from pathlib import Path
import pretend                                              # first: it shows Python where the brain's files are
import health, trials
from trials import No

NOON = dt.datetime(2026, 12, 28, 12, 0).timestamp()
GOOD = {"lowest": 40 * 1024, "inside": 48 * 1024, "outside": 7_000_000, "block": 20 * 1024, "work": 20000, "worst": 60000, "pictures": 1500, "seconds": 60, "touches": 0, "answer": 0, "slowest": 0, "lost": 0, "stuck": 0,
        "stacks": [3000, 3000, 2000], "saves": 250, "battery": 100, "plugged": True, "wifi": -50, "light": 400, "dark": False, "page": 0}
FEW = {"lowest": 9 * 1024}                                  # what he really had on his first day


def talk(holes=0, felt=2000, opening=900, spoke=12000, way="websocket"):
    """What he tells about his voice, in a minute in which he gave two answers."""
    return dict(dict.fromkeys(health.TALK, 0), answers=2, spoke=spoke, pieces=spoke // 60, holes=holes, silent=holes * 200, longest=200 if holes else 0, late=90, held=120, thought=felt - 900, felt=felt, slowest=felt, opened=1, opening=opening, closed=1, way=way)


class World:
    """A pretend Boop. be[build] says how he is with that program, brain[commit] how the Mac's side is; tuned is what he was told while he runs."""

    def __init__(self, now=NOON, **be):
        self.folder, self.t = Path(tempfile.mkdtemp(prefix="robot-test-")), now
        self.h = health.Health(self.folder, now=lambda: self.t); self.trials = trials.Trials(self.h)
        self.be = {"1 aaa": {}, **{"1 " + k: v for k, v in be.items()}}
        self.build, self.up, self.crashes, self.why, self.on, self.there, self.quiet = "1 aaa", 100, 0, "power", True, True, True
        self.tuned, self.log, self.backs, self.works, self.play, self.n, self.commit, self.brain = {}, [], [], True, {}, 0, "c0", {"c0": (0, .5)}
        self.start_brain("c0")

    def start_brain(self, commit): self.commit = commit; self.h.note("brain", "start " + commit)

    def report(self):
        be = {**self.be[self.build], **self.play, **self.be.get("light=%d,%d" % tuple(self.tuned.get("light", (0, 0))), {})}
        every = be.pop("crash every", None)
        if every and self.up > every * 60:
            self.crashes, self.up, self.why, self.tuned = self.crashes + 1, 20, "crash", {}
            self.h.note("crash", "0x42012345", None, False)
        p = {**GOOD, **{k: v(self) if callable(v) else v for k, v in be.items()}}
        self.h.pulse(dict(p, at=self.t, build=self.build, up=self.up, crashes=self.crashes, why=self.why, tuned=bool(self.tuned)))

    def send(self, m):
        if self.on: self.tuned = {k: v for k, v in m.items() if k != "t"}
        return self.on

    def install(self, program=None):
        """What install.py does. program: a file, or None for M5Stack's."""
        self.backs.append(program and Path(program).stem)
        if not self.works or program is None: self.on = self.on and self.works; return self.works
        self.build, self.up, self.why, self.crashes, self.tuned = "1 " + Path(program).stem, 10, "cable", 0, {}
        self.t += 100
        return True

    def back(self, t):
        if t["kind"] == "brain": self.t += 10; self.start_brain(t["back"] if self.works else t["what"]); good = self.works
        else:
            shelf = self.folder / "shelf"; shelf.mkdir(exist_ok=True); (shelf / (t["back"].split(" ")[-1] + ".bin")).write_bytes(b""); good = trials.program_back(t, self.install, shelf)
        self.trials.end(t, "undone", t["verdict"], t["note"])
        if not good: self.trials.stop("the way back failed")

    def go(self, minutes, every=5):
        for _ in range(int(minutes)):
            self.t += 60; self.up += 60; self.n += 1
            if self.on: self.report()
            if self.n % 5 == 0:
                bad, slow = self.brain[self.commit]
                for name, value in (("size", 90), ("late", .01), ("cpu", 2), ("disk", 80)): self.h.note("brain", name, value)
                self.h.note("tool", "weather", slow, self.n % 100 >= bad)
            if self.n % every == 0: self.look()
        self.look()

    def skip(self, minutes):
        """Time in which nothing happens and nobody writes."""
        self.t += 60 * minutes; self.up += 60 * minutes; self.go(35)

    def look(self):
        what = self.trials.step(self.send, self.back, lambda t: self.quiet, self.there)
        if what: self.log.append(what)

    def program(self, build, goal, why="because the test says so"):
        """What 'robot trial program' does, without a real robot."""
        t = self.trials.add("program", goal, "1 " + build, why, self.trials.proven(self.build), self.trials.may("program", goal, "1 " + build))
        self.install(self.folder / (build + ".bin")); self.backs.pop(); self.trials.change(t, state="open", begun=self.t)

    def brains(self, commit, goal):
        t = self.trials.add("brain", goal, commit, "because the test says so", self.commit, self.trials.may("brain", goal, commit))
        self.t += 10; self.start_brain(commit); self.trials.change(t, state="open", begun=self.t)

    def setting(self, text, goal):
        self.trials.add("setting", goal, text, "because the test says so", dict(self.h.ask("select name, value from setting")).get(text.split("=")[0], ""), self.trials.may("setting", goal, text))

    def last(self): return self.trials.table()[-1]
    def number(self, key): return self.h.measure(self.t - 86400).get(key, (None, 0))[0]
    def refused(self, f, *a):
        try: f(*a)
        except No as e: return str(e)
        return ""
