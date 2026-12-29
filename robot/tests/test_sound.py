"""Tests the robot's sounds without playing any: every effect and every background loop is made and measured.
Run: .venv/bin/python tests/test_sound.py              everything, about 20 seconds (four jobs at a time)
     .venv/bin/python tests/test_sound.py loops        only one kind: effects, loops, names"""
import os, shutil, sys, tempfile, time, traceback, wave
os.environ["ROBOT_SILENT"] = "1"
OWN = None if os.environ.get("ROBOT_DATA") else tempfile.mkdtemp(prefix="beep-sounds-")      # never the robot's real folder
if OWN:
    os.environ["ROBOT_DATA"] = OWN
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import numpy as np
import audio, synth
bad = 0


def check(name, ok, note=""):
    global bad
    bad += not ok
    print(("ok    " if ok else "WRONG ") + name + (("  " + str(note)[:700]) if note else ""), flush=True)


# ---------------------------------------------------------------- measuring
def basics(path):
    with wave.open(str(path)) as w:
        form = (w.getnchannels(), w.getsampwidth(), w.getframerate())
    x = synth.read(path)
    edge = 3
    heard = synth.ear(x)                                         # loudness as the ear hears it. The robot's speech: about .11 on average, .13 in its loudest moment
    return x, dict(form=form, seconds=len(x) / synth.SR, peak=float(np.abs(x).max()), average=synth.rms(heard), loudest=synth.loudness(heard), quiet=float(max(np.abs(x[:edge]).max(), np.abs(x[-edge:]).max())),
                   flat=int((np.abs(x) > .985).sum()), step=float(np.abs(np.diff(x)).max()))


# ---------------------------------------------------------------- making (in four helper processes)
def make(job):
    kind, name = job
    began = time.time()
    try:
        out = {"effects": an_effect, "loops": a_loop}[kind](name)
    except Exception:
        out = dict(error=" / ".join(traceback.format_exc().strip().splitlines()[-3:]))
    return kind, name, time.time() - began, out


def an_effect(name):
    return basics(synth.effect(name))[1]


def a_loop(name):
    x, d = basics(synth.ambient(name))
    w = synth.SR // 20
    level = np.log(np.sqrt((x[:len(x) // w * w].reshape(-1, w) ** 2).mean(1)) + .01)                     # every 50 ms
    d.update(jump=float(abs(x[0] - x[-1])), usual=float(np.quantile(np.abs(np.diff(x)), .999)), swell=float(abs(level[0] - level[-1])), swells=float(np.abs(np.diff(level)).max()))
    return d


# ---------------------------------------------------------------- judging
def common(kind, name, d, took, loud, lengths, limit):
    """Rules for every sound. loud: (measure, least, most)"""
    if "error" in d:
        check("%s: %s" % (kind, name), False, d["error"])
        return False
    how, least, most = loud
    wrong = [text for text, is_wrong in (
        ("not 16-bit mono at %d" % synth.SR, d["form"] != (1, 2, synth.SR)), ("peak %.2f" % d["peak"], not .2 < d["peak"] < .72), ("%d samples at the limit" % d["flat"], d["flat"] > 0),
        ("too %s: %s loudness %.3f" % ("quiet" if d[how] <= least else "loud", how, d[how]), not least < d[how] < most), ("%.1f s long" % d["seconds"], not lengths[0] <= d["seconds"] <= lengths[1]), ("%.1f s to make" % took, took > limit),
        ("starts or ends with a click (%.3f)" % d["quiet"], kind != "loop" and d["quiet"] > .03)) if is_wrong]
    d["line"] = "%5.1f s, peak %.2f, %s loudness %.3f, made in %.1f s" % (d["seconds"], d["peak"], how, d[how], took)
    if wrong:
        check("%s: %s" % (kind, name), False, "; ".join(wrong) + "  (" + d["line"] + ")")
    return not wrong


def judge(kind, name, took, d):
    if kind == "effects" and common("effect", name, d, took, ("loudest", .06, .2), (.08, 8), 6):
        check("effect: " + name, True, d["line"])
    if kind == "loops" and common("loop", name, d, took, ("average", .02, .07), (45, 80), 10):
        check("loop: " + name, d["jump"] <= 1.2 * d["usual"] and d["swell"] <= 1.05 * d["swells"], d["line"] + ", step at the seam %.4f (elsewhere up to %.4f), change in loudness at the seam %.1f dB (elsewhere up to %.1f)" % (
            d["jump"], d["usual"], 8.7 * d["swell"], 8.7 * d["swells"]))


def names():
    for call in (lambda: synth.effect("no such sound"), lambda: synth.ambient("no such sound")):
        try:
            call()
            check("an unknown name is refused", False)
        except KeyError:
            check("an unknown name is refused", True)
    check("110 beats a minute for CPR, without a gap", basics(synth.beat())[1]["seconds"] == 60.0)
    for kind, have, need in (("effects", synth.EFFECTS, "drumroll, tada, sad trombone, rimshot, applause, laser, boing, ding, buzzer, whoosh, magic, heartbeat, thunder, creaky door, explosion, fireworks, spaceship, beep boop, countdown, level up, coin, game over, "
                              "record scratch, party horn, ticking clock, crickets, train whistle, bicycle bell, fart, footsteps, wind up, glasses, snore"), ("loops", synth.AMBIENT, "rain, ocean, fireplace, wind, night, brown noise, spaceship, purring cat, birds, train, underwater")):
        missing = [n for n in need.split(", ") if n not in have]
        check("all the promised %s are there" % kind, not missing, "%d of them %s" % (len(have), missing or ""))


if __name__ == "__main__":
    began = time.time()
    lists = {"loops": synth.AMBIENT, "effects": synth.EFFECTS}
    chosen = [a for a in sys.argv[1:] if a in lists or a == "names"] or [*lists, "names"]
    try:
        with ProcessPoolExecutor(4, initializer=os.nice, initargs=(10,)) as pool:      # politely: everything else on this Mac goes first
            made = pool.map(make, [(k, n) for k in lists if k in chosen for n in lists[k]])                 # the longest jobs start first
            if "names" in chosen:
                names()                                          # while the helpers are busy
            for kind, name, took, d in made:
                judge(kind, name, took, d)
        real = Path(__file__).resolve().parent.parent / "data"
        check("nothing was written to the robot's own folder", audio.CACHE.resolve() != (real / "audio").resolve(), audio.CACHE)
    finally:
        if OWN:
            shutil.rmtree(OWN, ignore_errors=True)
    print("%s, %.0f seconds" % ("ALL GOOD" if not bad else "%d WRONG" % bad, time.time() - began))
    sys.exit(bool(bad))
