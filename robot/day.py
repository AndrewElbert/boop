"""day.py - the day at a glance: "what's my day?", "I'm leaving", "I'm home", "good night", "what do I have on Friday?"

  await plan(powers, moment, day)   -> (plain sentences, what the robot should do with them)
  await important(powers)           -> one thing that cannot wait (a storm warning, trouble with their trains), for the greeting; told once every six hours

It puts together: official warnings, weather and clothes, trains, the calendar, reminders, chores, dates, and the list of things to take along.
Every part has a few seconds; a slow one is left out.
"""
import asyncio
import datetime as dt
import re

import mbta
import outlook
import web
import words
from clock import parse_when


def moment_of(said, now):
    """morning, leaving, home, night, or day (just a look at the day)"""
    low = said.lower()
    for name, pattern in (("leaving", r"\bleav|\bhead\w* (out|off|to)|\bgo(ing)? (out|to work)|\bout the door|\bon my way|\bbye|\boff to"), ("home", r"\b(i'?m|i am|we'?re|got|get|came|coming|back) ?(back|home)|^home$|\barriv"),
                          ("night", r"\bnight|\bbed|\bsleep|\bevening"), ("morning", r"\bmorning|\bwak|\bget(ting)? up|\bbriefing")):
        if re.search(pattern, low):
            return name
    if low.strip() in ("", "now", "none"):
        return "night" if now.hour < 4 or now.hour >= 21 else "morning" if now.hour < 11 else "day"
    return "day"


def which_day(said, now):
    """'tomorrow', 'Friday', 'January 9' -> a date; today when they said nothing."""
    low = said.lower().strip()
    if not low or re.search(r"\b(today|now|tonight|this (morning|afternoon|evening))\b", low):
        return now.date()
    if "tomorrow" in low:
        return now.date() + dt.timedelta(days=1)
    at, _ = parse_when(re.sub(r"\b(on|this|next|for|the)\b", " ", low).strip() + " at noon", now.replace(hour=0, minute=0, second=0))
    return at.date() if at else now.date()


async def soon(job, seconds=5.0):
    """A part of the plan, or '' when it takes too long or does not work."""
    try:
        return await asyncio.wait_for(job, seconds) or ""
    except (web.Trouble, asyncio.TimeoutError):
        return ""


# ---------------------------------------------------------------- the parts
async def storm(p, now, hours=36, size=110):
    home = p.settings.get("home")
    return outlook.told(await outlook.warnings(home, now, hours), now, 3, size) if home else ""


async def sky(p, now, date, moment):
    home = p.settings.get("home")
    if not home:
        return ""
    data = await web.forecast(home)
    ahead = (date - now.date()).days
    if ahead > 6:
        return ""
    if ahead > 0:
        text = web._day(data, ahead, "Tomorrow" if ahead == 1 and moment == "night" else "Weather")
        return text + (" " + outlook.clothes(data, True) if ahead == 1 and moment != "day" else "")
    c, d = data["current"], data["daily"]
    text = "It is %d degrees%s and %s, high %d." % (round(c["temperature_2m"]), "" if data["us"] else " Celsius", web.SKY.get(c["weather_code"], "mixed"), round(d["temperature_2m_max"][0])) if now.hour < 17 or moment == "leaving" else ""
    wet = outlook.spells(data, 14)
    return " ".join(t for t in (text, outlook.wet(data) if wet else "It stays dry.", outlook.clothes(data) if moment in ("morning", "leaving") else "") if t)


async def trains(p, now, moment):
    if not p.settings.get("stops"):
        return ""
    if moment == "leaving":
        text = await mbta.coming(p.settings, now)
        return "Trains: " + re.sub(r"^Live from the MBTA\. | Tell them every line.*$", "", text)
    text = await mbta.brief(p.settings, now, 200)
    return "" if "no alerts" in text else "Trains: " + text.split(": ", 1)[-1]


async def dates_of(p, date):
    """What the calendar says for that day (when somebody has connected one)."""
    return await p.agenda.day(date, p.store.now())


def planned(p, now, date):
    """Reminders and alarms of that day."""
    items = [i for i in p.clock.waiting() if i["kind"] not in ("watch", "chat", "timer") and p.clock.when(i).date() == date]
    return "Reminders: %s." % "; ".join("%s at %s" % (i["what"], mbta.clock(p.clock.when(i))) for i in items[:5]) if items else ""


def chores(p, now, date):
    if (date - now.date()).days > 1:
        return ""
    due = [t for _, t in p.logbook_.due(now, max(0, (date - now.date()).days))]
    return "Chores that are due: %s." % ", ".join(due[:4]) if due else ""


def special_dates(p, now, date):
    ahead = (date - now.date()).days
    out = ["%s%s" % (f["text"], "" if d == ahead else " (tomorrow)" if d - ahead == 1 else " (in %d days)" % (d - ahead)) for d, f in p.memory.coming(ahead + 3) if d >= ahead][:2]
    out += ["%s is %s" % (h, "that day" if ahead and d == ahead else "today" if d == 0 else "tomorrow") for h in words.HOLIDAYS for d in [(words.next_holiday(h, now.date()) - now.date()).days] if d == ahead or d == ahead + 1 and ahead == 0][:1]
    return "Dates: %s." % "; ".join(out) if out else ""


def take_along(p):
    """The list called "leaving" and the shopping list."""
    lists = p.store.doc("lists", {})
    bag = next((v for k, v in lists.items() if v and re.search(r"\b(leav|take|bring|don'?t forget|door|pack my bag)", k)), [])
    shop = lists.get("shopping") or []
    return " ".join(t for t in ("Don't forget: %s." % ", ".join(bag[:6]) if bag else "", "On the shopping list: %s%s." % (", ".join(shop[:5]), " and %d more" % (len(shop) - 5) if len(shop) > 5 else "") if shop else "") if t)


def first_alarm(p, now):
    limit = (now + dt.timedelta(hours=16))
    alarm = next((i for i in p.clock.waiting() if i["kind"] == "alarm" and p.clock.when(i) <= limit), None)
    return "The alarm is set for %s." % mbta.clock(p.clock.when(alarm)) if alarm else "No alarm is set for the morning."


# ---------------------------------------------------------------- all together
async def plan(p, moment="", day=""):
    now = p.store.now()
    date = which_day(day, now)
    moment = moment_of(moment or ("the day" if date != now.date() else ""), now)
    if moment == "night" and date == now.date() and now.hour >= 4:
        date += dt.timedelta(days=1)                               # in the evening people ask about tomorrow
    today = date == now.date()
    jobs = [soon(storm(p, now)) if (date - now.date()).days <= 1 else soon(asyncio.sleep(0, "")), soon(sky(p, now, date, moment)), soon(trains(p, now, moment)) if today or moment == "night" else soon(asyncio.sleep(0, "")), soon(dates_of(p, date), 6)]
    warn, weather, ride, calendar = await asyncio.gather(*jobs)
    name = "" if today else "Tomorrow" if (date - now.date()).days == 1 else date.strftime("%A, %B %d").replace(" 0", " ")
    parts = ["Weather warning: " + warn if warn else ""]
    if moment == "leaving":
        parts += [weather, ride, take_along(p), calendar]
    elif moment == "home":
        parts += [planned(p, now, date), calendar, chores(p, now, date), take_along(p) if not planned(p, now, date) else ""]
    else:
        parts += [weather, calendar, planned(p, now, date), ride, chores(p, now, date), special_dates(p, now, date), first_alarm(p, now) if moment == "night" else ""]
    text = " ".join(t.strip() for t in parts if t)
    if not any(parts[1:]) and not warn:
        text = "Nothing is planned."
    how = {"leaving": "They are about to leave. Tell them the warning if there is one, the clothes, the next train they need, and what to take along, in at most four short sentences. Then wish them a good trip.",
           "home": "They just came home. Welcome them, then tell them only what matters now, in one or two short sentences.",
           "night": "Tell them about tomorrow in at most three short sentences, the important things first.%s%s Then say good night." % (" Ask if they want an alarm." if "No alarm" in text else "", p.morning.evening() if moment == "night" and not 4 <= now.hour < 17 else ""),
           "morning": "Tell them this as a friendly morning briefing in at most five short sentences, the warning first. Leave out what does not matter today.",
           "day": "Tell them the important things in at most four short sentences, a warning first."}[moment]
    if not p.settings.get("home"):
        how += " You don't know their town yet, so the weather is missing: ask for it at the end."
    return (name + ": " if name and not (moment == "night" and name == "Tomorrow") else "") + text, how


async def important(p):
    """For the greeting: a storm warning, or trouble on their lines right now. Every piece of news only once in six hours."""
    now, home = p.store.now(), p.settings.get("home")
    told, out = p.store.doc("told", {}), []
    fresh = lambda key: now.timestamp() - told.get(key, 0) > 6 * 3600

    async def warn():
        return [w for w in await outlook.warnings(home, now, 30) if w["severity"] in ("Extreme", "Severe")] if home else []

    async def rail():
        own = p.settings.get("stops") or []
        return [a for a in await mbta.alerts(list(dict.fromkeys(e["route"] for e in own)), now) if a["now"] and not a["old"] and a["severity"] >= 5 and mbta.touches(a, own)] if own else []
    storms, trouble = await asyncio.gather(soon(warn(), 2.0), soon(rail(), 2.0))
    storms = [w for w in storms or [] if fresh("%s %s" % (w["event"], w["from"].date()))]
    if storms:
        out.append("a weather warning: " + outlook.told(storms, now, 2, 90))
        told.update({"%s %s" % (w["event"], w["from"].date()): now.timestamp() for w in storms})
    trouble = [a for a in trouble or [] if fresh(a["text"][:60])][:1]
    if trouble:
        out.append("trouble with their trains: " + web.clip(trouble[0]["text"], 150))
        told[trouble[0]["text"][:60]] = now.timestamp()
    if out:
        for k in [k for k, t in told.items() if now.timestamp() - t > 7 * 86400]:
            del told[k]
        p.store.save("told")
    return "IMPORTANT, tell them this right after hello, seriously: %s" % " And ".join(out) if out else ""
