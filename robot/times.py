"""times.py - what people say about time: "every Friday at 6", "the day after tomorrow", "7 in the evening", "the first of the month".

The plain reader (find_time in phrases.py) knows the usual forms. This file translates the others into those. Whatever it is not sure
about, it does not understand: an alarm at a wrong time is worse than a question.

  parse_when("tomorrow at 7", now)              -> (time, "") or (None, "unclear", "past" or "far")
  how_often("", "every Monday and Friday")      -> "days:0,4". "" means only once, None means: not possible, ask them
  first_time("days:0,4", "", "at 7 am", now)    -> (the first time that fits, "", the rule)
  following(at, "days:0,4", now)                -> the one after that
  say_rule("days:0,4")                          -> "every Monday and Friday"

The rules: daily, weekdays, weekends, days:0,4 (Monday is 0), weekly, step:14 (every 14 days), monthly, months:3:31 (every 3 months on the
31st, or on the last day), yearly, every:7200 (seconds).
"""
import datetime as dt
import re

from words import _nth, find_time, plain_dates

DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
MONTH = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b"
WEEKDAY = r"(?:mon|tues|wednes|thurs|fri|satur|sun)day"
SHORT = r"(?:mon|tues?|wed|thurs?|thur|fri|sat|sun)"
WORDS = {w: n for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split())}
WORDS.update({"a": 1, "an": 1, "half": .5, "a couple of": 2, "a couple": 2, "a few": 3, "thirty": 30, "forty": 40, "forty five": 45, "forty-five": 45, "sixty": 60, "ninety": 90})
COUNT = r"(?:\d+(?:\.\d+)?|%s)" % "|".join(sorted(WORDS, key=len, reverse=True))
NTH = {w: n for n, w in enumerate("first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth twentieth".split(), 1)}
NTH.update({"%s%s%s" % (a, dash, w): b + n for a, b in (("twenty", 20), ("thirty", 30)) for w, n in list(NTH.items())[:9] if b + n < 32 for dash in (" ", "-")}, thirtieth=30)
NTHS = "|".join(sorted(NTH, key=len, reverse=True))
HOUR = "one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve"
PART = r"(?:in the (?:morning|afternoon|evening|night)|at night|tonight|this (?:morning|afternoon|evening))"
# Words that must not be left over after the time was read: they would have changed it
MISSED = re.compile(r"\b(weeks?|weekends?|weekdays?|fortnight|months?|years?|every|each|except|until|till|between|ago|yesterday|last|following|other|(?:days?|nights?|mornings?|evenings?|hours?|minutes?|mins?) (?:after|before|past|to))\b", re.IGNORECASE)


def _count(word):
    return float(word) if word[0].isdigit() else WORDS[word]


def _index(day):
    return next(i for i, d in enumerate(DAYS) if d[:3].lower() == day[:3].lower())


def _week(text, short=False):
    """The days of the week in a text: 'Monday to Friday', 'Tuesdays and Thursdays'. short: 'Mon, Wed' also counts."""
    name = r"\b(?:%s|%s)s?\b" % (WEEKDAY, SHORT) if short else r"\b%ss?\b" % WEEKDAY
    days = {_index(d) for d in re.findall(name, text)}
    for a, b in re.findall(r"(%s) ?(?:to|through|thru|till|until|-) ?(%s)" % (name, name), text):
        days |= {(_index(a) + n) % 7 for n in range((_index(b) - _index(a)) % 7 + 1)}
    return days


# ---------------------------------------------------------------- how often
def how_often(repeat, when):
    """The rule from the field for it, or from the time itself. '' for only once, None when they want something that is not possible."""
    a, b = parse_repeat(repeat, field=True), parse_repeat(when)
    return a or b or (None if None in (a, b) else "")


def _rule(days):
    return "weekly" if len(days) == 1 else "daily" if len(days) == 7 else "weekdays" if days == {0, 1, 2, 3, 4} else "weekends" if days == {5, 6} else "days:" + ",".join(map(str, sorted(days)))


def parse_repeat(text, field=False):
    """field: the text stands in the field for it, so 'Friday' means every Friday."""
    t = " ".join(re.sub(r"[^a-z0-9 ,-]", " ", str(text).lower().replace("everyday", "every day")).split())
    if not t or field and t in ("no", "none", "once", "only once", "never", "false", "one time", "null", "0", "no repeat"):
        return ""
    every = re.search(r"\b(every|each)\b", t)
    if re.search(r"\b(?:every|each|the) (?:%s|last|1st|2nd|3rd|4th|5th) (?:%s|weekday|weekend|day of)" % (NTHS, WEEKDAY), t) and (every or field) and not re.search(r"\bevery (second|other) %s" % WEEKDAY, t):
        return "months:1:31" if re.search(r"\blast day of\b", t) else None if re.search(WEEKDAY + "|week", t) else "monthly"
    if re.search(r"\b(twice|times|thrice)\b", t):
        return None
    m = re.search(r"\b(?:every|each) ?(%s|other|second|third)? ?(minutes?|mins?|hours?|days?|weeks?|months?|years?)\b" % COUNT, t)
    if m or t == "hourly" or re.search(r"\bhourly\b", t):
        word, unit = (m.group(1) or "one", m.group(2)[:2]) if m else ("one", "ho")
        n = {"other": 2, "second": 2, "third": 3}.get(word) or _count(word)
        if unit in ("mi", "ho"):
            seconds = n * (60 if unit == "mi" else 3600)
            if seconds <= 86399:
                return "every:%d" % max(900, seconds)                   # never more often than every 15 minutes
            n, unit = seconds / 86400, "da"
        if n != int(n) or n < 1 or n > 400:
            return None
        if unit == "ye":
            return "yearly" if n == 1 else None
        if unit == "mo":
            return "monthly" if n == 1 else "months:%d" % n
        if unit == "we" and n > 1:
            return "step:%d" % (7 * n)
        if unit == "da" and n > 1:
            return "step:%d" % n
    if re.search(r"\b(biweekly|bi-weekly|fortnightly|every fortnight)\b|\b(every|each) (other|second) %s" % WEEKDAY, t):
        return "step:14"
    days = _week(t, field)
    skip = re.search(r"\b(?:except|but|not)\b(.*)", t)
    if skip and re.search(r"\b(every|each|daily)\b", t[:skip.start()]):
        days = set(range(7)) - _week(skip.group(1), field) - ({5, 6} if "weekend" in skip.group(1) else set())
    elif not (every or field or re.search(r"\b%ss\b|\bweekly\b" % WEEKDAY, t)):
        days = set()                                                    # "Friday at 6" is one Friday
    if days and len(days) < 7:
        return _rule(days)
    if re.search(r"\b(week|work|school|business) ?days\b|\b(every|each|on) (week|work|school|business) ?day\b" + (r"|\b(week|work|school|business) ?day" if field else ""), t):
        return "weekdays"
    if re.search(r"\bweekends\b|\b(every|each) weekend\b" + (r"|\bweekend" if field else ""), t):
        return "weekends"
    if days or re.search(r"\bdaily\b|\bnightly\b|\b(every|each) (single )?(day|morning|noon|afternoon|evening|night)\b", t):
        return "daily"
    for word, rule in (("week", "weekly"), ("month", "monthly"), ("year", "yearly")):
        if re.search(r"\b%sly\b|\b(every|each|once a|once every) %s\b" % (word, word), t) or word == "year" and re.search(r"\bannual(ly)?\b", t):
            return rule
    return None if every or field else ""


def say_rule(rule):
    if rule.startswith("days:"):
        names = [DAYS[int(d)] for d in rule[5:].split(",")]
        return "every " + ", ".join(names[:-1]) + " and " + names[-1]
    if rule.startswith("step:"):
        n = int(rule[5:])
        return "every other day" if n == 2 else "every other week" if n == 14 else "every %d weeks" % (n // 7) if n % 7 == 0 else "every %d days" % n
    if rule.startswith("months:"):
        n = int(rule.split(":")[1])
        return "every month" if n == 1 else "every %d months" % n
    if rule.startswith("every:"):
        minutes = int(rule[6:]) // 60
        return "every hour" if minutes == 60 else "every %d hours" % (minutes // 60) if minutes % 60 == 0 else "every %d minutes" % minutes
    return {"daily": "every day", "weekdays": "every weekday", "weekends": "on weekends", "weekly": "every week", "monthly": "every month", "yearly": "every year"}.get(rule, "")


def _fits(rule):
    return {"weekdays": {0, 1, 2, 3, 4}, "weekends": {5, 6}}.get(rule) or ({int(d) for d in rule[5:].split(",")} if rule.startswith("days:") else set(range(7)))


def _later(at, days):
    return dt.datetime.combine(at.date() + dt.timedelta(days=days), at.timetz())       # the same time on the clock, also when the clocks change


def first_time(rule, repeat, when, now):
    """The first time that fits the rule, and the rule: a repeat on the 31st has to remember that."""
    said = " ".join(("%s %s" % (repeat, when)).lower().split())
    if rule.startswith("every:"):
        rest = re.sub(r"\b(every|each) ?(?:%s|other|second|third)? ?(minutes?|mins?|hours?)\b|\bhourly\b|\b(starting|beginning|from|now|on)\b" % COUNT, " ", said).strip(" ,.")
        if not rest:
            return now + dt.timedelta(seconds=int(rule[6:])), "", rule
        return parse_when(rest, now) + (rule,)
    try:
        dt.datetime.fromisoformat(when.strip().replace("Z", "+00:00"))
        at, problem = parse_when(when, now)                             # the phone page sends the exact time
        days = _fits(rule)
    except ValueError:
        week = set() if rule in ("daily", "weekdays", "weekends") else _week(said, True)
        rule = _rule(week) if rule == "weekly" and week else rule       # "weekly", and the days stand in the other field
        days = week if week and rule in ("weekly", "step:14") else _fits(rule)
        rest = re.sub(r"\b(?:except|but|not)\b.*?(?=\bat\b|$)", " ", said)
        rest = re.sub(r"\b(?:every|each)(?: (?:%s|other|second|third)(?= (?:day|week|month|year|%s)))?|\b(?:daily|nightly|weekly|biweekly|bi-weekly|fortnightly|fortnight|monthly|yearly|annually|annual|starting|beginning|from)\b" % (COUNT, WEEKDAY), " ", rest)
        rest = re.sub(r"(?:\bon )?\b(?:(?:week|work|school|business) ?days?|weekends?|%ss?)\b(?: ?(?:,|and|to|through|thru|till|until|-|&)(?= ?(?:%s|%s)))?" % (WEEKDAY, WEEKDAY, SHORT), " ", rest)
        rest = re.sub(r"\b%ss?\b(?=[ ,]|$)" % SHORT, " ", rest) if re.search(r"\b%s\b" % SHORT, repeat.lower()) else rest
        rest = re.sub(r"\b(?:single )?(?:day|week|month|year)s?\b(?! of| after)", " ", rest) if not re.search(r"\blast day\b", rest) else rest
        rest = " ".join(re.sub(r" ,|^\W+|\bof\s*$|\bof (?=at\b)", " ", rest).split()).strip(" ,.")
        if re.search(r"\b(today|tonight|tomorrow|tmrw|tmr|in|the|%s)\b|\d{4}-\d\d|\d/\d|\bmidnight\b|%s" % (NTHS, MONTH), re.sub(PART.replace("|tonight", ""), " ", rest)):
            at, problem = parse_when(rest, now)                         # it starts on a certain day
        else:
            at, problem = parse_when("tomorrow " + rest, now)           # no day: 7 is in the morning and 5 in the afternoon, whatever time it is now
            if at and _later(at, -1) > now:
                at = _later(at, -1)
    if not at:
        return None, problem, rule
    while at.weekday() not in days:
        at = _later(at, 1)
    if rule.startswith("months:") or rule == "monthly" and at.day > 28:
        n = rule.split(":")[1] if ":" in rule else "1"
        rule = "months:%s:%d" % (n, 31 if re.search(r"\blast day\b", said) else at.day)
    return at, "", rule


def following(at, rule, now):
    """The next time for a repeating reminder, always in the future."""
    if rule.startswith("every:"):
        step = dt.timedelta(seconds=int(rule[6:]))
        while at <= now:
            at += step
        return at
    days = _fits(rule)
    for _ in range(4000):
        if rule == "monthly" or rule.startswith("months:"):
            part = rule.split(":")
            months = at.year * 12 + at.month - 1 + (int(part[1]) if len(part) > 1 else 1)
            wanted = int(part[2]) if len(part) > 2 else at.day
            last = (dt.date(months // 12 + (months % 12 == 11), (months + 1) % 12 + 1, 1) - dt.timedelta(days=1)).day
            at = at.replace(year=months // 12, month=months % 12 + 1, day=min(wanted, last))
        elif rule == "yearly":
            at = at.replace(year=at.year + 1, day=min(at.day, 28) if at.month == 2 else at.day)
        else:
            at = _later(at, 7 if rule == "weekly" else int(rule[5:]) if rule.startswith("step:") else 1)
        if at > now and at.weekday() in days:
            return at
    return None


# ---------------------------------------------------------------- when
def _dates(t, today):
    """Every day that somebody names in a longer way becomes 'January 3'. Returns the text, or None and the problem."""
    day, month = dt.timedelta(days=1), dt.date(today.year, today.month, 1)
    after = lambda first, n=1: dt.date(first.year + (first.month - 1 + n) // 12, (first.month - 1 + n) % 12 + 1, 1)
    wrong = []

    def name(d):
        if d < today:
            wrong.append("past")
        elif d > today + 364 * day:
            wrong.append("far")
        return " %s %d " % (d.strftime("%B"), d.day)

    def named(word, base=today):                                        # "today", "tomorrow" or the next such day of the week
        return base if word == "today" else base + day if word.startswith("tom") else base + day * ((_index(word) - base.weekday()) % 7 or 7)

    def month_of(word):                                                 # "the month", "next month", "january"
        if "month" in word:
            return after(month) if "next" in word else month
        first = dt.date(today.year, MONTHS.index(word.strip()[:3]) + 1, 1)
        return first if after(first) > today else dt.date(today.year + 1, first.month, 1)

    def exact(year, m, d):
        try:
            return name(dt.date(int(year), int(m), int(d)))
        except ValueError:
            wrong.append("unclear")
            return " "

    t = re.sub(r"\b(the|on|%s) (%s)\b(?! (?:thing|time|half|part|quarter|one)\b)" % (MONTH, NTHS), lambda m: "%s %dth" % (m.group(1), NTH[m.group(2)]), t)
    t = re.sub(r"\b(%s)(?= of (?:%s|the month|this month|next month))" % (NTHS, MONTH), lambda m: "the %dth" % NTH[m.group(1)], t)
    t = re.sub(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", lambda m: exact(*m.groups()), t)
    t = re.sub(r"\b(?:the )?(\d{1,2})(?:st|nd|rd|th)?(?: of)? (%s)(?! ?\d{1,2}(?:st|nd|rd|th|,| at\b| in\b| on\b|$))" % MONTH, r" \2 \1 ", t)
    t = re.sub(r"\b(%s)\.? +(\d{1,2})(?:st|nd|rd|th)? *,? *(20\d\d)\b" % MONTH, lambda m: exact(m.group(3), MONTHS.index(m.group(1)[:3]) + 1, m.group(2)), t)
    where = r"(the month|this month|next month|month|%s)" % MONTH
    t = re.sub(r"\b(?:the )?last day (?:of|in) " + where, lambda m: name(after(month_of(m.group(1))) - day), t)
    nths = r"\b(?:the )?(\d(?:st|nd|rd|th)|last|%s) (%s)\b" % (NTHS, WEEKDAY)

    def nth(m):                                                         # "the 2nd Friday of next month"
        n = -1 if m.group(1) == "last" else NTH.get(m.group(1)) or int(m.group(1)[0])
        first = month_of(m.group(3))
        d = _nth(first.year, first.month, _index(m.group(2)), n)
        if d < today and "month" in m.group(3):
            first = after(first)
            d = _nth(first.year, first.month, _index(m.group(2)), n)
        return name(d) if d.month == first.month else wrong.append("unclear") or " "

    t = re.sub(nths + r" (?:of|in) " + where, nth, t)
    if re.search(nths, t):
        return None, "unclear"
    if re.search(r"\bnext month\b", t):
        m = re.search(r"\b(?:the |on )(\d{1,2})(?:st|nd|rd|th)\b", t)
        if m:
            t = re.sub(r"(?:of )?\bnext month\b,?", " ", t[:m.start()] + exact(after(month).year, after(month).month, m.group(1)) + t[m.end():])
    t = re.sub(r"\b(?:of|in) (?:the|this) month\b", " ", t)
    t = re.sub(r"\b(?:the )?day after tomorrow\b", lambda m: name(today + 2 * day), t)
    t = re.sub(r"\b(?:the )?next (day|morning)\b", lambda m: "tomorrow" + (" morning" if m.group(1) == "morning" else ""), t)
    t = re.sub(r"\b(%s) weeks? (?:from|after) (today|tomorrow|%s)\b" % (COUNT, WEEKDAY), lambda m: name(named(m.group(2)) + 7 * day * int(_count(m.group(1)))), t)
    t = re.sub(r"\b(today|tomorrow|%s) in (%s) weeks?\b" % (WEEKDAY, COUNT), lambda m: name(named(m.group(1)) + 7 * day * int(_count(m.group(2)))), t)
    monday = today + day * (7 - today.weekday())
    t = re.sub(r"\bnext week,? (?:on )?(%s)\b|\b(%s),? (?:of )?next week\b" % (WEEKDAY, WEEKDAY), lambda m: name(monday + day * _index(m.group(1) or m.group(2))), t)
    t = re.sub(r"\b(?:this|the|on the) weekend\b", lambda m: name(today if today.weekday() > 4 else today + day * (5 - today.weekday())), t)

    def ahead(m):
        n = _count(m.group(1))
        if m.group(2).startswith("month"):
            first = after(month, int(n))
            return name(dt.date(first.year, first.month, min(today.day, (after(first) - day).day)))
        rest = t[:m.start()] + " " + t[m.end():]
        if n != int(n) or not re.search(r"\d|\b(morning|noon|afternoon|evening|night|midnight|%s)\b" % HOUR, rest):
            return m.group(0)                                           # "in 3 days": exactly 72 hours
        return name(today + day * int(n) * (7 if m.group(2).startswith("week") else 1))

    t = re.sub(r"\bin (%s) (days?|weeks?|months?)\b" % COUNT, ahead, t)
    return (None, wrong[0]) if wrong else (t, "")


def _clock(t, today):
    """The times on the clock: 'quarter to eight', 'seven thirty', '7 in the evening', 'tonight at 1'."""
    t = re.sub(r"\b([ap])\.? ?m\b\.?", r"\1m", t)
    minutes = {"fifteen": 15, "twenty": 20, "thirty": 30, "forty": 40, "forty five": 45, "forty-five": 45, "fifty": 50, "ten": 10, "oh five": 5, "o five": 5, "twenty five": 25, "thirty five": 35, "fifty five": 55}
    late = "|".join(sorted(minutes, key=len, reverse=True))
    t = re.sub(r"\b(%s)[ -](%s)\b(?! (?:minutes?|mins?|hours?|days?|weeks?|seconds?)\b)" % (HOUR, late), lambda m: "%d:%02d" % (WORDS[m.group(1)], minutes[m.group(2)]), t)
    t = re.sub(r"\b(at|by|around|about|past|to|till|of|after|before) (%s)\b(?! (?:minutes?|mins?|hours?|days?|weeks?|seconds?|of|people)\b)" % HOUR, lambda m: "%s %d" % (m.group(1), WORDS[m.group(2)]), t)
    t = re.sub(r"\b(%s)(?= (?:o'?clock|am\b|pm\b|%s))" % (HOUR, PART), lambda m: str(WORDS[m.group(1)]), t)
    t = re.sub(r"^(?:for )?(%s)$" % HOUR, lambda m: "at %d" % WORDS[m.group(1)], t)
    t = re.sub(r"\b(\d{1,2})[ .](\d\d) ?(am|pm)\b", r"\1:\2 \3", t)
    t = re.sub(r"\bat (\d{1,2})[.h]?(\d\d)\b(?![:\d])", r"at \1:\2", t)
    t = re.sub(r"\b(\d{1,2})(\d\d) ?(am|pm)\b", r"\1:\2 \3", t)

    def beside(m):                                                      # "quarter to 8", "10 past 6"
        word, side, hour, half = m.group(1), m.group(2), int(m.group(3)), m.group(4) or ""
        n = {"quarter": 15, "a quarter": 15, "half": 30, "five": 5, "ten": 10, "twenty": 20, "twenty five": 25, "twenty-five": 25}.get(word) or int(word)
        if side in ("past", "after"):
            return "at %d:%02d%s" % (hour, n, half)
        return "at %d:%02d%s" % (hour - 1 or 12, 60 - n, {" am": " pm", " pm": " am"}.get(half, half) if hour == 12 else half)

    t = re.sub(r"(?<!from )(?:\bat )?\b(half|a quarter|quarter|twenty[- ]five|five|ten|twenty|5|10|15|20|25)(?: minutes?| mins?)? (past|after|to|till|til|of|before) (\d{1,2})\b(?![:\d]| (?:minutes?|hours?|days?|weeks?))( ?[ap]m)?", beside, t)
    t = re.sub(r"\b12(?::00)? (noon|midnight)\b", r"\1", t)
    t = re.sub(r"(?<!at )(?<!by )(?<![:\d])\b(\d{1,2})(:\d\d)?(?= (?:o'?clock\b|%s))" % PART, r"at \1\2", t)
    t = re.sub(r"\b(today|tomorrow|tonight|morning|afternoon|evening|night|%s),? (\d{1,2})$" % WEEKDAY, r"\1 at \2", t)
    # after midnight people still say "tonight": 12, 1, 2 and 3 o'clock belong to the next day
    small = r"(12|1|2|3)(:\d\d)?(?: o'?clock)?(?: am)?"
    day = dt.timedelta(days=1)
    next_day = lambda word: today + day * 2 if word == "tomorrow" else today + day * ((_index(word) - today.weekday()) % 7 or 7) + day
    say = lambda d, h, m: "%s %d at %s%s am" % (d.strftime("%B"), d.day, h, m or "")
    t = re.sub(r"\b(tomorrow|%s) night (?:at )?%s(?![:\d]| ?pm)" % (WEEKDAY, small), lambda m: say(next_day(m.group(1)), m.group(2), m.group(3)), t)
    t = re.sub(r"\b(?:tonight|at night),? (?:at )?%s(?![:\d]| ?pm)" % small, lambda m: "at %s%s am" % (m.group(1), m.group(2) or ""), t)
    return re.sub(r"(?:\bat )?\b%s (?:tonight|at night)\b" % small, lambda m: "at %s%s am" % (m.group(1), m.group(2) or ""), t)


def parse_when(text, now, strict=True):
    """Their words -> (time or None, problem). strict: the text is only about the time, so words that were not understood are a reason to ask."""
    t = " ".join(str(text).strip().split())
    try:
        iso = dt.datetime.fromisoformat(t.replace("Z", "+00:00"))
        if re.match(r"\d{4}-\d\d-\d\dT?.*\d\d:\d\d", t):
            iso = iso.astimezone(now.tzinfo) if iso.tzinfo else iso.replace(tzinfo=now.tzinfo)
            return (iso, "") if iso > now else (None, "past")
    except ValueError:
        pass
    t = plain_dates(t, now.date()).lower().replace("\u2019", "'")
    t = re.sub(r"\b(from now|later|please|sharp|exactly)\b", " ", t).strip(" ,.!?")
    if strict and re.search(r"\byesterday\b|\bago\b|\blast (night|week|month|year|%s)\b(?! (of|in))" % WEEKDAY, t):
        return None, "past"
    t = re.sub(r"\b(half)[- ](an[- ])?hour\b", "30 minutes", t)
    t = re.sub(r"\b(one|1|an) and a half hours?\b|\b(an|one) hour and a half\b", "90 minutes", t)
    t = re.sub(r"\b(%s) and a half (hours?|minutes?|days?|weeks?)\b" % COUNT, lambda m: "%s %s" % (_count(m.group(1)) + .5, m.group(2)), t)
    t = re.sub(r"\b(three )?quarters? of an hour\b", lambda m: "45 minutes" if m.group(1) else "15 minutes", t)
    m = re.match(r"(?:in )?(%s) (minutes?|mins?|hours?) (before|after) (?!\d{1,2}\b(?! ?(?:am|pm|:)))(.+)$" % COUNT, t)
    if m and not re.match(r"(%s)$" % HOUR, m.group(4)):                 # "an hour before midnight"
        at, problem = parse_when(m.group(4), now, strict)
        away = dt.timedelta(minutes=_count(m.group(1)) * (60 if m.group(2)[0] == "h" else 1))
        at = at and (at - away if m.group(3) == "before" else at + away)
        return (None, problem) if not at else (at, "") if at > now else (None, "past")
    t, problem = _dates(t, now.date())
    if problem:
        return None, problem
    t = " ".join(_clock(t, now.date()).split())
    if re.match(r"(\d+(\.\d+)?|an?|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty|forty([- ]five)?|a few|a couple( of)?)[\s-]*(seconds?|secs?|minutes?|mins?|hours?|hrs?|days?|weeks?)\b", t):
        t = "in " + t
    if re.fullmatch(r"\d{1,2}(:\d\d)?", t):
        t = "at " + t
    # "1 hour 20 minutes", "2 minutes and 30 seconds"
    m = re.match(r"in (\d+) ?(hours?|hrs?|minutes?|mins?)(?: and)? (\d+) ?(minutes?|mins?|seconds?|secs?)$", t)
    if m:
        size = lambda u: 3600 if u[0] == "h" else 60 if u[0] == "m" else 1
        return now + dt.timedelta(seconds=int(m.group(1)) * size(m.group(2)) + int(m.group(3)) * size(m.group(4))), ""
    when, left, problem = find_time(t, now)
    if when and strict and MISSED.search(left):
        return None, "unclear"
    if when and when - now > dt.timedelta(days=5 * 366):
        return None, "far"
    return when, "" if when else (problem if problem == "past" else "unclear")
