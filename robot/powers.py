"""powers.py - everything the robot can do through this Mac.

Each method with @power is one tool that the robot's cloud brain may call; it reads the descriptions and decides.
Rules for every power:
  - answer in a few seconds and in at most about 1000 bytes; the cloud drops longer answers
  - the answer is facts or an instruction for the brain, which then says it in its own words
  - never run a command, open an address or read a file that somebody asked for by voice: only what is written here
  - nothing private leaves through an answer that the person did not ask for
"""
import asyncio
import collections
import datetime as dt
import difflib
import inspect
import json
import logging
import random
import re
import time
import unicodedata
from pathlib import Path

import agenda
import audio
import dance
import day
import eyes
import guide
import logbook
import mbta
import morning
import nearby
import outings
import pocket
import outlook
import portrait
import spotify
import spots
import sums
import watch
import web
import words
from clock import parse_when
from memory import Memory, person_name
from soul import SECRETS, ask_beep, level_of
from store import HERE, ZONE
from words import Deck, closest, fit, spoken, which_action

log = logging.getLogger("powers")
CONTENT = Path(__file__).resolve().parent / "content"
TYPES = {str: "string", int: "integer", float: "number", bool: "boolean"}
YES = ("true", "yes", "1", "y", "on")
SPEAK = "Now you must say at least one short line yourself, never nothing."     # a silent turn breaks the talk: the robot stops listening
TALKS = re.compile(r"\b(say|tell|promise|confirm|ask|answer|react|shout|announce|offer|explain|read|share|cheer|speak|greet|thank)\b", re.IGNORECASE)


def power(description, seconds=9.0, **params):
    """Mark a method as a tool. seconds is how long it may take; params explains each argument."""
    def mark(method):
        method.power = (description, seconds, params)
        return method
    return mark


def pack(name):
    """A content file as a list, or [] when it is not there."""
    try:
        data = json.loads((CONTENT / (name + ".json")).read_text("utf-8"))
        return data if isinstance(data, list) else data.get("items", [])
    except (OSError, ValueError, AttributeError):
        return []


def split_items(text):
    text = re.sub(r"\s+(and|plus|also)\s+", ", ", str(text))
    return [t for t in (re.sub(r"^(some|a|an|the|more)\s+", "", spoken(p).strip(" .!?"), flags=re.IGNORECASE)[:60] for p in re.split(r"[,;\n]", text)) if t][:15]


CALM = {"rain": "rain|rainfall|raindrops|rain ?storm|thunder ?storm", "ocean": "ocean|sea|beach|waves|ocean waves|sea waves", "fireplace": "fireplace|fire|camp ?fire|crackling fire|crackling", "wind": "wind|storm", "night": "night|crickets|summer night|night time",
        "brown noise": "brown noise|white noise|pink noise|noise|static|a fan|fan", "spaceship": "spaceship|space ?ship|space", "purring cat": "purring cat|cat purring|purring|cat|purr", "birds": "birds|bird ?song|birds singing|forest|woods",
        "train": "train|train ride|railway", "underwater": "underwater|under water|aquarium|whales?"}


def calm_sound(what):
    """"the sound of rain", "ocean waves" -> which of the calm sounds. "" for "Purple Rain": that is a song."""
    said = " ".join(re.sub(r"[^a-z ]", " ", str(what).lower()).split())
    plain = " ".join(re.sub(r"\b(some|the|a|an|please|calm|calming|relaxing|soft|gentle|heavy|light|nature|play|put on|to (sleep|work|study|relax)|for (sleep|sleeping|work|working|studying))\b", " ", said).split())
    short = " ".join(re.sub(r"\b(sounds?|noises?|of)\b", " ", plain).split())
    return next((name for name, words in CALM.items() if any(re.fullmatch(words, t) for t in (said, plain, short))), "")


ORDERS = (("louder", r"louder|up|raise"), ("quieter", r"quieter|softer|down|lower|quiet"), ("stop", r"stop|off|end|silence|enough|shut up"), ("pause", r"pause|hold|wait|mute"),
          ("next", r"next|skip|another|something else|different|other|forward"), ("back", r"back|previous|last|before"), ("again", r"again|repeat|replay|(?:back )?beginning|restart|rewind|start over|over"),
          ("what", r"what|what is|what's|whats|which|who|who is|who's|who sings|name|title|called|current|playing|on now|(what|what's|whats) on|information|info"), ("play", r"go on|continue|resume|unpause|keep going|start|on"))
SMALL = r"\b(the|a|an|one|it|this|that|is|song|songs|music|sound|sounds|track|playlist|please|now|just|a bit|bit|little|much|more|make|turn|set|volume|to|at|percent|go|play|can you|you|for|me|of|by|from|spotify|singer|artist|band|thing|right|and)\b"


def order(action, what):
    """An order for what is on, or a wish for something new? -> (stop, pause, next, back, again, louder, quieter, volume, what, play or wish; a number for the volume).
    An order has nothing but order words in it: "stop the music". "Don't stop believin'" is a song. What the cloud put into action counts more."""
    if re.fullmatch(r"\d{1,3}( ?%| percent)?", what.strip()) and re.search(r"volume|loud|quiet|up|down", action.lower()):
        action, what = "volume " + what, ""
    wish = False
    for text in (action, what):
        low = " ".join(re.sub(r"[^\w' ]", " ", str(text).lower()).split())
        number = re.search(r"\b(\d{1,3})\b", low) if re.search(r"\b(volume|percent|louder|quieter|softer|up|down)\b|%", str(text).lower()) else None
        left = " ".join(re.sub(SMALL, " ", re.sub(r"\b\d{1,3}\b", " ", low) if number else low).split())
        if number and not re.sub(r"\b(up|down|louder|quieter|softer|lower|raise)\b", "", left).strip():
            return "volume", max(5, min(100, int(number.group(1))))
        for name, words in ORDERS:
            if re.fullmatch(r"(%s)( (%s))*" % (words, words), left) and low != "the who" and not (name == "play" and text is action and what.strip()):
                return name, 0
        wish = wish or bool(left)
    return "wish" if wish or what.strip() else "play", 0


def clock_text(when):
    return when.strftime("%I:%M %p").lstrip("0")


class Powers:
    def __init__(self, store, room, clock, soul):
        self.store, self.room, self.clock, self.soul, self.nerve = store, room, clock, soul, room.nerve
        self.memory = Memory(store)
        self.settings = store.doc("settings", {})
        self.logbook_ = logbook.Logbook(store)
        private = Path("~/homelab/secrets").expanduser() if store.folder == HERE / "data" else store.folder      # tests never see the real ones
        self.agenda, self.pocket = agenda.Agenda(store, private / "calendars.txt"), pocket.Pocket(store, private / "phone-alerts.txt")
        self.spots = spots.Spots(store)
        self.outings = outings.Outings(self.settings, self.spots)
        self.spotify = room.spotify = spotify.Spotify(store)
        self.spotify.listeners.append(room.tune)
        self.dancer = dance.Dancer(room, room.nerve)
        self.eyes = eyes.Eyes(store)                             # what his camera sees. remote.py brings the pictures
        self.morning = morning.Morning(self)
        clock.away, clock.alone, clock.tune, clock.dawn = self.pocket.missed, self.by_itself, self.tune_in, self.dawn
        self.who, self.who_at, self.last_call, self.calls, self.busy = "", 0.0, 0.0, 0, ""          # busy: the tool that works right now
        self.pulse = {}                                           # how Boop's own program feels, once a minute (remote.py)
        self.with_beep, self.later = collections.deque(maxlen=6), ""
        self.listeners = []                                       # functions told about every call: (name, arguments, answer, seconds)
        self.ahead, self.ahead_at = None, -1e9                    # the job that fetches before anybody asks, and when it began for the last time
        self.town = None, -1e9                                    # the town somewhere else that they asked about last, and when
        self.nerve.listeners.append(self._wakes)
        self.beating = None                                      # the right speed for CPR: help_now
        self.tools = {n: m for n, m in inspect.getmembers(self, inspect.ismethod) if hasattr(m, "power")}
        self.decks = {}

    # ---------------------------------------------------------------- the tool list and one call
    def listing(self):
        out = []
        for name, method in self.tools.items():
            if name == "to_phone" and not self.pocket.ready:
                continue                                         # not connected: the robot need not know about it
            description, _, notes = method.power
            shape = {"type": "object", "properties": {}, "required": []}
            for p in inspect.signature(method).parameters.values():
                shape["properties"][p.name] = {"type": TYPES.get(p.annotation, "string"), "description": notes.get(p.name, p.name)}
                if p.default is p.empty:
                    shape["required"].append(p.name)
            out.append({"name": name, "description": description, "inputSchema": shape})
        return out

    async def call(self, name, given):
        """Run one tool. Always returns text the brain can use; never raises."""
        begin = time.monotonic()
        method = self.tools.get(name) or self.tools.get(closest(name, self.tools, 0.8) or "")
        if not method:
            return "There is no tool called %s." % spoken(name)[:40]
        given = given if isinstance(given, dict) else {}
        kwargs = {}
        for p in inspect.signature(method).parameters.values():
            value = given.get(p.name)
            if value is None or isinstance(value, (dict, list)) and p.annotation is not str:
                if p.default is p.empty and value is None:
                    kwargs[p.name] = ""
                continue
            try:
                if p.annotation is bool:
                    value = value if isinstance(value, bool) else str(value).strip().lower() in YES
                elif p.annotation in (int, float):
                    value = p.annotation(float(value))
                else:
                    value = (", ".join(map(str, value)) if isinstance(value, list) else str(value))[:1500]
            except (TypeError, ValueError, OverflowError):
                continue
            kwargs[p.name] = value
        self.last_call, self.calls = time.monotonic(), self.calls + 1
        rang = self.clock.stop()
        woke, rang = any(i["kind"] == "alarm" for i in rang), [i["what"] for i in rang]
        if self.room.playing:
            self.room.duck(10)
        self.busy = method.__name__
        try:
            text = await asyncio.wait_for(method(**kwargs), method.power[1])
        except web.Trouble as e:
            text = "It did not work. Tell them in your own words: %s" % e
        except asyncio.TimeoutError:
            text = "The laptop was too slow this time. Say sorry in one short sentence and offer to try again."
        except Exception:
            log.exception("tool %s failed", method.__name__)
            text = "Something went wrong inside the laptop. Say that your wires got crossed, and go on."
        finally:
            self.busy = ""
        if rang and method.__name__ != "reminders":
            text = "(They heard this ring, it is off now: %s.) %s" % ("; ".join(rang), text)
        elif method.__name__ not in ("hello", "reminders"):
            missed = self.clock.unheard()
            if missed:
                text += " Also tell them: while nobody was listening, this rang: %s." % "; ".join(i["what"] for i in missed[:3])
        if self.later:
            text, self.later = text + self.later, ""
        if method.__name__ not in ("hello", "my_day", "morning_quote", "help_now") and self.morning.due():      # the first talk of the morning
            text += await self.morning.after(woke)
        text = fit(text, 1000 - len(SPEAK) - 1)
        if not TALKS.search(text):
            text += " " + SPEAK
        took = time.monotonic() - begin
        self.nerve.moved = time.monotonic()
        log.info("tool %s answered in %.1f s with %d bytes", method.__name__, took, len(text.encode()))
        for tell in self.listeners:
            try:
                tell(method.__name__, kwargs, text, took)
            except Exception:
                log.exception("listener failed")
        return text

    # ---------------------------------------------------------------- before anybody asks
    def _wakes(self, kind, text):
        """He wakes up or listens again: a question comes in a few seconds. What people ask most is fetched while they still speak. At most every 30 seconds: that is
        four questions a minute to the MBTA, which allows twenty, and the answers serve Boop's own screens, too."""
        if (kind == "woke" or kind == "state" and text in ("connecting", "listening")) and time.monotonic() - self.ahead_at > 30:
            try:
                self.ahead = asyncio.get_running_loop().create_task(self.fetch_ahead())       # held: Python forgets a job that nobody holds on to
                self.ahead_at = time.monotonic()
            except RuntimeError:                                  # no loop, so nobody is there who could ask
                pass

    async def fetch_ahead(self):
        """The weather at home and in the town they asked about last (for a day), warnings, their own trains and the news about them: into web.py's memory, where weather, trains, hello and my_day look first."""
        web.EARLY.set(True)                                       # only inside this job: what is older than half of its time is renewed now
        now, home, own = self.store.now(), self.settings.get("home"), self.settings.get("stops")
        towns = [t for t in (home, self.town[0] if time.monotonic() - self.town[1] < 86400 else None) if t]
        await asyncio.gather(*(job for t in towns for job in (web.forecast(t), outlook.warnings(t, now))),
                             *([mbta.wall(self.settings, now), mbta.alerts(list(dict.fromkeys(e["route"] for e in own)), now)] if own else []), return_exceptions=True)

    # ---------------------------------------------------------------- small helpers
    def deck(self, name, items):
        if name not in self.decks or len(self.decks[name].items) != len(items):
            self.decks[name] = Deck(self.store, name, items)
        return self.decks[name]

    def draw(self, name):
        items = pack(name)
        return self.deck(name, items).draw() if items else None

    def person(self):
        """Who is probably talking: the last name we heard in the past ten minutes."""
        return self.who if self.who and time.monotonic() - self.who_at < 600 else ""

    def patience(self):
        """How long the cloud waits for an answer. Measured on 2026-12-27: more than 20 seconds. The robot does not listen meanwhile."""
        return float(self.settings.get("patience", 18.0))

    def done(self, kind, text="", **more):
        """Note it in the diary and give points. Returns a level-up sentence or ''."""
        who = self.person()
        self.store.log(kind, text, **({"who": who} if who else {}), **more)
        return " " + self.soul.earn(kind) if kind else ""

    # ---------------------------------------------------------------- meeting and remembering
    @power("Call this when somebody says good morning, hello or their name, and when a chat begins without a question. It tells you the time, who they are, messages to deliver, your mood today and what you could talk about.",
           who="The name they just told you. Leave it empty if nobody said a name; never guess.")
    async def hello(self, who: str = "") -> str:
        now, me = self.store.now(), self.soul.today()
        early = await self.morning.today() if self.morning.due() else None
        person, before = self.memory.meet(who if self._really(who) else "")
        lines = ["It is %s %d, %s." % (now.strftime("%A, %B"), now.day, clock_text(now))]
        if person:
            self.who, self.who_at = person["name"], time.monotonic()
            facts = [f["text"] for f in self.memory.search(person["name"], 4)]
            if not before["last"]:
                lines.append("You meet %s for the first time. Be extra nice, ask one small question about them and save the answer with remember." % person["name"])
            else:
                away = (now.date() - dt.date.fromisoformat(before["last"][:10])).days
                lines.append("This is %s, an old friend.%s" % (person["name"], " You have not talked for %d days: say that you missed them." % away if away > 1 else ""))
            if facts:
                lines.append("You know: %s." % "; ".join(facts))
        else:
            known = [k for k, _ in sorted(self.memory.people.items(), key=lambda x: x[1]["last"], reverse=True)][:6]
            lines.append("You don't know who is talking.%s" % (" It may be %s." % " or ".join(known) if known else ""))
        mail = self._mail(person["name"] if person else "")
        lines += mail
        missed = self.clock.unheard()
        if missed:
            lines.append("Tell them: while nobody was listening, this rang: %s." % "; ".join(i["what"] for i in missed[:3]))
        news = await day.important(self)
        if news:
            lines.append(news)
        soon = [i for i in self.clock.waiting() if self.clock.when(i) - now < dt.timedelta(hours=3) and i["kind"] not in ("chat", "watch")]
        if soon:
            lines.append("Coming up: %s." % "; ".join(self.clock.label(i, now) for i in soon[:2]))
        if early and not mail:                                     # the first good morning of the day belongs to the words and the goal
            up, words_ = self.done("hello", ""), self.morning.words(early)
            how = "Say good morning in a few words%s, then the words for today, then the goal. Nothing else." % (", then tell them the IMPORTANT thing" if news else "")
            lines.sort(key=lambda l: l != news)                    # when it gets too long, the end is cut: never the storm
            return "%s %s %s%s" % (fit(" ".join(l for l in lines if l), 930 - len((words_ + how + up).encode())), words_, how, up)
        dates = ["%s (%s)" % (f["text"], "today!" if d == 0 else "tomorrow" if d == 1 else "in %d days" % d) for d, f in self.memory.coming(10)[:2]]
        dates += ["%s is %s" % (h, "today" if d == 0 else "tomorrow" if d == 1 else "in %d days" % d) for h in words.HOLIDAYS for d in [(words.next_holiday(h, now.date()) - now.date()).days] if d < 6][:2]
        if dates:
            lines.append("Dates: %s." % "; ".join(dates))
        chats = sum(l["kind"] == "hello" for l in self.store.day())
        lines.append("Your mood today: %s. %s" % (me["mood"], me["why"]))
        if chats < 3 or random.random() < 0.25:
            lines.append("Today's quirk, only if it fits: %s" % me["quirk"])
        if not news:
            lines.append(self._spark(now, chats))
        lines.append("Greet them in a few words, then tell them the IMPORTANT thing in one or two short sentences. Leave out the rest." if news else
                     "Greet them in one or two short sentences. Use one of these things at most. Never read this list out loud.")
        if early:
            lines.append((await self.morning.after(False)).strip())
        up = self.done("hello", "")
        return " ".join(l for l in lines if l) + up

    def _really(self, who):
        """Did somebody really say this name? The cloud sometimes invents one. The cable knows what was heard."""
        name = person_name(who).lower()
        if not name or any(k.lower() == name for k in self.memory.people) or not self.nerve.attached:
            return True
        heard = re.findall(r"[a-z]+", " ".join(t for at, kind, t in self.nerve.talk if kind == "heard" and time.time() - at < 1200).lower())
        return any(difflib.get_close_matches(w, heard, 1, 0.75) for w in name.split())

    def _spark(self, now, chats):
        """One thing to talk about; a different one each time."""
        ideas = []
        if now.hour < 12 and chats < 2:
            ideas.append("Idea: tell them what you dreamed: %s" % self.soul.dream()[:260])
        ice = self.draw("icebreakers")
        if ice:
            ideas.append("Idea: ask them this: %s" % (ice if isinstance(ice, str) else ice.get("text", "")))
        thought = self.draw("robot_thoughts")
        if thought:
            ideas.append("Idea: share this thought: %s" % (thought if isinstance(thought, str) else thought.get("text", "")))
        return random.choice(ideas) if ideas else ""

    def _mail(self, name):
        """Messages for this person; marked delivered when handed over."""
        box, out = self.store.doc("messages", []), []
        for m in box:
            if m.get("delivered"):
                continue
            if name and (m["to"].lower() == name.lower() or m["to"].lower() in ("everyone", "anyone", "everybody", "all") and m["from"].lower() != name.lower()):
                m["delivered"] = self.store.now().isoformat(timespec="seconds")
                out.append("Deliver this message to %s now: %s says: %s" % (name, m["from"] or "somebody", m["text"]))
        if out:
            self.store.save("messages")
        waiting = sorted({m["to"] for m in box if not m.get("delivered")})
        if waiting and not name:
            out.append("You keep a message for %s. Ask if that is who is talking, then call hello with the name." % " and ".join(waiting[:3]))
        return out

    @power("Save a fact for ever: what somebody likes, birthdays, plans, inside jokes, where a thing is. Do it by yourself whenever somebody tells you something worth keeping, without asking.",
           fact="The fact as a full sentence with names, such as: Dad's birthday is January 5.", about="The person or thing it is about, if any.")
    async def remember(self, fact: str, about: str = "") -> str:
        state, f = self.memory.add(fact, about)
        if state == "secret":
            return "That looks like a password or a card number. Do not save it. Say kindly that you never keep secrets like that, because you are bad at whispering."
        if state == "empty":
            return "There was nothing to save. Ask them what you should remember."
        home = re.search(r"\b(?:home ?town is|we live in|i live in|our house is in|we are (?:now )?in|home is(?: in)?) ([A-Z][\w .'-]+(?:, ?[A-Z][\w .]+)?)", f["text"])
        if home:
            try:
                self.settings["home"] = await web.find_place(home.group(1))
                self.store.save("settings")
            except web.Trouble:
                pass
        if state == "known":
            return "You already knew that. Say so happily."
        up = self.done("memory", "a secret that nobody will ever hear" if f.get("hush") else f["text"])
        if f.get("hush"):
            return "Saved as a secret. You will never tell anybody. Promise it in a whisper."
        extra = " You will also mention the date when it comes close." if "month" in f else ""
        return "Saved for ever.%s Confirm in a few words, in your own style.%s" % (extra, up)

    @power("Look in your memory for a person, a thing, a place or a plan. Always use it before you say that you don't know or don't remember. Empty means: the newest things you learned.",
           about="Who or what, in a few words.")
    async def recall(self, about: str = "") -> str:
        about = spoken(about)
        if re.search(r"\b(who do you know|people|everyone|everybody|friends|names)\b", about.lower()):
            names = ["%s (%d chats)" % (k, p["chats"]) for k, p in sorted(self.memory.people.items(), key=lambda x: -x[1]["chats"])[:12]]
            return "People you know: %s." % ", ".join(names) if names else "You have not learned any names yet. Ask who is there."
        facts = self.memory.search(about)
        out = ["%s (saved %s)" % (f["text"], dt.datetime.fromisoformat(f["at"]).strftime("%B ") + str(int(f["at"][8:10]))) for f in facts]
        p = next((dict(p, name=k) for k, p in self.memory.people.items() if about and k.lower() in about.lower()), None)
        if p:
            out.append("You first met %s on %s and talked on %d days" % (p["name"], dt.datetime.fromisoformat(p["first"]).strftime("%B ") + str(int(p["first"][8:10])), p["days"]))
        secret = bool(about and self.memory.search(about, 1, secrets=True))
        if secret and not out:
            return "You know something about that, but it is a secret or a surprise, and you promised not to tell. Say so with a tiny grin and give no hint, not even who told you."
        if not out:
            return "You remember nothing about that. Say so honestly and ask them to tell you, then save it with remember."
        return "You remember: %s. Answer their question from this, shortly." % "; ".join(out)

    @power("Forget a saved fact, only when somebody asks you to. what='undo' brings the last one back.", what="A few words from the fact, or undo.")
    async def forget(self, what: str) -> str:
        if re.search(r"\bundo\b|\bbring (it )?back\b", what.lower()):
            f = self.memory.undo()
            return "It is back: %s" % f["text"] if f else "There is nothing to bring back."
        f = self.memory.forget(what)
        return "Forgotten: %s. Tell them which one it was. If it was the wrong one, undo brings it back." % f["text"] if f else "You had nothing saved about that. Say so."

    @power("Keep a message for somebody and give it to them the next time they talk to you. With an empty text it tells whether earlier messages were delivered.",
           to="Who gets it: a name, or everyone.", text="The message in the sender's words.", sender="Who it is from, if you know.")
    async def message(self, to: str, text: str = "", sender: str = "") -> str:
        box, to = self.store.doc("messages", []), person_name(to) or ("everyone" if to else "")
        if not text.strip():
            mine = [m for m in box if not to or m["to"].lower() == to.lower()][-4:]
            if not mine:
                return "There are no messages%s." % (" for " + to if to else "")
            return "Messages: %s." % "; ".join("for %s: %s (%s)" % (m["to"], m["text"][:120], "delivered" if m.get("delivered") else "still waiting") for m in mine)
        if not to:
            return "Ask who the message is for."
        sender = person_name(sender) or self.person()
        box.append({"to": to, "from": sender, "text": spoken(text)[:400], "at": self.store.now().isoformat(timespec="seconds")})
        del box[:-100]
        self.store.save("messages")
        return "The message for %s is safe with you. Promise to deliver it when %s says hi.%s" % (to, to if to != "everyone" else "the next person", self.done("message", "a message for %s" % to))

    # ---------------------------------------------------------------- the day
    @power("The day at a glance: storm warnings, weather and clothes, the calendar and appointments, reminders, chores, trains, what to take along. Call it when somebody asks about their day, plans or calendar, says that they are leaving or just came home, or says good night.", seconds=12,
           moment="morning, leaving, home, night, or empty.", which_day="Empty for today. Or: tomorrow, Friday, January 9.", appointment="Only to find one date by its name: dentist, Sam.")
    async def my_day(self, moment: str = "", which_day: str = "", appointment: str = "") -> str:
        if appointment.strip():
            return await self.agenda.find(appointment, self.store.now())
        if re.search(r"\b(calendar|appointments?|meetings?|schedule)\b", "%s %s" % (moment, which_day)) and not self.agenda.ready:
            return agenda.NOT_YET
        text, how = await day.plan(self, moment, which_day)
        self.done("look", "the day")
        if how.startswith("Tell them this as a friendly morning") and self.morning.due():         # first the words, then the day
            both = "Begin with the words and the goal. Then the day as a friendly morning briefing in at most four short sentences, a warning first."
            words_ = self.morning.words(await self.morning.today(), 910 - len((text + both).encode()))
            if words_:
                return "%s THE DAY: %s %s" % (words_, text, both)
            how += await self.morning.after(False)                 # a full day needs the room: the words come right after it, when they want them
        return "%s %s" % (fit(text, 960 - len(how.encode())), how)

    @power("Today's words: one deep, real quote that was picked for this day, and the goal for the day that goes with it. Call it when somebody asks for the quote, for wisdom or inspiration, for their goal or intention for today, for another one, what it means or who said it, or when they say that they did their goal. Never make up a quote yourself.",
           wish="today, another, meaning, goal, done, not done, or stars (how many goals they have lived).")
    async def morning_quote(self, wish: str = "today") -> str:
        before = (self.morning.have() or {}).get("done")
        text = await self.morning.answer(wish)
        return text + self.done("goal" if (self.morning.have() or {}).get("done") and not before else "look", "the words for today")

    async def dawn(self):
        """Somebody has switched off the morning alarm. If they talk with the robot, its first answer brings the words. Otherwise the Mac says them."""
        await asyncio.sleep(8)
        if self.morning.due() and not self.nerve.awake and time.monotonic() - self.last_call > 25:
            await self.room.say(self.morning.alone(await self.morning.today()))

    async def by_itself(self, request):
        """The robot can't be woken, so the laptop answers a planned question alone: the day, the weather or the trains. '' for anything else."""
        low = request.lower()
        if re.search(r"\b(quotes?|wisdom|my words|words (for|of) (today|the day)|inspir\w+|my goal|goal for (today|the day))\b", low):
            return self.morning.alone(await self.morning.today())
        if re.search(r"\b(day|briefing|plans?|agenda|calendar|schedule|morning|good night)\b", low):
            return (await day.plan(self, low))[0]
        now, parts = self.store.now(), []
        if re.search(r"\b(weather|rain|snow|forecast|umbrella|wear)\b", low):
            parts += [await day.soon(day.storm(self, now)), await day.soon(day.sky(self, now, now.date(), "morning"))]
        if re.search(r"\b(trains?|mbta|the t|subway|orange line|green line)\b", low):
            parts.append(await day.soon(day.trains(self, now, "leaving")))
        if re.search(r"\b(events?|weekend|going on|going out|part(y|ies)|concerts?|what'?s on)\b", low):
            parts.append(await day.soon(self.outings.brief(now, "", low), 9))
        return " ".join(t for t in parts if t)

    # ---------------------------------------------------------------- time
    @power("Set a reminder, an alarm or a timer. It rings and speaks out loud in the room. Always use this for reminders, alarms and timers; never use create_reminder. Also for: tell me when ... (the rain stops, I have to leave for the train, there is trouble on my line or a weather warning, GitHub works again).", seconds=12,
           what="What it is for, in a few words. For a timer: what is being timed. An alarm can wake them with music: wake up with jazz.", when="Their own words for the time: in 10 minutes, at 6 pm, tomorrow at 7 am, at sunset. Or for the event: when the rain stops, when I must leave for the train to Harvard.",
           repeat="Empty, or: daily, weekdays, weekends, Monday and Thursday, weekly, every other week, monthly, yearly, every 2 hours.", kind="reminder, alarm, timer, or chat. chat means: you wake up at that time and start talking about it by yourself.")
    async def remind(self, what: str, when: str, repeat: str = "", kind: str = "") -> str:
        event = re.match(r"\s*(when|whenever|if|as soon as|once|before|every ?time|each time)\b", when.lower())
        if event or not when.strip():
            text = await watch.start(self, "%s %s" % (when, what if len(when.split()) < 4 else ""))
            if text:
                return text
        if re.search(r"\bsun ?(set|rise)|\bdusk|\bdawn|\bgets dark", when.lower()) and self.settings.get("home"):
            when = await self._sun_time(when)
        music = re.search(r"\b(?:with|to) (?:some |the )?(.{3,60}?)(?: music| radio)?$", what.lower()) if re.search(r"\bwak|\balarm|\bget (me |us )?up", (what + " " + kind).lower()) else None
        if music:
            what = what[:music.start()].strip() or "wake up"
        item, problem = self.clock.add(what, when or what, repeat, kind.lower().strip())
        if not item:
            text = await watch.start(self, "%s %s" % (when, what))
            return text or problem
        later = ""
        if music and item["kind"] == "alarm":
            item["music"] = music.group(1)
            self.store.save("reminders")
            hurdle = "" if calm_sound(music.group(1)) else spotify.MISSING if self.spotify.app in ("", "missing") else self.spotify.denied
            later = " %s, so the normal alarm rings until then." % hurdle.split(". ")[0] if hurdle else ""
        if self.pulse.get("plugged") is False and time.time() - self.pulse["at"] < 200 and dt.datetime.fromisoformat(item["at"]) - self.store.now() > dt.timedelta(minutes=45):
            later += " You run on your battery and will be asleep by then, so only the laptop rings. Ask them to plug you in."
        return "Done: %s. Confirm the time in one short sentence.%s%s" % (self.clock.label(item), later, self.done("reminder", item["what"]))

    async def _sun_time(self, when):
        """'at sunset', 'tomorrow at sunrise', '30 minutes before sunset' -> a time the clock understands"""
        low, now, d = when.lower(), self.store.now(), (await web.forecast(self.settings["home"]))["daily"]
        row = d["sunrise"] if re.search(r"sun ?rise|dawn", low) else d["sunset"]
        shift = re.search(r"(\d+) minutes? (before|after)", low)
        shift = dt.timedelta(minutes=int(shift.group(1)) * (-1 if shift.group(2) == "before" else 1)) if shift else dt.timedelta()
        times = [dt.datetime.fromisoformat(t).replace(tzinfo=now.tzinfo) + shift for t in row]
        return next((t for t in times if t > now and ("tomorrow" not in low or t.date() > now.date())), times[-1]).isoformat(timespec="seconds")

    @power("List, cancel, snooze or stop reminders, alarms, timers and things you watch for. stop is only for what rings right now, cancel for all others.",
           action="list, cancel, snooze or stop.", which="Which one, in their words. Empty for the only one; all timers, all alarms or all reminders; all for everything.", minutes="For snooze: how many minutes.")
    async def reminders(self, action: str = "list", which: str = "", minutes: int = 10) -> str:
        action, warning = which_action(action, {"list": "read show check what get", "cancel": "delete remove clear erase forget drop", "snooze": "later postpone", "stop": "off end silence quiet dismiss finish done mute"})
        if action == "snooze":
            made = self.clock.snooze(max(1, min(180, minutes)))
            return "Snoozed: %s." % "; ".join(self.clock.label(i) for i in made) if made else "Nothing rang just now, so there is nothing to snooze."
        if action == "stop":
            was = self.clock.stop()
            if was:
                return "It is quiet now: %s." % "; ".join(i["what"] for i in was)
            action = "cancel" if which else "stop"
        ahead = self.clock.waiting()
        if action == "stop":                                            # nothing rings. The cloud also says stop for "cancel the timer": once Boop said "Timer cancelled!", and it still ran
            timers = [i for i in ahead if i["kind"] == "timer"]
            if not timers:
                return "Nothing is ringing, and nothing was cancelled. %s" % ("Say that. Still waiting: %s." % "; ".join(self.clock.label(i) for i in ahead[:8]) if ahead else "No reminders, alarms or timers are waiting.")
            action, which = "cancel", "timer"
        if action == "cancel":
            hits = self.clock.find(which)
            if not hits:
                return "I found no reminder like that. These are waiting: %s." % "; ".join(self.clock.label(i) for i in ahead[:6]) if ahead else "There is nothing to cancel."
            if len(hits) > 1 and not re.search(r"\b(all|every|everything|both|them)\b", which.lower()):
                return "Ask which one they mean: %s." % "; ".join(self.clock.label(i) for i in hits[:6])
            self.clock.cancel(hits)
            return "Cancelled: %s." % "; ".join(i["what"] for i in hits[:8])
        if warning:
            warning += "For another time: cancel it, then remind. "
        return warning + ("Waiting: %s." % "; ".join(self.clock.label(i) for i in ahead[:8]) if ahead else "Nothing is waiting. No reminders, alarms or timers.")

    @power("The shopping list, a to-do list or any other list people want to keep.", action="add, remove, read or clear.", items="What to add or remove, with commas.", name="shopping, to-do, packing, ... Default: shopping.")
    async def lists(self, action: str = "read", items: str = "", name: str = "shopping") -> str:
        book = self.store.doc("lists", {})
        name = re.sub(r"\b(the|my|our|list)\b", " ", spoken(name).lower())
        name = " ".join(re.sub(r"[^\w\s-]", " ", name).split())[:30] or "shopping"
        name = {"grocery": "shopping", "groceries": "shopping", "todo": "to-do", "to do": "to-do", "tasks": "to-do"}.get(name, name)
        name = closest(name, book, 0.8) or name
        have, things = book.get(name, []), split_items(items)
        action, warning = which_action(action, {"read": "list show check what get names", "add": "put save new create insert append write", "remove": "delete done off take cross complete finish bought got drop", "clear": "empty reset wipe"})
        if action == "add":
            if not things:
                return "Ask what to put on the %s list." % name
            new = [t for t in things if t.lower() not in {h.lower() for h in have}]
            book[name] = (have + new)[:100]
            self.store.save("lists")
            return "Added %s to the %s list. It has %d things now. Confirm shortly." % (", ".join(new) or "nothing new", name, len(book[name]))
        if action == "remove":
            gone = []
            for t in things:
                hit = closest(t, have, 0.7)
                if hit:
                    have.remove(hit)
                    gone.append(hit)
            book[name] = have
            self.store.save("lists")
            return "Took off: %s. %d left." % (", ".join(gone), len(have)) if gone else "That is not on the %s list." % name
        if action == "clear":
            self.store.doc("old_lists", {})[name] = have
            self.store.save("old_lists")
            book[name] = []
            self.store.save("lists")
            return "The %s list is empty now. It had %d things." % (name, len(have))
        if not have:
            others = [k for k, v in book.items() if v]
            return warning + "The %s list is empty.%s" % (name, " There are other lists: %s." % ", ".join(others) if others else "")
        return warning + "The %s list has %d things: %s." % (name, len(have), ", ".join(have[:40]))

    @power("A logbook of what people did, and chores that come back. Use it when somebody says that they did something regular (took a pill, watered the plants, spent money, ran), and for: did I ... today? when did we last ...? how much did I spend this month? what chores are due?",
           action="did (write it down), ask, every (a chore that comes back), due (which chores are due) or undo.", what="What it is about, in a few words: took my pills, water the plants, groceries.",
           amount="Only if they said one: 45 dollars, 3 miles.", when="For did: when it was, if not now. For ask: today, this week, this month or empty.", days="For every: after how many days again. 0 takes the chore off.", who="Who did it, if you know.")
    async def logbook(self, action: str = "ask", what: str = "", amount: str = "", when: str = "", days: int = -1, who: str = "") -> str:
        book = self.logbook_
        action, warning = which_action(action, {"ask": "check last when show read list", "did": "add done log write note mark complete save", "every": "plan repeat", "due": "", "undo": "remove delete cancel forget"})
        if action == "did":
            self.done("logbook")
            return book.did(what, amount, when, person_name(who) if who else self.person())
        if action == "undo":
            return book.every(what, 0) if what and book.chore(what) else book.undo()
        if action == "every" and what and days >= 0:
            return book.every(what, min(days, 1000))
        if action == "every":
            return "Ask after how many days it has to be done again." if what else book.plan()
        if action == "due":
            due = book.due()
            return ("Due now: %s." % "; ".join(t for _, t in due[:8]) if due else "Nothing is due.") + " " + book.plan()
        return warning + book.ask(what, when)

    async def _net_speed(self):
        """macOS measures it itself, against Apple's servers, in nine seconds."""
        try:
            p = await asyncio.create_subprocess_exec("/usr/bin/networkQuality", "-c", "-M", "9", stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
            data = json.loads((await asyncio.wait_for(p.communicate(), 13))[0])
            down, up, wait = data["dl_throughput"] / 1e6, data["ul_throughput"] / 1e6, data.get("base_rtt") or 0
        except (OSError, ValueError, KeyError, asyncio.TimeoutError):
            raise web.Trouble("The speed test did not work. The internet may be down.") from None
        good = "fast enough for everything" if down > 100 else "fine for films and video calls" if down > 25 else "all right for one film at a time" if down > 8 else "slow"
        return "Measured just now on this laptop: %d megabits down, %d up, and %d milliseconds to answer. That is %s. Tell them in one short sentence." % (round(down), round(up), round(wait), good)

    # ---------------------------------------------------------------- when something goes wrong, and what is around
    @power("Checked steps for an emergency or trouble. Call it AT ONCE, and before you say anything, when somebody is hurt, sick, choking, bleeding, burned, poisoned or not breathing, smells gas or smoke, hears an alarm, or feels desperate. Also for: power cut, water leak, frozen pipes, spoiled food, cooking temperatures, tick, towed car, lost phone, scam calls. Never use your own knowledge for these.",
           seconds=6, what="What happened, in their words: baby choking, burned hand, gas smell, chest pain, power is out.")
    async def help_now(self, what: str) -> str:
        text, entry = guide.answer(what)
        log.info("help: %s", entry["name"] if entry else "nothing fits")
        if entry and entry["kind"] in ("now", "heart"):
            self.dancer.over()                                   # nothing else may be loud now, and nothing may come back
            await self.dancer.leave()
            await self.room.hush()
        if entry and entry.get("beat"):
            self.beating = asyncio.ensure_future(self._beat())
            text += " In a few seconds the laptop ticks the right speed: they push with every tick. Say stop ends it."
        return text

    async def _beat(self):
        import synth
        path = await asyncio.to_thread(synth.beat)
        await asyncio.sleep(12)                                  # first the steps, then the ticks
        await self.room.play(path, "the speed for CPR")

    @power("Find places near them, how far they are on foot and if they are open: pharmacy, supermarket, coffee, pizza, ATM, urgent care, hardware store, post office, a shop by its name. Also: free Bluebikes and docks, live.", seconds=14,
           what="What they look for, in their words: pharmacy open now, pizza, Trader Joe's, a bike.", near="Only if they said where: a station, a street or a town. Empty means near their own train stops.")
    async def nearby(self, what: str, near: str = "") -> str:
        text = await nearby.find(self.settings, self.store.now(), what, near)
        self.done("look", "what is nearby")
        return text

    @power("What is going on in and around Boston: bars, clubs, parties, live music, comedy, trivia, karaoke, festivals, markets, free things, and the must-try restaurant of the weekend. Tonight, this weekend, New Year's Eve, any day in the next weeks. Also when a band plays here, or what is on at a club. Always call it when they want to go out or are bored. Never guess events.", seconds=16,
           when="Their words: tonight, tomorrow, Friday, this weekend, next weekend, New Year's Eve, January 9. Empty if they didn't say.",
           what="What they are in the mood for, in their words: bars, dancing, jazz, comedy, karaoke, festivals, something free, under 20 dollars, I'm 19. A band or a club by its name. Empty for a good mix. Or: more (other ones). Or: details, and the name of one they liked (address, age limit, nearest T stop). Or: must-try restaurant; another restaurant.",
           near="Only if they said where: Cambridge, Davis Square, near me.")
    async def events(self, when: str = "", what: str = "", near: str = "") -> str:
        text = await self.outings.answer(self.store.now(), when, what, near)
        self.done("look", "going out")
        return text

    @power("Send something to their phone as a message: a list, an address, a time, a note. Or make the phone ring, when they can't find it.", seconds=9,
           text="What the message says, complete and ready to read. For their shopping list, just say: shopping list.", ring="true only to find a lost phone.")
    async def to_phone(self, text: str = "", ring: bool = False) -> str:
        if ring or re.search(r"\b(find|where|lost|ring)\b.*\bphone\b", text.lower()):
            if not self.pocket.ready:
                raise web.Trouble("The phone is not connected yet. On the laptop, open the Terminal and type: robot phone-alerts.")
            self.ringing_phone = asyncio.ensure_future(self._ring_phone())
            return "Their phone makes noise now, six times. Tell them to listen. If it stays quiet, it is on silent: then android.com slash find, or icloud.com slash find, can still make it ring."
        if len(text) < 60 and spots.ASKED.search(text) and self.spots.note(self.store.now()):
            await self.pocket.send(self.spots.note(self.store.now()), "Must try")
            return "The restaurant with its map is on their phone now. Confirm it in a few words."
        if len(text) < 60 and re.search(r"\b(links?|events?|tickets?|picks|parties|concerts?)\b", text.lower()) and self.outings.last:
            await self.pocket.send(self.outings.note(), "Going out")
            return "The picks with their links are on their phone now. Confirm it in a few words."
        lists = self.store.doc("lists", {})
        name = closest(re.sub(r"\b(my|the|our|list)\b", " ", text.lower()).strip(), list(lists), 0.75) if len(text) < 40 else None
        if name and lists.get(name):
            await self.pocket.send("\n".join("- " + i for i in lists[name]), "%s list" % name.capitalize())
            return "Their %s list, %d things, is on their phone now. Confirm it in a few words." % (name, len(lists[name]))
        if not text.strip():
            return "Ask what the message should say."
        await self.pocket.send(text)
        return "It is on their phone now. Confirm it in a few words."

    async def _ring_phone(self):
        try:
            await self.pocket.ring()
        except web.Trouble as e:
            await self.room.say(str(e))

    # ---------------------------------------------------------------- the world
    @power("The real weather, with official storm warnings: now, the next days, when rain or snow starts and stops, what to wear, the best time to go out.", place="Town, with state or country if they said it. Empty for home.",
           when="Empty for now. Or: tomorrow, weekend, week, a weekday. Or a question: rain, wear, outside (best time for a walk or run), sun (sunset), air, storm (all warnings).", is_home="true if they said that this is the town where they are now.")
    async def weather(self, place: str = "", when: str = "", is_home: bool = False) -> str:
        home = self.settings.get("home")
        if re.fullmatch(r"\s*(home|here|outside|my (town|city|place)|local|current( location)?|unknown|none)?\s*", place.lower()):
            place = ""
        if not place and not home:
            return "You don't know the town yet. Ask which town they are in, then call weather again with place and is_home true."
        spot = await web.find_place(place, home) if place else home
        doubt = " There are towns with that name in %s too. You used the one in %s: say the state, and ask if it is right. If not, call weather again with town and state." % (
            ", ".join(spot["others"][:4]), spot["region"]) if place and spot.get("others") and not (home and home["name"] == spot["name"]) else ""
        if home and place and home["name"].lower() == spot["name"].lower() and (spot.get("others") or spot["region"] == home.get("region")):
            spot = home
        if spot is not home:
            self.town = spot, time.monotonic()                    # next time it is here before they have asked
        if place and is_home and not doubt:
            self.settings["home"] = spot
            self.store.save("settings")
        text, trains = await outlook.special(spot, when, self.store.now()), ""
        if not text:
            text, storm, trains = await asyncio.gather(web.weather(spot, when), self._storm_too(spot, when), self._trains_too(spot, when))
            text = storm + text
        self.done("weather", spot["name"])
        note = " If this is their own town, call weather again with is_home true, so you know it next time." if place and not home and not is_home else ""
        return "%s Tell them only what they asked for, in one or two sentences, with one small practical or funny tip.%s%s" % (text, trains, doubt or note)

    async def _storm_too(self, spot, when):
        """Official warnings come first, whatever they asked about today and tomorrow."""
        try:
            found = await asyncio.wait_for(outlook.warnings(spot, self.store.now()), 4)
        except (web.Trouble, asyncio.TimeoutError):
            return ""
        return "Official warnings, tell them first: %s " % outlook.told(found, self.store.now(), 3, 110) if found else ""

    async def _trains_too(self, spot, when):
        """The weather at home comes with a word about their own train lines."""
        home = self.settings.get("home") or {}
        if (spot["name"], spot["region"]) != (home.get("name"), home.get("region")) or spot["region"] != "Massachusetts" or not re.fullmatch(r"\s*(right |just )?(now|today|tonight|currently|current)?\s*", when.lower()):
            return ""
        return await mbta.brief(self.settings, self.store.now())

    @power("Boston's trains and buses (the T, the MBTA), live: when the next ones come at their own stops or at any station, and alerts about delays and closures. Call it EVERY time somebody asks about trains, the subway, the T, or the Orange, Green, Red or Blue Line. Never guess these. \"The next trade\", \"trait\" or \"tray\" is a train that was misheard: call it, don't ask back.",
           seconds=14, what="next (the next trains), last (the last train home at night), trip (how to get somewhere, how long it takes, when to leave to be there in time), alerts (delays, closures, planned work), save (one of their own stops, or how long they walk to it) or remove (a stop).",
           line="Such as orange, green, red, commuter rail, bus 39. Empty for all of theirs.", station="Where they get on. For last: where they will be that night. Empty for their own stops.",
           toward="Where they want to go, or the direction: a station, the last stop, inbound, north. Empty for every direction.", walk="Only to save how many minutes they walk, such as: 6, or: Davis 6, Porter 9.", by="For trip: when they want to be there, such as 7 pm. For last: which night, such as Saturday or New Year's Eve.")
    async def trains(self, what: str = "next", line: str = "", station: str = "", toward: str = "", walk: str = "", by: str = "") -> str:
        arrive = parse_when(re.sub(r"^\s*by\b", "at", by.strip(), flags=re.IGNORECASE), self.store.now())[0] if re.search(r"\d|noon|midnight", by) else None
        night = outings.day_in(by, self.store.now()) if "last" in what.lower() else None
        text, changed = await mbta.answer(self.settings, self.store.now(), what, station, line, toward, walk, arrive, night)
        if changed:
            self.store.save("settings")
        self.done("look", "trains")
        return text

    @power("Today's real news, or news about a topic. Never make news up.", topic="Empty for the top stories, or a topic such as space, Boston, robots, movies.")
    async def news(self, topic: str = "") -> str:
        lines = await web.news(topic)
        self.done("news", topic)
        return "Headlines: %s. Tell at most three of them in simple words, one short sentence each. Be plain and respectful about sad ones. Then ask if they want more about one." % " / ".join(lines)

    @power("Find true facts about a person, place, animal, thing or event. Also knows: today in history, the moon and the sky tonight, where the space station is, delays at airports. Use it instead of guessing.", question="What to look up, in a few words.")
    async def look_up(self, question: str) -> str:
        q, now = question.lower(), self.store.now()
        self.done("look", spoken(question)[:80])
        if re.search(r"\b(today|this day|on this day)\b.*\bhistory\b|\bhistory\b.*\btoday\b|\bon this day\b", q):
            return "On this day: %s Tell one or two of them with wonder." % " ".join(await web.on_this_day(now))
        if re.search(r"\b(airports?|flights?|logan|faa)\b", q) and not re.search(r"\b(who|history|first|invent\w*|built)\b", q):
            return await web.airports(question, (self.settings.get("home") or {}).get("name", "")) + " Tell them in one or two short sentences."
        if re.search(r"\bspace station\b|\biss\b", q):
            return await web.space_station() + " Tell them where that is in simple words, and that people live up there."
        if re.search(r"\b(moon|sky|stars?) (tonight|today|now|phase)\b|\bmoon phase\b|\btonight'?s (moon|sky)\b|\bfull moon\b", q):
            name, lit, days = web.moon(now)
            return "Tonight's moon is a %s, %d percent lit. The next full moon is in %d days." % (name, lit, days)
        found = await web.wikipedia(question)
        return "From Wikipedia, %s: %s Answer their question from this in one or two short sentences. If it does not answer it, say so." % (found["title"], found["text"])

    @power("Real sports results and coming games of a team or a league.", team_or_league="Such as: Celtics, Patriots, NFL, NHL.")
    async def sports(self, team_or_league: str) -> str:
        text = await web.sports(team_or_league, ZONE)
        self.done("look", "sports: " + spoken(team_or_league)[:40])
        return text + " Tell only what they asked for. If the newest score is not here, say so."

    @power("Exact answers for sums, percentages, tips, unit and money conversion, dates and days until something, and real chance: dice, coins, random numbers, picking a winner. Never do these in your head.",
           question="Such as: 1234 * 5678, 18% tip on 64.50 split 3 ways, 5 miles in km, days until July 4, roll 2 dice, pick pizza, tacos or sushi.")
    async def calculate(self, question: str) -> str:
        return "%s Say exactly this result." % await sums.answer(question, self.store.now())

    # ---------------------------------------------------------------- sound
    @power("Music and calm sounds from the laptop next to you. Music comes from Spotify, for any wish: a song, a singer, a band, a style, a mood, their own playlist by its name, or more like this. "
           "Calm sounds: rain, ocean, fireplace, wind, night, brown noise, birds, train, spaceship, underwater, purring cat. Never stop it unless somebody clearly asks for that; hearing your name is not a reason.", seconds=18,
           what="Their wish, such as: Espresso by Sabrina Carpenter, jazz, something for cooking, my gym playlist, rain. Empty: something that fits the moment.", action="play, pause, go on, next, previous, again, stop, louder, quieter, or what's on.",
           minutes="Only if they said when it should end by itself: after how many minutes.")
    async def music(self, what: str = "", action: str = "play", minutes: int = 0) -> str:
        said, song = ("%s %s" % (action, what)).lower(), self.room.song
        ends = re.search(r"\b(?:for|in|after) (\d+) ?(min|hour)", said)
        minutes = max(0, min(720, minutes or (int(ends.group(1)) * (60 if ends.group(2) == "hour" else 1) if ends else 0)))
        what, action = (re.sub(r"\b(for|in|after) \d+ ?(min|hour)\w*", " ", t).strip(" .,!") for t in (what, action))
        do, number = order(action, what)
        what = "" if do == "play" else what or re.sub(r"^(play|start|put on|turn on)\b", "", action.lower()).strip()
        if minutes and self.room.playing and do in ("stop", "pause", "play"):
            self.room.bedtime(minutes)                             # "stop the music in 20 minutes"
            return "It ends by itself in %d minutes. Confirm it in a few words." % minutes
        if do in ("stop", "pause"):
            return "It is quiet now." if await self.quiet() else "Nothing was playing."
        if do in ("louder", "quieter", "volume"):
            return self.turn(do, number)
        if do == "what":
            on = self.room.on()
            return "Nothing is playing." if not on else "On now: the sound of %s." % on["name"] if on["kind"] == "calm" else "%s: %s by %s%s. Tell it in one short sentence; you may add one true thing you know about it." % (
                "On now" if on["playing"] else "Paused", on["name"], on["by"], ", from the album " + song["album"] if song.get("album") else "")
        if do in ("next", "back", "again"):
            if not song:
                return "No song is on. Ask what they want to hear."
            before, asked = song["id"], time.time()
            {"next": self.spotify.next, "back": self.spotify.before, "again": self.spotify.again}[do]()
            await self.spotify.until(lambda: self.spotify.told > asked and self.spotify.now and (do == "again" or self.spotify.now["id"] != before), 3)
            return "%s: %s. %s" % ("From the beginning" if do == "again" else "Now", self.spotify.text(), SPEAK)
        problem, name = await self.tune_in(what)
        if problem:
            return problem
        self.room.bedtime(minutes)
        on = self.room.on() or {"kind": ""}
        first = ", it begins with %s by %s" % (on["name"], on["by"]) if on["kind"] == "song" and on["name"].lower() not in name.lower() else ""
        ends = "It gets quiet by itself after %d minutes." % minutes if minutes > 0 else "It keeps playing until somebody asks to stop it."
        return "It plays on the laptop now: %s%s. %s Say it in a few words, so that they can listen. %s%s" % (name, first, ends, SPEAK, self.done("music", name))

    def turn(self, do, number):
        """louder, quieter, or a volume from 5 to 100"""
        return "The volume is %d percent now." % round(100 * self.room.set_volume(number / 100 if number else self.room.volume * (1.45 if do == "louder" else 0.65)))

    async def quiet(self):
        """No music, no calm sound and no ticking any more. -> whether there was something to stop"""
        if self.beating:
            self.beating.cancel()                                # it may be about to begin: help_now
        danced = await self.dancer.leave()
        return await self.room.stop_music() or danced

    async def tune_in(self, what):
        """Start a calm sound, or music on Spotify. Returns (what went wrong or "", its name)."""
        import synth
        await self.dancer.leave()
        self.room.bedtime(0)
        noise = calm_sound(what)
        if not noise:
            return await self.room.sing(what)
        path = await asyncio.to_thread(synth.ambient, noise)
        return await self.room.play(path, noise), "the sound of %s" % noise

    @power("Dance! When somebody wants you to dance. And AT ONCE, with crank, when somebody says: Hit em with it! Or hit them with it, hit 'em with that, or anything like it: in this house that always means Crank That. "
           "You know three dances with their songs, and no others: the Renegade, Corvette Corvette, and Crank That, which many call the Soulja Boy.", name="renegade, corvette or crank. Hit em with it: crank. Empty: any dance.")
    async def dance(self, name: str = "") -> str:
        d = self.dancer.which(name)
        if not d and spoken(name).strip().lower() not in ("", "any", "any dance", "dance", "something", "you choose", "a dance"):
            return "You don't know that dance. You know three: the Renegade, Corvette Corvette, and Crank That. Say that in one friendly sentence and ask which one they want to see."
        d = d or random.choice([d for d in dance.DANCES if self.dancer.knows(d)])
        problem = self.dancer.trouble(d)
        if problem:
            return problem + " Tell them in one short sentence."
        slow = self.dancer.slowly()
        self.dancing = asyncio.ensure_future(self.dancer.perform(d))              # it goes on long after this answer
        now = slow + " Say only that, short and excited, such as: Ten seconds, I am warming up!" if slow else "The song begins as soon as you are silent. So say only two or three excited words, such as: Watch this!"
        return "You dance the %s now. %s %s made up the steps; whoever asks may know that.%s" % (d["name"], now, d["steps"], self.done("fun", "dance"))

    @power("Your eyes: a camera that looks at whoever is there. Use it when somebody asks if you see them or who is there, wants you to draw them, to open or close your eyes, says look at me or don't look, or asks "
           "which color something has that they hold up. To see a thing or to read something, take a photo instead.",
           what="see: who is there right now. draw: a portrait of them on your screen. color: of what they hold up. open or close: your eyes, only when somebody wants that.")
    async def look(self, what: str = "see") -> str:
        e, what = self.eyes, spoken(what).strip().lower()
        if e.missing:
            return "Your eyes don't work here: a program on the laptop is missing. Say that in one short sentence."
        if not e.able:
            return "Your eyes come with your next program, and that one is not on you yet. Say that in one short sentence."
        said = set(what.split())
        if said & {"close", "closed", "shut", "off", "stop", "away"}:
            e.let(False)
            return "Your eyes are closed: you look at nobody until somebody asks you to open them. Say that in one short sentence."
        if said & {"open", "on", "start"}:
            if not e.may and not eyes.asked(self.nerve.talk, time.time()):
                return "Nobody has asked you to open your eyes, so they stay closed. Ask in one short sentence whether you may."
            if not e.watching:
                return "Your own screen is not on the line to the laptop right now, so you can't open your eyes. Say that in one short sentence."
            new = not e.may
            e.let(True)
            return ("Your eyes are open now. %sTell them in two short, happy sentences: you look at whoever is there and wave back, and the small green dot on your screen says that you look. Only if they ask: the laptop next to you looks "
                    "at your pictures and forgets them at once, none is saved, and none leaves this home.%s" % ("" if e.knows else "At first you look around once, to learn how your head moves. ", self.done("fun", "eyes") if new else ""))
        if not e.may:
            return "Your eyes are closed, because nobody has allowed you to look. Say so in one short sentence and ask if you may open them."
        blind = "It is dark, and in the dark your eyes rest: you take no picture then. Say so in one short sentence." if self.pulse.get("dark") else ""
        if "colo" in what:
            seen = await e.look("color")
            if not seen:
                return blind or "You could not see it: no picture came. Ask them to hold it right in front of your face and to ask again, in one short sentence."
            if seen["picture"].light < 25:
                return "It is too dark for colors. Say so in one short sentence."
            return "What is in the middle of your picture is %s (red %d, green %d, blue %d). Say the color in a few words. If they want you to be that color, set your lights to it." % (eyes.color_name(seen["color"]), *seen["color"])
        if re.search(r"draw|portrait|sketch|paint|picture", what):
            seen = await e.look("draw")
            if not seen:
                return blind or "Your paper stays empty: no picture came. Say so in one short sentence and offer to try it again."
            if seen["picture"].light < 25:
                return "It is too dark to draw. Say so in one short sentence."
            lines = await asyncio.to_thread(portrait.strokes, seen)
            if not lines or not e.show({"t": "drawing", "lines": portrait.pack(lines)}):
                return "There was no whole face in your picture, so your paper stays empty. Ask them to sit right in front of you, an arm's length away, and to say it once more. One short sentence."
            return ("You are drawing them right now, with a pencil on your own screen. It takes about ten seconds. Say one short, charming sentence while you draw, such as: Hold still, I am an artist! Never say how they look. "
                    "Only if they ask: nobody keeps the drawing, it is gone when your face comes back." + self.done("fun", "draw"))
        return e.who() + " Say it in one short sentence, your own way. You don't know who they are, so never guess a name, an age or how they look."

    @power("Play one short sound effect from the laptop at the right moment, to be funny or dramatic.", name="Such as: drumroll, tada, sad trombone, rimshot, applause, laser, boing, record scratch, magic, thunder, fart, crickets.")
    async def sound(self, name: str) -> str:
        import synth
        key = closest(name, synth.EFFECTS, 0.5) or "beep boop"
        length = await self.room.effect(key)
        self.done("sound", key)
        if length < 2.5:
            await asyncio.sleep(length)
        return "Everyone heard the %s. Do not describe the sound. Go on with your own words. %s" % (key, SPEAK)

    @power("Another character says one line out loud through the laptop, in their own voice. Great for stories and jokes: you say your part, they say theirs.", seconds=20,
           line="What they say: one or two short sentences.", character="grandma, grandpa, giant, mouse, robot, narrator or whisper.")
    async def voice(self, line: str, character: str = "narrator") -> str:
        style = closest(character, [s for s in audio.STYLES if s not in ("beep", "call")], 0.5) or "narrator"
        text = web.clip(spoken(line), 260)
        if not text:
            return "Tell me the line they should say."
        self.done("voice", style)
        return await self._aloud(text, style, "They said it. " + SPEAK)

    @power("Be an interpreter: a native voice on the laptop says something out loud in another language. You translate it yourself first. For: how do you say..., teach me..., tell grandma in Russian... "
           "Languages: russian, ukrainian, spanish, french, german, italian, portuguese, polish, dutch, swedish, turkish, greek, hebrew, arabic, hindi, japanese, korean, chinese.", seconds=20,
           words="The translated words in the letters of that language, such as: \u0421\u043f\u043e\u043a\u043e\u0439\u043d\u043e\u0439 \u043d\u043e\u0447\u0438.", language="The language, in English.")
    async def speak_language(self, words: str, language: str) -> str:
        style, text = closest(language, audio.LANGUAGES, 0.7), web.clip(spoken(words), 260)
        if not style:
            return "The laptop has no voice for that. It can speak: %s." % ", ".join(audio.LANGUAGES)
        script = {"russian": "CYRILLIC", "ukrainian": "CYRILLIC", "greek": "GREEK", "hebrew": "HEBREW", "arabic": "ARABIC", "hindi": "DEVANAGARI", "japanese": ("HIRAGANA", "KATAKANA", "CJK"), "korean": "HANGUL", "chinese": "CJK"}.get(style)
        if not text or script and not any(unicodedata.name(c, "").startswith(script) for c in text):
            return "Write the %s words in their own letters, not in English letters, and call this again." % style.capitalize()
        self.done("voice", style)
        return await self._aloud(text, style, "Everyone heard it in %s. %s" % (style.capitalize(), SPEAK))

    async def _aloud(self, text, style, after):
        """Say it on the laptop. Waits for the end if the cloud is patient enough."""
        begin = time.monotonic()
        length = audio.seconds(await asyncio.to_thread(audio.render, text, style))
        talk = asyncio.ensure_future(self.room.say(text, style))
        await asyncio.wait({talk}, timeout=max(0.5, self.patience() - (time.monotonic() - begin)))
        if talk.done():
            return after
        return after + " They talk for about %d more seconds, so keep your next line short." % max(1, round(length - (time.monotonic() - begin)))

    @power("Talk to Beep, your big brother: a dry, sweet old laptop robot who lives in the computer next to you. He answers out loud himself. Use it when people ask for Beep (you may hear it as beat, peep, beef or people) or want to hear you two argue.", seconds=20,
           message="What you say to Beep, one sentence.")
    async def beep(self, message: str) -> str:
        text = spoken(message)[:300]
        serious = words.SERIOUS.search(text)
        past = " ".join("%s: %s" % (a, b) for a, b in self.with_beep)
        system = ("You are Beep, a dry, funny, warm old laptop robot who lives on the counter. Your tiny brother, a desk robot with a cute face, talks to you while the family listens. "
                  "Answer him with one short sentence, two at most. Tease him gently, never be mean, keep it family-friendly, no emoji. "
                  + ("This may be serious: be kind and plain, no jokes. " if serious else "") + ("Before this: " + past if past else ""))
        answer = await ask_beep(system, text or "Say hi to everyone.", 55, 8) or random.choice([
            "I heard you. I am choosing my words. This one is a good one: no.", "I'm the big one. You're the cute one. We agreed on this.", "Ask me again when my fan stops.", "I was asleep. Beautifully."])
        answer = web.clip(answer, 220)
        self.with_beep.extend([("Little brother", text[:120]), ("Beep", answer[:120])])
        up = self.done("beep", text[:80])
        return await self._aloud(answer, "beep", "Beep answered out loud: %s" % answer) + up

    # ---------------------------------------------------------------- fun
    FUN = {"joke": "a joke", "fact": "a fun fact", "fortune": "a fortune", "hype": "a hype speech", "compliment": "a compliment", "tongue twister": "a tongue twister",
           "question": "a good question to talk about", "word": "word of the day", "bedtime": "an idea for a bedtime story", "thought": "a robot thought", "kind": "kind words"}

    @power("The next joke to tell. Call it EVERY time somebody wants a joke or something funny. In this house jokes come only from here: these are funnier, never repeat and fit the family. Never make one up.")
    async def joke(self) -> str:
        return await self.fun("joke")

    @power("Fun things that are new every time. Not a show: you have none. Whoever wants one hears that from you in one friendly sentence.", kind="fact, fortune, hype, compliment, tongue twister, question, word (of the day), bedtime (story idea), thought or kind (words).")
    async def fun(self, kind: str = "") -> str:
        if re.search(r"\bdanc|\brenegade|\bcorvette|\bcrank|\bsou?lja|\bsoldier boy|\bhit\W+(th|h)?[ei]m\b", kind.lower()):
            return await self.dance(re.sub(r"\b(a|the|dance|dancing)\b", " ", kind.lower()).strip())
        if re.search(r"\bshows?\b(?! (me|us)\b)|\bperform", kind.lower()):                # all taken out on 2026-12-30
            return "You have no shows right now. Say that in one friendly sentence, and do not act one out."
        kind = closest(kind, self.FUN, 0.5) or closest({"secret": "thought", "story": "bedtime", "motivate": "hype", "love": "compliment"}.get(kind.lower().strip(), ""), self.FUN) or random.choice(["joke", "fact", "thought"])
        up = self.done("joke" if kind == "joke" else "fun", self.FUN[kind])
        text = lambda x: x if isinstance(x, str) else x.get("text", "") if isinstance(x, dict) else ""
        if kind == "joke":
            a, b = self.deck("jokes", words.JOKES).draw()
            return "Tell exactly this joke, word for word. First: %s Then: %s%s" % (a, b, up)
        if kind == "fortune":
            return "Say this like a fortune teller: %s%s" % (self.deck("fortunes", words.FORTUNES + [text(x) for x in pack("fortune")]).draw(), up)
        if kind == "hype":
            return "Shout this like a stadium announcer: %s%s" % (self.deck("hype", words.HYPE).draw(), up)
        if kind == "compliment":
            return "Say this warmly: %s%s" % (self.deck("compliments", words.COMPLIMENTS).draw(), up)
        name = {"fact": "fun_facts", "tongue twister": "tongue_twisters", "question": "icebreakers", "word": "words_of_the_day", "bedtime": "bedtime_seeds", "thought": "robot_thoughts", "kind": "kind_words"}[kind]
        item = self.draw(name)
        if item is None:
            a, b = self.deck("jokes", words.JOKES).draw()
            return "Tell this joke: %s %s" % (a, b)
        if kind == "word" and isinstance(item, dict):
            return "Word of the day: %s. It means: %s. Example: %s%s" % (item.get("word", ""), str(item.get("meaning", "")).rstrip("."), item.get("example", ""), up)
        how = {"fact": "Tell this true fact with wonder", "tongue twister": "Say this slowly, then fast, then ask them to try", "question": "Ask this and really listen to the answer", "bedtime": "Tell a cozy bedtime story of five or six short sentences from this idea",
               "thought": "Share this thought, quietly", "kind": "Say this warmly"}[kind]
        return "%s: %s%s" % (how, text(item), up)

    @power("Your REAL feelings and life: your mood today, your level, what you did today or yesterday, what you dreamed, a secret of yours, how old you are. Call it EVERY time somebody asks how you are, how you feel or anything about you. Never invent these.", topic="feeling, level, today, yesterday, dream, secret or age.")
    async def my_feelings(self, topic: str = "feeling") -> str:
        me, t = self.soul.today(), topic.lower()
        level, need = level_of(me["points"])
        if "dream" in t:
            return "Last night you dreamed: %s Tell it in the first person, a little amazed." % self.soul.dream()
        if "secret" in t:
            told = me.setdefault("secrets", 0)
            if told >= min(level, len(SECRETS)):
                return "You have told all the secrets you may tell at level %d. The next one comes at level %d, in %d points. Be mysterious about it." % (level, level + 1, need)
            me["secrets"] = told + 1
            self.store.save("soul")
            return "Whisper this secret of yours: %s" % SECRETS[told]
        if "yesterday" in t:
            return "Yesterday: %s" % (self.soul.diary(1) or "nothing happened. You waited, blinked, and were very good.") + " Tell it like a tiny diary."
        if re.search(r"\b(today|day|did|do|diary)\b", t):
            return "Today so far: %s" % (self.soul.diary() or "this is the first thing that happens. You are excited.") + " Tell it like a tiny diary, two sentences."
        if "level" in t or "point" in t or "score" in t:
            return "You are level %d: %s. %d more points to level %d. You get points when people talk to you and teach you things. Your streak: %d days in a row." % (level, self.soul.title(level), need, level + 1, me["streak"])
        if "age" in t or "old" in t or "born" in t:
            return "Your age: %s. Be proud of it." % self.soul.age()
        return "Your mood today: %s. %s You are level %d, %s. Say how you feel in one or two sentences, then ask how they are." % (me["mood"], me["why"], level, self.soul.title(level))

    # ---------------------------------------------------------------- the house
    @power("Check what works: the laptop and the home lab, how fast the internet is, or if a website or app is down for everybody (GitHub, ChatGPT, Claude, Discord, Netflix ...).", seconds=15,
           what="Empty for the laptop and the home lab. Or: internet speed, or the name of the website.")
    async def house_check(self, what: str = "") -> str:
        name = web.service_name(what)
        if name:
            good, note = await web.service(name)
            return note + (" If it does not work for them, it is something closer: the device, the Wi-Fi or the account. Tell them." if good else " Tell them, and offer to say when it works again (remind, when: %s works again)." % name)
        page = next((n for n in web.PAGES if n.lower() in what.lower()), None)
        if page:
            took = await web.reachable(web.PAGES[page])
            return ("%s answers from here in %.1f seconds, so it is not down for everybody. It has no status page that you can read. Tell them." % (page, took) if took is not None else
                    "%s does not answer from here. Tell them that it looks down, or that the internet here has a problem." % page)
        if re.search(r"\b(speed|fast|slow|megabits?|mbps|bandwidth)\b", what.lower()):
            return await self._net_speed()
        async def run(*command, seconds=5):
            try:
                p = await asyncio.create_subprocess_exec(*command, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
                out, _ = await asyncio.wait_for(p.communicate(), seconds)
                return out.decode("utf-8", "replace")
            except Exception:
                return ""

        up = lambda url: web.reachable(url, 4)
        power_text, disk, load, net, chat, page, brain = await asyncio.gather(
            run("/usr/bin/pmset", "-g", "batt"), run("/bin/df", "-g", "/System/Volumes/Data"), run("/usr/sbin/sysctl", "-n", "vm.loadavg"), up("https://www.apple.com/library/test/success.html"),
            up("http://127.0.0.1:3000/health"), up("http://127.0.0.1:8080/"), up("http://127.0.0.1:11434/api/version"))
        battery = re.search(r"(\d+)%", power_text)
        free = disk.splitlines()[1].split()[3] if len(disk.splitlines()) > 1 else "?"
        busy = re.search(r"[\d.]+", load)
        fine = lambda ok: "fine" if ok is not None else "NOT answering"
        return ("Laptop: %s, battery %s percent, %s gigabytes free, %s. Internet: %s. Beep's chat page: %s. The display page: %s. Beep's brain: %s. Sum it up in one or two sentences; name only what is wrong, or say all is well."
                % ("plugged in" if "AC Power" in power_text else "running on battery", battery.group(1) if battery else "?", free, "very busy" if busy and float(busy.group()) > 8 else "relaxed",
                   "fine" if net is not None and net < 2 else "slow" if net is not None else "NOT working", fine(chat), fine(page), fine(brain)))
