"""A pretend app/spotify for the tests: the same commands and the same answers, but no app, no account and no sound. Not a test itself.

  pretend_spotify.py <file for the commands it got> <closed, open, missing, forbidden, asking or quiet>
asking: macOS still asks the person; half a second after the first wish they click Allow.
"""
import json, sys, threading, time
SONGS = {"spotify:track:Espresso00000000000001": ("Espresso", "Sabrina Carpenter", "Short n' Sweet"), "spotify:playlist:other": ("Clocks", "Coldplay", "A Rush of Blood to the Head")}
QUEUE = [("Dreams", "Fleetwood Mac", "Rumours"), ("Valerie", "Amy Winehouse", "Version"), ("Dreams", "Fleetwood Mac", "Rumours")]
notes, mood = open(sys.argv[1], "a", buffering=1), sys.argv[2]
state, song, number, volume, chosen, at, since = "stopped", None, 0, 60, None, 0.0, 0.0


def tell(**what):
    print(json.dumps(what), flush=True)


def now(everything=False, **more):
    """What the app tells the whole Mac by itself; volume and picture only when somebody looks."""
    if state == "stopped":
        return tell(state=state, **({"volume": chosen or volume} if everything else {}))
    where = at + (time.time() - since if state == "playing" else 0)
    tell(state=state, title=song[0], artist=song[1], album=song[2], id=song[3], length=175.0, at=round(where, 1),
         **({"volume": chosen or volume, "art": "https://i.scdn.co/image/ab67616d0000b273" + "%024x" % (len(song[0]) + number)} if everything else {}), **more)


def begin(what, where, new=False):
    global state, song, at, since
    state, song, at, since = "playing", (*what, where), 0.0, time.time()
    now(True, new=True) if new else now()                     # a list is told when it is there, a song at once


def allow(where):
    global mood
    mood = "open"
    begin(SONGS["spotify:playlist:other"], "spotify:track:Clocks0000000000000001")
    now(True)


tell(app="missing" if mood == "missing" else "open" if mood in ("open", "forbidden", "asking") else "closed")
for line in sys.stdin:
    word, *rest = line.split()
    notes.write(line)
    if mood == "asking":
        tell(failed=word, code=-1744) if word in ("look", "track") else None
        threading.Timer(0.5, allow, rest[:1]).start() if word == "track" else None
    elif word == "look":
        tell(failed="look", code=-1743) if mood == "forbidden" else now(True)
    elif mood in ("missing", "forbidden"):
        tell(app="missing") if mood == "missing" else tell(failed=word, code=-1743)
    elif word == "track" and mood != "quiet":
        number += 1
        begin(SONGS.get(rest[0], SONGS["spotify:playlist:other"]), rest[0] if rest[0].startswith("spotify:track:") else "spotify:track:Clocks%016d" % number, not rest[0].startswith("spotify:track:"))
    elif word == "dance" and mood != "quiet":                 # one song from one second on, and then the list behind it
        begin(SONGS.get(rest[0], ("A Song to Dance", "Somebody", "Album")), rest[0], True)
        at = float(rest[1])
        tell(clock=at, when=since, took=0.01, id=rest[0])
    elif word == "open":
        tell(app="open")
    elif word == "where" and state == "playing":
        tell(clock=at + time.time() - since, when=time.time(), took=0.01, id=song[3])
    elif word == "hunt":                                      # the singer's list has "Clocks" in it, and nothing else
        begin(SONGS["spotify:playlist:other"] if rest[1] == "clocks" else ("Yellow", "Coldplay", "Parachutes"), "spotify:track:Hunted0000000000000001", True)
    elif word == "again" or word == "back" and at + time.time() - since > 3:
        at, since = 0.0, time.time()                          # the app itself tells nobody that the same song begins again
        now(True)
    elif word in ("next", "back", "before") and song:
        number += 1 if word == "next" else -1
        begin(QUEUE[number % 3], "spotify:track:Queue%017d" % number)
    elif word == "drift":                                     # only for tests: the person drags the song and the volume in the app's own window
        at, since, volume, chosen = float(rest[0]), time.time(), int(rest[1]), int(rest[1]) if chosen is not None else None
        now(True)
    elif word == "pause" and state == "playing":
        state, at = "paused", at + time.time() - since
        now()
    elif word == "play" and song:
        state, since = "playing", time.time()
        now()
    elif word == "volume":
        chosen, volume = (int(rest[0]) if chosen is not None else None), int(rest[0])
    elif word == "part":
        chosen = None if rest[0] == "100" else chosen or volume
notes.write("the end\n")
