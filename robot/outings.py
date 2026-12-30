"""outings.py - "what's on this weekend?", "any karaoke on Friday?"

  Outings(settings).find(now, when, what, near)   -> the best picks, for the robot and for the phone page

Two free sources, asked only when somebody wants to know:
  Wicked Boston Events   its connector for AI assistants: bars, clubs, parties, comedy, trivia, markets, festivals. Its rules: name it, link to it, and
                         no copy of its list. So an answer is forgotten after a quarter of an hour, and nothing is written to the disk.
  Boston Shows           the open list of concerts by Solon Gordon. It also knows the age limits.
And one list of our own: content/big_days.json, for days when the whole town is out (First Night: when are the fireworks?), each with its source.
What leaves the house: the dates, the kind of event, the words that were looked for, and for "near me" a point rounded to about a kilometer.
"""
import asyncio
import datetime as dt
import difflib
import json
import math
import re
import string
import time
from pathlib import Path

import mbta
import nearby
import spots
import web
import words
from clock import parse_when

ABOUT = dt.timedelta(minutes=75)                                # two lists seldom name the same minute for one evening
CONNECTOR = "https://mcp.nycfunevents.com/mcp"
SHOWS = "https://bostonshows.org/events.json"
BIG = json.loads((Path(__file__).resolve().parent / "content" / "big_days.json").read_text("utf-8"))
SITES = {"wicked": ("Wicked Boston Events", "https://www.wickedbostonevents.com/"), "shows": ("Boston Shows", "https://bostonshows.org/")}
AREAS = {"boston": "boston", "cambridge": "cambridge", "somerville": "somerville"}
EVE = "New Year's Eve"
MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december")
PARTY_DAYS = (EVE, "Halloween", "Saint Patrick's Day", "Independence Day")          # worth a hint when they are next to the weekend somebody asks about
MIX = [{"category": "clubbing", "limit": 40}, {"category": "music", "limit": 40}, {"category": "comedy", "limit": 12}, {"category": "markets", "limit": 12}, {"category": "food", "limit": 25}, {"query": "festival", "limit": 8}]
KINDS = (                                                       # (how to say it, what people say, what to ask the connector)
    ("parties", r"part(y|ies)\b|\bclubs?\b|clubbing|danc|\bdjs?\b|\braves?\b|\bedm\b|night ?life|going out|disco\b|bar scene|crawl", [{"category": "clubbing", "limit": 50}, {"query": "crawl", "limit": 8}, {"query": "party", "limit": 25}]),
    ("bars", r"\bbars?\b|\bpubs?\b|drink|beers?\b|brewer|cocktail|tavern", [{"category": "clubbing", "limit": 50}, {"category": "food", "limit": 30}, {"query": "crawl", "limit": 8}, {"query": "brewing", "limit": 15}]),
    ("live music", r"music|concert|\bbands?\b|\bgigs?\b|\bshows?\b|singer", [{"category": "music", "limit": 50}]),
    ("comedy", r"comed|stand.?up|improv|funny|laugh", [{"category": "comedy", "limit": 30}]),
    ("trivia nights", r"trivia|quiz", [{"query": "trivia", "limit": 25}]),
    ("karaoke", r"karaoke", [{"query": "karaoke", "limit": 25}]),
    ("open mics", r"open.?mic", [{"query": "open mic", "limit": 25}]),
    ("festivals and markets", r"festiv|\bfests?\b|\bfairs?\b|market|flea|street|parade|procession|first night|ice sculpture|firework|pop.?ups?", [{"category": "markets", "limit": 25}, {"query": "festival", "limit": 20}, {"query": "fest", "limit": 15}, {"query": "first friday", "limit": 5}, {"query": "first night", "limit": 10, "after_hour": 0}, {"query": "pop-up", "limit": 10}]),
    ("game nights", r"board ?games?|game ?nights?|arcade|gaming|pinball", [{"category": "gaming", "limit": 40}]),
    ("food and drink", r"\bfood|brunch|tasting|\bwine|dinner|\beat", [{"category": "food", "limit": 40}]),
    ("art", r"\barts?\b|galler|museum|exhibit", [{"category": "art", "limit": 40}]),
    ("theater", r"theat|musicals?\b|\bplays?\b|burlesque", [{"category": "theater", "limit": 30}]),
    ("movies", r"movie|film|cinema", [{"category": "film", "limit": 30}]),
    ("sports", r"sports?\b|\bmatch(es)?\b", [{"category": "sports", "limit": 30}]),
    ("things outdoors", r"outdoor|\bhik|\bruns?\b|running", [{"category": "outdoors", "limit": 30}]),
    ("things for children", r"\bkids?\b|child|famil(y|ies)|toddler", [{"category": "family", "limit": 40}]),
    ("ways to meet people", r"meet (new )?(people|friends|somebody|someone)|make friends|dating|singles?\b|mixer|social", [{"query": "social", "limit": 20}, {"query": "singles", "limit": 10}, {"query": "mixer", "limit": 10}, {"query": "speed dating", "limit": 10}]),
)
STYLE = re.compile(r"\b(jazz|rock(?! climb)|indie|punk|metal|folk|hip ?hop|rap|latin|salsa|bachata|r ?(?:&|and|n) ?b|blues|country|reggae|soul|funk|techno|house(?! part| of)|trance|emo|goth|k-?pop|afrobeats?|bluegrass|irish|disco|classical|drag|ska)\b", re.IGNORECASE)
SMALL = re.compile(r"\b(a|an|the|any|some|for|in|on|at|to|of|or|and|with|is|are|there|what'?s?|whats|going|happening|things?|stuff|events?|something|anything|fun|cool|good|best|do|we|i|me|my|us|our|can|could|please|find|tonight|today|tomorrow|this|next|coming|weekend|week|night|evening|"
                   r"boston|area|around|near|more|like|type|types|kind|kinds|scene|young|early|twenties|20s?|20'?s|twentys?|year ?olds?|people|college|students?|crowd|age|also|free|cheap|under|below|less|than|dollars?|bucks|plus|ages|mix|nights?|city|town|out|go|live|really|maybe|see|show|which|you|know|u|new|year'?s'?|eve|nye|friday|saturday|sunday|monday|tuesday|wednesday|thursday|january|february|march|april|may|june|july|august|september|october|november|december|not|no|big|other|others|else|have|got|want|about|place|places|spots?|where|when)\b", re.IGNORECASE)
WEIGHT = {"clubbing": 3.0, "music": 2.5, "comedy": 2.5, "markets": 1.7, "food": 1.0, "gaming": 1.0, "experiences": 1.4, "community": .8, "other": .8, "dance": .9, "theater": .9, "sports": .7, "art": .7, "outdoors": .6, "film": .4, "books": .1, "tech": .1, "talks": 0, "services": -4, "family": -5}
CALLED = {"clubbing": "party", "music": "live music", "comedy": "comedy", "markets": "market", "film": "movie", "theater": "theater", "sports": "sports", "art": "art", "gaming": "games", "family": "for children"}
NEAR = {"boston", "cambridge", "somerville", "brookline", "allston", "brighton", "medford", "malden", "everett", "chelsea", "revere", "quincy", "watertown", "newton", "arlington", "winthrop", "milton", "jamaica plain", "dorchester", "roxbury", "south boston", "east boston", "charlestown"}
FUN = re.compile(r"part(y|ies)\b|\bdjs?\b|danc|karaoke|trivia|crawl|festival|\bfest\b|night market|first friday|first night|pop.?up|\brave\b|\bdrag\b|silent disco|throwback|\b(90|80|00|2000)'?s\b|\bemo\b|countdown|masquerade|skat|game night|mixer|block party|firework|singalong|r&b|hip.?hop|latin", re.IGNORECASE)
DULL = re.compile(r"\bkids?\b|famil(y|ies)|toddler|bab(y|ies)\b|child|preschool|story ?time|puppet|senior|youth|\bages? (\d|1[0-7]|3\d|[4-9]\d)\b|\b[3-9]\d ?\+|over (3|4|5|6)0|church|\bmass\b|parish|hymn|\borgan\b|choir|chorus|support group|meditat|workshop|\bclass(es)?\b|lessons?\b|networking|webinar|retire|symphon|philharmon|baroque|chamber|lecture|memory caf|blood drive", re.IGNORECASE)
OFF = re.compile(r"\bclos(ed|es|ing)\b|cancel+ed|private event|postponed|staff appreciation|no (show|trivia|event)", re.IGNORECASE)
KEEP_BIG = {"DJ", "DJS", "NYE", "EDM", "R&B", "BBQ", "VIP", "PBR", "TV", "UK", "USA", "NYC", "LGBTQ", "II", "III", "MGM", "SLC", "MC", "K-POP"}
AGE = re.compile(r"\(?\s*\b(16|18|19|21)\s*(?:\+|plus\b|and (?:over|up)\b)(?:\s*(?:only|event|show|dance party))?\s*\)?", re.IGNORECASE)


# ---------------------------------------------------------------- when
def dates_in(text, today):
    """Every date in a text, in any usual form: 2027-01-02, 1/2, Jan 2nd, January 1-3, the 31st."""
    text, out = words.plain_dates(text, today).lower(), []
    month = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?"

    def add(m, d, y=None):
        try:
            y = int(y) + (2000 if int(y) < 100 else 0) if y else today.year
            date = dt.date(y, int(m), int(d))
            out.append(date if date >= today or y != today.year else dt.date(y + 1, int(m), int(d)))
        except ValueError:
            pass
    for y, m, d in re.findall(r"\b(20\d\d)-(\d\d?)-(\d\d?)\b", text):
        add(m, d, y)
    text = re.sub(r"\b20\d\d-\d\d?-\d\d?\b", " ", text)
    for m, d, y in re.findall(r"\b(\d\d?)/(\d\d?)(?:/(\d{2,4}))?\b", text):
        add(m, d, y)
    number = lambda name: "jan feb mar apr may jun jul aug sep oct nov dec".split().index(name) + 1
    for m, d, e, y in re.findall(r"\b%s ?(\d\d?)(?:st|nd|rd|th)?(?: ?(?:-|\u2013|to|and|through|until) ?(\d\d?)(?:st|nd|rd|th)?\b(?! ?(?:[ap]m|:|/)))?(?:,? ?(20\d\d))?" % month, text):
        add(number(m), d, y)
        if e:
            add(number(m), e, y)
    for d, m in re.findall(r"\b(\d\d?)(?:st|nd|rd|th)? (?:of )?%s\b(?! ?\d)" % month, text):
        add(number(m), d)
    if not out:
        for d in re.findall(r"\b(?:the |on )(\d\d?)(?:st|nd|rd|th)\b", text):
            for ahead in range(3):
                first = (today.replace(day=1) + dt.timedelta(days=32 * ahead)).replace(day=1)
                try:
                    if first.replace(day=int(d)) >= today:
                        out.append(first.replace(day=int(d)))
                        break
                except ValueError:
                    continue
    return sorted(set(out))


def span(said, now, wide=False):
    """'this weekend', 'tonight', "New Year's Eve", 'Friday and Saturday' -> (first day, last day, from this hour on, how to say it). wide: nothing said means the next ten days."""
    low, today, day = " ".join(str(said).lower().replace("\u2019", "'").split()), now.date(), dt.timedelta(days=1)
    late = 22 if re.search(r"\blate\b", low) else 17 if re.search(r"night|evening|after work|\bnye\b|new year'?s eve", low) else 12 if "afternoon" in low else 0
    friday = today + day * ((4 - today.weekday()) % 7)
    name = lambda d: "today" if d == today else "tomorrow, " + d.strftime("%A") if d == today + day else "%s, %s %d" % (d.strftime("%A"), d.strftime("%B"), d.day)
    reach = lambda a, b, hour=0: (a, b, hour, name(a) if a == b else "%s to %s" % (name(a), name(b)))
    hours = re.search(r"\b(?:after|from) (\d\d?)(?: ?pm| ?p\.m\.| o'?clock)?\b(?! ?(?:am|a\.m|/|-|st|nd|rd|th))", low)
    if hours and 0 < int(hours.group(1)) < 24:
        late = int(hours.group(1)) + (12 if int(hours.group(1)) < 12 else 0)
        low = low.replace(hours.group(0), " ").strip()
    exact = [d for d in dates_in(low, today) if (d - today).days < 370]
    if exact and "weekend" in low:                                  # "Thanksgiving weekend", "the weekend of January 9"
        d = exact[0]
        first = d - day * (d.weekday() - 4) if d.weekday() >= 4 else d if d.weekday() == 3 else d + day * (4 - d.weekday())
        return reach(first, first + day * (6 - first.weekday()), late)
    if re.search(r"\bnye\b|new year'?s?'?(?! day)\b", low) and not re.search(r"new year'?s? day", low):
        eve = words.next_holiday(EVE, today)
        return eve, eve, 17 if late == 17 or "eve" in low or "nye" in low else 0, "%s, %s" % (EVE, name(eve)[0].upper() + name(eve)[1:])
    if "weekend" in low or (not low and not wide):
        running = today.weekday() >= 5 and not re.search(r"\b(next|coming|upcoming|following)\b", low) and not (today.weekday() == 6 and now.hour >= 15)
        first, last = (today, today + day * (6 - today.weekday())) if running else (friday, friday + day * 2)
        if re.search(r"\bnext\b", low) and today.weekday() < 5 and not re.search(r"\b(this|coming|upcoming) next\b|coming", low) or "after next" in low:
            first, last = friday + day * 7, friday + day * 9
        return reach(first, last, late)
    if re.search(r"\b(two|2|couple of|few) weeks\b|\bmonth\b", low):
        return reach(today, today + day * 13, late)
    month = re.search(r"\b(?:in |all |of )?(%s)\b(?! ?\d)" % "|".join(MONTHS), low)
    if month and not re.search(r"\d", low):
        number = MONTHS.index(month.group(1)) + 1
        begin = dt.date(today.year + (number < today.month), number, 1)
        end = (begin + day * 32).replace(day=1) - day
        return max(begin, today), end, late, begin.strftime("%B")
    if re.search(r"\bweek\b", low):
        monday = today + day * (7 - today.weekday())
        return reach(monday, monday + day * 6, late) if "next" in low else reach(today, max(today + day * 3, today + day * (6 - today.weekday())), late)
    many = re.search(r"\b(?:next|coming) (\d+|few|couple of) (?:days|nights)|\bcoming (?:days|nights)", low)
    if many:
        return reach(today, today + day * min(13, int(many.group(1)) if (many.group(1) or "").isdigit() else 4), late)
    if re.search(r"\b(tonight|today|now|this (evening|afternoon|morning))\b", low):
        return today, today, late, "tonight" if late else "today"
    if re.search(r"\btomorrow\b", low):
        return reach(today + day, today + day, late)
    names = [n.lower() for n in ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")]
    said_days = [i for i, n in enumerate(names) if re.search(r"\b%s\b" % n, low)]
    if exact:
        return reach(exact[0], exact[-1] if (exact[-1] - exact[0]).days < 32 else exact[0], late)
    if said_days:                                                  # "Friday", "Friday and Saturday", "Friday to Sunday"
        order = sorted(said_days, key=lambda i: low.index(names[i]))
        first = today + day * ((order[0] - today.weekday()) % 7 or 7 * ("next" in low))
        last = first + day * ((order[-1] - order[0]) % 7)
        if (last - first).days > 4:                                # said the other way round: "Saturday or Friday"
            first, last = sorted(today + day * ((i - today.weekday()) % 7) for i in (order[0], order[-1]))
        return reach(first, last, late)
    if re.search(r"\bin \w+ (days?|nights?)\b", low):
        at, _ = parse_when(low, now)
        if at:
            return reach(at.date(), at.date(), late)
    return reach(today, today + day * 9, late) if wide else span("weekend" + (" night" if late else ""), now)


def day_in(said, now):
    """The day somebody names ("Saturday", "New Year's Eve", "January 9"), or None when there is only a time, or nothing."""
    low = str(said).lower().replace("\u2019", "'")
    named = dates_in(low, now.date()) or re.search(r"\b((mon|tues|wednes|thurs|fri|satur|sun)day|tomorrow|nye|new year'?s?)\b", low)
    return span(low, now)[0] if named else None


# ---------------------------------------------------------------- one event, made fit to say
def clean(title, venue=""):
    """'CROWN THE COUNTDOWN @ KINGS SEAPORT | BOSTON NEW YEARS EVE 2027' -> 'Crown the Countdown'"""
    text = "".join(c if ord(c) < 0x2190 or 0xC0 <= ord(c) < 0x250 else " " for c in str(title).replace("\ufe0f", "").replace("\u200d", ""))
    text = re.sub(r"\bw/ ?", "with ", AGE.sub(" ", text))
    text = re.sub(r"^\d{1,2}(:\d\d)? ?[ap]m\b[:\s-]+(?=\S{3})", "", text, flags=re.IGNORECASE)
    text = re.sub(r"^.{2,40}? presents?\b[:\s-]*(?=\S{3})", "", text, flags=re.IGNORECASE)
    if len(venue.strip()) > 3 and text.lower().startswith(venue.strip().lower()):          # a pattern of its own for each venue costs more than all the rest here
        text = re.sub(r"^%s\s*:\s*(?=\S{3})" % re.escape(venue.strip()), "", text, flags=re.IGNORECASE)
    parts = [p.strip(" -:,") for p in re.split(r"\s*\|\s*|\s[\u2013\u2014-]\s|(?<=[a-z])-\s", text) if p.strip(" -:,")]
    if parts:
        text = parts[0] if len(parts[0]) >= 17 or len(parts) == 1 else "%s, %s" % (parts[0], parts[1])
    known = {w for w in re.findall(r"[a-z]{4,}", venue.lower())}
    at = re.search(r"\s*(?:@|\bat\b)\s*(.+)$", text)
    if at and at.start() > 2 and known & set(re.findall(r"[a-z]{4,}", at.group(1).lower())):
        text = text[:at.start()]
    text = re.sub(r"^\$?\d+[-\d+]*\s+", "", text) if re.match(r"\$\d", text) else text
    text = re.sub(r"\s*[-,(]*\s*(mon|tues|wednes|thurs|fri|satur|sun)day,? \w+ \d+(st|nd|rd|th)?\)?$", "", text, flags=re.IGNORECASE)
    letters = [c for c in text if c.isalpha()]
    if len(letters) > 7 and sum(c.isupper() for c in letters) > .7 * len(letters):
        little = {"the", "of", "and", "a", "at", "in", "on", "with", "for", "to"}
        text = " ".join(w if w.strip(",.:!()") in KEEP_BIG else w.lower() if i and w.lower() in little else string.capwords(w) for i, w in enumerate(text.split()))
    text = re.sub(r", Boston$", "", " ".join(text.split()).strip(" -:,.&"))
    bare = [i for i, c in enumerate(text) if c.isalnum()]             # '90sPARTY 90s PARTY' says it twice
    half = len(bare) // 2
    if len(bare) > 7 and len(bare) % 2 == 0 and [text[i].lower() for i in bare[:half]] == [text[i].lower() for i in bare[half:]]:
        text = text[bare[half]:]
    if len(text) <= 64:
        return text
    cut = text[:64].rsplit(" ", 1)[0]
    cut = cut[:cut.rfind(",")] if cut.rfind(",") > 24 else re.sub(r"(\s+(with|and|&|feat\.?|ft\.?|of|the|a|an|in|at|for|to|special|by))+$", "", cut, flags=re.IGNORECASE)
    return cut.strip(" -:,.&(")


def price(text, free=False):
    """'$22.99+' -> ('from $23', 23.0); 'Free' -> ('free', 0.0); nothing -> ('', None)"""
    text = re.sub(r"(\$ ?\d[\d.,]*) ?- ?(?=\d)", r"\1 - $", str(text or "").replace("\u2013", "-").replace("\u2014", "-"))
    if re.search(r"sold.?out", text, re.IGNORECASE):
        return "sold out", None
    found = [float(n.replace(",", "")) for n in re.findall(r"\$ ?(\d[\d,]*(?:\.\d\d)?)", text)]
    if free or re.match(r"\s*(free|no cover)\b", text, re.IGNORECASE) or found and max(found) == 0:
        return "free", 0.0
    if not found:
        return "", None
    more = "from " if re.search(r"\+|from|and up", text, re.IGNORECASE) else ""
    whole = lambda n: "$%d" % math.ceil(n - .01)
    return (whole(found[0]) + " to " + whole(max(found)) if len(found) > 1 and max(found) > found[0] else more + whole(found[0])), found[0]


def spot(near, address, area):
    """The part of town: 'Downtown / Faneuil' -> 'Downtown'; without one, the city at the end of the address."""
    text = str(near or "").split("/")[0].strip()
    if not text:
        ends = [p.strip() for p in re.sub(r"\b(MA|Massachusetts|USA|United States)\b|\d{5}", " ", str(address or "")).split(",") if p.strip()]
        text = ends[-1] if len(ends) > 1 and not re.search(r"\d", ends[-1]) else str(area or "").replace("_", " ").title()
    return text


def house(venue):
    """'Club Cafe (Moonshine Room)' -> 'Club Cafe'"""
    text = re.sub(r"\([^)]*\)?|,\s*Boston$|\s+[\u2013\u2014-]\s+.*$|(?<=\w\s)(\w+)\s+Boston$", lambda m: " " + (m.group(1) or ""), str(venue or ""))
    text = " ".join(text.split()).strip(" ,-")
    return "" if len(text) > 48 or re.search(r"\b(please|read|tba|tbd|secret|check|announced|register|online|virtual|premier venues|various|multiple|locations?)\b", text, re.IGNORECASE) else text


def row(kind, title, venue, start, near, cost, free, link, source, ages="", address="", at=None, weekly=False, style=""):
    said, low = price(cost, free)
    found = AGE.search(str(title))
    return {"title": clean(title, str(venue)), "venue": house(venue), "start": start, "spot": near, "price": said, "low": low, "ages": (found.group(1) + "+") if found else ages if ages in ("18+", "21+", "16+") else "all ages" if ages else "",
            "kind": kind, "link": link if re.match(r"https://[\w.-]+/", str(link)) else "", "source": source, "address": address, "at": at, "weekly": weekly, "style": style, "raw": str(title), "hit": False,
            "far": bool(address) and not NEAR & {p.strip().lower() for p in re.sub(r"\b(MA|Massachusetts|USA|United States)\b|\d{5}", " ", address).split(",")} and near.lower() not in NEAR}


def told_by(r):
    """The words that tell an event from others -> (of its place, of its title). The row remembers them: it is compared with hundreds."""
    if "words" not in r:
        r["words"] = [set(re.findall(r"[a-z0-9]{3,}", r[k].lower().replace("'", "").replace("\u2019", ""))) - {"the", "cafe", "club", "bar", "lounge", "boston", "and", "music", "hall"} for k in ("venue", "title")]
    return r["words"]


def same(a, b):
    """Two listings of one event: the same place, about the same time, and a word in common."""
    if not -ABOUT <= a["start"] - b["start"] <= ABOUT:
        return False
    (here, one), (there, two) = told_by(a), told_by(b)
    if not here & there:
        return False
    return any(len(w) > 3 for w in one & two) or difflib.SequenceMatcher(None, a["title"].lower(), b["title"].lower()).ratio() > .55


# ---------------------------------------------------------------- the two sources
async def ask(tool, **given):
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool, "arguments": dict(given, city="boston")}}
    raw = (await web.get(CONNECTOR, keep=900, seconds=7, body=body, old_ok=False)).decode("utf-8", "replace")
    try:
        if not raw.lstrip().startswith("{"):                       # the same answer as a stream of events
            raw = "".join(l[5:] for l in raw.splitlines() if l.startswith("data:"))
        result = json.loads(raw)["result"]
        data = result.get("structuredContent") or json.loads(result["content"][0]["text"])
        if result.get("isError") or not isinstance(data, dict):
            raise ValueError
        return data
    except (ValueError, KeyError, IndexError, TypeError):
        raise web.Trouble("The event list sent something I can't read.") from None


async def wicked(first, last, questions, extra, center=None):
    """-> ([rows, the best first], {kind: how many there are}). center: a place name or a point; then only what is around it."""
    dates = {"start_date": first.isoformat(), "end_date": last.isoformat()}
    tool = "events_near" if center else "search_events"
    answers = await asyncio.gather(*(ask(tool, **{**dates, **extra, **(center or {}), **{k: v for k, v in q.items() if k != "hit"}}) for q in questions), return_exceptions=True)
    good = [a for a in answers if isinstance(a, dict)]
    if not good:
        raise next((a for a in answers if isinstance(a, web.Trouble)), web.Trouble("I can't reach the event list right now."))
    rows, seen, many, middle = [], set(), {}, None
    for q, a in zip(questions, answers):
        if not isinstance(a, dict):
            continue
        many[q.get("category") or q.get("query")] = a.get("total") or 0
        middle = middle or a.get("center")
        for rank, e in enumerate(a.get("events") or []):
            try:
                start = dt.datetime.fromisoformat(e["start"])
                if e["id"] in seen or start.tzinfo is None:
                    for r in rows:
                        r["hit"] = r["hit"] or r["id"] == e["id"] and bool(q.get("hit"))
                    continue
                seen.add(e["id"])
                rows.append(dict(row(e.get("category") or "", e["title"], e.get("venue"), start, spot(e.get("neighborhood"), e.get("address"), e.get("area")), e.get("price"), e.get("free"), e.get("url"), "wicked", address=e.get("address") or ""),
                                 rank=rank, miles=e.get("distance_miles"), id=e["id"], hit=bool(q.get("hit"))))
            except (KeyError, TypeError, ValueError):
                continue
    return rows, many, middle


_book = [b"", {}]                                                  # the list of concerts as it came, and read


async def book():
    """All of them. The list is renewed once a day, so half a day old is new enough. It has 900 kB, and reading that takes 15 ms: once for each copy is enough."""
    raw = await web.get(SHOWS, keep=43200, seconds=9)
    if raw is not _book[0]:
        try:
            _book[:] = raw, json.loads(raw)
        except ValueError:
            raise web.Trouble("The list of concerts sent something I can't read.") from None
    return _book[1]


async def shows(first, last, zone):
    """The concerts of those days."""
    data = await book()
    venues, begin, end, out = data.get("venues") or {}, first.isoformat(), last.isoformat(), []
    for e in data.get("events") or []:
        try:
            if not begin <= e["start"][:10] <= end:
                continue
            if "row" not in e:                                     # made fit to say once, not at every question
                v = venues.get(e["venue"]) or {}
                e["row"] = dict(row("music", e["title"], e["venue"], dt.datetime.fromisoformat(e["start"]).replace(tzinfo=zone), spot(v.get("neighborhood"), "", e.get("city")), e.get("price"), False, e.get("link"), "shows",
                                    e.get("ages") or "", v.get("address") or "", (v["lat"], v["lng"]) if v.get("lat") else None, bool(e.get("recurring")), e.get("genre") or ""), rank=20, miles=None, id=None)
            out.append(dict(e["row"]))
        except (KeyError, TypeError, ValueError):
            continue
    return out


# ---------------------------------------------------------------- which ones to tell
def worth(r, asked):
    """How much somebody in their twenties who wants to go out would like it. asked: they asked for this kind, so it only has to be a good one ("no movies", "children": but watch that)."""
    text, hour = r["raw"] + " " + r["venue"], r["start"].hour
    small = r["kind"] in ("family", "services", "talks") or r["kind"] == "film" and asked == "no movies"
    score = (2.5 if asked and not small or asked == "children" else WEIGHT.get(r["kind"], .5)) - min(r["rank"], 45) * .035 + 2.5 * r["hit"] - 1.6 * r["far"]
    score += 1.2 * bool(FUN.search(text)) - (0 if asked == "children" else 4) * bool(DULL.search(text)) + (.6 if hour >= 19 or hour < 3 else 0 if hour >= 16 or r["kind"] == "markets" or "first night" in text.lower() else -.8 if hour >= 12 else -3 if r["kind"] in ("music", "clubbing", "comedy") else -1.5)
    if (r["start"].month, r["start"].day) == (12, 31):
        score += .8 * bool(re.search(r"new year|\bnye\b", text, re.IGNORECASE)) + 3.5 * bool(re.match(r"first night boston", r["raw"], re.IGNORECASE))
    score += (.5 if r["price"] == "free" else .3 if r["price"] else 0) + .2 * bool(r["ages"]) - .9 * r["weekly"] - (2.5 if r["style"] == "classical" else .5 if r["style"] == "jazz" else 0) * (not asked)
    score -= 2 if (r["low"] or 0) > 120 else 1 if (r["low"] or 0) > 60 else 0
    loud = sum(ord(c) > 0x2190 for c in r["raw"])
    return score - (1.5 if loud > 3 or re.search(r"early bird|cheapest|% off", r["raw"], re.IGNORECASE) else 0) - 1.5 * (not r["venue"]) - .4 * (not r["spot"])


def choose(rows, mixed):
    """The best first, but not twice the same place, and at first a bit of every kind and every day."""
    left, out = sorted(rows, key=lambda r: -r["score"]), []
    days = len({r["start"].date() for r in rows})
    while left:
        part = out[len(out) // 5 * 5:]                             # five are told at a time
        fits = lambda r: (r["venue"] not in {x["venue"] for x in part} and (not mixed or sum(x["kind"] == r["kind"] for x in part) < 2)
                          and (days < 2 or sum(x["start"].date() == r["start"].date() for x in part) < (3 if days == 2 else 2)))
        pick = next((r for r in left if fits(r)), None) or next((r for r in left if r["venue"] not in {x["venue"] for x in part}), None) or left[0]
        left.remove(pick)
        out.append(pick)
    return out


def tell(r, days=0, kinds=True):
    """'Sat 9 PM, Kabir Sen, live music at Lizard Lounge, Porter Square, $15, 21+'"""
    at = r["start"].strftime("%I:%M %p").lstrip("0").replace(":00", "")
    kind = CALLED.get(r["kind"], "") if kinds else ""
    kind = "" if kind and kind.split()[-1] in r["title"].lower() else kind
    return "%s%s, %s%s%s" % ("" if not days else r["start"].strftime("%a ") if days < 7 else r["start"].strftime("%a %b ") + "%d " % r["start"].day, at, r["title"], (", %s" % kind if kind else "") + (" at %s" % r["venue"] if r["venue"] and r["venue"].lower() not in r["title"].lower() else ""),
                             "".join(", " + p for p in (r["spot"] if r["spot"].lower() not in r["venue"].lower() else "", r["price"], r["ages"] if r["ages"] != "all ages" else "all ages welcome") if p))


def stop(at):
    """The T stop next to a point -> (its name, minutes on foot), or None."""
    near = mbta.nearest(at) if at else None
    return (mbta.say(near[0]), nearby.walk(near[1])) if near else None


class Outings:
    def __init__(self, settings, spots=None):
        self.spots = spots                                         # the must-try restaurant, it belongs to every weekend
        self.settings, self.last = settings, None                  # the last answer, for "more", "tell me about the second one" and the phone page

    async def wish(self, now, when, what, near, name=False):
        """What they said -> a plan: which days, which questions, which limits."""
        old = self.last if self.last and time.monotonic() - self.last["asked"] < 2700 else None
        said = " ".join(what.lower().replace("\u2019", "'").split())
        if not when.strip():                                       # the day may stand among the other words
            day = re.search(r"\b((this|next|coming) )*(tonight|today|tomorrow|weekend|(mon|tues|wednes|thurs|fri|satur|sun)day|new year'?s'? eve|nye|halloween)( night| evening)?\b", said)
            when = day.group(0) if day else ""
        try:                                                       # "what's at House of Blues?" is about a place, not about house or blues
            halls = [re.sub(r"^the ", "", v.lower()) for v in (await book()).get("venues") or {}]
        except web.Trouble:
            halls = []
        heard = said + " | " + near.lower()
        hall = max((v for v in halls if len(v) > 4 and v in heard and re.search(r"\b%s\b" % re.escape(v), heard)), key=len, default="")
        if hall:
            said, near = "", ""
        elif name:
            hall, said = " ".join(re.sub(r"[^\w&' -]", " ", re.sub(r"\b(the|a|an|one|event|show|at|in|on|of|please)\b", " ", said)).split()), ""
        style, kinds = STYLE.search(said), [k for k in KINDS if re.search(k[1], said)]
        if re.search(r"bar scene|young|twent|20'?s|night ?life|going out", said):
            kinds += [k for k in KINDS if k[0] == "live music" and k not in kinds]
        rest = hall or " ".join(w for w in re.sub(r"[^\w&' -]", " ", SMALL.sub(" ", STYLE.sub(" ", re.sub(r"\$? ?\b\d+\b\+?", " ", said)))).split() if not any(re.search(k[1], w) for k in KINDS)).strip(" -'")
        rest = rest if hall or not kinds and not style else ""
        if old and not when and not rest:
            first, last, hour, label = old["first"], old["last"], old["hour"], old["label"]
        elif rest and not when:                                    # "when does ... play here?": as far as the lists go
            first, last, hour, label = now.date(), now.date() + dt.timedelta(days=90), 0, "the next three months"
        else:
            first, last, hour, label = span(when, now, bool(kinds or style) and not when)
        if last < now.date():
            raise web.Trouble("That day is over.")
        if (first - now.date()).days > 120:
            raise web.Trouble("That is too far away. I know about two weeks of parties and about four months of concerts.")
        extra, cheap = {}, re.search(r"(?:under|below|less than|max(?:imum)?|up to|at most) ?\$? ?(\d+)", said)
        if re.search(r"\bfree\b|no cover|without paying", said):
            extra["free_only"] = True
        elif cheap or "cheap" in said:
            extra["max_price"] = int(cheap.group(1)) if cheap else 20
        if hour:
            extra["after_hour"] = hour
        questions = [q for k in kinds for q in k[2]]
        if style or rest:
            questions = [{"query": style.group(1).lower() if style else rest, "limit": 40, "hit": True}] + questions
        questions = questions or MIX + ([{"query": "first night", "limit": 10, "after_hour": 0}] if first <= words.next_holiday(EVE, now.date()) <= last else [])
        place, center = near.strip(), None
        if re.fullmatch(r"\s*(in |the |greater )*(boston|cambridge|somerville)( area)?\s*", near.lower()):
            place = extra["area"] = re.search(r"boston|cambridge|somerville", near.lower()).group(0)
        elif place:
            place, center = await self._center(near)
        return {"first": max(first, now.date()), "last": last, "hour": hour, "label": label, "kinds": kinds, "names": [k[0] for k in kinds], "style": style.group(1).lower() if style else "", "rest": rest, "extra": extra, "center": center, "place": place,
                "questions": list({json.dumps({x: v for x, v in q.items() if x != "limit"}, sort_keys=True): q for q in questions}.values()),
                "young": bool(re.search(r"under 21|not (yet |even )?21|\b(18|19|20)( ?\+| plus| and (over|up)| years?\b)|all ages|i'?m (18|19|20)\b", said + " " + when.lower()))}

    async def find(self, now, when="", what="", near="", name=False, quiet=False):
        """Look for events. The answer is kept as self.last. name: what is the name of one event, not a kind. quiet: nobody asked, it is only for a screen."""
        f = await self.wish(now, when, what, near, name)
        first, last, extra, style, rest, center = f["first"], f["last"], f["extra"], f["style"], f["rest"], f["center"]
        music = not f["kinds"] or style or {"live music", "parties", "bars"} & set(f["names"])
        asked = "children" if "things for children" in f["names"] else "no movies" if f["kinds"] and "movies" not in f["names"] else bool(f["kinds"] or style or rest)
        wide = not asked and not center and not extra.get("max_price") and not extra.get("free_only") and first < last
        got, concerts, party = await asyncio.gather(wicked(first, min(last, first + dt.timedelta(days=13)), f["questions"], extra, center), shows(first, last, now.tzinfo) if music else asyncio.sleep(0, []),
                                                    self._party_day(now, first, last) if wide else asyncio.sleep(0, ("", [])), return_exceptions=True)
        for x in (got, concerts, party):
            if isinstance(x, BaseException) and not isinstance(x, web.Trouble):
                raise x
        if isinstance(got, web.Trouble) and (isinstance(concerts, web.Trouble) or not music):
            raise got
        rows, many, middle = ([], {}, None) if isinstance(got, web.Trouble) else got
        concerts = [] if isinstance(concerts, web.Trouble) else concerts

        def wanted(c):
            text = (c["raw"] + " " + c["venue"]).lower()
            c["hit"] = bool(style and (c["style"] == style or re.search(r"\b%s" % re.escape(style), text)) or rest and all(w in text for w in rest.split()))
            return ((c["hit"] or not style and not rest) and (not f["hour"] or c["start"].hour >= f["hour"] or c["start"].hour < 3) and (not extra.get("free_only") or c["price"] == "free")
                    and (not extra.get("max_price") or c["low"] is not None and c["low"] <= extra["max_price"]) and ("area" not in extra or extra["area"] in c["address"].lower()))
        for c in concerts:
            twin = next((r for r in rows if same(r, c)), None)
            if twin:                                               # the same evening in both lists: take the age limit and the point on the map
                twin.update(ages=twin["ages"] or c["ages"], price="sold out" if c["price"] == "sold out" else twin["price"] or c["price"], at=c["at"], weekly=c["weekly"], style=c["style"], address=twin["address"] or c["address"],
                            spot=c["spot"] if twin["spot"].lower() in AREAS and c["spot"] else twin["spot"])
            elif wanted(c):
                if middle and c["at"]:
                    c["miles"] = round(nearby.meters((middle["lat"], middle["lng"]), c["at"]) / 1609.3, 1)
                if not center or c["miles"] is not None and c["miles"] <= center["radius_miles"]:
                    rows.append(c)
        begin, eve = now - dt.timedelta(minutes=45), re.compile(r"\bnye\b|new year'?s eve", re.IGNORECASE)
        rows = [r for r in rows if r["start"] > begin and r["title"] and (r["price"] != "sold out" or rest) and not OFF.search(r["raw"]) and not (f["young"] and r["ages"] == "21+")
                and not (eve.search(r["raw"]) and (r["start"].month, r["start"].day) not in ((12, 31), (12, 30)))]
        if style and not f["kinds"]:
            rows = [r for r in rows if r["hit"]]
        f["big"] = next((b for b in BIG if not center and "area" not in extra and not style and first <= dt.date.fromisoformat(b["day"]) <= last
                         and (not asked or re.search(b["say"], what.lower()) or "festivals and markets" in f["names"] and not rest)), None)
        if f["big"] and first < last:                              # more than one day: say which one it is
            day, (title, rest_) = dt.date.fromisoformat(f["big"]["day"]), f["big"]["text"].split(" is ", 1)
            f["big"] = dict(f["big"], text="%s on %s, %s %d, is %s" % (title, day.strftime("%A"), day.strftime("%B"), day.day, rest_))
        for r in rows:                                             # what the note about the big day tells need not come twice
            r["score"] = worth(r, asked) - (.8 * (r["miles"] or 0) if center else 0) - (3 if f["big"] and re.search(f["big"]["say"], r["raw"].lower()) else 0)
        if not rest:
            rows = [r for r in rows if r["score"] > (0 if asked else 1.2)] or [r for r in rows if r["score"] > -1.5]
        rows = choose(rows, mixed=not style and not rest and len(f["kinds"]) != 1)
        f.update(rows=rows, told=0, asked=time.monotonic(), at=time.time(), many=many, sources=list(dict.fromkeys(r["source"] for r in rows[:15])) or ["wicked"], hint=party[0], also=party[1])
        if not quiet and (rows or f["big"] or not self.last):      # "more" and "the second one" still mean the last list that had something in it
            self.last = f
        return f

    async def _center(self, near):
        """'near me' becomes a rounded point; a place that the event list knows by its name stays a name. -> (how to say it, what to ask)"""
        if not re.search(r"\b(me|us|here|home|nearby|close|our|my)\b", near.lower()):
            name = re.sub(r"^\s*(near|around|in|by|at|close to)\s+", "", near.strip(), flags=re.IGNORECASE)[:60]
            return name, {"near": name, "radius_miles": 1.5}
        point, called = await nearby.center(self.settings, "")
        return called, {"lat": round(point[0], 2), "lng": round(point[1], 2), "radius_miles": 1.5}

    async def _party_day(self, now, first, last):
        """The weekend starts on Friday, but New Year's Eve is on Thursday: say so, with an example."""
        for name in PARTY_DAYS:
            day = words.next_holiday(name, now.date())
            if 0 < (first - day).days <= 3 or 0 < (day - last).days <= 2:
                try:
                    rows, many, _ = await wicked(day, day, [{"category": "clubbing", "limit": 40}], {"after_hour": 17})
                except web.Trouble:
                    break
                rows = [dict(r, score=worth(r, False)) for r in rows if r["title"] and not OFF.search(r["raw"]) and r["start"] > now]
                if rows:
                    r = choose(rows, False)[0]
                    big = next((", and " + b["short"] for b in BIG if b["day"] == day.isoformat()), "")
                    return "And %s is %s: %d parties, such as %s at %s%s%s." % (name, day.strftime("%A"), many.get("clubbing", len(rows)), r["title"], r["venue"], ", " + r["price"] if r["price"] else "", big), [r]
        return "", []

    # ------------------------------------------------------------ what the robot gets
    def lead(self, f):
        """'parties and bars in Cambridge, Friday, January 1'"""
        free = f["extra"].get("free_only")
        what = (f["style"] or f["rest"]) + (" " + f["names"][0] if f["style"] and f["names"] else "") or " and ".join(dict.fromkeys(f["names"][:2])) or ("things" if free else "a mix")
        return "%s%s%s, %s" % ("free " if free else "", what, " " + ("in " + f["place"].title() if "area" in f["extra"] else "near " + f["place"]) if f["place"] else "", f["label"])

    async def answer(self, now, when="", what="", near=""):
        """The whole power, for the robot."""
        low = re.sub(r"^(the )?((first|second|third|fourth|fifth|last)( one)?|number (one|two|three|four|five|\d))[ .?!]*$", r"details: \g<0>", what.lower().strip()) if self.last else what.lower().strip()
        more = re.fullmatch(r"(some |any |a few |show |tell )?(more|others?|else|next|(some|any)thing else|different( ones)?|what else|more (of )?(them|these|those|events?|ideas|options))[ .?!]*", low) and not when and self.last
        if self.spots and (spots.ASKED.search(low) or (p := self.spots.now(now)) and p["name"].lower() in low):
            return await self.spots.answer(now, low)
        about = re.match(r"\s*(?:the )?(?:details?|info(?:rmation)?|tell (?:me|them|us) (?:more )?about|more about|about|address|where is|directions?)\b[\s:,]*(?:(?:of|for|on|about|to)\b)?\s*(.*)$", low)
        if about:
            text = await self.details(about.group(1))
            if not text and about.group(1):                        # not one of the last list: look for it by its name
                f = await self.find(now, when, about.group(1), near, name=True)
                text = await self.details(about.group(1)) if f["rows"] else "You found nothing called %s. Say that, and ask for the name or the place again." % about.group(1)[:60]
            return text or "You are not sure which one they mean. Ask for the name or the place."
        if more and self.last["told"] >= len(self.last["rows"]):
            return "That was all you found for %s. Say so, and ask if they want another day or another kind." % self.last["label"]
        f = self.last if more else await self.find(now, when, what, near)
        eat = ""
        if self.spots and not more and not f["names"] and not f["rest"] and not f["style"] and any(f["first"] <= d <= f["last"] for d in spots.weekend(now)):
            eat = " " + self.spots.short(now) if await self.spots.fresh(now) else ""
        big = f["big"]["text"] + ". " if f["big"] and not more else ""
        if not f["rows"] and big:
            return "%s: %sTell them that. The link is on their phone page. Then ask if they want parties or live music that day too." % (self.lead(f)[0].upper() + self.lead(f)[1:], big)
        if not f["rows"]:
            return "You found nothing: %s. Say that. The lists cover Boston, Cambridge, Somerville and the towns around them. Then offer to look for something else: parties, live music, comedy, trivia, a festival, or another day." % self.lead(f)
        days, best = (f["last"] - f["first"]).days, f["rows"][f["told"]:f["told"] + 5]
        best = [r for i, r in enumerate(best) if i < 3 or r["score"] > best[0]["score"] - 3]
        none = "Nothing says that it is %s, so tell them that. Instead: " % f["style"] if f["style"] and not any(r["hit"] for r in best) else ""
        end = eat + " Tell them %s: %s, place, price.%s%s Source: %s. The links are on their phone page. Then ask: more, details, or another kind?" % (
            "about %s first, then the best two" % re.split(r" is | on ", f["big"]["text"])[0] if big else "the best two or three", "day" if days else "time", "" if all(r["ages"] or r["kind"] not in ("clubbing", "music", "food") for r in best) else " No age here means not listed, clubs are mostly 21+.", " " + f["hint"] if f["hint"] and not more else "", " and ".join(SITES[s][0] for s in f["sources"]))
        while True:                                                # the best ones stay when there is no room for five
            text = "%s%s, %s. %s%s" % (none, "More" if more else "Real events", self.lead(dict(f, style="") if none else f), big, " ".join("%d) %s." % (i + 1, tell(r, days)) for i, r in enumerate(sorted(best, key=lambda r: r["start"])))) + end
            if len(text.encode()) <= 915 or len(best) < 3:
                break
            best = best[:-1]
        f["told"], f["shown"], f["at"] = f["told"] + len(best), sorted(best, key=lambda r: r["start"]), time.time()
        return text

    async def details(self, said):
        """One event of the last answer: where exactly, which T stop, how much, what age. '' when none of them is meant."""
        f = self.last
        if not f or not f["rows"]:
            return ""
        bare = lambda t: set(re.findall(r"[a-z0-9]{3,}", t.lower().replace("'", "").replace("\u2019", ""))) - {"the", "one", "party", "show", "event", "and", "about", "that", "please", "more"}
        said = re.sub(r"\b(first|second|third|fourth|fifth|last) one\b", r"\1", said)
        shown, asked, all_ = f.get("shown") or f["rows"][:5], bare(said), f["rows"] + f["also"]
        number = next((i for i, w in enumerate((r"\b(first|one|1)\b", r"\b(second|two|2)\b", r"\b(third|three|3)\b", r"\b(fourth|four|4)\b", r"\b(fifth|five|5)\b")) if re.search(w, said)), None)
        best = max(all_, key=lambda r: (len(asked & bare(r["title"] + " " + r["venue"])), r in shown, r["score"]))
        if asked & bare(best["title"] + " " + best["venue"]):
            r = best
        elif number is not None or re.search(r"\blast\b", said) or len(shown) == 1 and not asked - {"this", "it", "them", "there"}:
            r = shown[min(len(shown) - 1, 0 if number is None and len(shown) == 1 else 4 if number is None else number)]
        else:
            return ""
        try:
            way = await self._stop(r)
        except web.Trouble:
            way = ""
        when = "%s, %s %d at %s" % (r["start"].strftime("%A"), r["start"].strftime("%B"), r["start"].day, r["start"].strftime("%I:%M %p").lstrip("0").replace(":00", ""))
        return "%s: %s%s%s. %s%s%sTell them. The link is on their phone page. Then offer one of these: a reminder, the train there, or the last train home." % (
            r["title"], when, ", " + r["venue"] if r["venue"] else "", ", " + re.sub(r",? MA\b.*$", "", r["address"]) if r["address"] else "",
            "Price: %s. " % r["price"] if r["price"] else "The price is not listed. ", "Age: %s. " % r["ages"] if r["ages"] else "No age limit is listed, so they should check that. ", way)

    async def stop_of(self, r):
        """The T stop next to an event -> (its name, minutes on foot), or None."""
        at = r["at"]
        if not at and r["address"]:
            found = await web.get_json("https://nominatim.openstreetmap.org/search", {"q": re.sub(r"\s*\([^)]*\)", "", r["address"]) + ", Massachusetts", "format": "json", "limit": 1}, keep=86400 * 30, seconds=4)
            at = (float(found[0]["lat"]), float(found[0]["lon"])) if found else None
        return stop(at)

    async def _stop(self, r):
        found = await self.stop_of(r)
        return "Nearest T stop: %s, %d minute walk. " % found if found else ""

    async def brief(self, now, when="", what=""):
        """The same as plain speech, for the laptop's own voice when the robot can't be woken."""
        f = await self.find(now, when, what)
        told = [f["big"]["text"]] if f["big"] else []
        told += [tell(r, (f["last"] - f["first"]).days) for r in sorted(f["rows"][:2 if told else 3], key=lambda r: r["start"])]
        return "%s: %s." % (self.lead(f)[0].upper() + self.lead(f)[1:], ". ".join(told)) if told else ""

    def note(self):
        """The picks as a message for the phone, with links."""
        rows = (self.last.get("shown") or sorted(self.last["rows"][:5], key=lambda r: r["start"])) if self.last else []
        big = [self.last["big"]["text"] + "\n" + self.last["big"]["from"][0]] if self.last and self.last["big"] else []
        return "\n\n".join(big + ["%s\n%s" % (tell(r, 9), r["link"]) for r in rows]) + "\n\nFrom " + " and ".join(SITES[s][0] for s in self.last["sources"])

    def posters(self, f, now, most=9):
        """The best ones in order of time, for Boop's own screen. When the whole town is out on a day next to it, that comes first."""
        rows = [dict(r, big=False) for r in f["rows"][:most] + f["also"]]
        for b in BIG:
            day, p = dt.date.fromisoformat(b["day"]), b.get("poster")
            if p and not f["names"] and not f["rest"] and -3 <= (day - f["first"]).days <= (f["last"] - f["first"]).days + 1:
                start = dt.datetime.combine(day, dt.time.fromisoformat(p["time"]), now.tzinfo)
                if start > now - dt.timedelta(hours=p.get("hours", 3)):
                    rows = [r for r in rows if r["start"].date() != day or not re.search(b["say"], r["raw"].lower())]
                    rows.append({"title": p["title"], "venue": p["place"], "spot": "", "address": p.get("address", ""), "price": p["price"], "ages": p["ages"], "kind": p["kind"], "link": b["from"][0], "start": start, "at": None, "way": p["way"], "raw": p["title"], "big": True})
        return sorted(rows, key=lambda r: r["start"])

    def page(self):
        """The same picks for the phone page, with links."""
        f = self.last
        if not f:
            return None
        rows = sorted(f["rows"][:max(15, f["told"])][-20:], key=lambda r: r["start"])
        return {"title": self.lead(f), "rows": [{"title": r["title"], "at": r["start"].timestamp(), "place": ", ".join(p for p in (r["venue"], r["spot"] if r["spot"].lower() not in r["venue"].lower() else "") if p),
                                                 "price": r["price"], "ages": r["ages"], "kind": CALLED.get(r["kind"], ""), "link": r["link"], "told": r in f.get("shown", [])} for r in rows],
                "asked": f["at"], "big": {"say": f["big"]["text"] + ".", "link": f["big"]["from"][0]} if f["big"] else None,
                "from": [{"name": SITES[s][0], "link": SITES[s][1]} for s in f["sources"]]}
