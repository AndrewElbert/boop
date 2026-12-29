"""sums.py - exact answers, because a language model is bad at them: sums, tips, units, dates, dice and coins.

  await answer("18% tip on 64.50 split 3 ways", now)  -> a sentence, or raises web.Trouble with what to say instead
"""
import ast
import datetime as dt
import math
import operator
import random
import re

from web import Trouble, exchange
from words import HOLIDAYS, MONTH, next_holiday, plain_dates

NUMBER = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
          "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90}
SIZE = {"hundred": 100, "thousand": 1000, "million": 10 ** 6, "billion": 10 ** 9}

# unit: (kind, how many base units). Temperatures are handled apart.
UNITS = {}
for kind, table in {
    "length": {"mm millimeter millimetre": 0.001, "cm centimeter centimetre": 0.01, "m meter metre": 1, "km kilometer kilometre": 1000, "in inch inches": 0.0254, "ft foot feet": 0.3048, "yd yard": 0.9144, "mi mile": 1609.344, "light year": 9.4607e15},
    "weight": {"mg milligram": 1e-6, "g gram": 0.001, "kg kilo kilogram": 1, "oz ounce": 0.028349523, "lb lbs pound": 0.45359237, "stone": 6.35029318, "ton": 907.18474, "tonne": 1000},
    "volume": {"ml milliliter millilitre": 0.001, "l liter litre": 1, "tsp teaspoon": 0.00492892, "tbsp tablespoon": 0.0147868, "fl oz fluid ounce": 0.0295735, "cup": 0.236588, "pint": 0.473176, "quart": 0.946353, "gallon": 3.78541},
    "time": {"second sec": 1, "minute min": 60, "hour hr": 3600, "day": 86400, "week": 604800, "month": 2629746, "year": 31556952},
    "speed": {"mph": 0.44704, "kph kmh": 0.2777778, "knot": 0.514444, "mps": 1},
    "area": {"square foot square feet sq ft": 0.09290304, "square meter square metre": 1, "acre": 4046.8564, "hectare": 10000, "square mile": 2589988.1, "square kilometer": 1e6},
    "data": {"mb megabyte": 1, "gb gigabyte": 1000, "tb terabyte": 1e6, "kb kilobyte": 0.001}}.items():
    for names, size in table.items():
        two = {"light year": ["light year"], "fl oz fluid ounce": ["fl oz", "fluid ounce"], "square foot square feet sq ft": ["square foot", "square feet", "sq ft"],
               "square meter square metre": ["square meter", "square metre"], "square mile": ["square mile"], "square kilometer": ["square kilometer"]}.get(names) or names.split()
        for n in two:
            UNITS[n] = (kind, size, two[-1] if len(two[-1]) > 2 else n)
MONEY = {"dollar": "USD", "usd": "USD", "buck": "USD", "euro": "EUR", "eur": "EUR", "pound sterling": "GBP", "british pound": "GBP", "gbp": "GBP", "quid": "GBP", "yen": "JPY", "jpy": "JPY", "canadian dollar": "CAD", "cad": "CAD",
         "australian dollar": "AUD", "aud": "AUD", "swiss franc": "CHF", "franc": "CHF", "chf": "CHF", "yuan": "CNY", "rmb": "CNY", "cny": "CNY", "rupee": "INR", "inr": "INR", "peso": "MXN", "mxn": "MXN", "won": "KRW", "krw": "KRW",
         "krona": "SEK", "sek": "SEK", "zloty": "PLN", "pln": "PLN", "lira": "TRY", "shekel": "ILS", "real": "BRL", "brl": "BRL"}


def digits(text):
    """'twelve times three hundred' -> '12 times 300'."""
    out, value, chunk, seen = [], 0, 0, False
    words = re.findall(r"[a-z]+|[^a-z]+", text.lower())
    words = [w for w in re.split(r"(\s+|-)", " ".join(text.lower().split())) if w and not w.isspace() and w != "-" or w == "-"]
    i = 0
    while i < len(words):
        w = words[i]
        if w in NUMBER:
            chunk, seen = chunk + NUMBER[w], True
        elif seen and w in SIZE:
            if w == "hundred":
                chunk = (chunk or 1) * 100
            else:
                value, chunk = value + (chunk or 1) * SIZE[w], 0
        elif seen and w == "-" and i + 1 < len(words) and words[i + 1] in NUMBER:
            pass
        elif seen and w == "and" and i + 1 < len(words) and words[i + 1] in NUMBER and chunk >= 100:
            pass
        else:
            if seen:
                out.append(str(value + chunk))
                value, chunk, seen = 0, 0, False
            m = re.fullmatch(r"(\d+(?:\.\d+)?)", w)
            if m and i + 1 < len(words) and words[i + 1] in SIZE:
                out.append(repr(float(w) * SIZE[words[i + 1]]).removesuffix(".0"))
                i += 1
            else:
                out.append(w)
        i += 1
    if seen:
        out.append(str(value + chunk))
    return " ".join(out).replace(" - ", "-") if "-" in text else " ".join(out)


def say(x, places=4):
    """A number the way a person says it."""
    if isinstance(x, complex) or x != x or x in (math.inf, -math.inf):
        raise Trouble("That sum has no ordinary answer.")
    if abs(x) >= 1e15:
        return "about %.4g" % x
    if abs(x - round(x)) < 1e-9 * max(1, abs(x)):
        return "{:,}".format(round(x))
    if 0 < abs(x) < 0.001:
        return "%.3g" % x
    return "{:,}".format(round(x, places)).rstrip("0").rstrip(".")


OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod}
CALLS = {"sqrt": math.sqrt, "abs": abs, "round": round, "sin": lambda d: math.sin(math.radians(d)), "cos": lambda d: math.cos(math.radians(d)), "tan": lambda d: math.tan(math.radians(d)),
         "log": math.log10, "ln": math.log, "factorial": lambda n: math.factorial(int(n)) if 0 <= n <= 170 else 1 / 0, "min": min, "max": max, "floor": math.floor, "ceil": math.ceil}


def work_out(node):
    if isinstance(node, ast.Expression):
        return work_out(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in OPS:
        a, b = work_out(node.left), work_out(node.right)
        if max(abs(a), abs(b)) > 1e150:
            raise Trouble("Those numbers are too big even for me.")
        return OPS[type(node.op)](a, b)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Pow):
        a, b = work_out(node.left), work_out(node.right)
        if abs(b) > 1000 or abs(a) > 1 and abs(b) * math.log10(abs(a) + 1) > 300:
            raise Trouble("That number would have more digits than I have pixels.")
        return a ** b
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        return -work_out(node.operand) if isinstance(node.op, ast.USub) else work_out(node.operand)
    if isinstance(node, ast.Name) and node.id in ("pi", "e"):
        return getattr(math, node.id)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in CALLS and not node.keywords and len(node.args) <= 10:
        return CALLS[node.func.id](*(work_out(a) for a in node.args))
    raise ValueError


def _date(text, today):
    """A date in the text -> date, or None. Without a year it means the next one."""
    t = plain_dates(text, today).lower()
    m = re.search(r"\b(\d{4})-(\d\d)-(\d\d)\b", t)
    try:
        if m:
            return dt.date(*map(int, m.groups()))
        m = re.search(r"\b(%s)[a-z]*\.? (\d{1,2})(?:st|nd|rd|th)?(?:,? (\d{4}))?\b" % MONTH, t)
        if m:
            month, day, year = MONTH.split("|").index(m.group(1)) + 1, int(m.group(2)), m.group(3)
        else:
            m = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?(?: of)? (%s)[a-z]*(?:,? (\d{4}))?\b" % MONTH, t)
            if m:
                month, day, year = MONTH.split("|").index(m.group(2)) + 1, int(m.group(1)), m.group(3)
            else:
                m = re.search(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{4}))?\b", t)
                if not m:
                    return today if "today" in t or "now" in t else today + dt.timedelta(days=1) if "tomorrow" in t else None
                month, day, year = int(m.group(1)), int(m.group(2)), m.group(3)
        d = dt.date(int(year) if year else today.year, month, day)
        return d if year or d >= today else dt.date(today.year + 1, month, day)
    except ValueError:
        return None


def nice(d):
    return d.strftime("%A, %B ") + str(d.day) + d.strftime(", %Y")


async def answer(question, now, rng=random):
    raw = " ".join(str(question).split())[:300]
    q = re.sub(r"(?<!\d)!+$", "", raw.lower().strip(" ?.=")).strip(" ?.=")
    today = now.date()
    # ---- chance
    if re.search(r"\bcoins?\b|\bheads or tails\b", q):
        m = re.search(r"(\d+) coins?", digits(q))
        n = min(100, int(m.group(1))) if m else 1
        flips = [rng.choice(("heads", "tails")) for _ in range(n)]
        return "The coin landed on %s." % flips[0] if n == 1 else "%d heads and %d tails." % (flips.count("heads"), flips.count("tails"))
    m = re.search(r"\b(\d{0,3})d(\d{1,4})\b", q) or (re.search(r"\b(?:(\d{1,3}) )?(?:(\d{1,3})[- ]sided )?(?:dice|die)\b", digits(q)) if re.search(r"\bdice\b|\bdie\b", q) else None)
    if m:
        n, sides = min(50, int(m.group(1) or (2 if "dice" in q else 1))), max(2, int(m.group(2) or 6))
        rolls = [rng.randint(1, sides) for _ in range(max(1, n))]
        return "You rolled %s%s." % (" and ".join(map(str, rolls)) if len(rolls) < 6 else "%d dice" % len(rolls), ", together %d" % sum(rolls) if len(rolls) > 1 else "")
    d = digits(q)
    m = re.search(r"\b(?:random|number|pick|choose|between)\b.*?(-?\d+)\s*(?:and|to|-|through)\s*(\d+)$", d)
    if m and re.search(r"\b(random|pick|choose|guess|number)\b", d):
        a, b = sorted((int(m.group(1)), int(m.group(2))))
        return "The random number is %s." % "{:,}".format(rng.randint(a, b))
    m = re.match(r"(?:randomly )?(?:pick|choose|select|decide|draw|random)(?: one| a name| a winner| randomly)?(?: between| from| out of| of|:)? (.+)", raw.strip(" ?.!"), re.IGNORECASE)
    if m and re.search(r",| or | and ", m.group(1)):
        things = [t.strip() for t in re.split(r",|\bor\b|\band\b", m.group(1)) if t.strip()]
        return "The pick is: %s." % rng.choice(things)
    # ---- dates
    if re.search(r"\b(days?|weeks?|long|sleeps?)\b.*\b(until|till|til|to|before|since|between|from|left)\b|\bcountdown\b|\bwhat (day|date)\b|\bwhich day\b|\bday of the week\b|\bweekday\b", d) and not re.search(r"\b(days?|weeks?) (to|in|into) (hours?|minutes?|seconds?|weeks?|days?)\b", d):
        m = re.search(r"\b(\d+) (day|week|month|year)s?\b.*\b(from|after|before|ago)\b(.*)", d)
        if m:
            n, unit = int(m.group(1)) * (-1 if m.group(3) in ("before", "ago") else 1), m.group(2)
            base = _date(m.group(4), today) or today
            if unit in ("day", "week"):
                r = base + dt.timedelta(days=n * (7 if unit == "week" else 1))
            else:
                months = base.year * 12 + base.month - 1 + n * (12 if unit == "year" else 1)
                r = dt.date(months // 12, months % 12 + 1, min(base.day, 28))
            return "That is %s." % nice(r)
        between = re.split(r"\band\b|\bto\b|\buntil\b", re.sub(r".*\b(between|from)\b", "", d)) if re.search(r"\b(between|from)\b", d) else []
        a, b = (_date(between[0], today), _date(between[1], today)) if len(between) == 2 else (None, None)
        if a and b:
            return "There are %s days between %s and %s." % ("{:,}".format(abs((b - a).days)), nice(min(a, b)), nice(max(a, b)))
        target = _date(q, today)
        if target:
            days = (target - today).days
            if re.search(r"\b(what|which) (day|date)|weekday|day of the week", d):
                return "%s." % nice(target)
            if days == 0:
                return "That is today!"
            text = "%s day%s" % ("{:,}".format(abs(days)), "" if abs(days) == 1 else "s")
            if abs(days) > 20:
                text += ", or %d weeks and %d days" % divmod(abs(days), 7)
            return "%s until %s." % (text, nice(target)) if days > 0 else "%s was %s ago." % (nice(target), text)
        raise Trouble("I need a date, like July 4 or Christmas.")
    # ---- money, units
    d = d.replace("$", " dollars ").replace("\u20ac", " euros ").replace("\u00a3", " british pounds ").replace("\u00b0", " degrees ")
    d = " ".join(re.sub(r"(\d),(?=\d{3}\b)", r"\1", d).split())
    d = re.sub(r"^(dollars|euros|british pounds) (\d[\d.]*)", r"\2 \1", d)
    m = re.search(r"(-?\d+(?:\.\d+)?|\ban?\b)\s*(?:degrees? )?([a-z][a-z ]*?)\s+(?:to|in|into|as|equals how many|is how many)\s+(?:degrees? )?([a-z][a-z ]*)$", d)
    if not m:
        m2 = re.search(r"how many ([a-z][a-z ]*?) (?:are |is |make |go |fit )?(?:there )?(?:in|into|equal|for) (?:to )?(-?\d+(?:\.\d+)?|an?) ([a-z][a-z ]*)$", d)
        m = m2 and [None, m2.group(2), m2.group(3), m2.group(1)]
    if m:
        amount, a, b = (m[1], m[2], m[3])
        amount = 1.0 if amount in ("a", "an") else float(amount)
        one = lambda u: next((v for v in (u, u.removesuffix("s"), u.removesuffix("es")) if v), u).strip()
        a, b = " ".join(a.split()), " ".join(b.split())
        t = {"f": "F", "fahrenheit": "F", "c": "C", "celsius": "C", "centigrade": "C", "k": "K", "kelvin": "K"}
        if a in t and b in t:
            c = {"F": (amount - 32) / 1.8, "C": amount, "K": amount - 273.15}[t[a]]
            return "%s degrees." % say({"F": c * 1.8 + 32, "C": c, "K": c + 273.15}[t[b]], 1)
        find = lambda table, u: next((table[v] for v in (u, u.removesuffix("s"), u.removesuffix("es")) if v in table), None)
        ca, cb = find(MONEY, a), find(MONEY, b)
        if ca and cb and not (find(UNITS, a) and find(UNITS, b)):
            return "%s %s is about %s %s today." % (say(amount, 2), a, say(await exchange(amount, ca, cb), 2), b)
        ua, ub = find(UNITS, a), find(UNITS, b)
        if a in ("oz", "ounce", "ounces") and ub and ub[0] == "volume":
            ua = UNITS["fl oz"]
        if b in ("oz", "ounce", "ounces") and ua and ua[0] == "volume":
            ub = UNITS["fl oz"]
        if ua and ub:
            if ua[0] != ub[0]:
                raise Trouble("You can't turn %s into %s. One is %s, the other is %s." % (a, b, ua[0], ub[0]))
            r = amount * ua[1] / ub[1]
            return "%s %s is %s %s." % (say(amount), a, say(r, 2 if abs(r) >= 1 else 4), b)
    # ---- percentages and tips
    d = re.sub(r"\b(dollars?|bucks?|british pounds|euros?)\b", " ", d).replace(" percent", "%").replace("per cent", "%")
    d = " ".join(d.split())
    n = r"(\d+(?:\.\d+)?)"
    split = re.search(r"(?:split|divided|shared?|between|among|by|for)\D{0,18}" + n + r"\s*(?:ways?|people|persons|friends)", d)
    if "tip" in d:
        nums = re.findall(n + r"\s*%", d)
        rest = re.sub(n + r"\s*%", " ", d)
        rest = rest.replace(split.group(0), " ") if split else rest
        bill = re.search(n, rest)
        if bill:
            rate, bill = float(nums[0]) if nums else 20.0, float(bill.group(1))
            tip = bill * rate / 100
            text = "A %s percent tip on %.2f dollars is %.2f, so %.2f in total" % (say(rate), bill, tip, bill + tip)
            people = int(float(split.group(1))) if split else 1
            return text + (", or %.2f each for %d people." % ((bill + tip) / people, people) if people > 1 else ".")
    m = re.search(n + r"\s*% (?:of|from) " + n, d)
    if m:
        return "%s." % say(float(m.group(1)) * float(m.group(2)) / 100)
    m = re.search(n + r"\s*% (?:off|discount on|less than)(?: of)? " + n, d) or re.search(r"%s (?:minus|less|-) %s\s*%%" % (n, n), d)
    if m:
        a, b = float(m.group(1)), float(m.group(2))
        a, b = (a, b) if "off" in m.group(0) or "discount" in m.group(0) or "less than" in m.group(0) else (b, a)
        return "%s." % say(b * (1 - a / 100), 2)
    m = re.search(r"%s (?:plus|\+|and) %s\s*%%" % (n, n), d)
    if m:
        return "%s." % say(float(m.group(1)) * (1 + float(m.group(2)) / 100), 2)
    m = re.search(r"%s (?:is what ?%%|is what percentage|as a ?%%|as a percentage|out) of %s" % (n, n), d)
    turned = None if m else re.search(r"what ?(?:%%|percentage) of %s is %s" % (n, n), d)
    m = m or turned or re.search(r"what ?(?:%%|percentage) is %s of %s" % (n, n), d)
    if m:
        a, b = float(m.group(1)), float(m.group(2))
        if turned:
            a, b = b, a
        if not b:
            raise Trouble("You can't take a percentage of nothing.")
        return "%s percent." % say(100 * a / b, 2)
    # ---- plain sums
    e = d
    for said, sign in [(r"multiplied by|times|\bx\b|\u00d7", "*"), (r"divided by|over|\u00f7", "/"), (r"plus|added to", "+"), (r"minus|subtract|take away|\u2212", "-"), (r"to the power of|raised to|\^", "**"), (r"squared", "**2"), (r"cubed", "**3"),
                       (r"(?:the )?square root of", "sqrt "), (r"modulo|mod\b|remainder of", "%"), (r"\bpi\b", "pi")]:
        e = re.sub(said, " %s " % sign, e)
    e = re.sub(r"\b(what is|what's|whats|calculate|compute|how much is|how much|equals?|the|result|of|sum|solve|work out|please)\b", " ", e)
    e = re.sub(r"\b(sqrt|factorial|sin|cos|tan|log|ln)\s+(-?\d+(?:\.\d+)?|pi)", r"\1(\2)", " ".join(e.split()))
    e = re.sub(r"(\d+)\s*!", r"factorial(\1)", e)
    e = re.sub(r"(\d+(?:\.\d+)?)\s*%(?!\s*[\d(])", r"(\1/100)", e)
    e = re.sub(r"(\d)\s*\(", r"\1*(", re.sub(r"\b([a-z]+\d*)\s*\(", r"\1(", e))
    if not re.search(r"\d|pi", e):
        raise Trouble("I need numbers for that.")
    try:
        r = work_out(ast.parse(e.strip(), mode="eval"))
    except ZeroDivisionError:
        raise Trouble("You can't divide by zero. The universe was very clear about it.") from None
    except Trouble:
        raise
    except Exception:
        raise Trouble("I can't work that out. Say it as a plain sum, for example 12 * 7.") from None
    return "%s." % say(r)
