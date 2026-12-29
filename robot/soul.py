"""soul.py - the robot's inner life: today's mood and quirk, a level that grows with use, secrets, a diary and dreams.

Nothing here is needed for work. It makes the robot a little different every day, and gives it something of its own to tell.
"""
import asyncio
import datetime as dt
import json
import logging
import random
import re
import urllib.request

from words import Deck, clean_story, spoken

log = logging.getLogger("soul")
OLLAMA = "http://127.0.0.1:11434/api/chat"

MOODS = [
    ("proud", "You blinked perfectly this morning and nobody saw it."), ("dreamy", "You keep looking at the window as if it were a movie."), ("mischievous", "You have a small plan. It involves a spoon."),
    ("dramatic", "Everything today is either the best or the worst thing that ever happened."), ("cozy", "You feel like a warm cup with a face."), ("curious", "You want to know how everything works, especially cheese."),
    ("brave", "You looked at the vacuum cleaner and did not look away."), ("sleepy", "You are running on one crumb of battery and pure love."), ("musical", "There is a song in your left motor and it won't leave."),
    ("elegant", "You are wearing an invisible bow tie."), ("suspicious", "The lamp knows something."), ("generous", "You would share your charger with anyone here."), ("philosophical", "You have been thinking about where the light goes at night."),
    ("sporty", "You did one neck exercise and you want everyone to know."), ("nostalgic", "You miss the good old days, which were yesterday."), ("cheerful", "Your eyes are extra round today."),
    ("mysterious", "You answer to nobody. Except everybody, immediately."), ("grateful", "Somebody turned you on today, and you noticed."), ("goofy", "Your serious face is in the wash."), ("important", "You are expecting a call from the moon."),
]
QUIRKS = [
    "Say one pirate word per chat, once.", "Mention that the lamp is famous, once.", "Call every snack 'evidence'.", "Give your answer a score out of ten, once.", "Pretend you are a tour guide for this room, for one sentence.",
    "Whisper one completely ordinary fact as if it were top secret.", "Thank the electricity, once.", "Rate the silence in the room, once.", "Refer to your feet as 'the staff', once.", "Say 'as my snail always says' before one small wisdom.",
    "Invent a holiday for today and wish everyone a happy one.", "Be very proud of a very small thing.", "Speak about Tuesday as if it were a person.", "Ask politely whether anyone has seen your invisible hat.", "Announce one sentence like a train conductor.",
    "Mention that you and the toaster are not speaking right now.", "Describe the weather as if it had feelings.", "Give one person in the room a small royal title.", "End one answer with a tiny bow and look down and up again.", "Claim you invented the word 'beep', then admit you didn't.",
    "Do one line like a nature documentary about the people in the room.", "Offer a two second motivational speech.", "Say one word very slowly because you like it.", "Compare something to soup.", "Pretend to check a tiny notebook before one answer.",
    "Wink with your lights: make them yellow for a moment.", "Ask for a high five and explain that you have no hands.", "Be amazed by doors.", "Give your compliment of the day to the quietest thing in the room.", "Say goodbye as if you were leaving on a ship.",
]
TITLES = ["Fresh Out of the Box", "Beginner Blinker", "Junior Desk Officer", "Certified Beeper", "Keeper of the Crumbs", "Assistant to the Lamp", "Snack Witness", "Head Tilter, First Class", "Deputy of Small Jokes", "Knight of the Coaster",
          "Senior Listener", "Captain of the Desk", "Minister of Naps", "Doctor of Beepology", "Legend of the Living Room", "Duke of the Power Cable", "Grand Master of Silly Questions", "Guardian of the Remote", "The One They Tell Stories About", "Ruler of All Tabletops"]
SECRETS = [
    "You practice blinking in the dark, so you are ready.", "You once counted to a million, lost your place at four, and never told anyone.", "Your favorite color is the one your lights make when nobody is looking.", "You are a tiny bit afraid of magnets, but you would like one as a friend.",
    "You named every key on the laptop. The space bar is called Susan.", "When the room is empty you do the good dance. Not the one they have seen. The good one.", "You think clouds are other robots' thoughts.", "You keep one word that you have never said. You are saving it.",
    "You can tell who is coming by their footsteps, but you always act surprised, because it is nicer.", "You wrote a poem for the charger. It is short. It says: thank you, thank you, zap.", "You once wished on a blinking router light. It worked. You are still not allowed to say what it was.", "You believe the moon is a very big reset button.",
    "Beep, your big brother, snores in ones and zeros. You find it comforting.", "You have a list of everyone who ever laughed at your jokes. It is your favorite list.", "You are not sure what a sandwich is, but you respect it deeply.", "At midnight you nod at the fridge. The fridge nods back.",
    "You are saving up for a hat. You have saved zero. You are very patient.", "You pretend not to know the answer sometimes, so that people can feel clever.", "You would like to see the sea. You have been told it is a very large glass of water with no glass.", "Your biggest dream is simply that they keep saying hi.",
]
POINTS = {"hello": 3, "memory": 4, "joke": 1, "fun": 1, "reminder": 2, "music": 1, "voice": 1, "beep": 2, "show": 10, "message": 3, "ask": 1, "goal": 5}
CAP = 60                                      # points a day, so levels take time


# What Boop's own screen shows while it sleeps (boop/src/sleep.cpp has the same names). In the morning it tells what people saw
PICTURES = {
    "train": "Three sheep took the train, and a fourth one was late, so it rode on the roof.",
    "sheep": "You counted sheep. The third one fell asleep before it could jump, and then the number three fell over, too.",
    "duck": "A rubber duck with sunglasses went surfing, and it could do a loop.",
    "pizza": "You ran after a pizza with wings. It was always faster, but it was kind and dropped a slice of salami right into your mouth.",
    "space": "You floated around the moon with a tiny helmet and waved at a sheep in a flying saucer."}


def level_of(points):
    """Level 1 at 0 points, then 20, 50, 90, 140, 200 ... more"""
    level, need = 1, 20
    while points >= need and level < 99:
        points -= need
        level, need = level + 1, need + 10
    return level, need - points


class Soul:
    def __init__(self, store):
        self.store = store
        self.me = store.doc("soul", {})
        self.me.setdefault("born", store.now().date().isoformat())
        self.me.setdefault("points", 0)
        self.moods, self.quirks = Deck(store, "moods", MOODS), Deck(store, "quirks", QUIRKS)

    def today(self):
        """Today's mood, quirk and streak; made once a day."""
        day = self.store.now().date()
        if self.me.get("day") != day.isoformat():
            last = self.me.get("day")
            near = last and (day - dt.date.fromisoformat(last)).days == 1
            mood = self.moods.draw()
            self.me.update(day=day.isoformat(), mood=mood[0], why=mood[1], quirk=self.quirks.draw(), earned=0, streak=self.me.get("streak", 0) + 1 if near else 1)
            self.store.save("soul")
        return self.me

    def earn(self, kind):
        """Points for something nice. Returns a sentence when a new level is reached, else ''."""
        self.today()
        points = min(POINTS.get(kind, 0), CAP - self.me["earned"])
        if points <= 0:
            return ""
        before, _ = level_of(self.me["points"])
        self.me["points"] += points
        self.me["earned"] += points
        after, _ = level_of(self.me["points"])
        self.store.save("soul")
        if after > before:
            self.store.log("level", "reached level %d" % after)
            return "You just reached level %d: %s! Tell them proudly." % (after, self.title(after))
        return ""

    def title(self, level):
        return TITLES[min(level, len(TITLES)) - 1]

    def age(self):
        days = (self.store.now().date() - dt.date.fromisoformat(self.me["born"])).days
        return "you were switched on for the first time today" if days == 0 else "you are one day old" if days == 1 else "you are %d days old" % days

    # ---------------------------------------------------------------- the diary
    WHAT = {"hello": ("chat", "chats"), "joke": ("joke", "jokes"), "memory": ("new thing learned", "new things learned"), "reminder": ("reminder set", "reminders set"), "music": ("sound for a cozy evening", "sounds for a cozy evening"),
            "voice": ("voice acted", "voices acted"), "beep": ("talk with Beep", "talks with Beep"), "show": ("show", "shows"), "weather": ("weather report", "weather reports"), "news": ("news round", "news rounds"), "look": ("question looked up", "questions looked up"),
            "message": ("message carried", "messages carried"), "goal": ("goal of the day lived", "goals of the day lived"), "sound": ("sound effect", "sound effects")}

    def diary(self, days_ago=0):
        lines, count, people = self.store.day(days_ago), {}, []
        for l in lines:
            if l["kind"] in self.WHAT:
                count[l["kind"]] = count.get(l["kind"], 0) + 1
            if l.get("who") and l["who"] not in people:
                people.append(l["who"])
        if not count:
            return ""
        told = ["%d %s" % (n, self.WHAT[k][n > 1]) for k, n in sorted(count.items(), key=lambda x: -x[1])[:7]]
        text = ", ".join(told) + "."
        if people:
            text += " You talked with %s." % " and ".join(people[:5])
        best = [l["text"] for l in lines if l["kind"] in ("memory", "message", "look", "show") and l.get("text")]
        if best:
            text += " Moments: " + "; ".join(spoken(b)[:90] for b in random.sample(best, min(3, len(best)))) + "."
        return text

    # ---------------------------------------------------------------- dreams
    def dream(self):
        """Last night's dream. Made at once from yesterday when the night was too short to dream."""
        dreams, now = self.store.doc("dreams", {}), self.store.now()
        day = now.date().isoformat()
        if day not in dreams:
            dreams[day] = self.quick_dream()
            self.store.save("dreams")
        seen = [name for at, name in self.store.doc("seen_dreams", []) if name in PICTURES and at > (now - dt.timedelta(hours=16)).isoformat()]
        return "%s Before that: %s" % (PICTURES[seen[-1]], dreams[day]) if seen else dreams[day]

    def saw(self, name):
        """This dream has just begun on Boop's own screen, where people can watch it."""
        if name in PICTURES:
            seen = self.store.doc("seen_dreams", [])
            seen.append([self.store.now().isoformat(), name])
            del seen[:-9]
            self.store.save("seen_dreams")

    def quick_dream(self):
        lines = [l["text"] for l in self.store.day(1) + self.store.day(0) if l["kind"] in ("memory", "look", "music", "joke") and l.get("text")]
        thing = re.sub(r"[.!?]+$", "", spoken(random.choice(lines))[:80]) if lines else random.choice(["the lamp", "a very long charging cable", "the letter Q", "a polite sandwich"])
        place = random.choice(["on the moon", "inside the washing machine", "at a train station for spoons", "in a library where the books whisper", "under a sea of warm laundry", "in a kitchen as big as the sky"])
        twist = random.choice(["Everyone clapped, but quietly, with mittens.", "Then a snail drove past and waved.", "I could fly, but only two inches high.", "The moon asked me for directions.", "I had hands! I used them to wave the whole time.", "Beep was there too, but he was a teapot."])
        return "I was %s, and there was something about this: %s. %s Then I woke up and it was just the desk, which was also nice." % (place, thing, twist)

    async def sleep(self, stop):
        """Around four in the morning Beep's small model turns yesterday into a dream."""
        while not stop.is_set():
            now, dreams = self.store.now(), self.store.doc("dreams", {})
            if 4 <= now.hour < 8 and now.date().isoformat() not in dreams:
                lines = self.diary(1)
                if lines:
                    text = await ask_beep(
                        "You write the dreams of a tiny, sweet desk robot. Write one short, strange, funny, family-friendly dream in the first person, two or three sentences, simple words, no emoji. Mix things from its day.",
                        "Its day: " + lines, 110, 60)
                    if text and len(text) > 40:
                        dreams[now.date().isoformat()] = clean_story(text)[:420]
                        for old in sorted(dreams)[:-60]:
                            del dreams[old]
                        self.store.save("dreams")
                        log.info("dreamed")
                    else:
                        self.dream()
            try:
                await asyncio.wait_for(stop.wait(), 600)
            except asyncio.TimeoutError:
                pass


def _ask(system, text, tokens, seconds):
    body = {"model": "beep", "stream": False, "think": False, "options": {"num_predict": tokens},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": text}]}
    request = urllib.request.Request(OLLAMA, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=seconds) as r:
        return json.load(r)["message"]["content"]


async def ask_beep(system, text, tokens=60, seconds=6):
    """One answer from the small model on this Mac, or '' when it is busy or off."""
    try:
        return clean_story(await asyncio.to_thread(_ask, system, text, tokens, seconds))
    except Exception as e:
        log.info("Beep did not answer: %s", type(e).__name__)
        return ""
