"""Shared by the newer tests: a quiet robot brain and a pretend internet. Not a test itself.

  NET["piece of the address"] = an answer, or a function that gets the question; None means "no internet"
"""
import datetime as dt, json, os, sys, tempfile, tidy
from pathlib import Path
os.environ["ROBOT_SILENT"] = "1"
os.environ["ROBOT_DATA"] = tempfile.mkdtemp(prefix="robot-test-")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import clock, powers, room, soul, store, web

NET, ASKED, WRONG = {}, [], [0]
HOME = {"name": "Boston", "region": "Massachusetts", "country": "US", "lat": 42.36, "lon": -71.06, "zone": "America/New_York"}


def check(name, ok, note=""):
    WRONG[0] += not ok
    print(("ok    " if ok else "WRONG ") + name + ((" -> " + str(note)[:420]) if note and not ok else ""))


def has(text, *parts):
    return all(p.lower() in str(text).lower() for p in parts)


def done():
    print("\nALL GOOD" if not WRONG[0] else "\n%d WRONG" % WRONG[0])
    sys.exit(1 if WRONG[0] else 0)


async def _get(url, params=None, keep=600, seconds=6, old_ok=True, body=None):
    params = body or params
    ASKED.append((url, params or {}))
    for part, answer in NET.items():
        if part in url:
            answer = answer(params or {}) if callable(answer) else answer
            if answer is None:
                break
            return answer if isinstance(answer, (bytes, str)) else json.dumps(answer).encode()
    raise web.Trouble("I can't reach that website right now. The internet may be slow.")
REAL, web.get = web.get, _get                # the real one is for the test of web.get itself


def brain(now, home=HOME):
    """A whole brain without sound. now: a list with the time in it, so a test can move it."""
    s = store.Store(tempfile.mkdtemp(prefix="robot-test-"))
    s.now = lambda: now[0]
    r = room.Room(s)
    c = clock.Clock(s, r)
    p = powers.Powers(s, r, c, soul.Soul(s))
    if home:
        p.settings["home"] = dict(home)
    return p


def sky(now, temp=42, feels=None, rain=(), snow=(), gust=10, code=3, uv=1, us=True, icy=False):
    """A forecast as Open-Meteo sends it. rain and snow: [(from, to)] in hours from now. temp and feels: a number, or a function of the time."""
    now, stamp = now.replace(tzinfo=None), lambda t: t.isoformat(timespec="minutes")
    at = lambda v, t: v(t) if callable(v) else v
    feels = temp if feels is None else feels
    hit = lambda spans, begin, end: any(begin < now + dt.timedelta(hours=b) and end > now + dt.timedelta(hours=a) for a, b in spans)
    midnight = now.replace(hour=0, minute=0)
    hours = [midnight + dt.timedelta(hours=n) for n in range(24 * 7)]
    first = now.replace(minute=now.minute // 15 * 15)
    near = [first + dt.timedelta(minutes=15 * n) for n in range(24)]
    H, Q = dt.timedelta(hours=1), dt.timedelta(minutes=15)
    wet = lambda t, d: hit(rain, t - d, t) or hit(snow, t - d, t)
    days = [midnight + dt.timedelta(days=n) for n in range(7)]
    of = lambda d, f: [f(t) for t in hours if t.date() == d.date()]
    return {"current": {"time": stamp(first), "temperature_2m": at(temp, now), "apparent_temperature": at(feels, now), "weather_code": code, "wind_speed_10m": 8, "wind_gusts_10m": gust, "precipitation": 0, "is_day": int(7 <= now.hour < 17)},
            "hourly": {"time": [stamp(t) for t in hours], "precipitation_probability": [90 if wet(t, H) else 5 for t in hours], "weather_code": [66 if icy and wet(t, H) else 63 if wet(t, H) else code for t in hours], "temperature_2m": [at(temp, t) for t in hours],
                       "apparent_temperature": [at(feels, t) for t in hours], "precipitation": [0.05 if wet(t, H) else 0 for t in hours], "snowfall": [0.4 if hit(snow, t - H, t) else 0 for t in hours], "wind_gusts_10m": [gust] * len(hours),
                       "uv_index": [uv] * len(hours), "is_day": [int(7 <= t.hour < 17) for t in hours]},
            "minutely_15": {"time": [stamp(t) for t in near], "precipitation": [0.02 if wet(t, Q) else 0 for t in near], "snowfall": [0.1 if hit(snow, t - Q, t) else 0 for t in near]},
            "daily": {"time": [d.date().isoformat() for d in days], "weather_code": [code] * 7, "temperature_2m_max": [max(of(d, lambda t: at(temp, t))) for d in days], "temperature_2m_min": [min(of(d, lambda t: at(temp, t))) for d in days],
                      "precipitation_probability_max": [90 if any(of(d, lambda t: wet(t, H))) else 5 for d in days], "snowfall_sum": [0.4 * sum(of(d, lambda t: hit(snow, t - H, t))) for d in days],
                      "sunrise": [stamp(d.replace(hour=7, minute=12)) for d in days], "sunset": [stamp(d.replace(hour=16, minute=18)) for d in days], "uv_index_max": [uv] * 7}}


def warning(now, event, begin, end, severity="Severe", what="East winds 25 to 35 mph with gusts up to 60 mph expected.", urgency="Expected", do="Stay inside.", **more):
    """An official warning as the National Weather Service sends it. begin and end in hours from now."""
    t = lambda h: (now + dt.timedelta(hours=h)).isoformat()
    return {"properties": dict({"event": event, "status": "Actual", "messageType": "Alert", "severity": severity, "urgency": urgency, "certainty": "Likely", "onset": t(begin), "effective": t(-1), "ends": t(end), "expires": t(end),
                                "description": "* WHAT...%s\n\n* WHERE...Suffolk County.\n\n* IMPACTS...Power outages are expected.\n" % what, "instruction": do}, **more)}
