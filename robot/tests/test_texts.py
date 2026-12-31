"""Tests the packs of small texts (content/*.json): enough of them, none twice, fit to be spoken. And that no game and no show is left, or offered. Silent.
Run: .venv/bin/python tests/test_texts.py"""
import asyncio, collections, datetime as dt, json, re
from pathlib import Path
from pretend import brain, check, done, store
import powers, shows, soul, words

HERE = Path(__file__).resolve().parent.parent
C = lambda name: json.loads((HERE / "content" / (name + ".json")).read_text("utf-8"))
flat = lambda text: " ".join(str(text).split())


def strings(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for k, v in x.items():
            yield from (() if k in ("say", "from", "about", "id", "link") else strings(v))          # what people may say, where it was read, notes for people
    elif isinstance(x, list):
        for v in x:
            yield from strings(v)


least = {"fun_facts": 80, "tongue_twisters": 25, "icebreakers": 60, "fortune": 30, "bedtime_seeds": 20, "words_of_the_day": 60, "kind_words": 40, "robot_thoughts": 60, "calm": 30}
for name, n in least.items():
    items = C(name)
    keys = [json.dumps(i["word"] if name == "words_of_the_day" else i).lower() for i in items]
    twice = [k for k, c in collections.Counter(keys).items() if c > 1]
    check("%s: %d texts (at least %d), none twice" % (name, len(items), n), len(items) >= n and not twice, twice)
files = sorted(p.stem for p in (HERE / "content").glob("*.json"))
odd = [(f, s) for f in files for s in strings(C(f)) if flat(words.spoken(s)) != flat(s) or not s.strip() or s != s.strip()]
check("every text in %d files can be spoken as it is" % len(files), not odd, odd[:4])
dull = [(f, s) for f in files for s in strings(C(f)) if re.search(r"\b(as an ai)\b", s, re.IGNORECASE)]
check("no words that do not belong here", not dull, dull[:4])
ends = [(f, s) for f in least if f != "words_of_the_day" for s in C(f) if s[-1] not in ".!?" or len(s) > 170]
check("whole sentences of at most 170 letters", not ends, ends[:4])
long_ = [s for s in C("calm") if len(s) > 30]
check("the calm words fit into one line on Boop's screen", not long_, long_)
form = [w for w in C("words_of_the_day") if set(w) != {"word", "meaning", "example"} or w["example"][-1] not in ".!?"]
check("words of the day: meaning and example", not form, form[:2])

# ---- the games were taken out on 2026-12-27
GAME = re.compile(r"trivia|riddle|\bquiz|twenty questions|guess the number|would you rather|scavenger|name that tune|two truths|story relay|simon|freeze dance|let'?s play|tiny mission|\bscores?board", re.IGNORECASE)
p = brain([dt.datetime(2027, 1, 4, 9, 0, tzinfo=store.ZONE)])
tools = {t["name"]: json.dumps(t) for t in p.listing()}
left = {n: GAME.findall(t) for n, t in tools.items() if GAME.search(t) and not (n == "events" and set(x.lower() for x in GAME.findall(t)) == {"trivia"})}          # trivia night in a bar is fine
check("no tool is a game or offers one (%d tools)" % len(tools), "game" not in tools and not left, left)

# ---- the ten shows were taken out on 2026-12-30
check("no tool is a show", "show" not in tools and not any(hasattr(shows, x) for x in ("SHOWS", "ACTS", "perform")), sorted(tools))
no = {k: asyncio.run(p.fun(k)) for k in ("a show", "magic show", "perform something")}
check("whoever asks for a show gets a friendly no", all("no shows" in x and "friendly" in x for x in no.values()) and "Not a show" in tools["fun"], no)
check("hit em with it: the voice cloud is told what that means", "Hit em with it!" in tools["dance"] and "Crank That" in tools["dance"], tools["dance"])
check("he knows three dances and says so: no others", all(x in tools["dance"] for x in ("Renegade", "Corvette Corvette", "Crank That", "no others")), tools["dance"])
check("\"show me a fact\" is no wish for a show", "no shows" not in asyncio.run(p.fun("show me a fun fact")))
check("no points for shows", "show" not in soul.POINTS)
SHOW = re.compile(r"\bget ready: |love letter|mood lamp|birthday show|now on stage|pick a show|\bendshow\b|\bstage: magic", re.IGNORECASE)
left = [(f, l.strip()[:120]) for f in ("app/remote.html", "app/screen.html", "app/character.txt", "README.md", "powers.py", "remote.py") for l in (HERE / f).read_text("utf-8").splitlines() if SHOW.search(l)]
check("no page, no paper and no tool offers one", not left, left)

check("no kind of fun is a game", not {"mission", "riddle", "game"} & set(powers.Powers.FUN), powers.Powers.FUN)
check("no points for games", "game" not in soul.POINTS)
offers = [(f, l.strip()[:120]) for f in ("app/remote.html", "app/screen.html", "app/character.txt") for l in (HERE / f).read_text("utf-8").splitlines() if GAME.search(re.sub(r"Trivia and karaoke|trivia and karaoke", "", l))]
check("the personality has room in the maker's app", len((HERE / "app" / "character.txt").read_text("utf-8").strip()) <= 2000)
check("the pages and the personality offer none", not offers and "never offer one" in (HERE / "app" / "character.txt").read_text("utf-8"), offers)
sparks = [p._spark(p.store.now(), n) for n in range(60)]
check("it does not start one by itself", all(s and not GAME.search(s) for s in sparks), [s for s in sparks if GAME.search(s)][:2])
done()
