"""agenda.py - your calendar, read only.

    robot calendar          connect a calendar (asks for its private link with a hidden prompt)
    robot calendar off      forget all links

Google, Apple and Outlook give every calendar a private link. The link is a key: whoever has it can read the calendar. It stands in
~/homelab/secrets/calendars.txt (one a line, only you can read it) and is never shown, logged or spoken. The Mac reads the calendar
straight from there every ten minutes; nothing is ever written into it.
"""
import asyncio
import datetime as dt
import difflib
import logging
import os
import re
import sys
import time
import urllib.request
from pathlib import Path

import web

log = logging.getLogger("agenda")
FILE = Path("~/homelab/secrets/calendars.txt").expanduser()
EVERY, BACK, AHEAD = 600, 1, 120                                 # seconds between two looks; days to know
NOT_YET = "No calendar is connected yet. Tell them: on the laptop, open the Terminal and type: robot calendar. It explains the rest."


def clean_link(text):
    """The link as we can open it, or None."""
    text = "".join(str(text).split()).strip("<>\"'")
    text = re.sub(r"^webcals?://", "https://", text, flags=re.IGNORECASE)
    return text if re.match(r"https://[\w.-]+\.\w+/\S+$", text) else None


def _fetch(link):
    with urllib.request.urlopen(urllib.request.Request(link, headers={"User-Agent": web.AGENT}), timeout=20) as answer:
        return answer.read(40_000_000).decode("utf-8", "replace")


def slim(text, today):
    """Leave out single dates that are long over: a calendar of ten years would take half a minute to read."""
    first, *blocks = re.split(r"(?=^BEGIN:VEVENT\s*$)", text, flags=re.MULTILINE)
    limit = (today - dt.timedelta(days=BACK + 1)).strftime("%Y%m%d")
    keep = []
    for n, b in enumerate(blocks):
        end, _, tail = b.partition("END:VEVENT")
        last = re.search(r"^DTEND[^:\n]*:(\d{8})", end, re.MULTILINE) or re.search(r"^DTSTART[^:\n]*:(\d{8})", end, re.MULTILINE)
        until = re.search(r"^RRULE:.*UNTIL=(\d{8})", end, re.MULTILINE)
        again = re.search(r"^(RRULE|RDATE|RECURRENCE-ID)", end, re.MULTILINE)
        old = until.group(1) < limit if until else not again and last and last.group(1) < limit and "DURATION" not in end
        keep.append(tail.lstrip("\r\n") if old else b)
    return first + "".join(keep)


def read(text, now):
    """An iCal text -> [(begin, end, all day, title, place)] in local time, sorted."""
    import icalendar
    import recurring_ical_events
    book = icalendar.Calendar.from_ical(slim(text, now.date()))
    out = []
    for e in recurring_ical_events.of(book, skip_bad_series=True).between(now - dt.timedelta(days=BACK), now + dt.timedelta(days=AHEAD)):
        if str(e.get("STATUS", "")).upper() == "CANCELLED" or not e.get("DTSTART"):
            continue
        begin = e["DTSTART"].dt
        end = e["DTEND"].dt if e.get("DTEND") else begin + e["DURATION"].dt if e.get("DURATION") else begin
        whole = not isinstance(begin, dt.datetime)
        if whole:
            begin = dt.datetime(begin.year, begin.month, begin.day, tzinfo=now.tzinfo)
            end = dt.datetime(end.year, end.month, end.day, tzinfo=now.tzinfo) if end > begin.date() else begin + dt.timedelta(days=1)
        else:
            begin, end = (t.astimezone(now.tzinfo) if t.tzinfo else t.replace(tzinfo=now.tzinfo) for t in (begin, end if isinstance(end, dt.datetime) else begin))
        title = re.sub(r"https?://\S+", "", " ".join(str(e.get("SUMMARY") or "something without a name").split())).strip()[:70]
        place = " ".join(str(e.get("LOCATION") or "").split())
        place = "online" if re.search(r"https?://|zoom|google meet|teams", place, re.IGNORECASE) else place.split(",")[0][:45]
        out.append((begin, end, whole, title or "something", place))
    return sorted(set(out), key=lambda e: (e[0], not e[2], e[3]))


def clock(t):
    return t.strftime("%I:%M %p").lstrip("0").replace(":00", "")


class Agenda:
    def __init__(self, store, file=FILE):
        self.store, self.file, self.events, self.at, self.problem = store, Path(file), [], 0.0, ""

    def links(self):
        try:
            return [l.strip() for l in self.file.read_text().splitlines() if l.strip() and not l.startswith("#")]
        except OSError:
            return []

    @property
    def ready(self):
        return bool(self.links())

    async def refresh(self):
        """Read every calendar again. What cannot be read keeps its old dates."""
        found, now = [], self.store.now()

        def job(link):
            return read(_fetch(link), now)
        results = await asyncio.gather(*(asyncio.to_thread(job, l) for l in self.links()), return_exceptions=True)
        bad = [type(r).__name__ for r in results if isinstance(r, BaseException)]
        for r in results:
            if isinstance(r, list):
                found += r
        self.problem = ", ".join(bad)
        if bad:
            log.warning("a calendar could not be read: %s", self.problem)                # only the kind of error: the text could hold the link
        if len(bad) < len(results) or not results:
            self.events, self.at = sorted(set(found), key=lambda e: (e[0], not e[2], e[3])), time.time()

    async def run(self, stop):
        while not stop.is_set():
            if self.ready:
                await self.refresh()
            elif self.events:
                self.events, self.at = [], 0.0
            for _ in range(EVERY // 10):
                before = self.links()
                try:
                    await asyncio.wait_for(stop.wait(), 10)
                    return
                except asyncio.TimeoutError:
                    if self.links() != before:                    # a calendar was just connected
                        break

    async def _fresh(self):
        if self.ready and time.time() - self.at > EVERY * 3:
            await self.refresh()

    def _line(self, e, now, day=False):
        begin, end, whole, title, place = e
        when = "all day" if whole else "now, until " + clock(end) if begin <= now < end else clock(begin)
        date = "" if not day or begin.date() == now.date() else "tomorrow, " if (begin.date() - now.date()).days == 1 else begin.strftime("%A, %B ") + "%d, " % begin.day
        return "%s%s: %s%s" % (date, when, title, " (%s)" % place if place else "")

    async def day(self, date, now):
        """"Calendar: 9 AM: Dentist (Main Street 5); ..." or '' when nothing is connected."""
        await self._fresh()
        if not self.ready:
            return ""
        if not self.at:
            return "The calendar could not be read right now."
        begin = dt.datetime(date.year, date.month, date.day, tzinfo=now.tzinfo)
        some = [e for e in self.events if e[0] < begin + dt.timedelta(days=1) and e[1] > max(begin, now if date == now.date() else begin)]
        if not some:
            return "The calendar is empty%s." % (" for the rest of the day" if date == now.date() and now.hour >= 12 else "")
        return "Calendar: %s%s." % ("; ".join(self._line(e, now) for e in some[:7]), "; and %d more" % (len(some) - 7) if len(some) > 7 else "")

    async def find(self, what, now):
        """The next date with these words in its name."""
        await self._fresh()
        if not self.ready:
            return NOT_YET
        want = [w for w in re.findall(r"[a-z0-9']+", what.lower()) if w not in ("my", "the", "a", "an", "next", "when", "is", "appointment", "meeting", "event", "with", "at", "for", "to")]
        ahead = [e for e in self.events if e[1] > now]
        near = lambda w, title: any(w in t or difflib.SequenceMatcher(None, w, t).ratio() > 0.8 for t in re.findall(r"[a-z0-9']+", title.lower()))
        hits = [e for e in ahead if want and all(near(w, e[3] + " " + e[4]) for w in want)] if want else ahead
        if not hits:
            return "The calendar shows nothing like that in the next %d days. Tell them." % AHEAD
        return "From the calendar: %s. Tell them the day and the time." % "; ".join(self._line(e, now, True) for e in hits[:3])


# ---------------------------------------------------------------- for people at the Mac
HELP = """Connect a calendar, so the robot can tell you what is on today.

You need the calendar's private link. Open one of these on this Mac and copy the link:
  Google   calendar.google.com > the gear > Settings > click your calendar on the left > Integrate calendar
           > "Secret address in iCal format" (the copy button beside it)
  Apple    icloud.com/calendar > the person symbol beside a calendar > Public Calendar > Copy link
  Outlook  outlook.com > Calendar > the gear > Shared calendars > Publish a calendar > Can view all details > the ICS link

The link is like a password: don't paste it into a chat. It stays on this Mac, in ~/homelab/secrets/calendars.txt.
The robot says dates out loud only when somebody asks, and then they go through its cloud, like everything it says.
"""


def main():
    import getpass
    what = (sys.argv[1:] or [""])[0]
    if what == "off":
        FILE.unlink(missing_ok=True)
        print("All calendar links are forgotten.")
        return 0
    if what:
        print(__doc__)
        return 0
    print(HELP)
    link = clean_link(getpass.getpass("Paste the link here and press Enter (you won't see it): "))
    if not link:
        print("That is not a link that begins with https:// or webcal://. Nothing was saved.")
        return 1
    print("Reading the calendar...")
    now = dt.datetime.now().astimezone()
    try:
        text = _fetch(link)
        if "BEGIN:VCALENDAR" not in text[:2000]:
            print("That page is not a calendar. For Google it has to be the SECRET address in iCal format. Nothing was saved.")
            return 1
        events = read(text, now)
    except Exception as e:
        print("That did not work (%s). Nothing was saved. Copy the link again and try once more." % type(e).__name__)
        return 1
    FILE.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    old = FILE.read_text().splitlines() if FILE.exists() else []
    with os.fdopen(os.open(FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        f.write("\n".join([l for l in old if l.strip() and l.strip() != link] + [link]) + "\n")
    os.chmod(FILE, 0o600)
    week = [e for e in events if e[1] > now and e[0] < now + dt.timedelta(days=7)]
    print("It works: %d dates in the next 7 days. The robot knows them within a few seconds.\nTry it: \"Hi, Stack Chan ... what's my day?\"" % len(week))
    return 0


if __name__ == "__main__":
    sys.exit(main())
