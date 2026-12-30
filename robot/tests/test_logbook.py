"""Tests the logbook: notes, questions, sums and chores. No sound, no internet.
Run: ~/homelab/robot/.venv/bin/python tests/test_logbook.py"""
import datetime as dt, os, sys, tempfile, tidy
from pathlib import Path
os.environ["ROBOT_SILENT"] = "1"; os.environ["ROBOT_DATA"] = tempfile.mkdtemp(prefix="robot-test-")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import logbook, store
bad = 0


def check(name, ok, note=""):
    global bad
    bad += not ok
    print(("ok    " if ok else "WRONG ") + name + ((" -> " + str(note)[:300]) if note and not ok else ""))


now = [dt.datetime(2026, 12, 27, 8, 12, tzinfo=store.ZONE)]
s = store.Store(); s.now = lambda: now[0]
b = logbook.Logbook(s)
has = lambda text, *parts: all(p.lower() in text.lower() for p in parts)

for a, c in (("I took my pills", "take my pill"), ("took my medication", "did I take my pills"), ("watered the plants", "water the plants"), ("we mopped the kitchen floor", "mop kitchen floor"), ("changed the water filter", "change the filter"), ("fed the cat", "feed the cat")):
    check("the same thing: %s / %s" % (a, c), logbook.alike(logbook.core(a), logbook.core(c)) >= 0.62, (logbook.core(a), logbook.core(c)))
for a, c in (("watered the plants", "took my pills"), ("changed the water filter", "watered the plants"), ("changed the sheets", "changed the water filter"), ("fed the cat", "cleaned the litter box")):
    check("not the same: %s / %s" % (a, c), logbook.alike(logbook.core(a), logbook.core(c)) < 0.62, logbook.alike(logbook.core(a), logbook.core(c)))
for said, want in {"": "2026-12-27 08:12", "yesterday at 9 pm": "2026-12-26 21:00", "this morning at 7": "2026-12-27 07:00", "3 days ago": "2026-12-24 08:12", "two hours ago": "2026-12-27 06:12", "last night": "2026-12-26 21:00", "on Saturday": "2026-12-26 12:00",
                   "Monday at 5 pm": "2026-12-21 17:00", "at 7:30": "2026-12-27 07:30", "at 11 pm": "2026-12-26 23:00", "this morning": "2026-12-27 08:00", "yesterday": "2026-12-26 12:00"}.items():
    got = logbook.past(said, now[0]); check("when: %s" % (said or "(now)"), got.strftime("%Y-%m-%d %H:%M") == want, got)
for said, want in {"45 dollars": (45, "dollars"), "$12.50": (12.5, "dollars"), "two glasses": (2, "glasses"), "3 miles": (3, "miles"), "1,200 steps": (1200, "steps"), "a lot": (1, "lot"), "": (None, "")}.items():
    check("amount: %s" % said, logbook.number(said) == want, logbook.number(said))

text = b.did("took my pills", who="Maria"); check("a note", has(text, "took my pills", "today at 8:12 AM") and "Careful" not in text, text)
now[0] += dt.timedelta(minutes=40)
text = b.did("I took my pills"); check("twice on one day is noticed", has(text, "careful", "8:12 AM", "by Maria"), text)
check("undo takes back the last note", has(b.undo(), "taken back", "8:52 AM") and len(b.data["notes"]) == 1)
text = b.ask("did I take my pills today"); check("yes, today", text.startswith("Yes, today at 8:12 AM"), text)
now[0] += dt.timedelta(days=1)
text = b.ask("did I take my pills today"); check("no, not today", text.startswith("No, not today") and has(text, "yesterday at 8:12 AM"), text)
b.did("watered the plants", when="9 days ago", who="Robin")
text = b.ask("when did we last water the plants"); check("the last time", has(text, "9 days ago, on Saturday, December 19", "Robin"), text)
check("nothing about that", has(b.ask("when did we clean the oven"), "nothing about that"), b.ask("when did we clean the oven"))
b.did("groceries", "45 dollars"); text = b.did("groceries", "$30.50"); check("spending adds up", has(text, "75.5 dollars this month"), text)
b.did("gas", "40 dollars")
text = b.ask("how much did I spend on groceries this month"); check("a sum", has(text, "This month: 75.5 dollars in 2 notes"), text)
b.did("ran", "3 miles", when="yesterday"); b.did("went for a run", "2 miles")
text = b.ask("run", "this month"); check("miles", has(text, "5 miles in 2 notes"), text)
text = b.every("water the plants", 7); check("a chore", has(text, "every 7 days", "9 days ago"), text)
check("it is due", [t for _, t in b.due()] == ["water the plants (2 days late)"], b.due())
b.every("change the water filter", 90); check("a new chore is due at once", len(b.due()) == 2, b.due())
text = b.did("changed the filter"); check("done moves it on", has(text, "Next time: Sunday, March 28") and len(b.due()) == 1, (text, b.due()))
check("the plan", has(b.plan(), "water the plants now", "change the water filter in 90 days"), b.plan())
b.did("watered the plants"); check("nothing is due", b.due() == [], b.due())
check("a chore can go", has(b.every("water the plants", 0), "off the chore list") and len(b.data["chores"]) == 1)
text = b.ask("", "today"); check("what happened today", has(text, "groceries", "watered the plants") and "pills" not in text, text)
check("an empty note is asked back", has(b.did("", ""), "ask what"))
again = logbook.Logbook(store.Store()); check("everything is on the disk", len(again.data["notes"]) == len(b.data["notes"]) and again.data["chores"] == b.data["chores"])
print("ALL GOOD" if not bad else "%d WRONG" % bad); sys.exit(bool(bad))
