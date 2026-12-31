"""spotify.py - music from the Spotify app on this Mac. Its owner installs it and logs in; Boop only presses the buttons.

  s = Spotify(store)
  await s.run(stop)                 keeps app/spotify alive: it passes the commands on and tells every change
  await s.play("some jazz")         -> (what went wrong or "", what plays now)
  s.pause()  s.next()  s.back()  s.set_volume(40)        s.now: what is on, or None. s.cover: the picture of its album

It works with the commands that Spotify's Mac app offers to every AppleScript, and needs no password, no key and no developer
account. Spotify's rules forbid voice control to programs that use its interface for developers, so nothing here touches that.
How a wish becomes a Spotify number:
  a name that was saved on the phone page   -> that playlist
  a style or a mood                         -> one of Spotify's own playlists (content/playlists.json)
  a singer or a band                        -> Wikidata keeps the Spotify number of every artist it knows
  "something like ...", "more like this"    -> Spotify's radio of that song or singer
  a song                                    -> Apple's song search knows title and artist, ListenBrainz knows the Spotify number. When it is down: every song that
                                               ever played here is remembered, and any other one is looked for in its singer's own list, without a sound
What leaves the house: the words for the singer or the song, to those three (free, without a key). Nothing is kept there about who asked.
The picture of the album comes from Spotify's own picture server, as in the app.
"""
import asyncio
import collections
import json
import logging
import os
import re
import statistics
import time
import unicodedata
from pathlib import Path

import cover
import web
from words import closest, spoken

log = logging.getLogger("spotify")
HERE = Path(__file__).resolve().parent
HELPER = HERE / "app" / "spotify"                         # built from app/spotify.swift
STYLES = json.loads((HERE / "content" / "playlists.json").read_text("utf-8"))["items"]
ADDRESS = re.compile(r"(?:^spotify:|open\.spotify\.com/(?:intl-[a-z]{2,5}/)?)(track|album|artist|playlist|show|episode)[:/]([A-Za-z0-9]{8,64})\b")
FILLER = re.compile(r"\b(please|for (me|us)|on spotify|from spotify|spotify|the song|the band|the singer|the artist|songs? (by|from|of)|something (by|from)|some|a bit of|a little|music (by|from)|musics?|playlists?|my|our|put on|play)\b")
ODD = re.compile(r"\b(remix|mix|version|live|karaoke|instrumental|covers?|sped up|slowed|tribute|acoustic|originally performed|kidz bop|lullab\w*|lullapop|rockabye|8.?bit)\b")
ART = re.compile(r"https://i\.scdn\.co/image/[0-9a-f]{20,80}")
LIKE = re.compile(r"^(?:(?:something|anything|songs?|music|stuff|more|some|tracks?|artists?|bands?|other|ones?|things?) )+(?:that (?:is|are|sounds?) )?(?:like|similar to)\b(.*)$"
                  r"|^(?:(?:something|more|some|other|a few) )?similar(?: (?:songs?|music|artists?|bands?|stuff|ones?|tracks?))?(?: to\b(.*))?$")
RADIO = re.compile(r"^(?:the |a )?(.+) radio$")
THIS = re.compile(r"(?:(?:this|that|it|these|what|what's|the|the current) ?)?(?:songs?|ones?|music|singer|band|artist|track)?(?: ?(?:that )?(?:is playing|playing|is on|plays|on))?(?: (?:right )?now)?")
MOMENTS = ((5, "sleep, lofi, piano, relax, chill, jazz"), (11, "coffee, happy, focus, pop, indie, 80s"), (17, "focus, lofi, pop, chill, indie, 80s"),
           (21, "dinner, jazz, pop, throwback, soul, chill"), (24, "chill, lofi, jazz, r&b, relax, piano"))          # until this hour: what fits, best first
PARTY = "party, throwback, pop, hip hop, dance, house"                                                                # Friday and Saturday from 5 PM
MISSING = "The Spotify app is not on the laptop yet. Tell them: install Spotify on the Mac and log in, then ask again. Until then you have calm sounds, such as rain or a fireplace."
FORBIDDEN = "macOS does not let you press Spotify's buttons yet. Tell them, on the Mac: System Settings, Privacy and Security, Automation, Beep Robot, and switch Spotify on."
ASKING = "It is not playing yet: the Mac is asking on its screen if Beep Robot may control Spotify. Tell them to click Allow there, only once. Then the music starts by itself."
QUIET = "Spotify got the wish, but nothing plays. Tell them to look at the Mac: maybe nobody is logged in to Spotify there."
STARTING = "The laptop's Spotify helper is just starting. Tell them to try again in a few seconds."
BRIEF = {MISSING: "Songs come from the Spotify app. Install it on the Mac and log in.", FORBIDDEN: "The Mac has to allow it: System Settings, Privacy, Automation.",      # the same for people who read it
         ASKING: "The Mac asks: may Beep Robot control Spotify? Please click Allow.", QUIET: "Nothing plays. Is somebody logged in to Spotify on the Mac?", STARTING: "One moment, please. Try again in a few seconds."}                         # on Boop's screen: two lines, 72 letters


def bare(text):
    """'The Weeknd & ROSALÍA' -> 'weeknd rosalia', to compare names."""
    text = unicodedata.normalize("NFKD", str(text).lower()).encode("ascii", "ignore").decode()
    return " ".join(w for w in re.sub(r"[^a-z0-9]+", " ", text.replace("'", "")).split() if w not in ("the", "and", "a"))


def title_only(text):
    """'Bohemian Rhapsody - Remastered 2011' -> 'Bohemian Rhapsody'. Live, acoustic and Taylor's versions keep their names."""
    return re.sub(r"(?: - | ?[(\[])(?:\d{4} |the |new )*(?:remaster|feat\b|ft\b|featuring\b|with |from |radio |single |album |original |mono\b|stereo\b|bonus |\d{4}\b).*$", "", text, flags=re.IGNORECASE).strip() or text


def address(text):
    """A link from Spotify's Share button -> spotify:playlist:..., or ''."""
    m = ADDRESS.search(str(text).strip())
    return "spotify:%s:%s" % m.groups() if m else ""


def style(said):
    """One of Spotify's own playlists for a style or a mood, or None."""
    low = " ".join(re.sub(r"[^\w\s&'-]", " ", said.lower()).split())
    words = {w: s for s in STYLES for w in s["say"]}
    if low in words:
        return words[low]
    rest = re.sub(r"\b(music|songs?|hits|playlist|vibes?|beats?|stuff|tunes?|mix|something|for|the|a|to|while|when|i'?m|we'?re|good|nice|best of|best)\b", " ", low)
    rest = " ".join(rest.split())
    if rest in words or not rest:
        return words.get(rest)
    parts = [w for w in sorted(words, key=len, reverse=True) if re.search(r"\b%s\b" % re.escape(w), rest)]
    left = rest
    for w in parts:
        left = re.sub(r"\b%s\b" % re.escape(w), " ", left)
    return words[parts[0]] if parts and not left.strip() else None        # "chill studying": every word of it is a style


def moment(now):
    """What fits this hour: ["dinner", "jazz", ...]"""
    return (PARTY if now.weekday() in (4, 5) and now.hour >= 17 else next(words for until, words in MOMENTS if now.hour < until)).split(", ")


async def _artist(name):
    """A singer or a band -> spotify:artist:... Wikidata knows about it, or ''."""
    data = await web.get_json("https://www.wikidata.org/w/api.php", {"action": "query", "generator": "search", "gsrsearch": name + " haswbstatement:P1902", "gsrlimit": 6, "prop": "info", "format": "json"}, keep=86400 * 30, seconds=5)
    ids = [p["title"] for p in sorted((data.get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 9))]
    if not ids:
        return ""
    data = await web.get_json("https://www.wikidata.org/w/api.php", {"action": "wbgetentities", "ids": "|".join(ids), "props": "claims|labels|aliases", "languages": "en|mul", "format": "json"}, keep=86400 * 30, seconds=5)
    best = None
    for e in (data.get("entities") or {}).values():
        names = [x["value"] for x in e.get("labels", {}).values()] + [x["value"] for row in e.get("aliases", {}).values() for x in row]
        claims = e.get("claims", {})
        number = next((c["mainsnak"]["datavalue"]["value"] for c in claims.get("P1902", []) if "datavalue" in c.get("mainsnak", {})), "")
        if number and bare(name) in map(bare, names) and (not best or len(claims) > best[0]):       # two with one name: the one the world has written more about
            best = (len(claims), number)
    return address("spotify:artist:" + best[1]) if best else ""


_down = {"until": 0.0}                                       # ListenBrainz did not answer: nobody asks it again before that


async def _song(title, artist, album):
    """A recording -> spotify:track:..., or ''. It gets three seconds, somebody is waiting for music."""
    try:
        if time.time() < _down["until"]:
            raise web.Trouble("resting")
        data = await asyncio.wait_for(web.get_json("https://labs.api.listenbrainz.org/spotify-id-from-metadata/json", {"artist_name": artist, "release_name": album, "track_name": title}, keep=86400 * 30, seconds=3), 3)
    except (web.Trouble, asyncio.TimeoutError):
        if time.time() >= _down["until"]:
            _down["until"] = time.time() + 600
            log.info("ListenBrainz does not answer: ten minutes without it")
        raise web.Trouble("The list of songs on the internet does not answer right now. Styles, moods and singers still work.") from None
    ids = data[0].get("spotify_track_ids") if isinstance(data, list) and data else None
    return address("spotify:track:" + ids[0]) if ids else ""


def _people(artist):
    """'Fred again.. & Skepta' -> the whole name and each single one"""
    return [artist] + [p for p in re.split(r"\s*(?:,|&|\bfeat\.?|\bfeaturing\b| x )\s*", artist) if p != artist and p]


LISTENED = 5                                             # after so many seconds a song has really played here, and is remembered
OTHER = re.compile(r"\b(acoustic|cover|demo|instrumental|karaoke|live|remix|slowed|sped up|unplugged)\b")        # behind the title: another song


def letters(title):
    """'Dreams - 2004 Remaster' -> 'dreams', but 'Cruise - Remix' -> 'cruiseremix', because that is another song.
    The helper writes the titles that it sees in the same way (letters() in app/spotify.swift), and a test compares the two."""
    title = "".join(c for c in unicodedata.normalize("NFKD", str(title)) if not unicodedata.combining(c)).lower()               # é -> e
    more = re.search(r"(?<=.) (?:- |[(\[]).*$", title)
    name = title[:more.start()] + "".join(sorted(set(OTHER.findall(more.group())))) if more else title
    return "".join(c for c in name if c.isalnum())


def key(title, artist):
    """Under this name a song is remembered: the same for Apple's 'Calm Down (with Selena Gomez), Rema & Selena Gomez' and Spotify's 'Calm Down, Rema'."""
    return "%s|%s" % (letters(title), letters((_people(artist) + [artist])[1]))


def choose(want, songs):
    """What did they mean? -> (the singer or "", the songs that fit, best first). songs: [(title, artist, album)] as Apple's search sorts them."""
    said, wish = bare(want), set(bare(want).split())
    short = lambda title: bare(re.sub(r"[(\[].*?[)\]]| - .*$", " ", title)) or bare(title)
    singers = [p for _, artist, _ in songs for p in _people(artist) if bare(p) == said]
    if len(singers) > sum(short(t) == said for t, _, _ in songs):                    # "Queen" is a band, "Espresso" is a song
        return singers[0], [s for s in songs if any(bare(p) == said for p in _people(s[1]))]
    often = collections.Counter((short(t), bare(_people(a)[-1 if len(_people(a)) == 1 else 1])) for t, a, _ in songs)
    rows = []
    for i, (title, artist, album) in enumerate(songs):
        words = set(short(title).split())
        if words & wish:
            odd = set(m.group() for m in ODD.finditer(("%s %s %s" % (title, artist, album)).lower())) - set(want.lower().split())
            main = [bare(p) for p in _people(artist)]
            rows.append(((bool(odd), not words <= wish, not any(set(m.split()) <= wish for m in main if m), -max(often[(short(title), m)] for m in main), i), (title, artist, album)))
    return "", [s for _, s in sorted(rows)]


async def search(said, known=None):
    """Their words -> (address, name to say, "artist" or "song"), or None when nobody knows it. known: the songs that played here, key() -> number, and the singers, "@coldplay" -> number.
    "hunt": only the singer's address could be found, and the song has to be looked for in their list."""
    known = {} if known is None else known

    async def singer_of(name):
        who = "@" + letters(name)
        found = "spotify:artist:" + known[who] if who in known else await _artist(name)
        if found and len(who) > 1:
            known[who] = found[15:]
        return found

    want = " ".join(re.sub(r"\s+by\s+", " ", " %s " % said).split())
    data = await web.get_json("https://itunes.apple.com/search", {"term": want, "entity": "song", "limit": 15, "country": "US"}, keep=86400 * 30, seconds=5)
    singer, songs = choose(want, [(r.get("trackName", ""), r.get("artistName", ""), r.get("collectionName", "")) for r in data.get("results", [])])
    if singer:
        try:
            found = await singer_of(singer)
        except web.Trouble:                                  # busy: then one of their songs has to do
            found = ""
        if found:
            return found, singer, "artist"
    for title, artist, album in songs[:3]:
        name, number = "%s by %s" % (title, artist), known.get(key(title, artist))
        if number:
            return "spotify:track:" + number, name, "song"
        try:
            found = await _song(title, artist, album)
        except web.Trouble:
            found = await singer_of(artist) or await singer_of((_people(artist) + [artist])[1])
            if not found:
                raise
            return found, name, "hunt"
        if found:
            return found, name, "song"
    return None


class Spotify:
    def __init__(self, store, helper=None):
        self.store, self.helper = store, helper or ([] if os.environ.get("ROBOT_SILENT") else [str(HELPER)])          # a test never touches the real app
        self.app, self.now, self.volume, self.failed = "", None, None, None            # app: "" (not known yet), missing, closed or open
        self.process, self.since, self.changed = None, 0.0, asyncio.Event()
        self.part, self.sent, self.starting = 1.0, 1.0, False                        # how loud it may be now; what the helper knows about that
        self.recent, self.cover, self.painting, self.denied = [], None, None, ""             # denied: "", FORBIDDEN or ASKING
        self.told = self.begun = 0.0                                                 # when the app said the last time what is on, and that a new list is there
        self.zeros = collections.deque(maxlen=5)                                     # when this song would have begun, from its last exact answers (seconds since 1970)
        self.list = ""                                                               # the list that the brain has started last: after a dance it goes on
        self.listeners = []                                                          # told when something changes

    @property
    def book(self):
        book = self.store.doc("spotify", {})
        book.setdefault("names", {})
        book.setdefault("found", {})
        book.setdefault("known", {})
        return book

    # ---------------------------------------------------------------- the helper program
    async def run(self, stop):
        """Keep the helper alive. Without it (not built yet) there is simply no Spotify."""
        while not stop.is_set():
            if self.helper and Path(self.helper[0]).exists():
                self.sent = 1.0
                self.process = await asyncio.create_subprocess_exec(*self.helper, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
                reading, ending = asyncio.ensure_future(self._read(self.process)), asyncio.ensure_future(stop.wait())
                await asyncio.wait({reading, ending}, return_when=asyncio.FIRST_COMPLETED)
                process, self.process = self.process, None
                for job in (reading, ending):
                    job.cancel()
                if process.returncode is None:
                    try:
                        process.stdin.close()                                        # it sets the old volume again and goes
                        await asyncio.wait_for(process.wait(), 3)
                    except (asyncio.TimeoutError, OSError):
                        process.kill()
            try:
                await asyncio.wait_for(stop.wait(), 30)
            except asyncio.TimeoutError:
                pass

    def _send(self, line):
        if self.process and self.process.returncode is None:
            try:
                self.process.stdin.write((line + "\n").encode())
                return True
            except (BrokenPipeError, ConnectionResetError, RuntimeError):
                pass
        return False

    async def _read(self, process):
        async for raw in process.stdout:
            try:
                self._heard(json.loads(raw))
            except (ValueError, AttributeError):
                continue

    def _heard(self, m):
        if "app" in m:
            self.app = m["app"]
            if self.app == "open":
                self._send("look")
            else:
                self.now = None
        elif "failed" in m:
            self.failed, self.denied = m, {-1743: FORBIDDEN, -1744: ASKING}.get(m.get("code"), self.denied)
            log.info("Spotify did not take %s: %s", m["failed"], m.get("code"))
        elif "clock" in m:
            zero = float(m["when"]) - float(m["clock"])
            if self.zeros and abs(zero - statistics.median(self.zeros)) > 0.4:       # somebody has moved the song: the old answers say nothing any more
                self.zeros.clear()
            self.zeros.append(zero)
            self.changed.set()                                                       # no news for the screens
            return
        elif "state" in m:
            self.app, old, self.told = "open", self.now or {}, time.time()
            self.begun = self.told if m.get("new") else self.begun
            if m.get("title"):
                same, at, plays = old.get("id") == m.get("id"), float(m.get("at") or 0), m["state"] == "playing"
                steady = same and plays and old.get("playing") and abs(self.at() - at) < 1.5     # it only looked: then the clock on the screens does not jump about
                self.now = {k: m.get(k, old.get(k, "") if same else "") for k in ("title", "artist", "album", "id", "art")}
                self.now.update(title=title_only(self.now["title"]), length=float(m.get("length") or 0), at=old["at"] if steady else at, playing=plays)
                self.since = self.since if steady else self.told
                if not same and str(self.now["id"]).startswith("spotify:track:"):
                    self.recent = [r for r in self.recent if r["id"] != self.now["id"]][-9:] + [{k: self.now[k] for k in ("title", "artist", "id")}]
                if same and plays and at >= LISTENED:
                    self._remember()
                if not self.now["art"] and "volume" not in m:
                    self._send("look")                                               # the message of the app has no picture and no volume
                elif ART.fullmatch(str(self.now["art"])) and self.now["art"] != self.painting:
                    self.painting = self.now["art"]
                    self.painter = asyncio.ensure_future(self._paint(self.painting))
            elif m["state"] == "stopped":
                self.now = None
            elif self.now:
                self.now["at"], self.now["playing"], self.since = self.at(), m["state"] == "playing", time.time()
            if "volume" in m:
                self.denied = ""
                if self.volume is None or abs(self.volume - m["volume"]) > 1:         # 20 instead of 19
                    self.volume = int(m["volume"])
            self.set_part(self.part)
        self._news()

    def _remember(self):
        """Every song that really played here (not only for a moment) can be found again without the internet. Only its name and its number are kept, not when it played."""
        known, name = self.book["known"], key(self.now["title"], self.now["artist"])
        if self.now["id"].startswith("spotify:track:") and "" not in name.split("|") and known.get(name) != self.now["id"][14:]:           # no podcast and no advertisement
            known[name] = self.now["id"][14:]
            while len(known) > 3000:
                known.pop(next(iter(known)))
            self.store.save("spotify")

    def _news(self):
        self.changed.set()
        for tell in self.listeners:
            tell()

    async def _paint(self, art):
        """The picture of the album. When the next song has already begun, nobody needs it any more."""
        try:
            data = await web.get(art, keep=0, seconds=8)
            web._cache.pop(art, None)
            small, page = await cover.make(data)
        except (web.Trouble, ValueError, OSError) as e:
            log.info("no picture of the album: %s", e)
            return
        if art == self.painting:
            self.cover = {"id": art[-16:], "small": small, "page": page}
            self._news()

    # ---------------------------------------------------------------- what is on
    @property
    def ready(self):
        return self.app in ("open", "closed") and self.process is not None

    @property
    def playing(self):
        return bool(self.now and self.now["playing"])

    def at(self):
        """Seconds into the song."""
        if not self.now:
            return 0.0
        at = self.now["at"] + (time.time() - self.since if self.now["playing"] else 0)
        return max(0.0, min(at, self.now["length"] or at))

    @property
    def picture(self):
        """The cover of the song that is on, or None while it is not there yet."""
        return self.cover if self.cover and self.now and self.now["art"][-16:] == self.cover["id"] else None

    def hint(self):
        """For the screens: why there are no songs. '' when all is well."""
        if self.app in ("", "missing"):
            return BRIEF[MISSING]
        return BRIEF[self.denied] if self.denied else ""

    def picks(self, now, most=6):
        """What the screens offer: their own playlists first, then what fits the hour. [(what to ask for, its name on a button)]"""
        own = list(self.book["names"])[::-1][:3]
        rest = [w for w in moment(now) if w not in own]
        return [(w, "R&B" if w == "r&b" else w[:1].upper() + w[1:]) for w in (own + rest)[:most]]

    def text(self):
        return "%s by %s" % (self.now["title"], self.now["artist"]) if self.now and self.now["artist"] else self.now["title"] if self.now else ""

    # ---------------------------------------------------------------- the buttons
    async def until(self, right, seconds):
        """Wait until this is so. False when it takes too long."""
        end = time.monotonic() + seconds
        while not right():
            left = end - time.monotonic()
            if left <= 0:
                return False
            self.changed.clear()
            try:
                await asyncio.wait_for(self.changed.wait(), left)
            except asyncio.TimeoutError:
                return right()
        return True

    async def _press(self, line, right, seconds):
        """Press a button and wait until the app says that it happened. Returns what went wrong, or ''."""
        if self.app == "missing" or not (self.helper and Path(self.helper[0]).exists()):
            return MISSING
        self.failed = None
        if not self._send(line):
            return STARTING
        if await self.until(lambda: right() or self.failed or self.app == "missing", seconds) and not self.failed and self.app != "missing":
            return ""
        return MISSING if self.app == "missing" else self.denied if self.failed and self.failed.get("code") in (-1743, -1744) else QUIET

    async def play(self, what="", seconds=15):
        """Play what they said; nothing said means: go on. -> (what went wrong or "", what plays now)"""
        begin = time.monotonic()
        if self.app == "missing" or not self.helper:
            return MISSING, ""
        if not what.strip() and self.now:
            return await self._press("play", lambda: self.playing, 5), self.text()
        found = await self.find(what)
        if not found:
            return "You can't find that on Spotify. Say so, and offer something close: a style, the singer, or another song. They can also save any playlist under a name on the phone page.", ""
        where, name, kind = found
        before, was, asked = (self.now or {}).get("id"), self.at(), time.time()      # an answer about the song before may still be on its way
        self.starting = True                                                         # so that it already begins as quiet as it has to be
        self.set_part(self.part)
        try:
            title = letters(name.rsplit(" by ", 1)[0]) if kind == "hunt" else ""
            problem = await self._press("hunt %s %s" % (where, title) if title else "track " + where, (lambda: self.playing and self.begun > asked) if where.startswith(("spotify:playlist:", "spotify:artist:", "spotify:station:")) else
                                        lambda: self.playing and self.told > asked and (self.now["id"] != before or before == where or self.now["at"] < was - 1),
                                        max(3, seconds - (time.monotonic() - begin)))
        finally:
            self.starting = False
            self.set_part(self.part)
        self.list = self.list if problem else "" if where.startswith("spotify:track:") else where
        if kind == "hunt" and not problem and (not title or letters(self.now["title"]) != title):
            name = "songs by %s, because the exact song can't be looked up right now" % name.rsplit(" by ", 1)[1]
        return problem, name

    def open(self):
        """The app needs some seconds to start. Whoever knows early that he will need it can say so."""
        if self.app == "closed":
            self._send("open")

    async def dance(self, where, second, inside="", seconds=15):
        """A song from one exact second on, because somebody dances to it (dance.py), or because it was interrupted for that. inside: the list that it comes from.
        True when it plays there. From then on exact() knows where it is. After so many seconds it gives up: an app that is still closed needs more of them."""
        self.zeros.clear()
        self.starting = True
        self.set_part(self.part)
        there = False
        try:
            problem = await self._press(("dance %s %.2f %s" % (where, second, inside)).strip(), lambda: bool(self.zeros), seconds)
            there = not problem and bool(self.zeros)
        finally:
            if not there:                                                            # it takes too long, or nobody wants it any more: then it must not begin later, out of nowhere
                self._send("pause")
            self.starting = False
            self.set_part(self.part)
        return there

    def where(self):
        """Ask the app at which second the song is. exact() knows it a moment later."""
        self._send("where")

    def exact(self):
        """The second of the song right now, to a few hundredths: the middle of its last answers. None when nothing plays."""
        return time.time() - statistics.median(self.zeros) if self.zeros and self.playing else None

    def pause(self):
        """Quiet. Also when a song is only just coming: then it does not begin any more."""
        was = self.playing or self.starting
        if was:
            self._send("pause")
        if self.starting:
            self.failed = {"failed": "pause"}
            self.changed.set()
        return was

    def next(self):
        return bool(self.now) and self._send("next")

    def back(self):
        """The button of every player: the song from the beginning, or the one before if it has just begun."""
        return bool(self.now) and self._send("back")

    def before(self):
        """'The previous song': really that one."""
        return bool(self.now) and self._send("before")

    def again(self):
        return bool(self.now) and self._send("again")

    def set_volume(self, percent):
        """The volume of the Spotify app, 0 to 100."""
        self.volume = max(5, min(100, round(percent)))
        self._send("volume %d" % self.volume)
        return self.volume

    def set_part(self, part):
        """Step back while somebody talks: 0.12 is a whisper, 1 is normal. The helper remembers the volume that the person chose."""
        self.part = max(0.0, min(1.0, part))
        wanted = self.part if self.playing or self.starting else 1.0
        if (abs(wanted - self.sent) >= 0.02 or wanted == 1.0 != self.sent) and self._send("part %d" % round(wanted * 100)):
            self.sent = wanted

    # ---------------------------------------------------------------- finding
    async def find(self, said):
        """Their words -> (address, name, kind) or None. kind: saved, style, artist, song or radio."""
        if address(said):
            return address(said), "that link", "saved"
        said = " ".join(spoken(said).split())[:120]
        low, names, found = said.lower(), self.book["names"], self.book["found"]
        name = closest(re.sub(r"\b(my|our|the|playlist|music|play|on spotify)\b", " ", low).strip(), names, 0.8) if names else None
        if name:
            return names[name]["address"], "the playlist %s" % name, "saved"
        words = " ".join(re.sub(r"\b(play|put on|please|on spotify|spotify|me|us|for|just)\b|[.,!?]", " ", low).split())
        like, radio = LIKE.match(words), RADIO.match(words)
        if like and " by " in low:                                                   # "Something Like That by Tim McGraw" is a song
            hit = await search(low, self.book["known"])
            if hit and bare(hit[1]).startswith(bare(low.split(" by ")[0])):
                return hit
        if like or radio:
            hit = await self._radio(" ".join(next((g for g in (like or radio).groups() if g), "").split()), bool(radio))
            if hit or like:                                                          # "On the Radio" is a song, too
                return hit
        plain = " ".join(FILLER.sub(" ", low).split())
        s = style(low) or style(plain)
        if s:
            return "spotify:playlist:" + s["id"], s["name"], "style"
        if not plain or re.fullmatch(r"music|(the )?radio|something( good| nice| fun| cool)?|anything|whatever|songs?|a song|surprise( me| us)?|you (choose|pick|decide)|your choice|something you like", plain):
            s = style(moment(self.store.now())[0])                                    # they leave it to the robot: something for this hour
            return "spotify:playlist:" + s["id"], s["name"], "style"
        if plain in found:
            return tuple(found[plain])
        hit = await search(plain, self.book["known"])
        if hit and hit[2] != "hunt":
            found[plain] = list(hit)
            while len(found) > 300:
                found.pop(next(iter(found)))
            self.store.save("spotify")
        return hit

    async def _radio(self, base, only_singers=False):
        """Similar music: "something like Espresso", "more like this", "Coldplay radio". Spotify has a radio for every song and every singer. A style has its playlist."""
        if THIS.fullmatch(base) and not only_singers:
            number = str(self.now["id"]) if self.now else ""
            return ("spotify:station:" + number[8:], "music like " + self.now["title"], "radio") if number.startswith("spotify:track:") else None
        found = await self.find(base)
        if not found or found[2] == "style" or only_singers and found[2] != "artist":
            return found if found and found[2] == "style" else None
        return ("spotify:station:" + found[0][8:], "music like " + found[1], "radio") if found[0].startswith(("spotify:track:", "spotify:artist:")) else found

    async def save(self, name, link):
        """Keep a playlist, an album or a song under a name. -> (what went wrong or "", its title)"""
        where, name = address(link), " ".join(re.sub(r"[^\w\s&'-]", " ", spoken(name).lower()).split())[:30]
        if not where:
            return "That is not a Spotify link. In Spotify: Share, Copy link.", ""
        try:
            title = (await web.get_json("https://open.spotify.com/oembed", {"url": "https://open.spotify.com/%s/%s" % tuple(where.split(":")[1:])}, seconds=5))["title"][:60]
        except (web.Trouble, KeyError, TypeError):
            title = ""
        name = name or " ".join(re.sub(r"[^\w\s&'-]", " ", title.lower()).split())[:30]
        if not name:
            return "Give it a name, such as: gym.", ""
        self.book["names"][name] = {"address": where, "title": title or name}
        while len(self.book["names"]) > 40:
            self.book["names"].pop(next(iter(self.book["names"])))
        self.store.save("spotify")
        return "", title or name

    def drop(self, name):
        gone = self.book["names"].pop(name, None)
        self.store.save("spotify")
        return bool(gone)
