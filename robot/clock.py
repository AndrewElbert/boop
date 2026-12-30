"""clock.py - reminders, alarms and timers that ring out loud in the room, also after a restart.

  clock.add("call Mom", "at 6")            -> (item, "") or (None, what to ask the person)
  clock.find("mom") / cancel / snooze / stop
  await clock.run(stop)                     rings whatever is due

Kinds: timer, alarm, reminder, chat (the Mac wakes the robot, so the robot starts talking by itself), watch (watch.py keeps an eye
on something; "at" is when it gives up) and news (said right away).
"""
import asyncio
import datetime as dt
import logging
import re

from times import first_time, following, how_often, parse_when, say_rule
from words import say_when, spoken

log = logging.getLogger("clock")
LATE = dt.timedelta(minutes=10)
HOW_OFTEN = "I can't repeat it like that. I can do every day, on certain days of the week, every other week, every month, every year, or every few hours. Ask which of these they want."


class Clock:
    def __init__(self, store, room):
        self.store, self.room = store, room
        self.book = store.doc("reminders", {})
        self.book.setdefault("next", 1)
        self.book.setdefault("items", [])
        self.ringing, self.changed = {}, asyncio.Event()
        self.alone, self.tune, self.away = None, None, None        # set by powers: the Mac's own answer to a planned question, music for an alarm, and a message to the phone when nobody is home
        self.dawn, self.jobs = None, set()                         # and what comes when somebody has switched off the morning alarm

    # ---------------------------------------------------------------- the list
    def waiting(self):
        return sorted((i for i in self.book["items"] if i["state"] == "waiting"), key=lambda i: i["at"])

    def when(self, item):
        return dt.datetime.fromisoformat(item["at"])

    def label(self, item, now=None):
        now = now or self.store.now()
        if item["kind"] == "watch":
            return item["what"]
        if item.get("music"):
            item = dict(item, what="%s with %s" % (item["what"], item["music"]))
        again = say_rule(item["repeat"])
        return "%s %s%s" % (item["what"], say_when(self.when(item), now), ", " + again if again else "")

    def add(self, what, when, repeat="", kind=""):
        now = self.store.now()
        text = "%s %s" % (what, when)
        rule = how_often(repeat, when)
        if rule is None:
            return None, HOW_OFTEN
        wake = re.search(r"\b(wak(e|ing)|get(ting)? (me |us |him )?up)\b", text.lower()) and re.fullmatch(r"(at |by |for )?0?([4-9]|1[01])(:\d\d)?( o'?clock)?", when.strip().lower())
        if wake and not rule:                                           # nobody wants to be woken at 7 in the evening, but after a nap at 4 in the afternoon
            nap, _ = parse_when(when, now)
            when += "" if nap and 11 <= now.hour < 18 and nap - now < dt.timedelta(hours=2, minutes=30) else " am"
        at, problem, rule = first_time(rule, repeat, when, now) if rule else parse_when(when, now, strict=when != what) + ("",)
        if not at:
            return None, ("That time has already passed. Ask for a new time." if problem == "past" else "That is too far away." if problem == "far"
                          else "I don't understand that time. Ask when, for example in 10 minutes, or tomorrow at 7 in the morning.")
        what = spoken(what)[:140].strip(" .!?,") or ""
        low = text.lower()
        if kind not in ("timer", "alarm", "reminder", "chat"):
            kind = ("alarm" if re.search(r"\balarm\b|\bwake\b", low) else "timer" if re.search(r"\btimer\b", low) or not what else "reminder")
        what = re.sub(r"^(remind (me|us) (to|about|that) |reminder (to|for|about) |to )", "", what, flags=re.IGNORECASE)
        what = re.sub(r"^(set )?(an? |the )?(timer|alarm)( for)?\b", "", what, flags=re.IGNORECASE).strip() or {"alarm": "wake up", "timer": "timer"}.get(kind, "something")
        for old in self.waiting():
            if old["what"].lower() == what.lower() and abs((self.when(old) - at).total_seconds()) < 60:
                return old, ""
        if len(self.waiting()) >= 60:
            return None, "There are already sixty reminders. Cancel some first."
        item = {"id": self.book["next"], "what": what, "at": at.isoformat(timespec="milliseconds"), "repeat": rule, "kind": kind, "state": "waiting", "made": now.isoformat(timespec="seconds")}
        self.book["next"] += 1
        self.book["items"] = [i for i in self.book["items"] if i["state"] == "waiting"] + [i for i in self.book["items"] if i["state"] != "waiting"][-40:] + [item]
        self.store.save("reminders")
        self.changed.set()
        return item, ""

    def watch(self, what, spec, until):
        """Keep an eye on something until that time. what reads like: tell them when the rain stops."""
        for old in self.waiting():
            if old["kind"] == "watch" and old["what"].lower() == what.lower():
                self.cancel([old])
        now = self.store.now()
        item = {"id": self.book["next"], "what": what, "at": until.isoformat(timespec="seconds"), "repeat": "", "kind": "watch", "watch": spec, "state": "waiting", "made": now.isoformat(timespec="seconds")}
        self.book["next"] += 1
        self.book["items"].append(item)
        self.store.save("reminders")
        return item

    def announce(self, text):
        """Say something important now, and again a little later if nobody reacts. If nobody hears it, it is told at the next hello."""
        now = self.store.now()
        self.book["items"].append({"id": self.book["next"], "what": text, "at": now.isoformat(timespec="milliseconds"), "repeat": "", "kind": "news", "state": "waiting", "made": now.isoformat(timespec="seconds")})
        self.book["next"] += 1
        self.store.save("reminders")
        self.changed.set()

    def find(self, which):
        """The waiting reminders that match what somebody said."""
        which, all_of_them = str(which).lower(), self.waiting()
        kinds = [i for i in all_of_them if re.search(r"\b%ss?\b" % i["kind"], which)]
        if re.search(r"\b(all|every|everything|them)\b", which):
            return kinds if re.search(r"\b(timer|alarm|reminder)s?\b", which) else all_of_them      # "all my timers" leaves the alarm for the morning alone
        keys = {w.rstrip("s") for w in re.findall(r"[a-z]{3,}", which)} - {"the", "for", "reminder", "timer", "alarm", "about", "one", "that", "last", "next", "first", "minute", "please"}
        hits = [i for i in all_of_them if keys & {w.rstrip("s") for w in re.findall(r"[a-z]{3,}", i["what"].lower())}]
        if hits:
            return hits
        now = self.store.now()
        at, _ = parse_when(which, now) if re.search(r"\d", which) else (None, "")
        if at:
            near = [i for i in all_of_them if abs((self.when(i) - at).total_seconds()) < 120]
            if near:
                return near
        if keys:
            return []
        pool = kinds or all_of_them
        if "last" in which:
            return pool and [max(pool, key=lambda i: i["id"])]
        return pool[:1] if "next" in which or "first" in which or len(pool) == 1 else pool

    def cancel(self, items):
        for i in items:
            i["state"] = "cancelled"
        self.store.save("reminders")
        self.changed.set()

    # ---------------------------------------------------------------- ringing
    def stop(self):
        """Somebody heard it. Returns what was ringing."""
        was = [r["item"] for r in self.ringing.values()]
        for r in self.ringing.values():
            r["heard"].set()
        return was

    def snooze(self, minutes):
        recent = self.stop() or [i for i in self.book["items"] if i.get("rang") and self.store.now() - dt.datetime.fromisoformat(i["rang"]) < dt.timedelta(minutes=30)][-1:]
        made = []
        for i in recent:
            item, _ = self.add(i["what"], "in %d minutes" % minutes, kind=i["kind"])
            if item:
                made.append(item)
        return made

    def unheard(self):
        """Things that rang while nobody answered in the last 12 hours. Told once, the next time somebody says hello."""
        now, out = self.store.now(), []
        for i in self.book["items"]:
            if i.get("unheard") and now - dt.datetime.fromisoformat(i["rang"]) < dt.timedelta(hours=12):
                out.append(i)
            if i.get("unheard"):
                i["unheard"] = False
        if out:
            self.store.save("reminders")
        return out

    async def run(self, stop):
        while not stop.is_set():
            now = self.store.now()
            for item in self.waiting():
                if self.when(item) > now:
                    break
                if item["kind"] == "watch":                           # it did not happen in time
                    item["state"] = "ended"
                    self.store.save("reminders")
                    continue
                late = now - self.when(item) > LATE
                item["rang"] = now.isoformat(timespec="seconds")
                again = following(self.when(item), item["repeat"], now) if item["repeat"] else None
                if again:
                    copy = dict(item, id=self.book["next"], at=again.isoformat(timespec="seconds"), rang=None)
                    self.book["next"] += 1
                    self.book["items"].append(copy)
                item["state"] = "rang"
                self.store.save("reminders")
                if late and (item["repeat"] or now - self.when(item) > dt.timedelta(hours=3)):
                    item["unheard"] = not item["repeat"]          # the Mac was asleep: mention it later, don't shout
                    self.store.save("reminders")
                    continue
                heard = asyncio.Event()
                self.ringing[item["id"]] = {"item": item, "heard": heard}
                self._keep(self._ring(item, heard, late))
            ahead = self.waiting()
            wait = min(20.0, max(0.05, (self.when(ahead[0]) - self.store.now()).total_seconds())) if ahead else 20.0
            self.changed.clear()
            waits = [asyncio.ensure_future(self.changed.wait()), asyncio.ensure_future(stop.wait())]
            _, pending = await asyncio.wait(waits, timeout=wait, return_when=asyncio.FIRST_COMPLETED)
            for p in pending:
                p.cancel()

    def _keep(self, work):
        """Do it in the background. Python forgets a job that nobody holds on to, and an alarm must not be forgotten."""
        job = asyncio.ensure_future(work)
        self.jobs.add(job)
        job.add_done_callback(self.jobs.discard)

    async def _wake_gently(self, item, heard, clock):
        """Music that starts quietly and grows for a minute. True when somebody reacted; if not, the loud alarm follows."""
        self.room.grow(60)
        try:
            problem, _ = await asyncio.wait_for(self.tune(item["music"]), 20)
        except Exception as e:
            problem = type(e).__name__
        if problem:
            log.info("no music for the alarm: %s", problem)
            self.room.gain = None
            return False
        for wait in (8, 40, 40):
            try:
                await asyncio.wait_for(heard.wait(), wait)
                return True
            except asyncio.TimeoutError:
                await self.room.say("Good morning. It's %s." % clock)
        await self.room.stop_music()
        return False

    def _up(self, item):
        """Somebody is awake now."""
        if item["kind"] == "alarm" and self.dawn:
            self._keep(self.dawn())

    async def _ring(self, item, heard, late):
        log.info("ringing: %s", item["kind"])
        self.store.log("rang", item["what"], what=item["kind"])
        clock = self.store.now().strftime("%I:%M").lstrip("0")
        sorry = "Sorry, I'm a little late. " if late else ""
        line = {"timer": "Time's up! %s" % ("Your timer is done." if item["what"] == "timer" else "Timer for %s." % item["what"]),
                "alarm": "It's %s. %s" % (clock, "Good morning! Time to get up." if item["what"] == "wake up" else "Alarm: %s." % item["what"]),
                "reminder": "Here is your reminder: %s." % item["what"], "news": item["what"]}.get(item["kind"], "")
        try:
            if item["kind"] == "chat":
                if await self.room.call_robot(item["what"]) is False:
                    text = await self.alone(item["what"]) if self.alone else ""       # the day plan, the weather and the trains: the Mac can tell them alone
                    await self.room.say(text or "Sorry, %s. He wanted to talk about this: %s." % (self.room.excuse(), item["what"]))
                    item["unheard"] = not text
                heard.set()
                return
            if item.get("music") and self.tune and await self._wake_gently(item, heard, clock):
                return self._up(item)
            rounds, gap = {"timer": (3, 12), "alarm": (12, 15), "reminder": (2, 45), "news": (2, 60)}[item["kind"]]
            for n in range(rounds):
                try:
                    await self.room.effect({"timer": "ding", "alarm": "level up"}.get(item["kind"], "magic"), min(1.0, 0.5 + 0.1 * n), wait=True)
                except Exception as e:                                # a missing effect must never stop an alarm
                    log.warning("no effect sound: %s", e)
                await self.room.say(sorry + line)
                try:
                    await asyncio.wait_for(heard.wait(), gap)
                    return self._up(item)
                except asyncio.TimeoutError:
                    continue
            item["unheard"] = True
            if self.away and await self.away(line):
                item["unheard"] = False                                # it is on the phone now
        except Exception:
            log.exception("ringing failed")
            item["unheard"] = True
        finally:
            self.ringing.pop(item["id"], None)
            self.store.save("reminders")
