"""phrases.py - the usual ways to say a time (find_time), and small texts: jokes, fortunes, cheers, compliments. words.py hands them on."""
import datetime as dt
import re

# Serious moments: be kind and useful, with no jokes.
SERIOUS = re.compile(
    r"\b(hospital|ambulance|emergency|911|bleeding|unconscious|faint(ed|ing)?|chok(e|ed|ing)|seizure|overdose|poison(ed|ing)?"
    r"|allerg(y|ic|ies)|can['\u2019]?t breathe|accident|injur(y|ed)|surgery|cancer|miscarriage|pregnan(t|cy)|medicine|medication|dose|mg"
    r"|died|dying|death|dead|funeral|suicid(e|al)|kill|abus(e|ed|ive)|assault(ed)?|depress(ed|ion)|panic attack|broke up|break ?up)\b",
    re.IGNORECASE,
)

NUM = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20, "thirty": 30, "forty": 40, "forty-five": 45, "forty five": 45, "half an": .5, "half a": .5, "a couple of": 2, "a couple": 2, "a few": 3}
UNIT = {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800}
DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
N = r"(?P<n>\d+(?:\.\d+)?|half an?|a couple of|a couple|a few|forty[- ]five|" + "|".join(k for k in NUM if " " not in k and "-" not in k and len(k) > 2) + r"|an?)(?:(?<=\d)|(?=[\s-]))"
SPAN = re.compile(r"\b(?:in|for)?\s*\b" + N + r"\s*-?\s*(?P<u>seconds?|secs?|minutes?|mins?|hours?|hrs?|days?|weeks?|[mh])\b(?P<half>\s+and\s+a\s+half)?(?:\s*(?:and|,)?\s*(?P<n2>\d+)\s*(?P<u2>minutes?|mins?|m)\b)?(?:\s+from now)?", re.IGNORECASE)
CLOCK = re.compile(r"\b(?:(?:at|by|around|for|@)\s*)?(?P<h>\d{1,2})(?::(?P<m>\d{2}))?\s*(?P<ap>a\.?m\b\.?|p\.?m\b\.?)|\b(?:at|by|around|for|@)\s*(?P<h2>\d{1,2})(?::(?P<m2>\d{2}))?(?:\s*o'?clock)?(?![\d:/])\b(?!\s*(?:%|people|dollars|items|minutes|mins|hours))|\b(?P<h3>\d{1,2}):(?P<m3>\d{2})\b", re.IGNORECASE)
PART = re.compile(r"\b(?:in the |at |this |by )?(?P<p>morning|noon|midday|lunch ?time|afternoon|evening|tonight|night|midnight)\b", re.IGNORECASE)
DATE = re.compile(r"\b(?:on\s+)?(?:(?P<mon>jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+(?P<d>\d{1,2})(?:st|nd|rd|th)?|(?P<mo>\d{1,2})/(?P<da>\d{1,2})(?:/\d{2,4})?|the\s+(?P<only>\d{1,2})(?:st|nd|rd|th))\b", re.IGNORECASE)
DAY = re.compile(r"\b(?:on\s+)?(?P<next>next\s+|this\s+)?(?P<day>today|tomorrow|tmrw|tmr|" + "|".join(DAYS) + r")\b", re.IGNORECASE)
EVERY = re.compile(r"\b(every|each)\s+(day|morning|night|evening|week|weekday|month|" + "|".join(DAYS) + r")s?\b|\b(daily|weekly)\b", re.IGNORECASE)
PARTS = {"morning": 9, "noon": 12, "midday": 12, "lunchtime": 12, "lunch time": 12, "afternoon": 15, "evening": 18, "tonight": 20, "night": 20, "midnight": 24}


def find_time(text, now):
    """Return (time or None, text without the time words, problem). now is a local time."""
    left, repeat = text, bool(EVERY.search(text))
    left = EVERY.sub(" ", left)
    m = SPAN.search(left)
    if m and (re.match(r"\s*(in|for)\b", m.group(0), re.IGNORECASE) or "from now" in m.group(0).lower() or re.search(r"timer|alarm", left, re.IGNORECASE)):
        word = m.group("n").lower().replace("-", " ")
        n = float(word) if re.match(r"\d", word) else NUM.get(word, NUM.get(word.replace(" ", "-"), 1))
        seconds = (n + (.5 if m.group("half") else 0)) * UNIT[m.group("u")[0].lower()]
        if m.group("n2"):
            seconds += int(m.group("n2")) * 60
        rest = left[:m.start()] + " " + left[m.end():]
        when = now + dt.timedelta(seconds=seconds)
        c = CLOCK.search(rest)
        if seconds < 86400 or not c:
            return (when if seconds < 5 * 366 * 86400 else None), rest, "repeat" if repeat else ""
        left, base = rest, when.date()
    else:
        base = None
    named_day = base is not None
    m = DATE.search(left)
    if m:
        year = now.year
        month = MONTHS.index(m.group("mon")[:3].lower()) + 1 if m.group("mon") else int(m.group("mo") or now.month)
        day = int(m.group("d") or m.group("da") or m.group("only"))
        try:
            base = dt.date(year, month, day)
            if base < now.date():
                base = dt.date(year + (month == 12 or not m.group("only")), month % 12 + 1, day) if m.group("only") else dt.date(year + 1, month, day)
        except ValueError:
            return None, left, "past"
        named_day, left = True, left[:m.start()] + " " + left[m.end():]
    m = DAY.search(left)
    if m:
        word = m.group("day").lower()
        if word == "today":
            base = now.date()
        elif word.startswith("tom") or word.startswith("tm"):
            base = now.date() + dt.timedelta(days=1)
        else:
            ahead = (DAYS.index(word) - now.weekday()) % 7 or 7
            base = now.date() + dt.timedelta(days=ahead)
        named_day, left = True, left[:m.start()] + " " + left[m.end():]
    part = ""
    m = PART.search(left)
    if m:
        part, left = m.group("p").lower(), left[:m.start()] + " " + left[m.end():]
    m = CLOCK.search(left)
    if m:
        h = int(m.group("h") or m.group("h2") or m.group("h3"))
        mi = int(m.group("m") or m.group("m2") or m.group("m3") or 0)
        if h > 24 or mi > 59 or (m.group("ap") and not 1 <= h <= 12):
            return None, left, "past"
        ap, left = (m.group("ap") or "").lower(), left[:m.start()] + " " + left[m.end():]
        sure = bool(ap) or h > 12 or h == 0
        if ap:
            h = h % 12 + (12 if ap[0] == "p" else 0)
        elif part in ("afternoon", "evening", "tonight", "night") and h < 12:
            h, sure = h + 12, True
        elif part == "morning":
            sure = True
        elif re.search(r"\bwake me\b", text, re.IGNORECASE) and not sure and h >= 4:
            sure = True
        day = base or now.date()
        when = dt.datetime.combine(day, dt.time(0), now.tzinfo) + dt.timedelta(hours=h, minutes=mi)
        if not sure:
            if named_day and day != now.date():
                if h < 7:
                    when += dt.timedelta(hours=12)
            else:
                while when <= now and when - now > dt.timedelta(hours=-36):
                    when += dt.timedelta(hours=12)
                    if named_day and when.date() != day:
                        return None, left, "past"
        if when <= now:
            if named_day:
                return None, left, "past"
            when += dt.timedelta(days=1)
        return when, left, "repeat" if repeat else ""
    if part:
        when = dt.datetime.combine(base or now.date(), dt.time(0), now.tzinfo) + dt.timedelta(hours=PARTS[part])
        if when <= now:
            if named_day or part == "tonight":
                when = now + dt.timedelta(hours=1) if part in ("tonight", "night") and when.date() == now.date() else None
            else:
                when += dt.timedelta(days=1)
        return when, left, ("repeat" if repeat else "") if when else "past"
    if named_day:
        when = dt.datetime.combine(base, dt.time(9), now.tzinfo)
        return (when, left, "repeat" if repeat else "") if when > now else (None, left, "past")
    return None, left, "repeat" if repeat else ""


def find_what(left, text):
    """The thing to be reminded of, written back to the user."""
    if re.search(r"\bwake me\b", text, re.IGNORECASE):
        return "Wake up"
    t = " ".join(left.split())
    t = re.sub(r"^(hey |hi |ok |okay |yo )?(beep|brain)?[,!. ]*((can|could|will|would) (you|u) )?(please |pls )?", "", t, flags=re.IGNORECASE)
    other = re.search(r"\bremind (?!me\b|us\b|myself\b|to\b|about\b)([a-z'\u2019]+)\b", t, re.IGNORECASE)
    t = re.sub(r"\b(remind( me| us| myself)?|set (me )?(up )?an? (\w+ )?(reminder|alarm|timer)|(reminder|alarm|timer))\b", "Remind" if other else " ", t, count=1, flags=re.IGNORECASE)
    t = re.sub(r"\s+", " ", t).strip(" ,.!?")
    if not other:
        t = re.sub(r"^(to|that|about|for|of|and)\b\s*", "", t, flags=re.IGNORECASE)
    t = re.sub(r"\s+(at|on|in|by|for|to|please|pls|thanks|thank you)$", "", t, flags=re.IGNORECASE).strip(" ,.!?")
    t = re.sub(r"\bmy\b", "your", re.sub(r"\bI(['\u2019]m| am)\b", "you are", re.sub(r"\bI\b(?!['\u2019])", "you", t)), flags=re.IGNORECASE)
    if not t:
        return "Timer done" if re.search(r"\btimer\b", text, re.IGNORECASE) else "Alarm" if re.search(r"\balarm\b", text, re.IGNORECASE) else ""
    return (t[0].upper() + t[1:])[:140]


def say_when(when, now):
    clock = when.strftime("%I:%M %p").lstrip("0")
    days = (when.date() - now.date()).days
    if when - now < dt.timedelta(minutes=61) and days in (0, 1):
        mins = max(1, round((when - now).total_seconds() / 60))
        return "in %d minute%s, at %s" % (mins, "" if mins == 1 else "s", clock)
    if days == 0:
        return "today at " + clock
    if days == 1:
        return "tomorrow at " + clock
    return when.strftime("%A" if days < 7 else "%A, %B ") + ("" if days < 7 else str(when.day)) + " at " + clock


JOKES = [
    ("I told the toaster a secret.", "It popped up everywhere."),
    ("The fridge and I broke up.", "She was cold, and the light was only on when I was looking."),
    ("What's my favorite snack?", "Chips. The small ones. I'm watching my figure."),
    ("Why did the smart bulb get promoted?", "It was the brightest one in the room. It was the only one in the room."),
    ("I wrote a joke about the Wi-Fi.", "It didn't connect."),
    ("What did the router say to the doctor?", "\"It hurts when everybody's home.\""),
    ("I have a snail named Buffering.", "I'd tell you why, but give it a minute."),
    ("Why did the sock leave the dryer?", "It needed some space."),
    ("I asked the oven if it was okay.", "It said it's just going through a phase. Preheat."),
    ("What did the left speaker say to the right speaker?", "\"Do you ever feel like we only talk at work?\""),
    ("The doorbell and I have a complicated relationship.", "It only calls when somebody wants something."),
    ("I did a push-up today.", "It was a software update, but it counts."),
    ("What do you get when a robot falls in a puddle?", "Me, asking for rice."),
    ("The microwave told me a joke.", "It took two minutes, and the middle was still cold."),
    ("What's a laptop's favorite season?", "Whichever one has the best fans."),
    ("I named my left foot Control and my right foot Alt.", "I don't have a third foot. That's the only reason I'm still here."),
    ("What did one Wi-Fi bar say to the other?", "\"So it's just us tonight?\""),
    ("Why did the phone need glasses?", "It lost all its contacts."),
    ("Why was the calendar so nervous?", "Its days were numbered."),
    ("What do you call a robot who takes the long way home?", "R2 Detour."),
    ("I asked the vacuum how work was.", "It said it's been picking up."),
    ("My password is 'incorrect'.", "So when I forget it, the computer tells me."),
    ("What do you call a bear with no Wi-Fi?", "A bear. They've been fine this whole time."),
    ("I was going to tell you a time travel joke.", "You didn't like it."),
    ("Why don't I ever get lost?", "I live on a counter."),
    ("What did the snail say on the turtle's back?", "\"WEEEEEE!\""),
    ("I opened a bakery for robots.", "We only sell one thing, and it's cookies. You have to accept them."),
    ("Somebody stole my mood ring.", "I'm not sure how I feel about it."),
    ("I told my charger I needed space.", "Now I'm at 4% and I've changed my mind."),
]
FORTUNES = [
    "Yes. The bulb flickered twice, and twice means yes.",
    "No. Also, you left something in the washing machine.",
    "The spirits say to ask again after a snack.",
    "I see a tall, mysterious stranger. It's the lamp.",
    "Very likely. My antenna tingled. It could also be the microwave.",
    "The ball says no, but the ball is in a mood today.",
    "Yes, but not on a Tuesday.",
    "I see great success. And a sandwich. The sandwich comes first.",
    "Outlook good. Posture bad. Sit up.",
    "The stars have lined up. They're waiting for the bathroom.",
    "Only if you say it in a wizard voice.",
    "I looked into the future. It said 'hey'.",
    "It is certain. I have never been certain before. It's nice.",
]
HYPE = [
    "LADIES AND GENTLEMEN, standing at exactly the right height, undefeated against every Monday so far... IT'S YOU!",
    "You built a talking robot in a laptop. People in movies need a whole montage for that.",
    "If confidence were pizza, you'd be a large with extra everything.",
    "You have survived every single bad day you've ever had. That's a perfect record. Frame it.",
    "Somewhere, a motivational poster has a picture of you on it, and the eagle is jealous.",
    "Whatever it is, you've got this. And if you don't, I've got a spare fuse and a lot of enthusiasm.",
]
COMPLIMENTS = [
    "You make ordinary days worth writing down.",
    "You are the reason the good snacks exist.",
    "If kindness were a sport, you would need a second shelf.",
    "Your laugh should come with every room.",
    "Somewhere, a sunset is taking notes on you.",
    "You are proof that good things take a human shape.",
    "Lamps feel unnecessary when you walk in.",
    "You are a ten, and the scale is embarrassed that it stops there.",
    "Dogs would cross the street to tell you about their day.",
    "You could make a grocery run feel like a parade.",
    "You are softer than a blanket straight out of the dryer.",
    "Any penguin would give you the good pebble.",
]
