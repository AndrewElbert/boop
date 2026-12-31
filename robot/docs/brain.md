# The brain

How the Python program works, for a coding agent who wants to change it. Start with [../AGENTS.md](../AGENTS.md). File names without a folder are in `robot/`.

Contents: [One question from start to end](#one-question-from-start-to-end) · [An old tool should know more](#an-old-tool-should-know-more) · [A new tool](#a-new-tool) · [A new button on the phone page](#a-new-button-on-the-phone-page) ·
[Something new on Boop's screens](#something-new-on-boops-screens) · [Asking the internet](#asking-the-internet) · [Sound](#sound) · [Texts](#texts) · [What it keeps](#what-it-keeps) ·
[The stage and Bluetooth](#the-stage-and-bluetooth) · [Tests](#tests) · [Which file does what](#which-file-does-what)

## One question from start to end

1. `service.py` starts every part as a task of its own (`parts`). A part that crashes is written to the log and starts again. There is one process and one asyncio loop, so nothing may block it:
   slow work goes into `asyncio.to_thread` or a program of its own.
2. `link.py` holds the line to the cloud and answers `tools/call` with `Powers.call(name, arguments)`.
3. `Powers.call` finds the method, turns the arguments into the right types (the cloud sends numbers as text, lists instead of words, or leaves things out), waits at most `seconds`,
   and cuts the answer to about 1,000 bytes. It never raises: the cloud always gets a sentence.
4. The method returns **text for a language model, not for a person**: facts, and what to do with them. "Tell them only what they asked for, in one or two sentences." A tool that did nothing says so first ("Nothing was changed"), or the model tells the good news anyway: once he said "Timer cancelled!", and it still ran. What an action means, `words.which_action` knows, from a fixed list and never by likeness.
5. Everybody in `powers.listeners` hears about the call. `remote.py` uses that to open the matching page on Boop's screens (`panel.PAGE_OF`).

## An old tool should know more

Most wishes end here: people ask something that an old tool nearly answers. Where each answer is made:

| Tool | Made in |
| --- | --- |
| `weather` | `outlook.special`, and when nothing matches there, `web.weather`. All numbers come from `web.forecast`. In `special` the first match wins ("dry" means rain, "outside" means a walk), so a new question goes above those. The cloud often leaves `when` empty: does your number belong into the plain answer, too? |
| `trains` · `nearby` · `events` | `mbta.answer` · `nearby.find` · `Outings.answer`, the restaurant in `spots.py` |
| `my_day` · `hello` · `morning_quote` | `day.plan`, `agenda.py` · `Powers.hello`, `day.important`, `soul.py` · `Morning.answer` |
| `remind`, `reminders` | `clock.py`. What people say about time: `times.py`. "Tell me when ...": `watch.start` |
| `remember`, `recall`, `message` · `logbook` · `lists` | `memory.py` · `Logbook.did`, `ask`, `every` · in `powers.py` itself |
| `help_now` · `calculate` | `guide.answer` with `content/guide.json` · `sums.answer` |
| `news` · `sports` · `look_up` | `web.news` · `web.sports` · `web.wikipedia` and its neighbors |
| `music`, `sound`, `voice` | `powers.order` decides what is meant, then `spotify.py` and `room.py` |

1. **Look what it answers today**, with the box below. Many of these functions take the **first line whose words match**, so a new question often ends in an old drawer. The new line has to stand before the one that catches it too.
2. Put the new word into the tool's description in `powers.py` as well (`when="... Or a question: rain, wear ..."`). That text is all the cloud knows.
3. A new number from a service: the question in the module, and the pretended answer in `tests/pretend.py`.
4. Test both sides: what it has to catch, and what it has to leave alone. "Stop the music" is an order, "Don't Stop Believin'" is a song.

The real answer of a tool, without the cloud and without sound:

```bash
cd ~/homelab/robot && ROBOT_SILENT=1 ROBOT_DATA="$(mktemp -d)" .venv/bin/python -c '
import asyncio, clock, powers, room, soul, store
s = store.Store(); r = room.Room(s)
p = powers.Powers(s, r, clock.Clock(s, r), soul.Soul(s))
print(asyncio.run(p.call("weather", {"place": "Boston"})))'
```

## A new tool

First ask yourself if an old tool can do it. Every tool costs room: the test allows 32 tools and 20,000 bytes for the whole list, 31 are taken (the cloud sees 30 until messages to a phone are set up, `to_phone`), and the cloud chooses worse when there are more.

```python
@power("When somebody wants to know how much battery is left in something. Never guess.",       # the cloud decides by this text alone
       what="The thing, in one or two words, such as: robot, laptop.")
async def battery(self, what: str) -> str:
    left = await somewhere.battery(what)                       # the work belongs into a module, powers.py only connects
    self.done("look", "battery")                               # the diary, and points for its level
    return "The battery is at %d %%. Tell them in one short sentence." % left
```

- The description says **when** to call it, in the words people use, and what never to do. Give two or three examples in each argument.
- The answer must ask for words ("Tell them ..."). `powers.TALKS` is what the test looks for. Put the most important thing first: the end is what gets cut.
- What a person says goes through `words.person_name`, `words.spoken` or `words.closest`. Times go through `clock.parse_when`.
- Trouble is `raise web.Trouble("a sentence the robot can say")`. Say what is the matter. Never make something up instead.
- Is there a screen for it? Add the tool to `panel.PAGE_OF`.
- Test: a few lines in `tests/test_powers.py` (`say("words|that must be there", "battery", what="robot")`), the rest in the module's own test with `pretend.brain`.
- Try the real answer with the box above. Then `./robot again`: the cloud reads the list of tools once per connection. If Boop does not use the new tool by itself, it often helps to say when in `app/character.txt`.
  The owner has to paste that text into the StackChan World app, so collect such changes and ask once.

## A new button on the phone page

`remote.py` is the server, `app/remote.html` the page (one file, nothing loaded from outside), `app/screen.html` the big screen. All messages stand in [../android/README.md](../android/README.md), chapter 4.

1. The page sends `{"do": "NAME", ...}`. In `remote.py` that is the method `do_NAME(self, m)`. Read text with `_words(m, "field", longest)`. Raise `Sorry("a sentence")` when it cannot be done.
   Whatever it returns appears as a note on the page.
2. What the page should show belongs into `state()`. It is sent only when something changed, at most five times a second.
3. Boop's real screens may send only what stands in `Remote.MAY`.
4. The pages are read from the disk for every visitor: a change in the HTML is there after a reload. A change in `remote.py` needs `./robot again`.
5. `tests/test_remote.py` runs all pages in a stand-in for the browser and presses every button. `tests/test_phone_doc.py` fails until the command stands in `android/README.md`.
6. The face is drawn by the same code in `remote.html` and `screen.html`. A test compares them: change both.

## Something new on Boop's screens

The brain thinks, the chip only shows. `panel.py` makes one small message for each subject, `boop/src/read.cpp` puts it into the fixed boxes of `boop/src/know.h`, a page draws it.

1. `panel.py`: a function that returns `{"t": "subject", ...}`, and a place in `everything()`. Every text through `clip(text, size)`, with the size of the box in `know.h` (bytes, with one for the end).
2. `boop/src/know.h`: the box. `boop/src/read.cpp`: fill it. `boop/src/pages.cpp` or `weekend.cpp`: draw it.
3. A command back from the screen (`{"do": ...}`) is a method `do_...` in `remote.py` and a word in `Remote.MAY`.
4. While he speaks, his chip has the least time, so nothing goes out then that can wait (`_waits` in `remote.py`). A new message waits, too, unless `_waits` names it.
5. `tests/test_panel.py` reads both programs and fails when a name is missing on one side. Then `boop/build.sh`, `node boop/tools/check.mjs`, pictures. More in [../boop/README.md](../boop/README.md).

## Asking the internet

- Always `web.get`, `web.get_json`: they remember answers, give up after a few seconds, and hand back an old answer when the new one fails (`old_ok` says how old it may be; never for trains). Tests replace them (`pretend.NET`).
- Slow is the first question to a website: the name, the line and the keys take longer than the answer. So `web.py` keeps a line open for 55 seconds. A website hangs up when nobody asks: the events' list after 5 seconds, the MBTA after 60, Open-Meteo after 75.
- What people ask for most is already on its way when he hears his name: the weather, the warnings, their own trains, and the weather of the town that they asked about last (`powers.py`).
- A town without a state is the one next door (`find_place` in `web.py`): the service only knows which one is the biggest, and for Quincy it says Illinois.
- Who makes people wait? `./robot log 2000 | grep "he speaks"` says for each answer how long it took, and how much of that was the cloud, and how much a tool. Compare an old way and a new one in turns, not one after the other: a website remembers what it was just asked.
- Only free services without an account or a key. What leaves the house is the question, never a name, an address or who asked. Say it at the top of the module.
- Known moods: the MBTA allows 20 questions a minute without a key. Wikidata and Wikipedia sometimes say "too busy" in an answer that looks good (`get_json` knows). ListenBrainz was down for hours on
  2026-12-28 (`spotify.py` has two other ways). OpenStreetMap wants one question a second and is often slow. macOS's own `/usr/bin/curl` and Python 3.9 know old certificates: never switch the check off,
  use the Python in `.venv`.
- Nobody may ask Spotify's interface for developers: its rules forbid voice assistants. `spotify.py` only uses the commands of the Mac app.

## Sound

- `room.py` decides, `audio.py` plays. `await room.say(text, style)`, `await room.effect(name)`. Never call `afplay` or `say` yourself: two voices would overlap, and many players at once stop `coreaudiod`.
- Songs and calm sounds get quiet while somebody talks (`duck`), glide back, and fade at bedtime.
- `ROBOT_SILENT=1` keeps the timing and makes no noise. All tests set it.
- Effects and calm sounds are computed by `synth.py`. After a change raise `VERSION`, or the old file stays. What is missing is made two minutes after the brain's start (`sounds` in `service.py`), so nobody has to wait for it.
- The voices are those of macOS. The robot wakes best to the voice Moira saying "Hi, Stack Chan" (`style="call"`). Samantha and Daniel were not understood.
- In a text for the Mac's voice a line break is a pause.

## Texts

| Pack | Rule |
| --- | --- |
| `content/mornings.json` | 467 quotes from 93 old books, each with a goal. Every quote must pass `./robot quotes`, which compares it with the book and writes `content/mornings.checked`. The test fails without that |
| `content/calm.json` | a few calm words for a screen on which nothing waits. At most 30 letters, or they don't fit |
| `content/spots.json` | restaurants. Copy an entry. Hours, dish and source must be real. `spots.py` asks the city's list of licenses once a week |
| `content/guide.json` | first aid and trouble at home. Every entry has its official source in `from`. Nothing from memory |
| `content/playlists.json` | which of Spotify's playlists fits a style or a mood |
| `content/big_days.json` | days when the whole town is out, each with its source |
| `content/mbta.json` | lines and stations of the T |
| the others | lists of short lines, fit to be spoken. `tests/test_texts.py` checks length, doubles and tone |
| `app/character.txt` | the personality. It works only after the owner pasted it into the StackChan World app (phone page: Memory, Boop, Show the text) |

## What it keeps

`store.doc("name", {})` is a live dictionary, `store.save("name")` writes `data/name.json`. A copy of each day is kept in `data/backups/` for two weeks. Everything in `data/` is private: look at the shape in the code, not
at the content.

| File in `data/` | Whose |
| --- | --- |
| `settings` | home town, train stops, minutes on foot, volume: `powers.py`, `mbta.py`, `room.py` |
| `reminders` | `clock.py`. Also what `watch.py` watches (`kind: watch`) |
| `memory`, `people` | `memory.py` |
| `messages`, `lists`, `old_lists`, `told` | `powers.py`, `day.py` |
| `logbook`, `soul`, `dreams`, `seen_dreams`, `decks` | `logbook.py`, `soul.py`, `words.py` (which joke was told already) |
| `morning`, `spots`, `spotify` | `morning.py`, `spots.py`, `spotify.py` |
| `diary/DAY.jsonl` | what it did, one line each: `store.log(kind, text)` |
| `remote.key`, `robot.key` | the keys of the phones and of Boop. Never show them |
| `health.db` | every minute of Boop for a month, every day for ever, and all trials: `health.py`, `trials.py`. Only numbers and names of parts. Never write into it by hand |
| `status.json`, `pulse.json`, `live.sock` | how it is right now, for `./robot status`, `./robot pulse` and `tests/talk.py` |

Outside of it: `~/homelab/secrets/mcp-endpoint.txt` (the access point), `calendars.txt`, `phone-alerts.txt`. The log is `~/homelab/logs/robot.log`; a filter takes the address out of every line.

## The stage and Bluetooth

The head, the face and the lights can only be moved while the robot's app DANCE is open, and then it hears nobody. `director.py` waits for that, `stage.py` sends, `shows.py` is the live control from the phone page and the voice with a moving mouth.
The ten shows are gone since 2026-12-30: the owner took them out. Whoever asks for one gets a friendly no: the tool `fun` and `app/character.txt` say it.
His three dances have nothing to do with this stage, see the next chapter.

- With `stage.FakeStage()` all of it runs without a robot.
- Python started from a terminal or by an agent may not use Bluetooth: macOS ends it at once. Always start it through `Beep Robot.app` (see the top of `app/make_app.sh`).
- Bluetooth is allowed since the brain runs with the stage (its log says "Bluetooth is ready"). Every new build of the app would make macOS ask again: leave `app/launcher.swift` alone if you can.

## His dances

"Dance the Renegade": Boop's own program dances, with his screen, his head and his lights, and the song comes from the Spotify app. Who does what:

- **The steps** are in `boop/src/steps.h`, each one with its count in the music ([../boop/README.md](../boop/README.md), "He dances").
- **The song** and the second at which the steps begin: `content/dances.json`. `calls` there are words that mean this dance without its name: "Hit em with it!" is Crank That.
- **The time:** `dance.py` lets him finish his sentence, starts the song about five seconds before the steps, and then tells his screen again and again where the song is:
  `{"t": "dance", "name": "renegade", "at": 3.21}`, seconds after the first count. Earlier than -15 means: go on stage, the song is not there yet. An empty name ends it. His screen has a clock of its own and follows softly.
  A message can come late but never early: so one that says "you are early" counts only when four in a row say it, or two when it is more than 0.3 seconds.
- **Spotify's clock lies at the beginning.** It runs while the song is still on its way over the internet. When the sound really begins, it jumps back to zero, and the second that somebody asked for is forgotten:
  after one second with an open app, after three with one that was closed. That is why `dance` in `app/spotify.swift` sets the second twice and lets nobody hear the song before (tried with the real app on 2026-12-30: then it never was more than 0.01 seconds off).
- **Is he behind the music, or ahead of it, on the real robot?** `EARLY` in `dance.py`, in seconds. It is the time that a message needs until the picture is on his glass, minus the time that a sound needs until it is in the room.
- **It ends** with the last pose, with a finger, with his name, when something rings, when somebody stops the music, or with the button on the phone page. Then the song goes away softly, and what was on before goes on where it was.
  Somebody presses "pause" or wishes for something else (`leave()` in `dance.py`), or the next song begins in the Spotify app: then nothing from before comes back.
- While he dances he gets no other news (`_waits()` in `remote.py`).

## "Stop!" "Quiet." "Bye."

The cloud answers everything with a speech, also a goodbye. So these words don't wait for it. `enough.py` says whether somebody wants him to be quiet ("stop") or says goodbye ("bye"), and only when they say nothing else: "stop the music" and "I'm leaving, bye" are wishes like any other.
`_enough()` in `remote.py` hears every sentence that the cloud has understood. The cloud says that he speaks before his first word is here, and in that moment he gets the same message as for an open hand: silent, and the talk is over. "Stop" also ends what rings, or else what plays. "Bye" lets the music play.
A new way to say it: one line in `enough.py`, and one phrase in `tests/test_enough.py`, where the sentences stand, too, that must not silence him.

## Tests

`./robot test quiet` runs them all, three at a time. Each is a plain program that prints `ok` or `WRONG` and ends with 1 when something is wrong. No robot, no sound, no internet, no real data.

```python
from pretend import brain, NET, check, done, sky
NOW = [dt.datetime(2026, 12, 28, 7, 30, tzinfo=store.ZONE)]       # move it, and it is another day
p = brain(NOW)                                                     # a whole brain without sound
NET["api.open-meteo.com"] = sky(NOW[0], rain=[(1, 3)])             # what "the internet" says. None: no internet
```

- Test from both sides: what a rule has to catch, and what it has to leave alone ("stop the music" is an order, "Don't Stop Believin'" is a song).
- `tests/test_panel.py` also plays with the screen program itself, in Node. `tests/pretend_spotify.py` is a Spotify without an account.
- With the word `online` some tests ask the real services once: `tests/test_mbta.py online`.
- `tests/talk.py "What's the weather?"` speaks to the real robot, **out loud**. Only with the owner's go. It also says how long each answer took. The same questions before and after a new program show what it brought.

## Which file does what

| File | What it does | Test |
| --- | --- | --- |
| `service.py` | starts everything and keeps it running, one copy only. `--no-stage`, `--no-cable`, `--no-remote`, `--test-tools` | `link` |
| `link.py` | the line to the cloud. Stops for good at a 401 (address no longer valid) and never tries again and again | `link` |
| `powers.py` | all 31 tools | `powers`, `texts` |
| `nerve.py` | how the robot is: awake, listening, talking, which app. From the cable's log, or over Wi-Fi from Boop's own program | `nerve` |
| `remote.py`, `app/remote.html`, `app/screen.html` | phone page, big screen, the line to Boop's own program (`/live`) | `remote`, `pages`, `phone_doc` |
| `panel.py` | what Boop's screens get to know | `panel` |
| `clock.py`, `times.py`, `watch.py` | reminders, alarms, timers · what people say about time · "tell me when ..." | `powers`, `times`, `watch` |
| `day.py`, `outlook.py`, `agenda.py`, `logbook.py` | the day plan · warnings, rain, clothes · the calendar · "I took my pills" and chores | `day`, `places`, `logbook` |
| `web.py`, `mbta.py`, `nearby.py`, `outings.py`, `spots.py`, `guide.py` | weather, news, facts, sports · trains · places and bikes · going out · the restaurant · first aid | `powers`, `mbta`, `places`, `outings`, `spots` |
| `memory.py`, `soul.py`, `morning.py`, `sums.py`, `words.py` | facts and people · moods, levels, dreams · the words for the day · exact numbers · names, jokes, `fit`, `closest` | `powers`, `morning`, `texts` |
| `room.py`, `audio.py`, `synth.py`, `spotify.py`, `cover.py`, `app/*.swift` | everything one can hear, and the album's picture | `sound`, `audio`, `spotify` |
| `health.py`, `trials.py`, `dashboard.py`, `app/health.html` | watches Boop and the brain, without a model · every change is a trial with an end and a way back · the page about his health ([health.md](health.md)) | `health`, `trials`, `pages` |
| `monitor.py`, `app/monitor.html`, `app/monitor.swift` | the widget about him that is always on this Mac's screen: the words, the page, the Mac app around it ([health.md](health.md), "The widget on this Mac") | `monitor`, `pages`, `remote` |
| `stage.py`, `shows.py`, `director.py` | head, face and lights over Bluetooth | `stage`, `director` |
| `dance.py`, `content/dances.json` | the song for a dance, and at which second it is | `dance` |
| `enough.py` | "stop", "quiet", "bye": which words end his talk | `enough`, `remote` |
| `eyes.py`, `app/eyes.swift`, `practice.py`, `boop/firmware/robot/eyes.cc`, `sight.h` | what his camera sees and what he makes of it · the helper that asks Apple's Vision · a drawn person to practice with · on his chip: when he looks, and how a picture gets small ([eyes.md](eyes.md)). `camera` plays the driver below them, Espressif's with our change in `stackchan.patch` | `eyes`, `remote`, `camera` |
| `portrait.py` | he draws whoever sits there: a few hundred points out of one picture | `portrait` |
| `boop/firmware/robot/voice.h`, `bridge.h`, `called.h`, `boop/firmware/stackchan.patch` | not a part of the brain: Boop's own voice and his talks with the cloud, on his chip ([firmware/README](../boop/firmware/README.md), "His voice") | `voice` |
| `boop/firmware/components/boop/quick_math.h` | not a part of the brain: the waves in his pictures, worked out quickly on his chip | `waves` |
| `boop/src/` | not a part of the brain: his screens. `wild` plays mad days on them, with a watchdog for the memory (20 s, `tests/test_wild.py 500` for 500 days). `boxes` asks every point of thousands of boxes whether it has the right color (4 s). `steps` finds any hand or foot of the dancer that jumps (6 s) | `panel`, `wild`, `boxes`, `steps` |
| `pocket.py` | messages to the phone (ntfy, switched off) | `places` |
| `store.py` | the notebook on the disk, and the clock (`now()`) | all |
| `phrases.py` | jokes, cheers, and the plain ways to say a time | `times`, `texts` |
| `quotes.py`, `no_secrets.py`, `map.py`, `testing.py`, `robot` | the check of the quotes · the look for secrets · the map of a file · tools that measure the cloud · the command | `morning`, `no_secrets`, `map` |

`words.py` takes the jokes and the older half of the time parser from `phrases.py`.
