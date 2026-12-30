"""ear.py - rooms and voices for main/ear.cpp

Does he hear his name, and does he notice when somebody stops talking?

    ~/homelab/robot/.venv/bin/python -I simulator/ear.py <folder with flash.bin> [part of a scene's name]

Nothing sounds, and nobody is recorded. The rooms are noise made of numbers, every pitch as loud as the robot measured it in two real rooms, one of them with a hum, and the voices are the Mac's, spoken
into files. A scene lasts three quarters of a minute and always comes out the same, so when one gets worse, it was the change. What it can not tell: how loud his neck is, how a real loudspeaker
bends a sound, and what people do. For that somebody has to talk to the real one (../README.md, "His ear")."""
import array
import hashlib
import re
import statistics
import subprocess
import sys
import threading
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

RATE, PIECE = 16000, 512                                                        # numbers a second, and in 32 ms
LONG = RATE * 47 // PIECE * PIECE                                               # of a scene. With both channels it just fits behind the listener's data
SOUND = 0xB00000                                                                # there in the pretend flash
CALLERS = ["Samantha", "Daniel", "Karen", "Moira", "Fred", "Tessa", "Rishi", "Kathy", "Eddy (English (US))", "Flo (English (US))", "Reed (English (US))", "Sandy (English (US))"]
QUESTIONS = ["What's the weather going to be like this afternoon?", "When is the next train?", "Can you tell me something interesting about owls?", "Set a timer for ten minutes.",
             "How many legs does a spider have?", "Who was the first person on the moon?"]
HIS = ("The sky looks blue because sunlight bumps into tiny molecules of air. Blue light has a short wave, so it is scattered much more than red light. That scattered blue comes to your eyes from every corner "
       "of the sky. At sunset the light has to travel through a lot more air, and most of the blue is lost on the way. What is left are the warm colors, orange and red. On the moon there is no air at all, so the "
       "sky up there is always black, even in the middle of the day. And if you ever go very high up in a plane, you can see how the blue gets darker and darker, because there is less and less air above you.")
PITCHES = [20, 125, 250, 500, 1000, 2000, 4000, 8000]                           # Hz. Between two of them a room is so many dB softer than the loudest number:
QUIET = [-80, -89, -87, -88, -87, -89, -87.5]
HUMS = [-62.8, -68.2, -73.2, -74.7, -77.5, -72.6, -70.9]                        # something hums there all day, 17 dB louder than the silence of the other
DEEPER = [-54.8, -60.2, *HUMS[2:]]                                              # the same with more deep notes, as from a bigger fan
RUMBLE = [-48, -58, -80, -85, -87, -88, -87]                                    # cars, or somebody walks upstairs
SCENES = [  # name, the room, so loud are the voices, so much louder is his own (None: he is silent); at least so many of the calls he has to hear; at most so much of the silence may be a voice for him,
    # and at least so much of the questions has to be one
    ("a quiet room, from near", QUIET, -50, None, 6, .02, .9),
    ("a quiet room, from far", QUIET, -64, None, 6, .02, .9),
    ("a room that hums, from near", HUMS, -50, None, 6, .05, .9),
    ("a room that hums, a soft voice", HUMS, -59, None, 6, .05, .9),
    ("a deeper hum, a soft voice", DEEPER, -59, None, 5, .05, .8),
    ("a hum ten times as strong", [v + 10 for v in HUMS], -47, None, 6, .05, .9),
    ("a deep rumble, a soft voice", RUMBLE, -59, None, 6, .05, .9),
    ("while he talks, 10 dB louder than they", QUIET, -45, 10, 11, None, None),
    ("while he talks, 25 dB louder than they", QUIET, -50, 25, 9, None, None),
    ("while he talks, 35 dB louder than they", QUIET, -60, 35, 2, None, None),
]
work = Path(sys.argv[1]).resolve()
(work / "voices").mkdir(exist_ok=True)
speaks = threading.Lock()


def loud(db):
    return 32768 * 10 ** (db / 20)


def say(voice, text, rate=170):
    """What one of the Mac's voices says, without a sound"""
    file = work / "voices" / (hashlib.sha1(f"{voice} {rate} {text}".encode()).hexdigest()[:16] + ".wav")
    with speaks:                                                                # three scenes are made at the same time, and some need the same voice
        if not file.exists():
            subprocess.run(["/usr/bin/say", "-v", voice, "-r", str(rate), "-o", str(file) + ".new", "--file-format=WAVE", f"--data-format=LEI16@{RATE}", text], check=True, timeout=90)
            Path(str(file) + ".new").rename(file)
    with wave.open(str(file)) as f:
        x = np.array(array.array("h", f.readframes(f.getnframes())), float)
    there = np.flatnonzero(np.abs(x) > np.abs(x).max() / 40)
    return x[there[0]:there[-1] + 1]


def as_loud(x, db):
    """The loud parts of it, on the average, become so loud"""
    around = np.sqrt(np.convolve(x ** 2, np.ones(4000) / 4000, "same"))
    return x * loud(db) / np.median(around[around > around.max() / 4])


def room(levels, dice):
    """Noise, and it swells a bit, as fans and fridges do"""
    noise, pitch, out = np.fft.rfft(dice.normal(0, 1, LONG)), np.fft.rfftfreq(LONG, 1 / RATE), np.zeros(LONG)
    for low, high, db in zip(PITCHES, PITCHES[1:], levels):
        x = np.fft.irfft(np.where((pitch >= low) & (pitch < high), noise, 0), LONG)
        out += x * loud(db) / np.sqrt(np.mean(x ** 2))
    t = np.arange(LONG) / RATE
    return out * (1 + .12 * np.sin(2 * np.pi * .7 * t) + .1 * np.sin(2 * np.pi * 7.3 * t))


def echo(x, db, slow, dice, direct=0):
    """The same sound in a room: at once, and then once more from everywhere"""
    t = np.arange(4000)
    late = dice.normal(0, 1, 4000) * np.exp(-t / slow) * (t > 40)
    way = late / np.sqrt(np.sum(late ** 2)) * 10 ** (db / 20)
    way[direct] += 1
    size = len(x) + len(way)
    return np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(way, size), size)[:len(x)]


def scene(number):
    """The two channels as his chip gets them, and who says what at which time"""
    name, levels, db, his, *_ = SCENES[number]
    dice = np.random.default_rng(number)
    people, what, at, k = np.zeros(LONG), [], 2 * RATE, 0
    while True:
        words = [("name", "Hi, Stack Chan!")] + ([("question", QUESTIONS[k % len(QUESTIONS)])] if his is None else [])
        now = [(kind, as_loud(say(CALLERS[(k + number) % len(CALLERS)], text), db)) for kind, text in words]
        pauses = [RATE, int(2.4 * RATE)] if his is None else [2 * RATE]
        if at + sum(len(x) for _, x in now) + sum(pauses) > LONG:
            break
        for (kind, x), pause in zip(now, pauses):
            people[at:at + len(x)] = x
            what.append((kind, at / RATE, (at + len(x)) / RATE))
            at += len(x) + pause
        k += 1
    speaker = np.zeros(LONG)
    if his is not None:                                                         # his loudspeaker is small and close: it bends the loudest moments, and nearly all goes straight into his ear
        x = np.concatenate([say("Samantha", HIS, 175), np.zeros(LONG)])[:LONG]
        speaker = np.round(np.clip(as_loud(x, -15), -32768 * .4, 32768 * .4))
        bent = np.tanh(speaker / 32768 * BENT) / BENT * 32768
        people = people + as_loud(echo(bent, -22, 1400., dice, 12), db + his)
    ear = echo(people, -6, 900., dice) if his is None else people
    both = np.empty(2 * LONG, "<i2")
    both[0::2], both[1::2] = np.clip(np.round(ear + room(levels, dice)), -32768, 32767), speaker
    return np.array([LONG // PIECE, 0, 0, 0], "<i4").tobytes() + both.tobytes(), what


BENT = 1.5


def play(number):
    """One simulated chip hears one scene"""
    sound, what = scene(number)
    place = work / str(number)
    place.mkdir(exist_ok=True)
    flash = bytearray((work / "flash.bin").read_bytes())
    flash[SOUND:SOUND + len(sound)] = sound
    (place / "flash.bin").write_bytes(flash)
    chip = subprocess.run(["docker", "run", "--rm", "--network", "none", "--cpus", "1.5", "-v", f"{place}:/work", "boop-simulator-slow", "timeout", "240", "qemu-system-xtensa", "-nographic", "-machine", "esp32s3", "-m", "8M",
                           "-drive", "file=/work/flash.bin,if=mtd,format=raw", "-global", "driver=timer.esp32s3.timg,property=wdt_disable,value=true", "-semihosting", "-no-reboot"], capture_output=True)
    (place / "flash.bin").unlink()
    text = re.sub(r"\x1b\[[0-9;]*m", "", (chip.stdout + b"\n" + chip.stderr).decode(errors="replace").replace("\r", ""))
    (place / "ear.log").write_text(text)
    return judge(number, what, text), text


def judge(number, what, text):
    name, _, _, his, calls, silence, words = SCENES[number]
    names = [int(x) * PIECE / RATE for x in re.findall(r"^NAME (\d+)", text, re.M)]
    row = "".join(x for _, x in sorted((int(a), b) for a, b in re.findall(r"^ROW (\d+) ([S.]+)$", text, re.M)))
    if "\nDONE" not in text or len(row) != LONG // PIECE:
        return False, f"{name}: the chip did not come to the end. {text[-600:]}"
    called = [(a, b) for kind, a, b in what if kind == "name"]
    sure = [next((t - b for t in names if a < t < b + 1.2), None) for a, b in called]
    wrong = sum(not any(a < t < b + 1.2 for a, b in called) for t in names)
    heard = [t for t in sure if t is not None]
    ok = len(heard) >= calls and not wrong
    line = "his name %2d of %2d%s%s" % (len(heard), len(called), ", sure of it %.2f s %s its end" % (abs(statistics.median(heard)), "after" if statistics.median(heard) >= 0 else "before") if heard else "", ", %d by mistake" % wrong if wrong else "")
    if silence is not None:                                                     # how long after the last word does he know, and how much of the silence does he take for a voice?
        piece = PIECE / RATE
        late, voice, much = [], 0, 0
        for (kind, a, b), after in zip(what, [a for _, a, _ in what[1:]] + [LONG / RATE]):
            rest = row[int(b / piece):int(after / piece)]
            q = re.search(r"\.{6}", rest)
            late.append(q.start() * piece if q and "S" in row[int(a / piece):int(b / piece) + 6] else None)
            voice, much = voice + rest[20:].count("S"), much + len(rest[20:])
        known = [t for t in late if t is not None]
        inside = [row[int((a + .35) / piece):int((b - .15) / piece)] for kind, a, b in what if kind == "question"]                       # it may take a moment until he is sure
        told_, hole = sum(x.count("S") for x in inside) / sum(map(len, inside)), max(len(x) for i in inside for x in re.findall(r"\.*", i)) * piece
        ok = ok and len(known) == len(late) and max(known) < 1 and voice <= silence * much and told_ >= words
        line += ";  %.0f %% of the questions were a voice for him, the longest hole %.2f s" % (100 * told_, hole)
        line += ";  they stop %2d of %2d%s, and %.0f %% of the silence" % (len(known), len(late), ", known after %.2f s, at most %.2f" % (statistics.median(known), max(known)) if known else "", 100 * voice / much)
    else:
        told = re.search(r"in his ear (-?\d+) dB.*after the filter (-?\d+) dB", text)
        line += ";  his own voice: %s dB in his ear, %s behind the filter" % (told[1], told[2]) if told else ""
    return ok, f"{name}:  {line}"


wanted = [i for i, s in enumerate(SCENES) if len(sys.argv) < 3 or sys.argv[2] in s[0]]
bad = 0
with ThreadPoolExecutor(3) as pool:
    for (ok, line), text in pool.map(play, wanted):
        bad += not ok
        print("good   " if ok else "WRONG  ", line, sep="", flush=True)
print("%s, %d scenes. All of it: %s/<number>/ear.log" % ("ALL GOOD" if not bad else "%d WRONG" % bad, len(wanted), work))
sys.exit(bad != 0)
