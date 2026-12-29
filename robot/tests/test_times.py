"""Tests what the robot understands when somebody says a time (times.py): a long list of sentences, and random days for the usual ones. Silent.
Run: .venv/bin/python tests/test_times.py"""
import datetime as dt, random
from zoneinfo import ZoneInfo
from pretend import check, done
from times import DAYS, first_time, following, how_often, parse_repeat, parse_when, say_rule

ZONE = ZoneInfo("America/New_York")
T = lambda text: dt.datetime.strptime(text, "%Y-%m-%d %H:%M").replace(tzinfo=ZONE)
NOON = T("2026-12-28 12:00")                                            # a Monday


def read(when, repeat="", now=NOON):
    """The same way the clock does it: 'Fri 01 Jan 18:00 weekly', or the problem."""
    rule = how_often(repeat, when)
    if rule is None:
        return "how often?"
    at, problem, rule = first_time(rule, repeat, when, now) if rule else parse_when(when, now) + ("",)
    return at.strftime("%a %d %b %H:%M") + (" " + rule if rule else "") if at else problem


ONCE = """
at 7                              Mon 28 Dec 19:00
7                                 Mon 28 Dec 19:00
seven                             Mon 28 Dec 19:00
at 11                             Mon 28 Dec 23:00
7 am                              Tue 29 Dec 07:00
7 a.m.                            Tue 29 Dec 07:00
7 30 am                           Tue 29 Dec 07:30
7.30 am                           Tue 29 Dec 07:30
730 am                            Tue 29 Dec 07:30
at 730                            Mon 28 Dec 19:30
19:45                             Mon 28 Dec 19:45
seven thirty pm                   Mon 28 Dec 19:30
at seven thirty                   Mon 28 Dec 19:30
half past seven                   Mon 28 Dec 19:30
half past 7 am                    Tue 29 Dec 07:30
quarter to eight                  Mon 28 Dec 19:45
quarter to 8 pm                   Mon 28 Dec 19:45
quarter to 12 pm                  Tue 29 Dec 11:45
a quarter past 6                  Mon 28 Dec 18:15
ten to six                        Mon 28 Dec 17:50
20 past 7 pm                      Mon 28 Dec 19:20
7 in the evening                  Mon 28 Dec 19:00
7 o'clock in the morning          Tue 29 Dec 07:00
seven in the morning              Tue 29 Dec 07:00
2 in the afternoon                Mon 28 Dec 14:00
9 at night                        Mon 28 Dec 21:00
noon                              Tue 29 Dec 12:00
12 noon                           Tue 29 Dec 12:00
midnight                          Tue 29 Dec 00:00
12 at night                       Tue 29 Dec 00:00
tonight at 12                     Tue 29 Dec 00:00
tonight at 12:30                  Tue 29 Dec 00:30
tonight at 1                      Tue 29 Dec 01:00
1 am tonight                      Tue 29 Dec 01:00
tonight at 8                      Mon 28 Dec 20:00
tonight                           Mon 28 Dec 20:00
friday night at 1                 Sat 02 Jan 01:00
tomorrow at 7                     Tue 29 Dec 07:00
tomorrow 7                        Tue 29 Dec 07:00
tomorrow evening at 7             Tue 29 Dec 19:00
tomorrow at quarter to 8          Tue 29 Dec 07:45
tomorrow                          Tue 29 Dec 09:00
first thing tomorrow              Tue 29 Dec 09:00
the next day at 9                 Tue 29 Dec 09:00
the day after tomorrow at 9       Wed 30 Dec 09:00
day after tomorrow                Wed 30 Dec 09:00
the day after tomorrow in the evening    Wed 30 Dec 18:00
in 20 minutes                     Mon 28 Dec 12:20
20 minutes                        Mon 28 Dec 12:20
20 minutes from now               Mon 28 Dec 12:20
in an hour and a half             Mon 28 Dec 13:30
in two and a half hours           Mon 28 Dec 14:30
in 1 hour and 20 minutes          Mon 28 Dec 13:20
in half an hour                   Mon 28 Dec 12:30
in three quarters of an hour      Mon 28 Dec 12:45
in 3 days                         Thu 31 Dec 12:00
in 3 days at 9 am                 Thu 31 Dec 09:00
in 3 days in the evening          Thu 31 Dec 18:00
in two weeks at 9                 Mon 11 Jan 09:00
in two months                     Sun 28 Feb 09:00
in a month at 6 pm                Thu 28 Jan 18:00
an hour before midnight           Mon 28 Dec 23:00
half an hour before 6 pm          Mon 28 Dec 17:30
2 hours after noon                Tue 29 Dec 14:00
Friday at 6 pm                    Fri 01 Jan 18:00
Friday 6                          Fri 01 Jan 18:00
next Tuesday at 8                 Tue 29 Dec 08:00
Friday next week at 6 pm          Fri 08 Jan 18:00
next week Friday at 6 pm          Fri 08 Jan 18:00
next week on monday at 9          Mon 04 Jan 09:00
a week from friday at 6 pm        Fri 08 Jan 18:00
two weeks from tomorrow at 8 am   Tue 12 Jan 08:00
this weekend at 10                Sat 02 Jan 10:00
on the weekend                    Sat 02 Jan 09:00
January 3 at 10 am                Sun 03 Jan 10:00
3 January 10 am                   Sun 03 Jan 10:00
the 3rd of January at 10          Sun 03 Jan 10:00
third of january at 10 am         Sun 03 Jan 10:00
first of the month                Fri 01 Jan 09:00
January third at 10               Sun 03 Jan 10:00
at 10 am january 3                Sun 03 Jan 10:00
January 3, 2027 at 10 am          Sun 03 Jan 10:00
2027-01-03 at 10 am               Sun 03 Jan 10:00
2027-01-03                        Sun 03 Jan 09:00
2027-01-03 10:00                  Sun 03 Jan 10:00
2026-12-29T07:30:00-05:00         Tue 29 Dec 07:30
1/3 at 10 am                      Sun 03 Jan 10:00
on the 5th at 9 am                Tue 05 Jan 09:00
the first at 10                   Fri 01 Jan 10:00
the first of the month at 10      Fri 01 Jan 10:00
the first of next month at 9      Fri 01 Jan 09:00
next month on the 15th at 9       Fri 15 Jan 09:00
the last day of the month at 8 pm    Thu 31 Dec 20:00
the last day of february at 9     Sun 28 Feb 09:00
the second friday of january at 7 pm    Fri 08 Jan 19:00
the last friday of next month     Fri 29 Jan 09:00
first monday in march at 9        Mon 01 Mar 09:00
New Year's Eve at 11              Thu 31 Dec 11:00
New Year's Eve at 11 pm           Thu 31 Dec 23:00
Valentine's Day at 9 am           Sun 14 Feb 09:00
may 5 at 9                        Wed 05 May 09:00
yesterday at 5                    past
last friday at 6                  past
two hours ago                     past
today at 9 am                     past
2026-12-20 at 9                   past
2029-05-05 at 9                   far
next week at 9                    unclear
next month                        unclear
the week after next at 9          unclear
in a bit                          unclear
the 1st friday at 6               unclear
friday except when it rains at 6  unclear
the 31st of february at 9         past
"""
AGAIN = """
every Friday at 6 pm              |                      | Fri 01 Jan 18:00 weekly
each monday 7:30                  |                      | Mon 04 Jan 07:30 weekly
every monday at 6 pm              |                      | Mon 28 Dec 18:00 weekly
Friday at 6 pm                    | weekly               | Fri 01 Jan 18:00 weekly
6 pm                              | every Friday         | Fri 01 Jan 18:00 weekly
6 pm                              | Friday               | Fri 01 Jan 18:00 weekly
6 pm                              | weekly on Fridays    | Fri 01 Jan 18:00 weekly
fridays at 6                      |                      | Fri 01 Jan 18:00 weekly
every week at 6 pm                |                      | Mon 28 Dec 18:00 weekly
every monday and wednesday at 7:30 |                     | Wed 30 Dec 07:30 days:0,2
7:30 am                           | Mon, Wed, Fri        | Wed 30 Dec 07:30 days:0,2,4
every tuesday, thursday and saturday at 8 pm |           | Tue 29 Dec 20:00 days:1,3,5
every weekday at 7                |                      | Tue 29 Dec 07:00 weekdays
7 am                              | weekdays             | Tue 29 Dec 07:00 weekdays
monday to friday at 7 am          | weekly               | Tue 29 Dec 07:00 weekdays
2026-12-29T07:30:00-05:00         | weekdays             | Tue 29 Dec 07:30 weekdays
2026-12-29T07:30:00-05:00         | weekends             | Sat 02 Jan 07:30 weekends
every weekend at 10               |                      | Sat 02 Jan 10:00 weekends
weekends at 10                    |                      | Sat 02 Jan 10:00 weekends
every saturday and sunday at 10   |                      | Sat 02 Jan 10:00 weekends
every day except sunday at 8 am   |                      | Tue 29 Dec 08:00 days:0,1,2,3,4,5
every day at 8 am                 |                      | Tue 29 Dec 08:00 daily
every day at 7 pm                 |                      | Mon 28 Dec 19:00 daily
every day at 5                    |                      | Mon 28 Dec 17:00 daily
every morning at 7                |                      | Tue 29 Dec 07:00 daily
every morning                     |                      | Tue 29 Dec 09:00 daily
every evening at 7                |                      | Mon 28 Dec 19:00 daily
every night at 11                 |                      | Mon 28 Dec 23:00 daily
every night at 12                 |                      | Tue 29 Dec 00:00 daily
tomorrow at 7 am                  | daily                | Tue 29 Dec 07:00 daily
starting tomorrow at 7 am         | every day            | Tue 29 Dec 07:00 daily
at noon                           | daily                | Tue 29 Dec 12:00 daily
every 2 hours                     |                      | Mon 28 Dec 14:00 every:7200
                                  | every 2 hours        | Mon 28 Dec 14:00 every:7200
at 1 pm                           | every 2 hours        | Mon 28 Dec 13:00 every:7200
in 10 minutes                     | hourly               | Mon 28 Dec 12:10 every:3600
every other day at 9              |                      | Tue 29 Dec 09:00 step:2
every 3 days at 9 am              |                      | Tue 29 Dec 09:00 step:3
every other friday at 6 pm        |                      | Fri 01 Jan 18:00 step:14
every two weeks on friday at 6 pm |                      | Fri 01 Jan 18:00 step:14
Friday 6 pm                       | biweekly             | Fri 01 Jan 18:00 step:14
every month on the first at 10    |                      | Fri 01 Jan 10:00 monthly
the 15th at 9                     | monthly              | Fri 15 Jan 09:00 monthly
the 31st at 9                     | monthly              | Thu 31 Dec 09:00 months:1:31
the last day of the month at 9    | monthly              | Thu 31 Dec 09:00 months:1:31
the last day of every month at 9  |                      | Thu 31 Dec 09:00 months:1:31
every 3 months on the 1st at 9    |                      | Fri 01 Jan 09:00 months:3:1
every year on March 3 at 9        |                      | Wed 03 Mar 09:00 yearly
March 3 at 9 am                   | yearly               | Wed 03 Mar 09:00 yearly
every first friday at 6           |                      | how often?
the first friday of every month at 6 |                   | how often?
twice a day                       |                      | how often?
8 am                              | three times a week   | how often?
8 am                              | sometimes            | how often?
8 am                              | none                 | Tue 29 Dec 08:00
8 am                              | once                 | Tue 29 Dec 08:00
every hour until 6 pm             |                      | unclear
"""
for line in ONCE.strip().splitlines():
    said, want = [p.strip() for p in line.split("  ") if p.strip()]
    check("%r" % said, read(said) == want, "%s, not %s" % (read(said), want))
for line in AGAIN.strip().splitlines():
    said, repeat, want = [p.strip() for p in line.split("|")]
    check("%r and %r" % (said, repeat), read(said, repeat) == want, "%s, not %s" % (read(said, repeat), want))

NIGHT, FRIDAY, SUNDAY = T("2026-12-28 23:30"), T("2027-01-01 12:00"), T("2027-01-03 15:00")
check("late in the evening, 7 is the morning", read("at 7", now=NIGHT) == "Tue 29 Dec 07:00", read("at 7", now=NIGHT))
check("tonight at 12, half an hour before", read("tonight at 12", now=NIGHT) == "Tue 29 Dec 00:00", read("tonight at 12", now=NIGHT))
check("every Friday, on a Friday at noon: first today", read("every friday at 6 pm", now=FRIDAY) == "Fri 01 Jan 18:00 weekly", read("every friday at 6 pm", now=FRIDAY))
check("every Friday, on a Friday, but it is over for today", read("every friday at 9 am", now=FRIDAY) == "Fri 08 Jan 09:00 weekly", read("every friday at 9 am", now=FRIDAY))
check("every weekday, on a Friday: the first is on Monday", read("every weekday at 7 am", now=FRIDAY) == "Mon 04 Jan 07:00 weekdays", read("every weekday at 7 am", now=FRIDAY))
check("the weekend, on a Sunday", read("this weekend at 6 pm", now=SUNDAY) == "Sun 03 Jan 18:00", read("this weekend at 6 pm", now=SUNDAY))
check("next week, on a Sunday", read("next week tuesday at 9 am", now=SUNDAY) == "Tue 05 Jan 09:00", read("next week tuesday at 9 am", now=SUNDAY))


def ring(rule, first, n):
    out, at = [], T(first)
    for _ in range(n):
        at = following(at, rule, at)
        out.append(at.strftime("%d %b"))
    return " ".join(out)


check("the last day of the month stays the last day", ring("months:1:31", "2027-01-31 09:00", 5) == "28 Feb 31 Mar 30 Apr 31 May 30 Jun", ring("months:1:31", "2027-01-31 09:00", 5))
check("every three months", ring("months:3:1", "2027-01-01 09:00", 4) == "01 Apr 01 Jul 01 Oct 01 Jan", ring("months:3:1", "2027-01-01 09:00", 4))
check("Mondays and Wednesdays", ring("days:0,2", "2026-12-28 09:00", 4) == "30 Dec 04 Jan 06 Jan 11 Jan", ring("days:0,2", "2026-12-28 09:00", 4))
check("every other Friday", ring("step:14", "2027-01-01 09:00", 3) == "15 Jan 29 Jan 12 Feb", ring("step:14", "2027-01-01 09:00", 3))
check("every year, also on February 29", ring("yearly", "2028-02-29 09:00", 2) == "28 Feb 28 Feb", ring("yearly", "2028-02-29 09:00", 2))
check("every month, from before this change", ring("monthly", "2027-01-15 09:00", 3) == "15 Feb 15 Mar 15 Apr", ring("monthly", "2027-01-15 09:00", 3))
spring = following(T("2027-03-13 07:00"), "daily", T("2027-03-13 07:00"))
check("the clocks change, the alarm stays at 7", spring.strftime("%d %H:%M %z") == "14 07:00 -0400", spring)
check("after three weeks away the next one is ahead", following(T("2026-12-01 07:00"), "weekdays", NOON) == T("2026-12-29 07:00"))
check("it can say every rule", [say_rule(r) for r in ("daily", "weekdays", "days:0,2,4", "step:2", "step:14", "step:21", "months:3:1", "months:1:31", "every:7200", "every:3600", "every:900", "yearly", "")] ==
      ["every day", "every weekday", "every Monday, Wednesday and Friday", "every other day", "every other week", "every 3 weeks", "every 3 months", "every month", "every 2 hours", "every hour", "every 15 minutes", "every year", ""])

# ---------------------------------------------------------------- random days: the usual sentences are always right
dice, wrong = random.Random(7), []
for _ in range(1000):
    now = dt.datetime(2027, 1, 1, tzinfo=ZONE) + dt.timedelta(minutes=dice.randrange(730 * 1440))
    now = now.replace(hour=dice.randrange(24), minute=dice.randrange(60))
    h, m, half, d = dice.randrange(1, 13), dice.choice((0, 15, 30, 5)), dice.choice(("am", "pm")), dice.randrange(7)
    clock = "%d%s %s" % (h, ":%02d" % m if m else "", half)
    time = dt.time(h % 12 + 12 * (half == "pm"), m)
    at = lambda day: dt.datetime.combine(day, time, ZONE)
    today, day = now.date(), dt.timedelta(days=1)
    soon = at(today) if at(today) > now else at(today + day)
    name = [today + day * n for n in range(8) if (today + day * n).weekday() == d and at(today + day * n) > now][0]
    other = (d + dice.randrange(1, 7)) % 7
    two = [today + day * n for n in range(8) if (today + day * n).weekday() in (d, other) and at(today + day * n) > now][0]
    some = today + day * dice.randrange(1, 360)
    some += day * ((some.month, some.day) == (2, 29))
    for said, want in (("at " + clock, soon), ("every day at " + clock, soon), ("tomorrow at " + clock, at(today + day)), ("the day after tomorrow at " + clock, at(today + 2 * day)),
                       ("every %s at %s" % (DAYS[d], clock), at(name)), ("every %s and %s at %s" % (DAYS[d], DAYS[other], clock), at(two)),
                       (some.strftime("%B ") + "%d at %s" % (some.day, clock), at(some)), ("%d of %s at %s" % (some.day, some.strftime("%B"), clock), at(some)), ("%s at %s" % (some, clock), at(some))):
        rule = parse_repeat(said)
        got = first_time(rule, "", said, now)[0] if rule else parse_when(said, now)[0]
        if got != want:
            wrong.append("%s, %s: %s, not %s" % (now.strftime("%a %Y-%m-%d %H:%M"), said, got and got.strftime("%a %Y-%m-%d %H:%M"), want.strftime("%a %Y-%m-%d %H:%M")))
check("9,000 sentences on random days", not wrong, "%d wrong, such as: %s" % (len(wrong), "; ".join(wrong[:3])))
done()
