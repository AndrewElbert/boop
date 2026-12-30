"""synth.py - every sound effect and calm background sound the robot uses, made from scratch with numpy.

  effect("drumroll")   a short sound       -> path of a WAV file
  ambient("rain")      a 60-second loop    -> path of a WAV file

Nothing is downloaded and nothing is played here: audio.py plays the files. A sound is made the first time somebody asks for
it (well under a second for effects, a few seconds for the loops) and then kept in audio.CACHE.
After changing how something sounds, raise VERSION, so new files are made.

Real music comes from Spotify (spotify.py). The tunes and songs this file once made are in Git, tag boop-with-music.
Short melodies in effects are written as text: "A4:1 C5:.5 r:.5" is note name and length in beats; r is a rest.
"""
import os
import threading
import time
import wave
import zlib
from functools import lru_cache

import numpy as np

import audio

VERSION = 2
SR = 32000
PEAK = 0.70                 # the loudest any sample may be: about -3 dB
TAU = 2 * np.pi


# ================================================================ small tools
def _n(seconds):
    return max(1, int(round(seconds * SR)))


def _t(seconds):
    return np.arange(_n(seconds)) / SR


def _rng(name):
    """The same name always gives the same 'random' sound."""
    return np.random.default_rng(zlib.crc32(str(name).encode()))


def _sin(freq, seconds=None):
    """A sine wave. freq is a number, or an array with one frequency per sample."""
    if np.ndim(freq):
        return np.sin(TAU * np.cumsum(freq) / SR)
    return np.sin(TAU * freq * _t(seconds))


def _glide(a, b, seconds, curve=1.0):
    """A frequency that moves from a to b."""
    u = np.linspace(0, 1, _n(seconds)) ** curve
    return a * (b / a) ** u


def _die(seconds, tau, attack=.002):
    """Fast attack, then dying away."""
    t = _t(seconds)
    return np.minimum(1, t / attack) * np.exp(-t / tau)


def _gate(n, hold, attack=.004, release=.05):
    """On for `hold` seconds with soft edges, for a sound of n samples."""
    t = np.arange(n) / SR
    return np.clip(t / attack, 0, 1) * np.clip(1 - (t - hold) / release, 0, 1) ** 2


def _good(n):
    """The next length that the Fourier transform handles quickly (only small factors)."""
    best = 1 << int(np.ceil(np.log2(max(n, 2))))
    for a in (3, 5, 9, 15, 25, 27, 45):
        best = min(best, a << max(0, int(np.ceil(np.log2(n / a)))))
    return best


def _shape(x, curve, loop=False):
    """Make each range of pitches louder or softer. curve: frequencies -> how much of each to keep. Long sounds are done in pieces: much faster."""
    n = len(x)
    if loop or n < 150000:
        size = n if loop else _good(n + 4096)
        return np.fft.irfft(np.fft.rfft(x, size) * curve(np.fft.rfftfreq(size, 1 / SR)), size)[:n]
    edge, size = 6144, 1 << 16
    step = size - 2 * edge
    padded = np.zeros(-(-n // step) * step + 2 * edge, np.float32)
    padded[edge:edge + n] = x
    pieces = np.lib.stride_tricks.sliding_window_view(padded, size)[::step]
    keep = curve(np.fft.rfftfreq(size, 1 / SR)).astype(np.float32)
    return np.fft.irfft(np.fft.rfft(pieces) * keep, size)[:, edge:edge + step].reshape(-1)[:n].astype(float)


def _band(x, lo=None, hi=None, steep=4, loop=False):
    """Keep only the frequencies between lo and hi."""
    def curve(q):
        keep = np.ones(len(q))
        if hi:
            keep /= np.sqrt(1 + (q / hi) ** (2 * steep))
        if lo:
            r = (q / lo) ** steep
            keep *= r / np.sqrt(1 + r * r)
        return keep
    return _shape(x, curve, loop)


def _noise(seconds, rng, lo=None, hi=None, steep=4):
    x = _band(rng.standard_normal(_n(seconds)), lo, hi, steep)
    return x / (np.abs(x).max() + 1e-9)


def _put(buf, x, at, gain=1.0):
    """Add sound x into buf, starting at `at` seconds."""
    i = int(round(at * SR))
    if i < 0:
        x, i = x[-i:], 0
    n = min(len(x), len(buf) - i)
    if n > 0:
        buf[i:i + n] += x[:n] * gain
    return buf


def _seq(seconds, *items):
    """Several sounds in one: items are (start, sound) or (start, sound, gain)."""
    buf = np.zeros(_n(seconds))
    for at, x, *gain in items:
        _put(buf, x, at, gain[0] if gain else 1.0)
    return buf


@lru_cache(maxsize=8)
def _hall(length, tone):
    rng = _rng("hall")
    t = _t(length)
    x = _band(rng.standard_normal(len(t)) * np.exp(-t / (length / 5)), 180, tone, 1)
    x[:_n(.008)] = 0
    return x / np.sqrt((x ** 2).sum())


def _ringing(x, ir):
    """Every moment of x rings on in the room (a convolution), as long as x and ir together."""
    n, m = len(x), len(ir)
    if n < 4 * m:
        size = _good(n + m)
        return np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(ir, size), size)[:n + m]
    size = 1 << int(np.ceil(np.log2(4 * m)))
    step = size - m
    pieces = np.zeros((-(-n // step), step), np.float32)
    pieces.reshape(-1)[:n] = x
    rung = np.fft.irfft(np.fft.rfft(pieces, size) * np.fft.rfft(ir.astype(np.float32), size), size)
    out = np.zeros(len(pieces) * step + m)
    for k, piece in enumerate(rung):
        out[k * step:k * step + size] += piece
    return out[:n + m]


def _echo(x, amount=.25, length=1.6, tone=4500, keep=True):
    """A room around the sound. keep: leave space at the end for the room to fade out."""
    ir = _hall(length, tone)
    y = np.concatenate([x, np.zeros(len(ir))]) + _ringing(x, ir) * amount * 1.8
    return y if keep else y[:len(x)]


def loudness(x, window=.4):
    """Loudness of the loudest moment: the RMS of the strongest 0.4 seconds."""
    w = _n(window)
    c = np.concatenate([[0], np.cumsum(np.concatenate([np.asarray(x, float), np.zeros(w)]) ** 2)])
    return float(np.sqrt((c[w:] - c[:-w]).max() / w))


def rms(x):
    return float(np.sqrt(np.mean(np.asarray(x, float) ** 2)))


def ear(x):
    """The sound as our ears weigh it: deep rumble counts less, the middle counts most (the usual A curve)."""
    def curve(f):
        q = f * f
        return 1.26 * 12194 ** 2 * q * q / ((q + 20.6 ** 2) * np.sqrt((q + 107.7 ** 2) * (q + 737.9 ** 2)) * (q + 12194 ** 2) + 1e-9)
    return _shape(x, curve)


def _overtones(x, amount):
    """A small speaker cannot play deep tones. Add their overtones, and the ear fills in the deep tone by itself. Small radios use this trick too."""
    low = _band(x, 35, 170, 2)
    top = np.abs(low).max() + 1e-9
    return x + amount * top * _band(np.tanh(5 * low / top) + .6 * np.abs(low / top), 170, 1200, 2)


def _finish(x, loud=.15, measure=loudness, fade=.004, loop=False, drive=3.5, least=.5, deep=0.0):
    """Everything as loud as the robot's speech for the ear, no clipping, no clicks. Gentle rounding of the peaks, like a real speaker.
    loud: the loudness to reach, measured as the ear hears it. least: how far very deep sounds may be turned up to get there. deep: overtones for small speakers."""
    x = np.asarray(x, float)
    x = x - x.mean() if loop else _band(x, 28, None, 2)
    if deep:
        x = _overtones(x, deep)
    x = x / (np.abs(x).max() + 1e-9)
    loud = loud / np.clip(measure(ear(x)) / measure(x), least, 1.35)
    lo, hi = .02, drive
    some = x[::5] if measure is rms and len(x) > 200000 else x                # every fifth sample is enough for an average
    for _ in range(12):
        mid = (lo * hi) ** .5
        if measure(PEAK * np.tanh(mid * some)) < loud:
            lo = mid
        else:
            hi = mid
    y = PEAK * np.tanh(hi * x)
    if not loop:
        a, b = _n(.002), min(_n(fade * 5), len(y) // 4)
        y[:a] *= np.linspace(0, 1, a)
        y[-b:] *= np.linspace(1, 0, b) ** 2
    return y


# ================================================================ files
_locks, _guard = {}, threading.Lock()


def _lock(name):
    with _guard:
        return _locks.setdefault(name, threading.Lock())


def write(path, x):
    """Save as 16-bit mono, through a temporary file, so nobody ever plays half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".%d.part" % threading.get_ident())
    with wave.open(str(part), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
    os.replace(part, path)
    return path


def read(path):
    with wave.open(str(path)) as w:
        return np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float) / 32768


def _drop_old(kind, version):
    """Remove files that an older version of this program made. Only our own kinds of files, and never fresh ones."""
    for p in audio.CACHE.glob(kind + "[0-9]*-*"):
        if not p.name.startswith("%s%d-" % (kind, version)):
            try:
                if time.time() - p.stat().st_mtime > 600:
                    p.unlink()
            except OSError:
                pass                                             # somebody else was faster


def _file(kind, name, make):
    path = audio.CACHE / ("%s%d-%s.wav" % (kind, VERSION, name.replace(" ", "_")))
    with _lock(path.name):
        if not path.exists():
            write(path, make())
            _drop_old(kind, VERSION)
    return path


# ================================================================ notes and instruments
STEP = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def midi(name):
    """'A4' -> 69, 'Bb3' -> 58, 'F#5' -> 78"""
    k = STEP[name[0]]
    rest = name[1:]
    while rest[0] in "#b":
        k += 1 if rest[0] == "#" else -1
        rest = rest[1:]
    return 12 * (int(rest) + 1) + k


def hz(m):
    return 440.0 * 2 ** ((np.asarray(m, float) - 69) / 12)


def notes(text):
    """'A4:1 r:.5' -> [(69, 1.0), (None, .5)]"""
    out = []
    for item in text.replace("|", " ").split():
        name, _, length = item.partition(":")
        out.append((None if name == "r" else midi(name), float(length or 1)))
    return out


_kept = lru_cache(maxsize=16)                                    # the same note often comes several times in one effect


def _wave(f, n, bright, dark, close, kind="saw", vibrato=0.0, top=26, delay=.18):
    """A rich tone made of harmonics. It starts bright and gets darker, like a real string or horn."""
    t = np.arange(n) / SR
    phase = TAU * f * t
    if vibrato:
        phase += vibrato * .0578 * f / 5.6 * np.sin(TAU * 5.6 * t) * np.clip((t - delay) / .2, 0, 1)
    cut = dark + (bright - dark) * np.exp(-t / close)
    # sin(2p), sin(3p)... by turning one circle again and again, and the darkness (h, h^4, h^9...) by multiplying: five times faster than sin and exp
    turn, now = np.exp(1j * phase).astype(np.complex64), np.ones(n, np.complex64)
    h = np.exp(-(f / cut) ** 2).astype(np.float32)
    square, step, soft = h * h, h.copy(), np.ones(n, np.float32)
    out = np.zeros(n, np.float32)
    for k in range(1, min(top, int(.44 * SR / f)) + 1):
        now *= turn
        soft *= step
        step *= square
        if kind == "square" and k % 2 == 0:
            continue
        a = np.sin(np.pi * k * .25) / k * 1.4 if kind == "p25" else 1 / k
        out += np.float32(a) * now.imag * soft
    return out.astype(float) * .8


@_kept
def tuba(m, s):
    n = _n(s + .07)
    return (_wave(hz(m), n, 700, 420, .1, top=9) + .5 * _sin(hz(m), n / SR)) * _gate(n, s, .022, .07) * .85


@_kept
def bell(m, s):             # glockenspiel
    t, f = _t(1.5), hz(m)
    x = sum(a * np.sin(TAU * f * r * t) * np.exp(-t / d) for r, a, d in ((1, 1, .55), (2.76, .35, .22), (5.40, .16, .09), (8.93, .05, .05)) if f * r < 14500)
    return x * np.minimum(1, t / .001) * .8


@_kept
def box(m, s):              # music box
    t, f = _t(1.9), hz(m)
    x = sum(a * np.sin(TAU * f * r * t) * np.exp(-t / d) for r, a, d in ((1, 1, .7), (2.0, .28, .4), (3.01, .22, .2), (6.2, .08, .06)) if f * r < 14500)
    return x * np.minimum(1, t / .0015) * .8


@_kept
def brass(m, s):
    n = _n(s + .08)
    t = np.arange(n) / SR
    rise = 1 - np.exp(-t / .035)
    soft, hard = _wave(hz(m), n, 900, 900, 1, vibrato=.10), _wave(hz(m) * 1.002, n, 3400, 2300, .25, vibrato=.12)
    return (soft * (1 - rise) + hard * rise) * _gate(n, s, .018, .08) * .85


@_kept
def strings(m, s):
    n = _n(s + .22)
    x = sum(_wave(hz(m) * d, n, 2700, 2300, .5, vibrato=v, top=18) for d, v in ((.9965, .10), (1.0, .16), (1.0042, .12)))
    return x * _gate(n, s, .05, .22) * .42


@_kept
def flute(m, s):
    n = _n(s + .07)
    t = np.arange(n) / SR
    f = hz(m) * (1 + .005 * np.sin(TAU * 5.1 * t) * np.clip((t - .15) / .2, 0, 1))
    p = TAU * np.cumsum(f) / SR
    return (np.sin(p) + .32 * np.sin(2 * p) + .1 * np.sin(3 * p) + .05 * _noise(n / SR, _rng(m), 1500, 6000)) * _gate(n, s, .03, .07) * .65


@_kept
def organ(m, s):
    n = _n(s + .03)
    t = np.arange(n) / SR
    x = sum(a * np.sin(TAU * hz(m) * r * t) for r, a in ((.5, .5), (1, 1), (2, .6), (3, .35), (4, .25), (6, .12)) if hz(m) * r < 12000)
    return x * (1 + .12 * np.sin(TAU * 6.2 * t)) * _gate(n, s, .004, .03) * .45


@_kept
def choir(m, s):            # "aah"
    n = _n(s + .3)
    t = np.arange(n) / SR
    x = np.zeros(n)
    for d, v in ((.995, 5.1), (1.0, 5.6), (1.006, 6.0)):
        p = TAU * hz(m) * d * t + .10 * np.sin(TAU * v * t)
        for k in range(1, min(24, int(9000 / hz(m))) + 1):
            f = k * hz(m)
            a = np.exp(-((f - 760) / 260) ** 2) + .55 * np.exp(-((f - 1180) / 260) ** 2) + .22 * np.exp(-((f - 2750) / 420) ** 2) + .10 / k
            x += a * np.sin(k * p + k)
    return x * _gate(n, s, .09, .3) * .35


@_kept
def pulse(m, s):            # game console, main voice
    n = _n(s + .01)
    return _wave(hz(m), n, 9000, 9000, 1, "p25", .12) * np.exp(-np.arange(n) / SR / 1.1) * _gate(n, s, .001, .01)


# ---------------------------------------------------------------- drums
@lru_cache(maxsize=12)
def drum(name):
    r = _rng("drum " + name)
    if name == "kick":
        return _sin(46 + 120 * np.exp(-_t(.38) / .028)) * _die(.38, .13, .001) + .25 * _noise(.38, r, 1500, 6000) * _die(.38, .004, .0005)
    if name == "boom":
        return _sin(40 + 90 * np.exp(-_t(.7) / .04)) * _die(.7, .28, .001) + .2 * _noise(.7, r, 800, 5000) * _die(.7, .006, .0005)
    if name == "snare":
        return .55 * _sin(196 + 60 * np.exp(-_t(.25) / .01)) * _die(.25, .06) + .85 * _noise(.25, r, 1300, 9500, 2) * _die(.25, .075, .001)
    if name == "rim":
        return (_sin(1720, .06) + .7 * _sin(820, .06)) * _die(.06, .010, .0005) + .4 * _noise(.06, r, 2000, 8000) * _die(.06, .004, .0005)
    if name == "sleigh":
        t = _t(.30)
        return sum(np.sin(TAU * f * t + p) for f, p in zip((4120, 5230, 6170, 7340, 8410, 9870), r.uniform(0, 6, 6))) / 4 * (_die(.30, .055) + .5 * np.roll(_die(.30, .05), _n(.03)) * (t > .03)) * .55
    if name == "crash":
        return (_noise(2.2, r, 3200, None, 2) * _die(2.2, .55, .002) + .25 * _noise(2.2, _rng("c2"), 700, 5000, 2) * _die(2.2, .16)) * .9
    if name == "wood":
        return (_sin(1180, .08) + .5 * _sin(1890, .08)) * _die(.08, .014, .0005)
    if name == "tick":
        return (_noise(.03, r, 2500, 9000) + _sin(3100, .03)) * _die(.03, .004, .0003) * .8
    if name == "tom":
        return _sin(140 * (1 + .5 * np.exp(-_t(.45) / .03))) * _die(.45, .13, .001) + .12 * _noise(.45, r, 600, 4000) * _die(.45, .01)
    if name == "timpani":
        t = _t(1.5)
        return sum(a * np.sin(TAU * 98 * q * t * (1 + .03 * np.exp(-t / .04))) * np.exp(-t / d) for q, a, d in ((1, 1, .5), (1.5, .55, .35), (1.98, .4, .25), (2.44, .2, .15))) * np.minimum(1, t / .002) * .8
    raise KeyError(name)


# ================================================================ sound effects
def _vocal(freq, seconds, vowel, breath=.03, seed="v"):
    """A simple mouth: a buzzing tone through moving vowel shapes. vowel: [(time 0..1, f1, f2, open 0..1), ...]"""
    n = _n(seconds)
    f = np.asarray(freq, float)
    f = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(f)), f) if np.ndim(f) else np.full(n, f)
    phase, u = TAU * np.cumsum(f) / SR, np.linspace(0, 1, n)
    v = np.array(vowel, float)
    f1, f2, loud = (np.interp(u, v[:, 0], v[:, i]) for i in (1, 2, 3))
    out = np.zeros(n)
    for k in range(1, int(5200 / f.min()) + 1):
        h = k * f
        out += (np.exp(-((h - f1) / 170) ** 2) + .6 * np.exp(-((h - f2) / 230) ** 2) + .18 * np.exp(-((h - 2900) / 500) ** 2) + .03) * np.sin(k * phase) * (h < 6000)
    return (out + breath * _noise(seconds, _rng(seed), 900, 5000) * 3) * loud


def _claps(seconds, how_many, rng, shape):
    """A crowd clapping: many small claps at random moments. shape(u) says how busy the crowd is over time."""
    n = _n(seconds)
    out = np.zeros(n)
    for _ in range(7):                                       # seven kinds of hands
        c = _noise(.05, rng, rng.uniform(600, 1100), rng.uniform(2200, 4200), 2) * _die(.05, rng.uniform(.004, .009), .0006)
        at = rng.uniform(0, 1, how_many // 7)
        at = at[rng.uniform(0, 1, len(at)) < shape(at)]
        train = np.zeros(n)
        np.add.at(train, (at * (n - 1)).astype(int), rng.uniform(.2, 1, len(at)))
        size = 1 << int(np.ceil(np.log2(n + len(c))))
        out += np.fft.irfft(np.fft.rfft(train, size) * np.fft.rfft(c, size), size)[:n]
    return out


def _notes(line, instrument, bpm=120, gap=.95, tail=1.0, gain=1.0):
    """A short melody as one sound."""
    ns = notes(line)
    total = sum(d for _, d in ns) * 60 / bpm + tail
    buf, at = np.zeros(_n(total)), 0.0
    for m, d in ns:
        s = d * 60 / bpm
        if m is not None:
            _put(buf, instrument(m, round(s * gap, 3)), at, gain)
        at += s
    return buf


def _stack(names, instrument, seconds, tail=.4):
    x = np.zeros(_n(seconds + tail))
    for name in names.split():
        _put(x, instrument(midi(name), seconds), 0)
    return x


def _slide_whistle(a, b, seconds):
    f = _glide(a, b, seconds, 1.2) * (1 + .012 * np.sin(TAU * 7 * _t(seconds)))
    return (_sin(f) + .12 * np.sin(2 * TAU * np.cumsum(f) / SR) + .05 * _noise(seconds, _rng("sw"), 1500, 6000)) * _gate(_n(seconds), seconds - .05, .02, .05)


def _beeps(line, bpm=300, inst=pulse):
    return _notes(line, inst, bpm, .8, .05)


def _fx_drumroll():
    r, n = _rng("roll"), _n(2.3)
    x, at, i = np.zeros(_n(4.0)), 0.0, 0
    while at < 2.2:
        _put(x, drum("snare"), at + r.uniform(-.003, .003), (.22 + .6 * (at / 2.2) ** 1.5) * r.uniform(.8, 1.1))
        at += .046 if i % 2 else .040
        i += 1
    _put(x, drum("crash"), 2.3, 1.1)
    _put(x, drum("kick"), 2.3, 1.2)
    return _put(x, drum("snare"), 2.3, 1.0)


def _fx_applause():
    x = _claps(4.2, 4200, _rng("clap"), lambda u: np.clip(u / .12, 0, 1) * np.clip((1 - u) / .35, 0, 1))
    cheer = sum(_vocal([f, f * 1.25, f * 1.1], 1.6, [(0, 700, 1100, 0), (.3, 800, 1250, 1), (1, 600, 1000, 0)], .1, f) for f in (310, 392, 247, 440))
    whoop = _sin(_glide(900, 1900, .35, .7)) * _gate(_n(.35), .30, .04, .05)
    return _echo(_seq(4.4, (0, x), (.4, cheer, .10 * np.abs(x).max() / (np.abs(cheer).max() + 1e-9) * 6), (1.3, whoop, .14 * np.abs(x).max())), .25)


def _fx_boing():
    t = _t(1.1)
    f = 190 * (1 + .55 * np.exp(-t / .5) * np.sin(TAU * 11 * t * (1 + .4 * t))) + 90 * t
    return (_sin(f) + .4 * np.sin(2 * TAU * np.cumsum(f) / SR) + .15 * np.sin(3 * TAU * np.cumsum(f) / SR)) * _die(1.1, .38, .003)


def _fx_thunder():
    r = _rng("thunder")
    t = _t(4.5)
    crack = _noise(4.5, r, 300, 5000, 2) * (_die(4.5, .06, .001) + .7 * np.roll(_die(4.5, .08), _n(.11)) + .5 * np.roll(_die(4.5, .05), _n(.24)))
    slow = np.interp(t, np.linspace(0, 4.5, 28), r.uniform(.3, 1, 28))
    roll = _noise(4.5, _rng("t2"), 35, 260, 2) * slow * np.exp(-t / 1.5) * np.clip(t / .05, 0, 1)
    return crack * .5 + roll * 1.3


def _fx_door():
    r, t = _rng("door"), _t(2.4)
    speed = np.interp(t, [0, .3, .9, 1.4, 2.0, 2.4], [18, 42, 26, 55, 34, 12]) * (1 + .15 * np.interp(t, np.linspace(0, 2.4, 40), r.uniform(-1, 1, 40)))
    ticks = np.diff(np.floor(np.cumsum(speed) / SR * 3.2), prepend=0) > 0
    ring = sum(a * np.sin(TAU * f * _t(.05)) for f, a in ((640, 1), (1130, .8), (1720, .6), (2480, .4))) * _die(.05, .009, .0005)
    size = 1 << 18
    x = np.fft.irfft(np.fft.rfft(ticks * np.interp(t, [0, .2, 2.1, 2.4], [.2, 1, 1, 0]), size) * np.fft.rfft(ring, size), size)[:len(t)]
    return _echo(x, .3)


def _fx_explosion():
    r, t = _rng("boom"), _t(3.0)
    return (_noise(3.0, r, 30, 900, 1) * np.exp(-t / .55) * 1.2 + _noise(3.0, _rng("b2"), 600, 7000, 1) * np.exp(-t / .13) * .7 + _sin(38 + 80 * np.exp(-t / .1)) * np.exp(-t / .5)) * np.clip(t / .002, 0, 1)


def _fx_fireworks():
    r, items = _rng("fire"), []
    for at, pitch in ((0, 1.0), (.75, 1.25), (1.5, .85), (1.75, 1.5)):
        up = _sin(_glide(500 * pitch, 1700 * pitch, .55, .7) * (1 + .01 * np.sin(TAU * 25 * _t(.55)))) * np.linspace(.1, .5, _n(.55)) * _gate(_n(.55), .5, .05, .05)
        bang = _noise(1.4, r, 60, 1400, 1) * _die(1.4, .16, .002) * 1.3
        crackle = np.zeros(_n(1.4))
        for q in r.uniform(.12, 1.2, 60):
            _put(crackle, _noise(.012, r, 2500, 9000) * _die(.012, .003, .0003), q, r.uniform(.2, .8) * (1.3 - q))
        items += [(at, up, .5), (at + .55, bang), (at + .55, crackle, .6)]
    return _echo(_seq(4.0, *items), .3)


def _fx_scratch():
    r = _rng("scratch")
    speed = np.concatenate([_glide(1, 4.5, .09), _glide(4.5, .5, .13), _glide(.5, 5, .10), _glide(5, .25, .24)])
    n = len(speed)
    base = _wave(180, _n(1.5), 5000, 5000, 1, top=24) * .5 + _noise(1.5, r, 600, 7000, 1) * .8
    x = np.interp((np.cumsum(speed) % (len(base) - 2)), np.arange(len(base)), base)
    return _seq(.75, (0, x * np.interp(np.arange(n), [0, 300, n - 1500, n], [0, 1, .8, 0])), (.60, drum("tick"), .4))


def _fx_party_horn():
    n = _n(1.0)
    t = np.arange(n) / SR
    f = np.interp(t, [0, .08, .7, 1.0], [360, 470, 480, 300]) * (1 + .02 * np.sin(TAU * 31 * t))
    x = _band(np.sign(np.sin(TAU * np.cumsum(f) / SR)) + .5 * np.sign(np.sin(TAU * np.cumsum(f * 1.5) / SR)), 350, 3400, 2)
    paper = _noise(1.0, _rng("paper"), 2500, 8000) * (_die(1.0, .05) + np.clip((t - .75) / .1, 0, 1) * np.exp(-(t - .75).clip(0) / .06)) * .3
    return x * _gate(n, .85, .03, .15) * .6 + paper


def _crickets(seconds, rng, count):
    out = np.zeros(_n(seconds))
    for f, rate in ((4300, 3.0), (4750, 2.55), (3900, 2.2))[:count]:
        chirp = np.zeros(_n(.16))
        for k in range(4):
            _put(chirp, _sin(f, .022) * np.sin(np.pi * _t(.022) / .022) ** 2, k * .034)
        at = rng.uniform(0, .3)
        while at < seconds - .2:
            _put(out, chirp, at, rng.uniform(.6, 1) * (.9 if f == 4300 else .5))
            at += 1 / rate * rng.uniform(.9, 1.1)
    return out


def _fx_train():
    n = _n(2.6)
    t = np.arange(n) / SR
    x = np.zeros(n)
    for f in (311, 370, 415, 494, 622):
        bend = f * (1 - .035 * np.exp(-t / .08) - .05 * np.clip((t - 2.1) / .5, 0, 1))
        p = TAU * np.cumsum(bend) / SR
        x += np.sin(p) + .5 * np.sin(2 * p) + .25 * np.sin(3 * p)
    e = _gate(n, .55, .05, .12) + np.where(t > .85, np.clip((t - .85) / .05, 0, 1) * np.clip((2.5 - t) / .5, 0, 1), 0)
    return _echo((x * .2 + _noise(2.6, _rng("steam"), 800, 6000) * .5) * e, .35)


def _fx_fart():
    r, t = _rng("toot"), _t(1.15)
    f = np.interp(t, [0, .15, .5, .8, 1.15], [95, 78, 92, 66, 118]) * (1 + .18 * np.interp(t, np.linspace(0, 1.15, 45), r.uniform(-1, 1, 45)))
    p = np.cumsum(f) / SR
    x = np.exp(-((p % 1) / .16)) - .3
    e = np.interp(t, [0, .03, .5, .72, .78, .86, 1.0, 1.15], [0, 1, .8, .55, .1, .6, .4, 0])
    return _band((x + .35 * _noise(1.15, r, 300, 2500) * (p % 1 < .4)) * e, 90, 1500, 2) + .4 * _band(x * e, 400, 900)


def _fx_footsteps():
    r, items = _rng("steps"), []
    for i in range(6):
        heel = _noise(.12, r, 90, 500, 2) * _die(.12, .025, .002)
        toe = _noise(.08, r, 500, 2600, 2) * _die(.08, .014, .002) * .5
        items += [(i * .48, heel * (1 if i % 2 else .85)), (i * .48 + .075, toe)]
    return _echo(_seq(3.1, *items), .25, 1.0)


def _fx_wind_up():
    r, items, at = _rng("wind"), [], 0.0
    for turn in range(4):
        for k in range(9):
            items.append((at, (_noise(.02, r, 1800, 7000) + _sin(2300 + turn * 160 + k * 22, .02)) * _die(.02, .004, .0003), .5 + .05 * k))
            at += .034
        at += .16
    return _seq(at + .7, *items, (at, _beeps("C5:1 E5:1 G5:1 C6:2", 420, box), .5))


def _fx_countdown():
    b = lambda f, d: (_sin(f, d) + .3 * _sin(2 * f, d)) * _gate(_n(d), d - .03, .004, .03)
    return _seq(4.0, (0, b(660, .22)), (1, b(660, .22)), (2, b(660, .22)), (3, b(1320, .8)))


def _fx_spaceship():
    t = _t(3.2)
    f = np.interp(t, [0, 1.0, 1.7, 3.2], [70, 95, 180, 950])
    x = sum(np.sin(TAU * np.cumsum(f * d) / SR * k) / k for d in (1, 1.01) for k in range(1, 8))
    return x * np.interp(t, [0, .4, 2.6, 3.2], [0, .5, 1, 0]) * .4 + _noise(3.2, _rng("jet"), 200, 4500, 1) * np.interp(t, [0, 1.2, 2.2, 3.2], [0, .3, .9, 0])


def _fx_magic():
    r, items = _rng("magic"), []
    for i, m in enumerate([76, 79, 83, 86, 88, 91, 95, 98, 100, 103]):
        items.append((i * .065, bell(m, .2), .4 + .05 * i))
    for q in r.uniform(.5, 1.6, 22):
        items.append((q, bell(int(r.choice([95, 98, 100, 103, 105])), .2), r.uniform(.08, .28)))
    return _echo(_seq(2.4, *items), .4, 2.0)


def _fx_doorbell():
    b = lambda m: sum(a * np.sin(TAU * hz(m) * k * _t(1.6)) * np.exp(-_t(1.6) / d) for k, a, d in ((1, 1, .7), (2, .4, .4), (3, .2, .2), (4.2, .1, .1)))
    return _seq(2.4, (0, b(76)), (.62, b(72)))


def _fx_cuckoo():
    c = lambda m: flute(m, .22)
    items = [(0, drum("wood"), .8)]
    for i in range(3):
        items += [(.25 + i * .95, c(79)), (.60 + i * .95, c(75))]
    return _echo(_seq(3.4, *items), .25)


def _fx_cash():
    r = _rng("cash")
    coins = [(.42 + q, bell(int(r.integers(92, 104)), .1), r.uniform(.1, .3)) for q in r.uniform(0, .5, 14)]
    return _seq(1.9, (0, drum("tick"), .8), (.07, drum("tick"), .8), (.14, drum("rim"), .6), (.22, bell(96, .5), .9), (.23, bell(100, .5), .7), *coins)


def _fx_air_horn():
    def h(d):
        n = _n(d)
        x = sum(_wave(f, n, 5000, 4200, .4, top=16) for f in (466, 587, 698))
        return np.tanh(1.4 * x) * _gate(n, d - .05, .01, .05)
    return _echo(_seq(1.9, (0, h(.16)), (.24, h(.16)), (.48, h(1.2))), .2)


def _fx_gong():
    t = _t(4.5)
    return sum(a * np.sin(TAU * f * t + a) * np.exp(-t / d) * np.clip(t / q, 0, 1) for f, a, d, q in
               ((92, .8, 1.9, .004), (138, .8, 1.6, .01), (187, .8, 1.5, .03), (251, .8, 1.4, .06), (333, .75, 1.2, .10), (447, .65, 1.0, .14), (612, .5, .8, .16), (838, .35, .7, .18), (1180, .2, .5, .2)))


def _fx_typewriter():
    r, items, at = _rng("type"), [], 0.0
    for _ in range(17):
        items.append((at, _noise(.04, r, 900, 6500, 2) * _die(.04, .006, .0004), r.uniform(.6, 1)))
        at += r.uniform(.07, .15)
    return _seq(at + 1.2, *items, (at + .1, bell(93, .5), .6), (at + .35, _noise(.3, r, 1200, 5000) * np.linspace(.2, .7, _n(.3)), .5), (at + .65, drum("rim"), .8))


def _fx_meow():
    return _vocal([430, 620, 700, 640, 500, 420], .85, [(0, 350, 2300, 0), (.12, 400, 2200, .8), (.4, 850, 1700, 1), (.75, 600, 1100, .7), (1, 380, 850, 0)], .04)


def _fx_ghost():
    x = _vocal([210, 330, 390, 330, 250, 190], 2.6, [(0, 330, 700, 0), (.2, 340, 760, .9), (.6, 420, 850, 1), (1, 300, 650, 0)], .12)
    return _echo(x * (1 + .25 * np.sin(TAU * 5.5 * _t(2.6))), .7, 2.4)


def _fx_plot_twist():
    x = np.zeros(_n(4.2))
    for at, low, names in ((0, "C3", "C4 Eb4 F#4 A4"), (.42, "Bb2", "Bb3 D4 E4 G4"), (.84, "F#2", "F#3 A3 C4 Eb4 F#4 C5")):
        long = 2.2 if at > .8 else .32
        _put(x, _stack(names, organ, long), at)
        _put(x, _stack(names, brass, long), at, .6)
        _put(x, tuba(midi(low), long), at, 1.6)
        _put(x, drum("timpani"), at, 1.5)
    return _echo(x, .35, 2.2)


def _fx_heaven():
    x = np.zeros(_n(3.2))
    for names, at, d in (("C4 E4 G4 C5 E5", 0, 2.6),):
        for name in names.split():
            _put(x, choir(midi(name), d), at, .7)
    for i, m in enumerate((84, 88, 91, 96, 100, 103)):
        _put(x, bell(m, .3), .1 + i * .11, .35)
    return _echo(x, .5, 2.4)


def _robot_says(pitches, each=.11, wobble=0.0, tail=.05):
    """Little talking beeps. pitches in Hz, 0 is a short pause."""
    x = np.zeros(_n(len(pitches) * each + tail))
    for i, f in enumerate(pitches):
        if f:
            d = each * .86
            g = f * (1 + wobble * np.sin(TAU * 13 * _t(d)))
            _put(x, (np.sin(TAU * np.cumsum(g) / SR) + .35 * np.sin(2 * TAU * np.cumsum(g) / SR) + .12 * np.sin(3 * TAU * np.cumsum(g) / SR)) * _gate(_n(d), d - .02, .008, .02), i * each)
    return x


def _fx_snore():
    r = _rng("snore")
    t = _t(1.3)
    rough = np.exp(-((np.cumsum(np.interp(t, [0, 1.3], [38, 52])) / SR) % 1) / .25)
    inn = _noise(1.3, r, 180, 900, 2) * rough * np.sin(np.pi * t / 1.3) ** 1.5 * 1.6
    out = _sin(_glide(900, 420, 1.0, .6) * (1 + .01 * np.sin(TAU * 7 * _t(1.0)))) * np.sin(np.pi * _t(1.0)) ** 2 * .35
    return _seq(5.2, (0, inn), (1.5, out), (2.7, inn), (4.2, out))


def _fx_bubbles():
    r, items = _rng("bubbles"), []
    for q in np.sort(r.uniform(0, 1.9, 26)):
        d, f = r.uniform(.04, .09), r.uniform(350, 1100)
        items.append((q, _sin(_glide(f, f * 2.1, d)) * np.sin(np.pi * _t(d) / d) ** 1.3, r.uniform(.3, 1)))
    return _seq(2.1, *items)


def _fx_splash():
    water = _noise(1.5, _rng("splash"), 500, 6500, 1) * _die(1.5, .22, .01)
    plop = _sin(_glide(300, 80, .16)) * _die(.16, .06)
    return _seq(1.5, (0, water), (0, plop, .9), (.1, _fx_bubbles()[:_n(1.4)], .25))


def _fx_flush():
    r, t = _rng("flush"), _t(4.0)
    e = np.interp(t, [0, .15, 1.6, 2.6, 4.0], [0, 1, .9, .35, 0])
    gulp = sum(np.where((t > a) & (t < a + .16), np.sin(TAU * np.cumsum(np.interp(t, [a, a + .16], [150, 320])) / SR) * np.sin(np.pi * np.clip((t - a) / .16, 0, 1)), 0) for a in (2.5, 2.8, 3.05, 3.35))
    return _noise(4.0, r, 250, 3200, 1) * e * (1 + .3 * np.sin(TAU * 6 * t)) + gulp * .5


def _fx_toaster():
    ring = sum(np.sin(TAU * f * _t(.5)) * a for f, a in ((410, 1), (983, .6), (1530, .35))) * _die(.5, .1, .001)
    return _seq(1.8, *[(i * .125, drum("tick"), .35) for i in range(6)], (.80, drum("rim")), (.80, ring, .7), (.83, _sin(_glide(300, 900, .12)) * _die(.12, .06), .5), (.95, bell(91, .5), .6))


def _fx_microwave():
    b = _sin(2050, .28) * _gate(_n(.28), .25, .004, .03)
    hum = (_sin(120, .9) + .4 * _sin(240, .9) + .2 * _noise(.9, _rng("mw"), 200, 1500)) * _gate(_n(.9), .85, .05, .05)
    return _seq(3.2, (0, hum, .5), (.9, drum("rim"), .5), (1.1, b), (1.75, b), (2.4, b))


def _fx_phone():
    t = _t(1.0)
    ring = (np.sin(TAU * 1330 * t) + np.sin(TAU * 1690 * t) + .4 * np.sin(TAU * 3100 * t)) * (np.sin(TAU * 20 * t) > -.2) * _gate(len(t), .9, .003, .1)
    return _seq(2.6, (0, ring), (1.45, ring))


def _fx_clock_alarm():
    t = _t(1.8)
    x = np.zeros(len(t))
    for i in range(46):
        _put(x, (_sin(2650, .06) + .6 * _sin(3480, .06) + .3 * _sin(5230, .06)) * _die(.06, .02, .0005), i * .039)
    return x


def _fx_squeak():
    a = _sin(_glide(900, 1750, .10, .6)) * _gate(_n(.10), .09, .01, .01)
    b = _sin(_glide(1600, 850, .13, 1.4)) * _gate(_n(.13), .11, .01, .02)
    x = _seq(.75, (0, a), (.12, b), (.36, a), (.48, b))
    return np.tanh(2.5 * x)


def _fx_clown():
    h = lambda f, d: _band(np.tanh(3 * _wave(f, _n(d), 2600, 2000, .2, "square")), 250, 2600, 2) * _gate(_n(d), d - .05, .015, .05)
    return _seq(.95, (0, h(294, .26)), (.32, h(220, .42)))


def _fx_mic_drop():
    r = _rng("mic")
    thud = lambda g: (_sin(_glide(180, 60, .22)) * _die(.22, .05) + _noise(.22, r, 150, 2500, 1) * _die(.22, .02)) * g
    t = _t(.9)
    squeal = _sin(np.interp(t, [0, .9], [2350, 2420])) * np.interp(t, [0, .35, .7, .9], [0, .55, .35, 0])
    return _echo(_seq(2.1, (0, thud(1)), (.21, thud(.5)), (.34, thud(.28)), (.55, squeal, .5)), .25)


def _fx_whip():
    swish = _noise(.25, _rng("whip"), 800, 5000, 2) * np.linspace(0, 1, _n(.25)) ** 3
    crack = _noise(.25, _rng("crack"), 1800, None, 1) * _die(.25, .012, .0003)
    return _echo(_seq(.6, (0, swish, .5), (.25, crack, 1.4)), .3)


def _fx_burp():
    r, t = _rng("burp"), _t(.75)
    f = np.interp(t, [0, .2, .55, .75], [105, 132, 98, 70]) * (1 + .12 * np.interp(t, np.linspace(0, .75, 38), r.uniform(-1, 1, 38)))
    return _vocal(f, .75, [(0, 420, 900, 0), (.08, 620, 1050, 1), (.6, 520, 980, .9), (1, 350, 700, 0)], .12)


def _fx_kiss():
    t = _t(.28)
    suck = _noise(.28, _rng("kiss"), 1500, 5200, 2) * np.interp(t, [0, .17, .19, .28], [0, .5, 0, 0])
    return _seq(.45, (0, suck), (.185, _sin(_glide(900, 2600, .035)) * _die(.035, .015, .001), 1.2))


def _fx_glass():
    g = lambda q: sum(a * np.sin(TAU * f * q * _t(1.6)) * np.exp(-_t(1.6) / d) for f, a, d in ((2210, 1, .5), (3380, .7, .35), (5460, .5, .2), (8100, .3, .1)))
    return _seq(1.9, (0, g(1.0)), (.012, g(1.13), .8))


def _fx_rooster():
    f = [520, 720, 700, 760, 940, 1080, 1060, 1000, 840, 640]
    cuts = lambda u: np.interp(u, [0, .02, .16, .19, .22, .33, .36, .40, .95, 1], [0, 1, 1, .1, 1, 1, .15, 1, .8, 0])
    x = _vocal(f, 1.8, [(0, 700, 1500, 1), (.5, 1000, 1900, 1), (1, 600, 1200, 1)], .06)
    return np.tanh(1.6 * x / np.abs(x).max()) * cuts(np.linspace(0, 1, len(x)))


def _fx_typing_robot():
    r = _rng("think")
    return _robot_says([int(r.choice([523, 587, 659, 784, 880, 1047, 0])) for _ in range(16)], .085)


EFFECTS = {
    # name: description
    "drumroll": "a drum roll that ends with a cymbal crash", "tada": "ta-da! a bright trumpet chord", "sad trombone": "wah, wah, wah, waaah", "rimshot": "ba-dum-tss, for after a joke",
    "applause": "a small crowd claps and cheers", "laser": "pew pew", "boing": "a springy bounce", "ding": "one clear bell", "buzzer": "the wrong-answer buzzer of a game show",
    "correct": "two happy notes for a right answer", "whoosh": "something flies past", "magic": "glittering magic dust", "heartbeat": "a slow heartbeat", "thunder": "a crack of thunder that rolls away",
    "creaky door": "an old door in a haunted house", "explosion": "a big boom", "fireworks": "rockets go up, bang and crackle", "spaceship": "a spaceship starts its engine and flies off",
    "beep boop": "the robot says beep boop", "countdown": "three beeps and a long GO", "level up": "a quick climb of game notes", "coin": "a coin from an old video game", "game over": "a sad little tune from an old video game",
    "record scratch": "the music stops because somebody said something strange", "party horn": "the rolled paper horn from a birthday party", "ticking clock": "a clock ticks for five seconds",
    "crickets": "awkward silence with crickets", "train whistle": "choo choo", "bicycle bell": "ring ring", "fart": "excuse me", "footsteps": "six steps on a wooden floor", "wind up": "somebody winds up a toy robot",
    "slide whistle up": "up it goes", "slide whistle down": "down it goes", "pop": "a tiny pop", "bubbles": "bubbles under water", "splash": "something falls into the water",
    "cash register": "ka-ching", "doorbell": "ding dong", "phone": "an old telephone rings twice", "alarm clock": "a very annoying alarm clock", "air horn": "the loud horn from a sports game", "gong": "one big mysterious gong",
    "typewriter": "typing, a bell and the carriage return", "camera": "a camera shutter", "meow": "a cat has a question", "rooster": "cock-a-doodle-doo", "ghost": "woooooo", "plot twist": "dun, dun, duuuun", "heaven": "angels sing one chord",
    "power up": "a machine wakes up", "power down": "a machine loses all its energy", "robot laugh": "the robot giggles in beeps", "robot sad": "the robot is sad in beeps", "robot confused": "the robot has a question in beeps",
    "robot thinking": "the robot thinks in quick beeps", "snore": "somebody is asleep", "toilet flush": "whoosh, gone", "toaster": "tick tick tick, pop, ding", "microwave": "the microwave is done and wants you to know",
    "cuckoo clock": "three cuckoos", "ship horn": "a big ship says goodbye", "squeaky toy": "squeak squeak", "clown horn": "honk honk", "mic drop": "the microphone falls and squeals", "whip": "a whip crack",
    "burp": "pardon me", "kiss": "a little smooch", "glasses": "two glasses clink, cheers", "timer": "a kitchen timer rings", "suspense": "a short shiver of strings",
}

_FX = {
    "drumroll": _fx_drumroll, "applause": _fx_applause, "boing": _fx_boing, "thunder": _fx_thunder, "creaky door": _fx_door, "explosion": _fx_explosion, "fireworks": _fx_fireworks, "record scratch": _fx_scratch,
    "party horn": _fx_party_horn, "train whistle": _fx_train, "fart": _fx_fart, "footsteps": _fx_footsteps, "wind up": _fx_wind_up, "countdown": _fx_countdown,
    "spaceship": _fx_spaceship, "magic": _fx_magic, "doorbell": _fx_doorbell, "cuckoo clock": _fx_cuckoo, "cash register": _fx_cash, "air horn": _fx_air_horn, "gong": _fx_gong, "typewriter": _fx_typewriter,
    "meow": _fx_meow, "ghost": _fx_ghost, "plot twist": _fx_plot_twist, "heaven": _fx_heaven, "snore": _fx_snore, "bubbles": _fx_bubbles, "splash": _fx_splash, "toilet flush": _fx_flush, "toaster": _fx_toaster,
    "microwave": _fx_microwave, "phone": _fx_phone, "alarm clock": _fx_clock_alarm, "squeaky toy": _fx_squeak, "clown horn": _fx_clown, "mic drop": _fx_mic_drop, "whip": _fx_whip, "burp": _fx_burp, "kiss": _fx_kiss,
    "glasses": _fx_glass, "rooster": _fx_rooster, "robot thinking": _fx_typing_robot,
    "tada": lambda: _echo(_seq(2.1, (0, _stack("C4 E4 G4 C5", brass, .13)), (.20, _stack("C4 E4 G4 C5 E5", brass, 1.3)), (.20, drum("crash"), .6), (.2, drum("timpani"), 1.2)), .3),
    "sad trombone": lambda: _echo(_seq(3.6, *[(i * .48, brass(m, .40)) for i, m in enumerate((58, 57, 56))],
                                       (1.44, _band(_wah(55, 1.7), 80, 2600, 2))), .2),
    "rimshot": lambda: _seq(1.9, (0, drum("snare"), 1.0), (.17, drum("tom"), .7), (.36, drum("kick"), .35), (.36, drum("crash"), 1.0), (.36, drum("snare"), .9)),
    "laser": lambda: _seq(.95, *[(i * .26, _sin(_glide(3200, 180, .22, .55)) * _die(.22, .10, .001)) for i in range(3)]),
    "ding": lambda: _seq(1.6, (0, bell(88, 1.0))),
    "buzzer": lambda: _band(np.tanh(2 * (_wave(116, _n(.85), 4000, 4000, 1, "square") + _wave(123, _n(.85), 4000, 4000, 1, "square"))), 260, 5000, 1) * _gate(_n(.85), .78, .004, .06),
    "correct": lambda: _seq(1.7, (0, bell(83, .3), .9), (.12, bell(88, .8))),
    "whoosh": lambda: sum(_noise(.8, _rng(c), c * .7, c * 1.4, 2) * np.exp(-((_t(.8) - a) / .11) ** 2) for c, a in ((500, .22), (900, .30), (1700, .38), (3000, .43), (1500, .50), (700, .57))),
    "heartbeat": lambda: _seq(3.6, *[(i * .95 + d, _band(drum("boom"), 70, 420, 1) * .5 + _put(np.zeros(_n(.7)), _sin(_glide(260, 120, .13)) * _die(.13, .040, .003), 0, 1.2), g) for i in range(4) for d, g in ((0, 1.0), (.27, .65))]),
    "beep boop": lambda: _seq(.8, (0, _robot_says([988], .22)), (.34, _robot_says([523], .30))),
    "level up": lambda: _notes("C5:.5 E5:.5 G5:.5 C6:.5 E6:.5 G6:1.5", pulse, 480, .9, .1),
    "coin": lambda: _seq(.75, (0, _wave(988, _n(.08), 9000, 9000, 1, "p25") * _gate(_n(.08), .07, .001, .01)), (.08, _wave(1319, _n(.55), 9000, 9000, 1, "p25") * _die(.55, .17, .001))),
    "game over": lambda: _notes("G4:1 E4:1 C4:1.5 r:.25 A3:.75 B3:.75 A3:.75 G#3:1 Bb3:1 G#3:1 G3:2.5", pulse, 330, .9, .2),
    "ticking clock": lambda: _echo(_seq(5.0, *[(i * .5, drum("tick") if i % 2 else drum("rim") * .8, 1.0 if i % 2 else .7) for i in range(10)]), .15, 1.0, keep=False),
    "crickets": lambda: _crickets(4.0, _rng("cr"), 2) * _gate(_n(4.0), 3.6, .2, .4),
    "bicycle bell": lambda: _seq(1.7, *[(i * .045 + g, sum(np.sin(TAU * f * _t(.8)) * a for f, a in ((2480, 1), (4110, .6), (6230, .3))) * _die(.8, .16, .0006), .8 - .04 * (i % 8)) for g in (0, .62) for i in range(8)]),
    "slide whistle up": lambda: _slide_whistle(520, 1900, .75), "slide whistle down": lambda: _slide_whistle(1900, 420, .95),
    "pop": lambda: _seq(.2, (0, _sin(_glide(380, 1500, .05, .7)) * _die(.05, .02, .001)), (0, _noise(.02, _rng("pop"), 800, 5000) * _die(.02, .003, .0003), .4)),
    "camera": lambda: _seq(.4, (0, _noise(.03, _rng("cam"), 1200, 7000, 2) * _die(.03, .006, .0003)), (.075, _noise(.05, _rng("cam2"), 900, 5000, 2) * _die(.05, .012, .0005), .9)),
    "power up": lambda: sum(np.sin(k * TAU * np.cumsum(_glide(70, 640, 1.5, 1.4)) / SR) / k for k in range(1, 7)) * _gate(_n(1.5), 1.35, .1, .15),
    "power down": lambda: sum(np.sin(k * TAU * np.cumsum(_glide(520, 38, 1.8, .8)) / SR) / k for k in range(1, 7)) * np.interp(_t(1.8), [0, .02, 1.3, 1.8], [0, 1, .8, 0]),
    "robot laugh": lambda: _robot_says([1047, 0, 988, 0, 932, 0, 1175, 0, 1047, 0, 988, 0, 880], .07, .02),
    "robot sad": lambda: np.concatenate([_sin(_glide(780, 520, .4)) * _gate(_n(.4), .36, .02, .04), np.zeros(_n(.08)), _sin(_glide(620, 330, .75) * (1 + .02 * np.sin(TAU * 6 * _t(.75)))) * _gate(_n(.75), .62, .02, .13)]),
    "robot confused": lambda: np.concatenate([_robot_says([587, 0, 587, 659], .1), _sin(_glide(600, 1250, .32, 1.8)) * _gate(_n(.32), .28, .01, .04)]),
    "ship horn": lambda: _echo(sum(_wave(f, _n(2.4), 900, 800, 1, top=12) for f in (87, 110, 131)) * _gate(_n(2.4), 2.1, .12, .3), .5, 2.6),
    "timer": lambda: _seq(1.9, *[(i * .052, bell(100, .1)[:_n(.25)] * _die(.25, .06), .9) for i in range(24)]),
    "suspense": lambda: _echo(np.concatenate([_stack("C4 F#4 B4 C5", strings, .10)[:_n(.115)] * g for g in np.linspace(.15, 1, 20)]), .35),
}


def _wah(m, seconds):
    """The last, long, drooping note of a sad trombone."""
    t = _t(seconds)
    f = hz(m) * (1 - .055 * np.clip((t - .5) / 1.2, 0, 1)) * (1 + .018 * np.sin(TAU * 5.2 * t) * np.clip(t / .3, 0, 1))
    p = TAU * np.cumsum(f) / SR
    openness = 900 + 700 * np.sin(TAU * 5.2 * t)
    return sum(np.sin(k * p) / k * np.exp(-(k * f / (openness + 700)) ** 2) for k in range(1, 18)) * _gate(len(t), seconds - .25, .03, .25)


def effect(name):
    """A short sound effect. Raises KeyError if there is no effect with exactly this name."""
    make = _FX[name]
    return _file("effect", name, lambda: _finish(make(), .15, deep=.6))


# ================================================================ background sounds that loop for ever
AMBIENT = {
    "rain": "steady rain on a window", "ocean": "slow waves on a beach", "fireplace": "a crackling fire", "wind": "wind around the house", "night": "a summer night with crickets and an owl",
    "brown noise": "deep, soft noise, good for sleeping", "spaceship": "the quiet hum of a spaceship", "purring cat": "a cat that is very happy with you",
    "birds": "birds in the morning", "train": "a night train, clickety-clack", "underwater": "deep under the sea, with bubbles",
}
LOOP = 60.0


def _ring(buf, x, at, gain=1.0):
    """Add a sound to a loop. What runs past the end continues at the beginning, so the loop has no seam."""
    i = int(at * SR) % len(buf)
    while len(x):
        n = min(len(x), len(buf) - i)
        buf[i:i + n] += x[:n] * gain
        x, i = x[n:], 0


def _loop_noise(rng, shape, seconds=LOOP):
    """Noise that repeats without a seam. shape: how strong each frequency is."""
    n = _n(seconds)
    q = np.fft.rfftfreq(n, 1 / SR)
    x = np.fft.irfft(shape(np.maximum(q, 1)) * np.exp(1j * rng.uniform(0, TAU, len(q))), n)
    return x / np.sqrt((x ** 2).mean())


def _loop_slow(rng, n, most, lo, hi, least=1):
    """A slowly moving value between lo and hi that ends where it began."""
    u = np.arange(0, n, 64) / n
    x = sum(np.sin(TAU * k * u + rng.uniform(0, TAU)) / np.sqrt(k) for k in range(least, most + 1))
    x = lo + (hi - lo) * (x - x.min()) / (x.max() - x.min())
    return np.interp(np.arange(n), np.append(np.arange(0, n, 64), n), np.append(x, x[0]))


def _between(lo, hi, tilt=0.0):
    return lambda q: q ** tilt * (q / lo) ** 2 / (1 + (q / lo) ** 2) / (1 + (q / hi) ** 4) ** .5


def _loop_grains(rng, n, sound, count, lo=.1, hi=1.0):
    """The same small sound many times at random moments, around the loop."""
    train = np.zeros(n)
    np.add.at(train, rng.integers(0, n, count), rng.uniform(lo, hi, count) ** 2)
    return np.fft.irfft(np.fft.rfft(train) * np.fft.rfft(sound, n), n)


def _amb_rain(r, n):
    x = _loop_noise(r, _between(500, 9000, -.25)) * .5 * _loop_slow(r, n, 9, .75, 1.0) + _loop_noise(r, _between(90, 500, -.5)) * .22
    for f in (900, 1400, 2100, 3000, 4300):
        x += _loop_grains(r, n, _sin(_glide(f, f * 1.25, .03)) * _die(.03, .006, .0008), 900, .05, 1.0) * .8
    return x


def _amb_ocean(r, n):
    out, waves = np.zeros(n), 7
    deep, foam = _loop_noise(r, _between(45, 420, -.6)), _loop_noise(r, _between(500, 6500, -.45))
    u = np.arange(n) / n * waves
    for shift, size in ((0, 1.0), (.42, .55)):
        p = (u + shift) % 1
        swell = np.where(p < .38, (p / .38) ** 2, np.exp(-(p - .38) / .16))
        swell = swell * np.clip((1 - p) / .1, 0, 1)
        hiss = np.where(p < .34, (p / .34) ** 4, np.exp(-(p - .34) / .24)) * np.clip((1 - p) / .1, 0, 1)
        out += size * (deep * swell * .9 + foam * hiss * .55)
    return out + deep * .15 + foam * .05


def _amb_fire(r, n):
    x = _loop_noise(r, _between(40, 260, -.5)) * _loop_slow(r, n, 40, .35, 1.0, 3) * .55 + _loop_noise(r, _between(400, 2500, -.5)) * .10
    for lo, count, size in ((900, 520, .9), (1800, 700, .7), (3500, 500, .45)):
        x += _loop_grains(r, n, _noise(.02, r, lo, lo * 3) * _die(.02, .003, .0002), count, .05, 1.0) * size * 3.2
    x += _loop_grains(r, n, _noise(.09, r, 200, 1400) * _die(.09, .016, .0005), 34, .4, 1.0) * 5
    return x


def _amb_wind(r, n):
    x = _loop_noise(r, _between(60, 350, -.4)) * _loop_slow(r, n, 10, .25, 1.0) * .8
    for i, f in enumerate((320, 430, 560, 720, 930, 1200)):
        width = f * .10
        x += _loop_noise(r, lambda q, f=f, w=width: np.exp(-((q - f) / w) ** 2)) * _loop_slow(r, n, 14, 0, 1.0) ** 3 * (.42 - .04 * i)
    return x


def _amb_night(r, n):
    x = _loop_noise(r, _between(120, 700, -.5)) * .05 * _loop_slow(r, n, 8, .4, 1)
    for f, rate, loud in ((4300, 183, .16), (4720, 150, .09), (3880, 128, .07), (5100, 201, .04)):
        chirp = np.zeros(_n(.16))
        for k in range(4):
            _put(chirp, _sin(f, .022) * np.sin(np.pi * _t(.022) / .022) ** 2, k * .034)
        quiet = _loop_slow(r, n, 7, .15, 1.0)
        for i in range(rate):
            at = (i + r.uniform(-.06, .06)) * LOOP / rate
            _ring(x, chirp, at, loud * quiet[int(at * SR) % n])
    for at in (9.0, 38.5):                                  # an owl, far away
        for d, f, long in ((0, 390, .22), (.42, 390, .16), (.66, 400, .18), (1.05, 375, .6)):
            hoot = _sin(f * (1 + .02 * np.exp(-_t(long) / .05)) * np.ones(_n(long))) * _gate(_n(long), long - .08, .05, .08)
            _ring(x, _echo(hoot, .5, 1.6, 1500), at + d, .10)
    return x


def _amb_brown(r, n):
    return _loop_noise(r, lambda q: 1 / np.maximum(q, 45) / (1 + (q / 1600) ** 4) ** .5)


def _amb_ship(r, n):
    t, x = np.arange(n) / SR, np.zeros(n)
    for f, a in ((55, .5), (55 + 7 / 60, .5), (82.5, .35), (110, .30), (110 + 11 / 60, .28), (165, .14), (220 + 13 / 60, .10)):
        f = round(f * LOOP) / LOOP
        x += a * np.sin(TAU * f * t)
    x += _loop_noise(r, _between(150, 900, -.6)) * .22 * _loop_slow(r, n, 5, .6, 1)
    for at, line in ((6, [1047, 1319]), (21.5, [880]), (33, [1319, 1047, 1319]), (48, [784, 0, 784])):
        _ring(x, _echo(_robot_says(line, .16), .6, 1.8, 3000), at, .10)
    return x


def _amb_cat(r, n):
    x, breath = np.zeros(n), LOOP / 22                      # 22 breaths a minute
    for i in range(22):
        for start, long, rate, loud, tone in ((0, .46, 25.5, 1.0, 520), (.52, .42, 23.0, .75, 380)):
            d = breath * long
            t = _t(d)
            p = np.cumsum(rate * (1 + .03 * np.sin(TAU * 1.3 * t + i))) / SR
            puff = np.exp(-((p % 1) / .22)) * np.clip((p % 1) / .03, 0, 1)
            _ring(x, _band(_noise(d, r, 45, tone, 2) * puff, 40, 1400) * np.sin(np.pi * t / d) ** .6, (i + start) * breath, loud)
    return x


def _amb_birds(r, n):
    x = _loop_noise(r, _between(200, 2500, -.6)) * .035 * _loop_slow(r, n, 9, .4, 1)
    for f, long, times, loud, every in ((3400, .09, 3, .30, 3.1), (2600, .16, 2, .24, 4.7), (4600, .05, 7, .16, 5.3), (2100, .22, 1, .2, 7.7)):
        at = r.uniform(0, every)
        while at < LOOP:
            up = r.choice([1.25, 1.4, .78])
            for k in range(times + int(r.integers(0, 2))):
                note = _sin(_glide(f * r.uniform(.96, 1.04), f * up, long)) * np.sin(np.pi * _t(long) / long) ** 1.2
                _ring(x, note, at + k * long * 1.45, loud * r.uniform(.5, 1))
            at += every * r.uniform(.6, 1.5)
    return x + np.fft.irfft(np.fft.rfft(x) * np.fft.rfft(_hall(1.6, 5000), n), n) * .35


def _amb_train(r, n):
    x = _loop_noise(r, _between(40, 320, -.5)) * .42 * _loop_slow(r, n, 6, .8, 1) + _loop_noise(r, _between(600, 3000, -.6)) * .05
    clack = _noise(.12, r, 120, 1300, 2) * _die(.12, .02, .001) + .5 * _sin(170, .12) * _die(.12, .03)
    for i in range(50):                                     # 50 rail joints a minute, four wheels each
        for d, g in ((0, 1.0), (.11, .8), (.42, .75), (.53, .6)):
            _ring(x, clack, i * LOOP / 50 + d + r.uniform(-.004, .004), g * 1.5)
    _ring(x, _fx_train(), 41, .10)
    return x


def _amb_sea(r, n):
    x = _loop_noise(r, _between(45, 380, -.6)) * _loop_slow(r, n, 9, .5, 1) * .6
    for i in range(26):
        at = r.uniform(0, LOOP)
        for k in range(int(r.integers(2, 8))):
            d, f = r.uniform(.05, .11), r.uniform(220, 720)
            _ring(x, _sin(_glide(f, f * 1.9, d)) * np.sin(np.pi * _t(d) / d) ** 1.3, at + k * r.uniform(.06, .13), r.uniform(.15, .5))
    for at, a, b in ((14, 210, 150), (44, 130, 240)):       # a whale, very far away
        _ring(x, _echo(_sin(_glide(a, b, 3.2) * (1 + .01 * np.sin(TAU * 4 * _t(3.2)))) * np.sin(np.pi * _t(3.2) / 3.2) ** 2, .8, 2.4, 1200), at, .22)
    return x


_AMB = {"rain": _amb_rain, "ocean": _amb_ocean, "fireplace": _amb_fire, "wind": _amb_wind, "night": _amb_night, "brown noise": _amb_brown, "spaceship": _amb_ship, "purring cat": _amb_cat,
        "birds": _amb_birds, "train": _amb_train, "underwater": _amb_sea}


def beat():
    """110 clear beats in 60 seconds, to push along with during CPR. It can be repeated without a gap."""
    def make():
        buf, hit = np.zeros(_n(LOOP)), sum(_sin(f, .09) * _die(.09, tau) * a for f, tau, a in ((880, .02, 1), (1320, .012, .5), (220, .03, .8)))
        for i in range(110):
            _ring(buf, hit, i * LOOP / 110)
        return buf
    return _file("beat", "110", lambda: _finish(make(), .3, loop=True))


def ambient(name):
    """A background sound of 60 seconds that can be repeated without a click."""
    make = _AMB[name]
    return _file("ambient", name, lambda: _finish(make(_rng("ambient " + name), _n(LOOP)), .05, rms, loop=True, least=.35))


def ahead():
    """Make everything that is not there yet, so that nobody has to wait for it. The beat for CPR first."""
    beat()
    for make, names in ((ambient, _AMB), (effect, _FX)):
        for name in names:
            make(name)


if __name__ == "__main__":                              # service.py starts it, a while after its own start
    try:
        os.nice(19)
    except OSError:                                     # it is polite already: beyond 20 macOS says no
        pass
    ahead()
