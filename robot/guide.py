"""guide.py - when something goes wrong: short, checked steps for emergencies and trouble at home.

  find(said)     -> the entry that fits what somebody said, or None
  answer(said)   -> (text for the robot, the entry or None)

Every step in content/guide.json comes from an official source, which stands next to it ("from"). The robot's cloud model must read the
steps out in order and add nothing: it is good at talking, but nobody should have to trust its memory with first aid.
"""
import json
import re
from functools import lru_cache
from pathlib import Path

CONTENT = Path(__file__).resolve().parent / "content"
HOW = {
    "now": "EMERGENCY about %s. Read these steps out at once, calmly and clearly, in this order. No jokes, no greeting, add nothing: \"%s\" You can't call anybody yourself: they have to call.",
    "care": "Checked steps for %s. Read them out calmly, in this order, and add no medical advice of your own: \"%s\" Then ask if they need it again.",
    "heart": "This is serious: %s. Be warm and calm, no jokes. Say that you are glad they told you, then tell them: \"%s\" Then listen.",
    "home": "Checked advice about %s. Tell them this in short sentences and add nothing: \"%s\""}
NONE = ("There are no checked steps for that. If somebody is in danger, tell them to call 911 now. For something that somebody swallowed: Poison Control, 1-800-222-1222. "
        "For other health questions: a doctor. Tell them honestly that you don't know, and never make up medical steps.")


@lru_cache(1)
def entries():
    return [dict(e, find=re.compile(e["say"], re.IGNORECASE)) for e in json.loads((CONTENT / "guide.json").read_text())]


def find(said):
    said = " ".join(str(said).replace("\u2019", "'").split())
    low = re.sub(r"^(a|an|the|possible|severe) ", "", said.lower())
    for e in entries():                                          # its own name first: "a burn", "choking"
        if low and low == re.sub(r"^(a|an|the|possible) ", "", e["name"].lower()):
            return e
    return next((e for e in entries() if e["find"].search(said)), None)


def answer(said):
    e = find(said)
    return (HOW[e["kind"]] % (e["name"], e["text"]), e) if e else (NONE, None)
