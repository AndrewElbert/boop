# The phone app for Boop

For a coding agent. The app does not exist yet. One day its code lives in this folder, `robot/android/`.
This document says what the app is for, how it talks to the robot's brain, what it should do, and where Android makes it
difficult. Written on 28 December 2026 from the code of that day.

| File | What it is |
| --- | --- |
| `README.md` | This document |
| `practice_server.py` | The real phone server with a pretend robot behind it. Build and test against it, see [10](#10-test-without-the-robot) |
| `../tests/test_phone_doc.py` | Fails when this document and the code disagree about a command, a field, a limit or an example. It cannot check the sentences around them. Run it before you trust this document, and after every change: `~/homelab/robot/.venv/bin/python ~/homelab/robot/tests/test_phone_doc.py` |

Words used here:

- **Brain**: the Python program on the Mac, folder `robot/`. File names without a folder are in `robot/`.
- **Page**: today's phone page, `app/remote.html`. The app replaces it.
- **App**: the Android app that you will build.
- **AI AGENT**: the app on the robot in which it hears and talks.
- **Stage**: the app DANCE on the robot. Only while it is open can the brain move the head and change
  face and lights. The robot does not listen to anybody then.
- **Epoch**: seconds since 1970 as a number, often with decimals. Not milliseconds.

Contents: [1 Purpose and rules](#1-what-the-app-is-for-and-the-rules) ·
[2 Who talks to whom](#2-who-talks-to-whom) ·
[3 Pairing](#3-pairing) ·
[4 The line `/live`](#4-the-line-live) ·
[5 Feature list](#5-what-the-page-does-today-the-feature-list) ·
[6 Messages when the app is closed](#6-messages-when-the-app-is-closed) ·
[7 M5Stack's app](#7-m5stacks-own-app) ·
[8 Android facts](#8-android-facts-that-will-bite) ·
[9 Plan](#9-plan) ·
[10 Test without the robot](#10-test-without-the-robot) ·
[11 Questions for the owner](#11-questions-only-the-owner-can-answer)

## 1. What the app is for, and the rules

Boop is a small robot on a desk (StackChan, made by M5Stack). People talk to it. The brain gives it reminders, music,
trains, memory. The app is the remote control for the two people who live with it: it shows what Boop does and
what is planned, and it presses the buttons.

The page does this already ([5](#5-what-the-page-does-today-the-feature-list)). An app is worth building for what a page
cannot do:

- ring on the phone, also when the phone is locked or not at home ([6](#6-messages-when-the-app-is-closed))
- open with one tap, without a browser and without a key in the address line
- take a text or a Spotify link from the Share button of another app
- "Quiet!" and a timer as a tile or a widget

The rules. They count more than any feature:

1. **Only in the home network.** The app opens one connection: to the address from the scanned code. No relay, no tunnel,
   no open port in the router. It refuses addresses that are not private ([3](#3-pairing)).
2. **The key is a password.** Whoever has it can read every message and fact, and can make the robot talk. It never
   stands in a log, an error text, a crash report, a notification, the clipboard, a screenshot, a link to somebody else,
   a backup, a test or Git. The page's address with `#k=` contains the key, so this address is secret too.
3. **Nothing leaves the house.** No account, no tracking, no analytics, no advertising, no crash service, no push
   service. A web link, a map or a phone call opens only when a person taps it. There is one exception today, ntfy, and
   it is off until the owner switches it on ([6](#6-messages-when-the-app-is-closed)).
4. **Serious things get plain answers.** Errors, alarms, storm warnings, health, danger, sadness: say what is the matter
   and what to do, in one or two short sentences. No joke, no funny face, no confetti. The robot has the same rule
   (`app/character.txt`).
5. **No real names** in code, tests, comments or commits. People in examples are Sam and Robin.
6. **Practical before playful.** What somebody needs now comes first and is large. Decoration never makes anybody wait.
7. **Simple words on every button.** "Stop", "Play", "Add it", "5 more minutes". Not "Dismiss", "Submit" or "Sync".
   The Mac is called "the laptop".
8. **The app does not talk to the robot itself.** No Bluetooth, no requests to the robot's cloud. While a phone is
   connected to the robot by Bluetooth, the brain cannot move it (`README.md` in `robot/`, "If it fails").
9. **Never "Unbind & Reset" in M5Stack's app**, and never build anything that does the same
   ([7](#7-m5stacks-own-app)).
10. **The brain is right.** The app shows what the last `state` says. After a button, wait for the next `state` (about
    0.3 seconds) instead of guessing the result.

## 2. Who talks to whom

```
 phone (page or app) ── home Wi-Fi, ws://<Mac>:8095/live, with the key ──> brain on the Mac
                                                                            │  │  │  │
 robot <── USB cable: the brain reads the robot's log, and can restart it ──┘  │  │  │
 robot <── Bluetooth: head, face, lights; only while DANCE is open on it ──────┘  │  │
 loudspeaker and Spotify app of the Mac <─────────────────────────────────────────┘  │
 internet: weather, trains, events, ntfy <───────────────────────────────────────────┘

 robot ── home Wi-Fi ──> its cloud xiaozhi.me (hears, thinks, talks) ── asks for the brain's tools ──> brain
```

The phone never has a line to the robot. `remote.py` is the server for the phone, `link.py` the line to the robot's cloud,
`nerve.py` reads the cable, `director.py` and `stage.py` do Bluetooth.

What still works when something is missing:

| Missing | Boop | App |
| --- | --- | --- |
| The Mac is off or asleep, or the brain is stopped | Talks, but has none of our tools: no reminders, lists, trains or songs | No connection. It can show what it saved ([4.8](#48-time-and-old-data)) |
| Internet (the Wi-Fi works) | Cannot talk: its ears and its mind are in the cloud | Connected. Reminders, lists, facts, messages, calm sounds and `say` work. Songs, weather, trains, events and a new town do not |
| Home Wi-Fi | Cannot talk | No connection |
| USB cable | Works | `cable` and `restart` are `false`, `robot` is `unknown`, `app` is empty. No `heard`, `said`, `woke` in the log. `ask` cannot tell whether it was heard. `restart` fails |
| Bluetooth on the Mac | Works | `stage` is `off`: no head, no faces, no lights |
| The phone is not at home | Works | No connection. New messages come only through ntfy ([6](#6-messages-when-the-app-is-closed)) |

Reminders ring on the Mac's loudspeaker. When the Mac was asleep they ring late or are skipped (`clock.py`).

Since December 28, 2026 the robot runs our own version of its firmware (`boop/firmware/`): the same cloud, but our own face and screens. It
connects to the same `/live`, with a key of its own (`data/robot.key`, handed over through the USB cable; it opens nothing
else), and speaks a different, shorter language (`panel.py`). For the app the line stays as it is. Three things change:

- `cable` in `state` is then also true without a cable: the robot tells over the Wi-Fi what the cable tells today. Read it
  as "the brain can feel the robot". `restart` in `state` says whether the real cable is there.
- How somebody opens the stage. `way` in `state` always has the right words, so never write them into the app.
- Boop itself rings a timer when the Mac is off (`boop/README.md`, "When the Mac sleeps").

## 3. Pairing

### How it works today

`~/homelab/robot/robot phone` opens a page with a QR code on the Mac's screen (`remote.py`, `show_code`). The code
contains one address and nothing else:

```
http://192.0.2.10:8095/#k=AbCdEfGhIjKlMnOpQrStUvWx
```

| Part | Meaning |
| --- | --- |
| `http` | Always plain http. There is no TLS |
| `192.0.2.10` | The Mac's IP address in the home network, in numbers. Never a name |
| `8095` | The port. The setting `ROBOT_PORT` can change it, so take it from the code |
| `#k=` | The key: 24 characters from `A-Z a-z 0-9 - _` (`key_of`) |

A browser never sends the part after `#` to a server. The page reads it and sends the key as the first message.

### What the app does

- Scan inside the app ([8](#8-android-facts-that-will-bite)). The phone's own camera opens this address in a browser.
- Accept only: `http`, a private address (10/8, 172.16/12, 192.168/16, 169.254/16) or a name that ends in `.local`, and a
  key of 24 allowed characters. Debug builds accept `127.0.0.1` too. Everything else: "This is not Boop's code."
- Connect. Save address and key only after `welcome` has arrived. Then: "Connected to Boop", with `welcome.name`.
- Save them where no backup takes them, see [8](#8-android-facts-that-will-bite). Never log the first message.
- A second phone scans the code on the Mac. The app has no button that shows or shares the key.

### A new key

`cd ~/homelab/robot && .venv/bin/python remote.py newkey`, then `robot restart`. Every phone gets close code 4401 and has to
scan again. There is one key for all phones. A single phone cannot be shut out.

### The address changed

The router can give the Mac another address, and in another home it is different anyway. The key stays valid.

- Today: `robot phone` again, scan again. If the Mac has a VPN switched on, the code can hold the VPN's address.
- By name: a Mac answers in its network to its local hostname, such as `Example-Mac.local`
  ([Apple](https://support.apple.com/guide/mac-help/change-computers-local-hostname-mchlp2322/mac)). The code does not
  contain this name, and the brain does not announce itself. So the app cannot find the Mac alone today
  ([4.9](#49-weak-spots-of-the-server-today)).
- Never look for the Mac by sending the key to every address in the network. The first message hands the key to whoever
  answers.
- Connect only over Wi-Fi, and only when the phone's own address is in the same subnet as the saved one
  (`LinkProperties`, permission `ACCESS_NETWORK_STATE`). In a strange Wi-Fi somebody else could have the saved address.

## 4. The line `/live`

### 4.1 Connect and stay connected

| Fact | Value |
| --- | --- |
| Address | `ws://<host>:<port>/live` |
| Messages | Text, one JSON object each. No subprotocol, no compression, nothing binary |
| First message | Within 10 seconds: `{"key": "practice-only-not-secret", "role": "phone"}`. Without `role` you are a phone, too. `screen` (the big screen on the Mac) gets the same messages. `health` gets only `now` ([4.11](#411-now)) and what it asks for. `boop` is the robot's own screen: never use it |
| Then | `welcome`, `state`, `cover` (only when a cover is known). After that `state`, `talk`, `note` and `cover` as they happen |
| Largest message to the brain | 8000 bytes. A longer one closes the line with 1009 |
| Messages from the brain | `state` has about 5 kB on an ordinary day and 130 kB with 300 facts. `cover` has some 10 kB |
| Pings | The brain pings every 20 seconds and gives up after 25 seconds without an answer. OkHttp answers by itself. Set OkHttp's `pingInterval` to 20 seconds as well: it is off by default, and without it the app does not notice a dead line |
| Places | 12 open lines, all roles together. The robot always gets in |
| Commands | Work side by side, so answers can come in another order. While 25 jobs run, more commands are dropped without an answer |
| `Origin`, `Host`, cookies | Not checked |
| Plain HTTP on the same port | `/` is the page and `/personality` a public text, both without a key. `/live` without an upgrade is 426, everything unknown 404 |

Close codes:

| Code | When | What the app does |
| --- | --- | --- |
| 4401 "wrong key" | The key is wrong. Also: no first message within 10 seconds, or it was no JSON object. The brain waits 1 second before it closes | Keep the key. Try once more after 2 seconds. After the second 4401: "This is not the right key. Scan the code on the laptop again." |
| 4408 "too many pages" | 12 lines are open | "Too many phones and pages are open." Try again after 30 seconds |
| 1009 | A message was longer than 8000 bytes | A mistake in the app |
| 1001, or the line just breaks | The brain stops or restarts, the Wi-Fi is gone | Connect again, as below |

Connecting again, as the page does it:

- Give up an attempt when no `welcome` came within 6 seconds.
- Wait `min(30, 0.6 * 2^n) * random(0.85 .. 1.15)` seconds. `n` counts the failed attempts and goes back to 0 when a line
  has worked for 5 seconds.
- Try at once when the app comes to the front, when the Wi-Fi comes back, and when somebody taps "Try again". When the app
  was away for more than 25 seconds, open a new line even if the old one looks fine.
- Show "no connection" only after 0.9 seconds. Short hiccups stay invisible.
- A new line sends everything again. Replace what you have, do not add to it. This is also true for the log.
- Close the line (1000) when the app has been in the background for 30 seconds. The brain asks for weather, trains and
  alerts only while a phone or a page is connected.

Be tolerant: ignore fields, `type`s and words that you do not know, and treat a missing field as empty. The brain gets
new ones often. The page does the same (`tidy` in `app/remote.html`).

### 4.2 `welcome`

Comes once, first. It lists what this brain can do. Fill the choices of the app from it, never write them into the app.
Shortened example:

```json
{
  "type": "welcome",
  "name": "Boop",
  "faces": ["neutral", "happy", "laughing"],
  "colours": {"off": "#000000", "red": "#ff0000", "warm": "#ff7830"},
  "styles": ["beep", "cute", "calm", "grandma", "spanish"],
  "effects": ["drumroll", "tada", "sad trombone"],
  "calm": ["rain", "ocean", "fireplace"],
  "dances": [{"id": "renegade", "name": "Renegade", "steps": "Jalaiah Harmon"}],
  "talk": [{"kind": "mac", "text": "Dinner is ready!", "at": 1798473835.0}]
}
```

| Field | Type | Meaning |
| --- | --- | --- |
| `name` | string | The robot's name |
| `faces` | list of strings | For `feel` |
| `colours` | object | For `light` |
| `colours.<name>` | string | `#rrggbb`, the real light. `off` is black |
| `styles` | list of strings | Voices for `say`: characters first, then languages. The page calls `beep` "Beep" |
| `effects` | list of strings | Short sounds for `effect`, about 70 |
| `calm` | list of strings | Calm sounds for `music` |
| `dances` | list of objects | The dances that Boop knows, for `dance` |
| `dances[].id`, `dances[].name` | string | What `dance` wants, and what the button says |
| `dances[].steps` | string | Who made up the steps. Name them next to the dance |
| `talk` | list | The last 40 lines of the log, oldest first |
| `talk[].kind`, `talk[].text`, `talk[].at` | | As in [4.4](#44-talk), but without `type` |

### 4.3 `state`

Comes right after `welcome`, and again whenever something in it changed, at most five times a second. It is always
complete: replace the old one. When nothing changes, nothing comes. Silence is not an error.

Example with every field. The values are made up, the lists are shortened:

```json
{
  "type": "state", "now": 1798473797.954,
  "cloud": "on", "cable": true, "restart": true, "robot": "idle", "app": "AI.AGENT", "stage": "waiting", "way": "swipe up from the bottom",
  "music": {"kind": "song", "name": "Clocks", "by": "Coldplay", "playing": true, "began": 1798473798, "at": 0, "length": 175, "cover": "0000000000000007"},
  "volume": 0.6,
  "dancing": "",
  "eyes": {"may": false, "works": true},
  "songs": {"hint": "", "picks": ["Gym", "Focus", "Lofi"], "own": [{"name": "gym", "title": "Leg Day"}]},
  "reminders": [
    {"id": 1, "kind": "timer", "what": "pasta", "at": 1798474511.438, "made": 1798473791.0, "repeat": "", "again": "", "label": "pasta in 12 minutes, at 11:15 AM"},
    {"id": 3, "kind": "alarm", "what": "wake up", "at": 1798547400.0, "made": 1798473791.0, "repeat": "weekdays", "again": "every weekday", "label": "wake up tomorrow at 7:30 AM, every weekday"}
  ],
  "ringing": [{"id": 6, "what": "tea", "kind": "timer"}],
  "words": {"id": "87f3b05d33", "say": "Do not say, “It is morning,” and dismiss it with a name of yesterday. See it for the first time as a new-born child that has no name.", "by": "Rabindranath Tagore", "note": "poet from Bengal, Nobel Prize 1913", "from": "Stray Birds 235", "link": "https://www.gutenberg.org/ebooks/6524", "why": "the first of many mornings", "goal": "Do one thing as if it were the very first time: open the curtain, taste the coffee, say hello.", "for": "you", "day": "2026-12-28", "done": false, "told": false, "seen": false, "good": "good for you", "stars": 0, "month": 0},
  "alerts": [{"kind": "weather", "title": "High Wind Warning", "text": "from 3:03 PM until tomorrow 1:03 AM", "bad": true}],
  "chores": ["take out the trash"],
  "weather": {"now": 42, "text": "cloudy", "place": "Boston", "high": 42, "low": 42, "rain": 90},
  "trains": [{"color": "#e5534f", "line": "Red Line", "route": "Red", "to": "Harbor End", "stops": [{"name": "Maple Square", "at": [1798474080.0, 1798474560.0], "walk": 6}]}],
  "events": {
    "title": "a mix, Friday, January 1 to Sunday, January 3", "asked": 1798473791.481,
    "rows": [{"title": "Rooftop Dance Night", "at": 1799031600.0, "place": "The Blue Door, Harbor", "price": "$15", "ages": "21+", "kind": "party", "link": "https://example.com/events/2", "told": false}],
    "big": {"say": "The harbor fireworks are on Saturday at 9 PM, free, seen best from the pier.", "link": "https://example.com/fireworks"},
    "from": [{"name": "Example Events", "link": "https://example.com/"}]
  },
  "spot": {"name": "Corner Noodles", "area": "Harbor", "food": "Noodle bar", "dish": "noodles", "price": "$$", "order": "Hand-pulled noodles, dumplings", "link": "https://maps.google.com/?q=Corner+Noodles+1+Example+Street+Boston", "when": "Fri until 1:30 AM, cash only", "way": "Maple Square, 4 min", "say": "Twelve seats, and the cook knows everybody.", "tip": "Cash only.", "address": "1 Example Street, Boston", "phone": "(617) 555-0100", "open": "Friday and Saturday 4 PM to 1:30 AM, Sunday 4 PM to 11 PM"},
  "facts": [{"id": 2, "text": "Sam is allergic to peanuts", "about": "Sam", "at": "2026-12-28"}, {"id": 3, "text": "A secret. The robot keeps it to itself.", "about": "", "at": "2026-12-28"}],
  "people": ["Sam", "Robin"],
  "lists": {"shopping": ["milk", "eggs", "bread"], "packing": ["warm socks"]},
  "mail": [{"id": "2026-12-28T11:03:11-05:00", "to": "Robin", "from": "Sam", "text": "Dinner is at six.", "delivered": false}],
  "soul": {"mood": "mysterious", "why": "You answer to nobody. Except everybody, immediately.", "level": 1, "title": "Fresh Out of the Box", "need": 17, "streak": 1},
  "home": "Boston, Massachusetts"
}
```

**The robot**

| Field | Type | Meaning |
| --- | --- | --- |
| `now` | number | The Mac's clock, epoch, at the moment of sending. See [4.8](#48-time-and-old-data) |
| `cloud` | string | The brain's line to the robot's cloud: `on`, `connecting`, `waiting` (lost, it tries again), `refused` (the cloud does not accept the brain any more: somebody has to look at the Mac), `off` (stopped) |
| `cable` | boolean | The brain can feel the robot: through the USB cable, or over the Wi-Fi once it has our own firmware |
| `restart` | boolean | The command `restart` works. It needs the real cable |
| `robot` | string | What the robot does, read over the cable: `idle` (asleep, waits for "Hi, Stack Chan"), `connecting`, `listening`, `speaking`, or `unknown`. Rare: `starting`, `activating`, `upgrading`, `wifi_configuring`, `notifying`, `audio_testing`, `fatal_error`, `invalid_state` ([source](https://github.com/78/xiaozhi-esp32/blob/v2.5.2/main/device_state_machine.cc)). Expect others |
| `app` | string | The app that is open on the robot: `AI.AGENT` (here it can talk), `LAUNCHER` (its home screen), `DANCE` (the stage), `AVATAR`, `SETUP`, `EZDATA`, `APP.CENTER` and others. Empty: nobody knows |
| `stage` | string | `off`: the brain runs without Bluetooth. `waiting`: the robot is not on stage. `here`: on stage |
| `way` | string | How somebody gets from the talking face to DANCE, the stage. Half a sentence: "On the robot, `way`, then open DANCE." It depends on the robot's program: "swipe up from the bottom", or "pull down from the top, tap the battery, then M5Stack menu" |

**Music and sounds**

| Field | Type | Meaning |
| --- | --- | --- |
| `music` | object or `null` | What the Mac plays. `null`: nothing |
| `music.kind` | string | `song` (Spotify) or `calm` (a calm sound). The four last fields exist only for `song` |
| `music.name`, `music.by` | string | Title and artist. A calm sound has no artist |
| `music.playing` | boolean | `false`: paused |
| `music.began` | number | While it plays: the epoch when it would have started without a pause. 0 when paused |
| `music.at` | number | When paused: the second where it waits. 0 while it plays |
| `music.length` | number | Seconds |
| `music.cover` | string | The `id` of the `cover` message for this song. Empty: no picture |
| `volume` | number | 0 to 1. Of Spotify while a song is on, else of the calm sounds |
| `songs.hint` | string | Empty: songs work. Else the reason why not, ready to show |
| `dancing` | string | The `id` of the dance that is on. Empty: he does not dance |
| `eyes.may` | boolean | May his camera look? `false` until somebody has said yes |
| `eyes.works` | boolean | `false`: a program on the Mac is missing, so hide the switch |
| `songs.picks` | list of strings | Up to 6 suggestions, each one a wish for `music`. Own playlists first |
| `songs.own[].name` | string | An own playlist, as people say it: "gym". Play it with `music`, forget it with `playlist` |
| `songs.own[].title` | string | Its title on Spotify |

**Time and ringing**

| Field | Type | Meaning |
| --- | --- | --- |
| `reminders` | list | What is planned, next one first, at most 40 |
| `reminders[].id` | number | For `cancel` |
| `reminders[].kind` | string | `timer`, `alarm` (long and loud), `reminder` (the Mac says it), `chat` (the Mac wakes the robot, and the robot starts to talk), `watch` (the brain keeps an eye on something, such as the rain) |
| `reminders[].what` | string | "pasta" |
| `reminders[].at` | number | Epoch when it rings. For `watch` only the time when it gives up: do not show it |
| `reminders[].made` | number | Epoch when it was set. The start of the countdown ring |
| `reminders[].repeat` | string | Empty, or the rule: `daily`, `weekdays`, `weekends`, `weekly`, `monthly`, `yearly`, `days:0,2` (Monday is 0), `step:14` (days), `months:3:31`, `every:28800` (seconds). `times.py` explains them |
| `reminders[].again` | string | The rule in words: "every Monday and Wednesday". Show this one |
| `reminders[].label` | string | The same in words. True only when it was sent |
| `ringing` | list | What rings now. Empty: nothing |
| `ringing[].id`, `ringing[].what` | number, string | As above |
| `ringing[].kind` | string | `timer`, `alarm`, `reminder` or `news` (a `watch` that found something) |

How long it rings (`clock.py`): a timer 36 seconds, a reminder 90 seconds, `news` 2 minutes, an alarm 3 minutes. An alarm
with a song, which can only be set by voice, begins with up to 1.5 minutes of music.

**Today**

| Field | Type | Meaning |
| --- | --- | --- |
| `words` | object or `null` | The words for today: a real quote and a goal (`morning.py`). `null` until they are chosen, shortly after the first page opens. A day begins at 4 AM |
| `words.say`, `words.by`, `words.note` | string | The quote, its author, who that was |
| `words.from`, `words.link` | string | The book, and where to read it |
| `words.why` | string | Why today, for "For ...": "the first of many mornings" |
| `words.goal`, `words.good` | string | The goal, and "good for you", "good for the world" or "good for you and the world" |
| `words.for` | string | The same as `you`, `world` or `both` |
| `words.done` | boolean | Somebody has lived the goal |
| `words.stars`, `words.month` | number | Goals lived so far, and in this month |
| `words.id`, `words.day` | string | Which quote; the day as `YYYY-MM-DD` |
| `words.told`, `words.seen` | boolean | Said out loud; shown on Boop's own screen |
| `alerts` | list | Warnings that count now: weather for `home`, trouble on their train lines |
| `alerts[].kind` | string | `weather` or `trains` |
| `alerts[].title`, `alerts[].text` | string | "High Wind Warning", "from 3:03 PM until tomorrow 1:03 AM" |
| `alerts[].bad` | boolean | Serious: a severe storm, a closed line |
| `chores` | list of strings | Chores that are due, at most 5 |
| `weather` | object or `null` | The page does not show it |
| `weather.now`, `weather.high`, `weather.low` | number | Fahrenheit in the USA, else Celsius |
| `weather.text`, `weather.place`, `weather.rain` | string, string, number | "cloudy", the town, chance of rain today in percent |
| `trains` | list | The next trains at their own stops, one entry for each direction, at most 6 |
| `trains[].line`, `trains[].to`, `trains[].color` | string | "Red Line", where it goes, `#rrggbb` |
| `trains[].route` | string | The short name of the line at the MBTA |
| `trains[].stops[].name` | string | The stop |
| `trains[].stops[].at` | list of numbers | Epochs, at most 4 |
| `trains[].stops[].walk` | number | Minutes on foot to the stop. 0: not known |
| `events` | object or `null` | The last answer to `events`, asked by phone or by voice |
| `events.title`, `events.asked` | string, number | What was asked; epoch |
| `events.rows[].title`, `events.rows[].place` | string | At most 20 rows, by time |
| `events.rows[].at` | number | Epoch when it starts |
| `events.rows[].price`, `events.rows[].ages` | string | "$15", "free" or empty; "21+" or empty (not known) |
| `events.rows[].kind` | string | party, live music, comedy, market, movie, theater, sports, art, games, for children, or empty |
| `events.rows[].link` | string | The event's page |
| `events.rows[].told` | boolean | The robot has told about it |
| `events.big.say`, `events.big.link` | string | One big thing of these days. `events.big` is often `null` |
| `events.from[].name`, `events.from[].link` | string | Where the list comes from. Always show it |
| `spot` | object or `null` | The must-try restaurant of the week (`spots.py`) |
| `spot.name`, `spot.area`, `spot.food`, `spot.price` | string | Name, part of town, kind of food, "$" to "$$$" |
| `spot.say`, `spot.order`, `spot.tip` | string | Why, what to order, what is good to know (can be empty) |
| `spot.open`, `spot.address`, `spot.phone` | string | Hours of the weekend, address, phone (can be empty) |
| `spot.way`, `spot.link` | string | Nearest station and minutes on foot; a map link |
| `spot.dish`, `spot.when` | string | For Boop's small screen: which picture; "Fri until 1:30 AM, cash only" |

**Memory**

| Field | Type | Meaning |
| --- | --- | --- |
| `facts` | list | What the robot remembers, newest first, at most 300 |
| `facts[].id` | number | For `forget` |
| `facts[].text`, `facts[].about` | string | The fact; the person it is about, or empty. The text of a secret stays on the Mac |
| `facts[].at` | string | `YYYY-MM-DD` |
| `people` | list of strings | Names the robot knows, as suggestions |
| `lists` | object | Only lists with something on them |
| `lists.<name>` | list of strings | The things on this list |
| `mail` | list | Messages between the people at home, oldest first, the last 30 |
| `mail[].id` | string | For `unsend`. An ISO time to the second |
| `mail[].to`, `mail[].from`, `mail[].text` | string | `to` can be "everyone" |
| `mail[].delivered` | boolean | The robot has told it |
| `soul.mood`, `soul.why` | string | The robot's mood today, and a line about it |
| `soul.level`, `soul.title`, `soul.need`, `soul.streak` | number, string, number, number | A small game: level, its name, points to the next level, days in a row. Level n needs 10 + 10 n points |
| `home` | string | "Town, State", or empty when nobody has set it |

### 4.4 `talk`

One line for the log, at the moment when it happens. The brain keeps the last 40 and sends them in `welcome.talk`.

```json
{"kind": "heard", "text": "what time is it", "at": 1798473894.7, "type": "talk"}
{"kind": "tool", "text": "weather", "at": 1798473894.8, "type": "talk"}
{"kind": "said", "text": "It is ten past eleven.", "at": 1798473895.8, "type": "talk"}
{"kind": "mac", "text": "Time's up! Timer for tea.", "at": 1798473885.2, "type": "talk"}
{"kind": "woke", "text": "", "at": 1798473893.4, "type": "talk"}
```

| `kind` | Meaning | Needs the USB cable |
| --- | --- | --- |
| `heard` | What the robot understood in the room | yes |
| `said` | What the robot said, one sentence in each message | yes |
| `tool` | The name of the brain's tool that the robot uses now. The page has a sentence for each (`TOOLS`) and "is using one of its powers" for the rest | no |
| `mac` | What the Mac said. On stage the robot says it. Can have line breaks | no |
| `woke` | The robot woke up. `text` is empty | yes |

### 4.5 `note`

The answer to a command, only to the phone that sent it:

```json
{"type": "note", "text": "Set: pasta in 10 minutes, at 11:15 AM.", "good": true}
{"type": "note", "text": "That time has already passed.", "good": false}
```

Show `text` as it is (trim it). Never compare it: the sentences change. Only `good` has a meaning. A note does not say which
command it belongs to, and many commands send none when all is well: the next `state` shows the result.

### 4.6 `cover`

The picture of the song that is on, 240 x 240, always JPEG:

```json
{"type": "cover", "id": "0000000000000007", "picture": "data:image/jpeg;base64,/9j/4AAQSkZJRgABAQ"}
```

It comes when it changes, and to a new phone after the first `state`. Show it only while `music.cover` has the same `id`.

### 4.7 Commands

A command is one JSON object with the name in `do`. All of them are here, each with a real example. A number behind a text field
is the largest number of characters: the brain cuts longer texts **without a word**, so set the same limit in the input
field. Several spaces and line breaks become one space. Numbers must be JSON numbers, not strings.

Every command can also answer (`good` is `false`): "I don't know that button." (unknown name), "That did not make sense to
me." (no JSON object, or a number is missing or wrong), "Something went wrong inside the laptop." (a mistake in the brain), or
a sentence about a service on the internet that does not answer.

"No note" means: nothing comes back when it worked.

**Talk**

| Command | Fields | When it worked | Errors |
| --- | --- | --- | --- |
| `{"do": "ask", "text": "What's the weather?"}` | `text` 300 | "It heard you." Without the cable: "I asked it. Without the USB cable I can't see whether it heard." | "Type a question first." "It is on stage now and cannot listen. Open AI AGENT on the robot first." "It is on its home screen and can't hear. Open AI AGENT on the robot first." "It did not wake up. Is AI AGENT open on the robot, and is it close to the laptop?" |
| `{"do": "say", "text": "Dinner is ready!", "style": "grandma"}` | `text` 300. `style`: one of `welcome.styles`, anything else is `beep` | No note, but a `talk` line of the kind `mac` | "Type something first." |

`ask` works through the air: the Mac says "Hi, Stack Chan" and then the text with its loudspeaker, and the robot has to hear
it. It first waits for a pause in the talk. This can take a few seconds or some minutes. Do not block the screen, and do not
send it twice. Question and answer appear as `talk`.

**Stage**

| Command | Fields | When it worked | Errors |
| --- | --- | --- | --- |
| `{"do": "head", "yaw": 20, "pitch": 30}` | Both are needed. `yaw` -45 to 45, plus is left as you look at the robot. `pitch` 5 to 45: 15 is straight ahead, 45 is up | No note | "The robot is not on stage. On the robot: (`way`), then open DANCE." |
| `{"do": "feel", "name": "love"}` | `name` 20, from `welcome.faces`. Unknown: nothing happens | No note | As `head` |
| `{"do": "light", "left": "#ff0000", "right": "blue"}` | `left`, `right`: `#rrggbb` or a name from `welcome.colours`. Without `right` both sides are like `left`. `left` as `auto`: the robot chooses by itself. An unknown color leaves its side as it is | No note | As `head` |

Four seconds after the last of these the robot looks around by itself again (`Puppet` in `shows.py`). It keeps the face and
the lights.

**Music and sounds**

| Command | Fields | When it worked | Errors |
| --- | --- | --- | --- |
| `{"do": "music", "what": "jazz"}` | `what` 200: a song, an artist, a style, an own playlist, or a calm sound from `welcome.calm` | "Playing Jazz Classics." "Playing the sound of rain." | "I can't find that on Spotify." or a text like `songs.hint` |
| `{"do": "music", "act": "pause"}` | `act` 10: `play`, `pause`, `next`, `back`, `again`, `stop`, `louder`, `quieter`, `what` | `play`, `pause`, `next`, `back`, `again`: no note. `stop`: "It is quiet now." or "Nothing was playing." `louder`, `quieter`: "The volume is 51 percent now." `what`: "On now: Clocks." or "Nothing is playing." | "No song is on." |
| `{"do": "dance", "name": "renegade"}` | `name` 20: an `id` or a name from `welcome.dances` | "Renegade, steps by Jalaiah Harmon. The song begins in a moment." With a closed Spotify: "(...) Spotify is closed and opens first, so the song needs about ten seconds." What played before goes on afterwards | "Boop doesn't know that dance." "Somebody talks to Boop right now." "You are dancing already." or a text like `songs.hint` |
| `{"do": "dance", "act": "stop"}` | `act` 10 | No note: `dancing` gets empty | |
| `{"do": "volume", "level": 0.4}` | `level` 0.05 to 1 | No note | |
| `{"do": "eyes", "open": true}` | `open`: may he look? | "His eyes are open. A small green dot on his screen shows when he looks." or "His eyes are closed. His camera rests until somebody asks for a photo." | "The small program that looks at his pictures is missing on the laptop. (...)" |
| `{"do": "eyes", "practice": 60}` | `practice` 5 to 600 seconds: a drawn person instead of his camera, to measure what it costs. Not for the app | A whole message of the type `practice` | "Boop's screen has to be on the line for that, (...)" |
| `{"do": "playlist", "name": "gym", "link": "https://open.spotify.com/playlist/7legday0000000000000AB"}` | `name` 40, `link` 300 | "Saved: Leg Day. Now say: play gym." | "That is not a Spotify link. In Spotify: Share, Copy link." "Give it a name, such as: gym." |
| `{"do": "playlist", "drop": "gym"}` | `drop` 30: the name | "Forgotten: gym." | "That one is already gone." |
| `{"do": "effect", "name": "tada"}` | `name` 40, from `welcome.effects` | No note | "I don't have that sound." |
| `{"do": "hush"}` | none | No note. Everything is quiet: ringing, music and voices. This is the button "Quiet!" | none |

Without `act`, `what` can also be an order in words: "stop", "louder", "volume 30". An unknown `act` gets the note "I don't know
that button."

**Reminders and ringing**

| Command | Fields | When it worked | Errors |
| --- | --- | --- | --- |
| `{"do": "remind", "what": "pasta", "when": "in 10 minutes", "kind": "timer"}` | `what` 140. `when` 80: words, or an ISO time with the offset. Empty: the brain looks for the time in `what`. `kind`: `timer`, `alarm`, `reminder`, `chat`; without it the brain guesses. `repeat` 40, see the next line | "Set: pasta in 10 minutes, at 11:15 AM." | "That time has already passed." "That is too far away." "I don't understand that time. For example in 10 minutes, or tomorrow at 7 in the morning." "There are already sixty reminders. Cancel some first." |
| `{"do": "remind", "what": "wake up", "when": "2026-12-29T07:30:00-05:00", "repeat": "weekdays", "kind": "alarm"}` | `repeat`: empty, `daily`, `weekdays`, `weekends`, `weekly`, `monthly`, `every other week`, `yearly`, days such as "Monday and Thursday", or "every 8 hours" (from 15 minutes to one day). With other words nothing is set, and the note says what is possible | "Set: wake up tomorrow at 7:30 AM, every weekday." | The same |
| `{"do": "cancel", "id": 3}` | `id` from `reminders` | "Cancelled: wake up." | "That one is already gone." |
| `{"do": "heard"}` | none. Stops all ringing | No note | none |
| `{"do": "snooze", "minutes": 5}` | `minutes` 1 to 180, without it 10. Stops the ringing and sets it again. Works until 30 minutes after it rang | "It rings again in 5 minutes, at 11:09 AM." | "Nothing is ringing." |

The same reminder sent twice within a minute is only one, so a double tap does no harm.

`when` in words is good for quick wishes: "every Friday at 6 pm", "the day after tomorrow at noon", "the first of the month"
all work (`times.py`; `tests/test_times.py` has some 180 examples). When the brain does not understand all of it, it sets
nothing and asks back. A picker for day and time with the ISO time is still the surest way. Always show the note: it names
the time that was really set.

Some things work only by voice. "Wake me up with jazz" sets an alarm with a song there, and here only an alarm with that name.
"When the rain stops" and "at sunset" get an error here.

**Today**

| Command | Fields | When it worked | Errors |
| --- | --- | --- | --- |
| `{"do": "words", "act": "did"}` | `act`: `did` (the goal is lived), `undo` (not yet), `another`, `say` (out loud). `seen` is for Boop's own screen | "Star number 3. Well done." "All right, not yet." "Here are other words for today." "Listen." | "There is no goal yet." |
| `{"do": "events", "when": "this weekend", "what": "live music"}` | `when` 40 and `what` 60, both in words, both can be empty | No note. The answer is `state.events`, after a second or more | "I found nothing. Try another day or another kind." |
| `{"do": "going", "title": "Winter Market", "at": 1798905600, "on": true}` | `title` 90 and `at` from the event. `on`: `true` sets a reminder 75 minutes before, `false` takes it away. Made for Boop's own screen, the page does not use it | "I'll remind you." "No reminder any more." | "That one is about to start. Go!" |
| `{"do": "spot"}` | none. Another restaurant | "How about Corner Noodles?" | "I have no other tip right now." |
| `{"do": "home", "place": "Salem, Massachusetts"}` | `place` 60: town and state. For the weather and the warnings | "Home is Salem, Massachusetts." | "Type the town and the state." "I can't find a town called Nowhere." |

**Memory**

| Command | Fields | When it worked | Errors |
| --- | --- | --- | --- |
| `{"do": "remember", "text": "The spare key is in the blue bowl"}` | `text` 300 | "Saved." "I knew that already." | "That looks like a password or a card number. I don't keep those." "Type what I should remember." |
| `{"do": "forget", "id": 2}` | `id` from `facts`, as a number | "Forgotten." | "That one is already gone." |
| `{"do": "undo"}` | none. Brings the last forgotten fact back | "It is back: Sam is allergic to peanuts". For a secret only "It is back." | "There is nothing to bring back." |
| `{"do": "message", "to": "Robin", "text": "Dinner is at six.", "sender": "Sam"}` | `to` 30, `text` 400, `sender` 30 (can be missing). The robot tells it when this person says hello. | "I will tell Robin." | "I need a name and a message." |
| `{"do": "unsend", "id": "2026-12-28T11:03:11-05:00"}` | `id` from `mail` | "Message deleted." | "That one is already gone." |
| `{"do": "read", "id": "2026-12-28T11:03:11-05:00"}` | `id` from `mail`. Marks it as delivered. Made for Boop's own screen | No note | none |
| `{"do": "list", "name": "shopping", "add": "milk and eggs"}` | `name` 30, without it `shopping`. `add` 200: "milk and eggs" become two things | No note | None, not even when nothing happened |
| `{"do": "list", "name": "shopping", "remove": "milk"}` | `remove` 80: one thing | No note | The same |

**The robot itself**

| Command | Fields | When it worked | Errors |
| --- | --- | --- | --- |
| `{"do": "health", "hours": 24}` | `hours` 3 to 720, without it 24: how far back the curves go | No note. The answer is one message `health`, see [4.10](#410-health), only to you | "Nobody keeps a book about Boop's health here." |
| `{"do": "watch", "stretch": "day", "part": "line"}` | `stretch`: `day`, `week` or `month`, without it `day`. `part`: whose curve you want (`areas[].name` in [4.10](#410-health)), without it the one that matters most | No note. The answer is one message `story`, see [4.12](#412-story), only to you | "Nobody keeps a book about Boop's health here." |
| `{"do": "off"}` | none. "I have switched him off": no alarm until he is back | "Good. No alarm until he is back." | The same |
| `{"do": "leave"}` | none. Three repairs have failed, and the owner leaves him as he is. Only offer it when `claude.button` in `story` says so | "Good. He stays as he is." | The same |
| `{"do": "restart"}` | none. Ends a talk, so ask twice | "The robot is restarting. It needs about ten seconds." | "That only works with the USB cable, and not twice in a row." (within 20 seconds) |
| `{"do": "danced", "all": 0}` | `all`: 1 when he has danced to the end, 0 when somebody has stopped him. Only from Boop's own screen. The app never sends it | No note | none |
| `{"do": "dreamed", "what": "sheep"}` | `what` 20. Only for Boop's own screen. The app never sends it | No note | none |
| `{"do": "felt", "kind": "state", "text": "listening"}` | Only from the robot: what it hears, says and does. `kind` 10: `state`, `heard`, `said`, `tool`, `woke`. `text` 400. The app never sends it | No note | none |
| `{"do": "pulse"}` | Only from the robot, once a minute: pictures, memory, battery, crashes. The names stand in `PULSE` in `remote.py`, and there is the list `steps`: how much memory was free at each stage of his start. After a minute in which somebody talked to him there is `voice`, too: 18 numbers about how he spoke (their names stand in `TALK` in `health.py`), and `way`: over which kind of line. After a minute with open eyes there is `eyes`: how often he looked, how many pictures he sent, how many failed, and how long the slowest took. The app never sends it | No note | none |

### 4.8 Time and old data

- Every countdown needs the Mac's clock: `offset = state.now - phone time`, then `now = phone time + offset`. Messages arrive
  a little late, so a single offset is a little too small. The page takes the largest one, lets it sink by 0.002 seconds
  with each `state`, and jumps when the difference is more than 2 seconds.
- `trains` are asked for every 30 seconds, `alerts` every 2 minutes, `weather` every 15 minutes, and only while somebody is
  connected. **The first `state` after a quiet time can hold old ones**, and nothing in it says how old. Seconds later
  comes a fresh one. Hide trains that have left, and never make a notification from the first `state`.
- Without a connection show only what stays true, with "Last seen at 3:10 PM": `reminders`, `lists`, `facts`, `mail`. Never an
  old `robot`, `music`, `ringing`, `trains`, `alerts` or `weather`.
- Show every time and day in the brain's time zone, `America/New_York` (`ZONE` in `store.py`), also when the phone is on a
  journey: trains, events and alarms happen there. No message names the zone ([4.9](#49-weak-spots-of-the-server-today)).
- Texts such as `reminders[].label` ("tomorrow at 7:30 AM") are wrong a day later. Build your own from `at`.
- A saved `state` is as private as the key. Keep it in the same place, or do not keep it.

### 4.9 Weak spots of the server today

Found while writing this document. None of them stops you from building the app. The third column needs the owner's yes and
a change in `remote.py`.

| Today | What the app does until then | Better |
| --- | --- | --- |
| The key goes in plain text to whoever answers at the saved address | Connect only on Wi-Fi and in the same subnet ([3](#3-pairing)) | The brain sends a random number first, and both sides answer with an HMAC of it. The key itself never travels |
| The code holds an IP address, and the brain does not announce itself | After a change of address: "Scan the code on the laptop again" | Announce a service such as `_boop._tcp`. Then Android's own device picker finds the Mac ([8](#8-android-facts-that-will-bite)) |
| 4401 means "wrong key", but also "too slow" and "not understood" | Never delete the key after one 4401. (The page does) | A code of its own, such as 4400 |
| A note does not say which command it answers. `list` never answers. With 25 jobs, commands vanish | Take the result from `state`. Unlock a waiting button after 20 seconds | Send back an `id` when the command had one, always answer it, and say "busy" |
| No version in `welcome` | Be tolerant | A number that grows when something old changes |
| `alerts`, `trains` and `weather` have no time | See [4.8](#48-time-and-old-data) | The epoch when they were asked for |
| No message names the time zone | Use `America/New_York` | Its name in `welcome` |
| Two messages written in the same second have the same `id` in `mail` | Wait a second between two messages | A number, as everywhere else |
| `events` does not say for which events a reminder is set | Look for a reminder that begins with "get ready for" and the title | A field `going` in each row |
| One key for all phones, and every phone sees every message and fact | Say so when a phone is paired | One key for each phone, if the owner wants it |

### 4.10 `health`

How Boop is, for a page or a screen of its own (`app/health.html` shows all of it). It comes only when you ask with `health`, and
only to you, so ask again once a minute while somebody looks. The Mac puts it together in `dashboard.py`; the words are ready to
show. This is a real one, with only one entry in each list:

```json
{"type": "health", "now": 1798492800.0, "hours": 24, "title": "Boop is okay", "face": "watch", "points": 87,
  "why": "Weakest part: smoothness. The slow pictures: 125 ms, good up to 100 ms.",
  "last": {"at": 1798492744.0, "build": "1 e4f5a6b", "up": 71940, "mode": "awake", "battery": 100, "plugged": true},
  "areas": [{"name": "pictures", "title": "Smoothness", "about": "Do his pictures flow?", "level": "watch", "points": 87, "missing": ["work for a picture, asleep"],
    "numbers": [{"key": "worst", "words": "the slow pictures", "text": "125 ms", "level": "watch", "points": 87, "good": "good up to 100 ms", "plain": "The slowest pictures. You see these as a little stutter.", "behind": 177}]}],
  "curves": {"at": [1798491900, 1798492260, 1798492620], "mode": ["awake", "awake", "awake"], "width": 360.0, "begin": 1798406400.0, "end": 1798492800.0,
    "lines": [{"name": "free", "title": "Free memory", "about": "the least since he started", "unit": "kB", "good": 25, "more": true, "values": [43.0, 43.0, null]}]},
  "marks": [{"at": 1798420800.0, "kind": "change", "text": "New program, for: least free fast memory"}],
  "tried": [{"at": 1798420800.0, "kind": "Boop's program", "what": "1 e4f5a6b", "goal": "least free fast memory", "why": "28 kB of code moved out of the fast memory", "state": "kept", "word": "Stays", "verdict": "better", "note": "least free fast memory: 9 kB → 43 kB"}],
  "loop": {"stopped": null, "failures": 0, "limit": 3, "left": [{"kind": "programs", "left": 2, "of": 3}], "visits": [{"at": 1798491000.0, "note": "all is well, nothing changed"}]}}
```

| Field | Type | Meaning |
| --- | --- | --- |
| `now`, `hours` | number | The Mac's clock; how far back `curves` and `marks` go |
| `title`, `why` | string | The large line and the sentence under it |
| `face` | string | `good`, `watch`, `bad`, or `silent` (no report for five minutes, or never one) |
| `points` | number or `null` | 0 to 100: as good as the worst area. `null`: nothing measured |
| `last` | object or `null` | His last report |
| `last.at`, `last.up`, `last.build` | number, number, string | When, how many seconds he had been running, which program |
| `last.mode` | string | `asleep`, `awake`, `talk` |
| `last.battery`, `last.plugged` | number, boolean | Percent; on the cable |
| `areas` | list | Always the same six: steady, memory, smoothness, reflexes, connection, brain on the Mac |
| `areas[].name`, `areas[].title`, `areas[].about` | string | `alive`, `memory`, `pictures`, `touch`, `line`, `brain`; the title; the question behind it |
| `areas[].level` | string | `good`, `watch`, `bad`, or `unknown`. Never show it by color alone |
| `areas[].points` | number or `null` | As `points` |
| `areas[].missing` | list of strings | Numbers for which there was too little to measure |
| `areas[].numbers[].key`, `areas[].numbers[].words` | string | The number's short name, and its name for people. The worst comes first |
| `areas[].numbers[].text`, `areas[].numbers[].good` | string | The value and what is good, with units |
| `areas[].numbers[].plain` | string | What it means |
| `areas[].numbers[].level`, `areas[].numbers[].points` | string, number | As in the area |
| `areas[].numbers[].behind` | number | From how many minutes, taps or calls it comes |
| `curves.at`, `curves.mode` | list | One entry for each piece of time: its middle, and what he did then. At most 241. **Pieces without a report are missing**, so break the line when two are further apart than 2.5 times `width` |
| `curves.width`, `curves.begin`, `curves.end` | number | Seconds in one piece; the ends of the time axis |
| `curves.lines[].name` | string | `free`, `flow`, `stutter`, `finger`, `wifi`, `battery` |
| `curves.lines[].title`, `curves.lines[].about`, `curves.lines[].unit` | string | For people. The unit can be empty |
| `curves.lines[].good`, `curves.lines[].more` | number or `null`, boolean | Where good begins; `true`: more is better |
| `curves.lines[].values` | list | As long as `curves.at`, with `null` where nothing was measured |
| `marks[].at`, `marks[].kind`, `marks[].text` | number, string, string | What happened when: `change`, `back` (taken back), `crash` |
| `tried[].at`, `tried[].kind`, `tried[].what` | number, string, string | When, what kind of change, which one. The newest first, at most 12 |
| `tried[].goal`, `tried[].why` | string | The number it should make better, and the idea |
| `tried[].state`, `tried[].word` | string | `new`, `open`, `back`, `kept`, `undone`, and the same for people |
| `tried[].verdict`, `tried[].note` | string | How it ended, and the numbers before and after |
| `loop.stopped` | object or `null` | The repair loop stands still, since `at`, because of `why`. Only a person at the Mac can start it again |
| `loop.failures`, `loop.limit` | number | Failed changes in 24 hours, and at how many everything stops |
| `loop.left[].kind`, `loop.left[].left`, `loop.left[].of` | string, number, number | How many changes are still allowed today |
| `loop.visits[].at`, `loop.visits[].note` | number, string | When Claude looked after him, and what came of it |

### 4.11 `now`

What he does this second, and how he is in two words. Only for a connection with the role `health`: it comes right after the first message, and then each time something changes, never on a clock. The window on the Mac
(`app/monitor.html`) lives from it, and a widget or a notification on the phone could do the same. The words are ready to show, and their rules stand in `docs/health.md`, "The window on this Mac":

```json
{"type": "now", "what": "away", "busy": "", "cloud": true, "report": 1798498300, "did": {"name": "weather", "took": 2.2, "good": true, "at": 1798496000}, "now": 1798498740.0,
  "head": {"two": "Offline", "act": "Go and look at him.", "why": "No word from him since 4:41 PM.\nFace dark? Plug him in. Face lit? Switch him off and on.", "turn": true, "sign": "Offline",
    "button": {"press": "off", "text": "I switched him off"}, "call": {"title": "Offline", "text": "Go and look at him. No word from him since 4:41 PM."}, "smile": false, "eyes": "empty", "beside": ["No news", "since 4:41 PM"]}}
```

| Field | Type | Meaning |
| --- | --- | --- |
| `what` | string | `here`, `listening`, `thinking`, `speaking`, `away`. Never what somebody said |
| `busy` | string | The tool that works right now, or empty |
| `cloud` | boolean | Is the line to the cloud there that he talks through? |
| `report` | number | When he told how he feels for the last time. 0: never |
| `did.name`, `did.took`, `did.good`, `did.at` | string, number, boolean, number | The last tool he used, for how many seconds, whether it found something, when. `did` is `null` until then |
| `now` | number | The Mac's clock |
| `head` | object or `null` | How he is. `null` where nobody keeps a book about his health |
| `head.two`, `head.act`, `head.why` | string | The two big words, what somebody should do, and the small print (one or two lines) |
| `head.turn` | boolean | It is the owner's turn: the only time for a color |
| `head.sign` | string | The word for the menu bar, or empty |
| `head.button.press`, `head.button.text` | string | A button, or `button` is `null`. `off`: send the command `off`. `copy`: copy the facts, so that they can be given to Claude |
| `head.call.title`, `head.call.text` | string | Somebody should be called, or `call` is `null`. Once for each title, between 9 AM and 10 PM |
| `head.smile`, `head.eyes` | boolean, string | How to draw him: `open`, `asleep`, `listening`, `thinking`, `speaking`, `empty` (dashed: no news) |
| `head.beside` | list of two strings | What he does, in two short lines |

### 4.12 `story`

What happened to him and how his six parts are, for the lower half of the same window. Ask with `watch`: once when you open, after every new `report` in `now`, and once a minute.

```json
{"type": "story", "stretch": "day", "first": 1798489500, "begin": 1798489500, "now": 1798498740, "title": "Since 3:11 PM", "days": 0.1, "line": [[1798494900, 1798495000, "gap"]],
  "events": [{"at": 1798495000, "kind": "new", "text": "New version, for more free memory."}], "parts": [{"name": "memory", "title": "Memory", "level": "bad", "word": "nearly full"}], "chosen": "memory",
  "curve": {"name": "memory", "title": "Lowest free memory", "about": "since 4:57 PM", "unit": "kB", "how": "line", "scale": [0, 60], "wish": "25 kB or more is good", "limit": 25, "more": true, "value": 9.0, "width": 96.2, "points": [[1798498690, 9.0]]},
  "claude": {"title": "New version taken back at 4:55 PM", "lines": ["The test said: slower. The old version runs again.", "Next version after 7:00 PM. Failed tries: 1 of 3."], "button": null}}
```

| Field | Type | Meaning |
| --- | --- | --- |
| `stretch`, `begin`, `now` | string, number, number | The time that `curve` shows: from `begin` to `now` |
| `first`, `days`, `title` | number, number, string | When his record began, how many days ago that is, and the title for the last 24 hours |
| `line` | list of `[from, to, how]` | The last 24 hours as one line. `up`: he could not do his job. `gap`: nobody knows, or somebody wanted it. Everywhere else he was fine |
| `events[].at`, `events[].kind`, `events[].text` | number, string, string | What happened in the last 24 hours, the oldest first. `crash`, `undone` (a new version went back), `new`, `ring` (some trouble), `dot` (good to know) |
| `parts[].name`, `parts[].title` | string | Always the same six, in the same order |
| `parts[].level`, `parts[].word` | string | `good`, `watch`, `bad`, `unknown`, and a word for it. Show a sign, never only a color |
| `chosen` | string | Whose curve this is |
| `curve.name`, `curve.title`, `curve.about` | string | Whose, what, and since when it is like that. For a week or a month: how it was compared with the one before |
| `curve.unit` | string | `hours`, `wifi` (dBm; say strong from -55, medium from -67, weak above -80), `kB`, `seconds`, or empty: a plain number |
| `curve.how` | string | `line`, `bars` or `dots` |
| `curve.scale` | list of two numbers or `null` | The ends of the scale, always the same for one part. `null`: from 0 to the largest |
| `curve.limit`, `curve.more`, `curve.wish` | number or `null`, boolean, string | Where good begins; `true`: more is better; the same in words |
| `curve.value` | number or `null` | How it is now: the number that `word` comes from |
| `curve.width`, `curve.points` | number, list of `[time, value]` | Seconds in one piece, at most 97 pieces. Break the line when two are further apart than 2.6 times `width` |
| `claude.title`, `claude.lines` | string, list of strings | What the repairs are doing |
| `claude.button` | object or `null` | `press` is `leave` and `text` is what stands on it: send the command `leave` |

## 5. What the page does today: the feature list

`app/remote.html` is the reference. To see it with sample data, start the practice server and open
`http://127.0.0.1:8097/#k=practice-only-not-secret` on the Mac. The page has five screens (Talk, Stage, Sounds, Time,
Memory), a header, and a window that opens when something rings.

**On every screen**

| Part | What it does |
| --- | --- |
| Header | Name, one line about what Boop does, the last words that were said, a picture of Boop with a fitting face |
| Line about Boop | The first that fits: no connection "Looking for the laptop..."; `cloud` is `refused` "The robot's cloud refused the key. Look at the laptop."; something rings "Something is ringing!"; on stage "On stage, waiting for you"; `listening` "Listening"; `speaking` "Talking"; `connecting` "Waking up"; `idle` "Asleep. Say “Hi, Stack Chan”"; no cable "No USB cable, so I can't see what it does"; `AI.AGENT` "Awake somewhere in there"; any other app but `LAUNCHER` "Busy in another app"; else "On its home screen. Open AI AGENT to talk" |
| "Quiet!" | Always at the same place, never asks back: `hush` |
| Notes | At the bottom, at least 3.5 seconds, longer for long texts (70 ms for each character), red when `good` is `false`, two at most |
| No connection | "I can't reach the laptop. Trying again in 8 seconds." and "Try again". All other buttons are off |
| Links | Only addresses with `https://` become links |

"On stage" means everywhere: `stage` is neither `off` nor `waiting`.

**Talk**

| Part | What it does | Uses |
| --- | --- | --- |
| Goal | "Today: ..." or "Goal lived: ...". A tap opens the words for today | `words` |
| Log | Bubbles: "Heard in the room", Boop, "Laptop". Small lines for `tool` and `woke`. The time after a gap of 5 minutes. Sentences of `said` within 20 seconds are one bubble. The last 160 lines. "See the new words" when somebody has scrolled up | `welcome.talk`, `talk` |
| "Ask the robot" or "Say it out loud" | One text field, one switch. On stage only "Say it out loud" | `ask`, `say` |
| Voices | For saying: one of `welcome.styles`, kept on the phone | `say` |
| Ideas | For asking: 15 ready questions, such as "What's the weather?" or "When's the last train home?" | `ask` |

**Stage**

| Part | What it does | Uses |
| --- | --- | --- |
| How to get there | "On the robot, `way`. Open DANCE." Only while the robot is not on stage | `stage`, `way` |
| Head | A stick and two sliders, "Look straight ahead". At most 12 messages a second, and only when the value changed | `head` |
| Faces, lights | A picture for each face. Lights: both, left or right, and "Let the robot choose" (`auto`) | `feel`, `light` |
| Speak | A text field. The robot says it itself | `say` |

**Sounds**

| Part | What it does | Uses |
| --- | --- | --- |
| What is on | Cover, title, artist, time bar, back, play or pause, next. For calm sounds only "Stop". Position: `now - began` while it plays, else `at`, never more than `length` | `music` |
| Volume | A slider. At most one message in 150 ms. For 2.5 seconds after a touch the page ignores `state.volume`, else the slider jumps back | `volume` |
| Songs | A wish field, `songs.picks`, own playlists (play, forget, keep a new one with name and link). When `songs.hint` is not empty, only this sentence. After a wish the button waits for the note, at most 20 seconds | `music`, `playlist` |
| Dances | One button for each of `welcome.dances`. While he dances, his button says "Stop dancing". Hide the part when `songs.hint` is not empty: without a song he does not dance | `dance` |
| Calm sounds | One button for each | `music` |
| Soundboard | 12 sounds, then a button that shows all | `effect` |

**Time**

| Part | What it does | Uses |
| --- | --- | --- |
| Words for today | Why, quote, author, book link, goal. "I did it" or "Done!", "Another one", "Say it out loud", the number of stars | `words` |
| Good to know | `alerts`, the bad ones in red, and "To do today" with the `chores` | |
| Next trains | "Maple Square 10 and 18 min, leave in 3". Rules below | `trains` |
| Going out | Only when `home` is in Massachusetts. Days: Tonight, Tomorrow, This weekend; "Next weekend" on Saturday and on Sunday before 3 PM; "New Year's Eve" in the nine days before. Kinds: a bit of everything (empty `what`), parties, bars, live music, comedy, trivia and karaoke, festivals and markets, something free. Below the list: where it comes from, and "No age means it is not listed: check it, clubs are mostly 21+." | `events` |
| Restaurant | Everything in `spot`, "Call them", "Open the map", "Another one" | `spot` |
| Start a timer | 3, 5, 10 and 20 minutes, with a name if somebody wants one | `remind` |
| Coming up | Every reminder with a countdown (from 12 hours before) and a cross. A `watch` has no time: "I keep an eye on it and tell you." | `reminders`, `cancel` |
| Add a reminder | What, when (in words), again, how: "Say it out loud" (`reminder`), "Ring like an alarm" (`alarm`), "Let the robot talk about it" (`chat`) | `remind` |

Trains: `m = (at - now) / 60`. When `walk` is known, leave out trains with `m < walk - 0.4`, else those with `m < -0.4`. Show
the next three: "now" below 0.5 minutes, "at 11:15 PM" from 60 minutes on. "leave in" is the first `m` minus `walk`, rounded
down, or "leave now" below 1. When none is left: "none you can still catch".

**Memory**

| Part | What it does | Uses |
| --- | --- | --- |
| Facts | Add, search (from 6 facts on), forget with "Undo" for 7 seconds, "Bring back the last forgotten one" | `remember`, `forget`, `undo` |
| Messages | For whom (suggestions from `people`), text, from whom (kept on the phone). "Waiting" or "Delivered". A waiting one can be taken back | `message`, `unsend` |
| Lists | All lists. Add (no name means shopping), take off | `list` |
| Boop | Level, mood, town, cloud, cable. "Restart the robot" needs a second tap within 4 seconds and is hidden while `restart` in `state` is `false`. Links to `/health` (the page about his health, [4.10](#410-health)), `/personality` (the text for M5Stack's app) and `/boop` (his screens to play with; the app can leave it out) | `soul`, `home`, `restart` |
| His eyes | One switch: "Open his eyes" or "Close his eyes", and a sentence that says what then happens. Hidden while `eyes.works` is `false`. The app never shows a picture of his, and not who is there: nobody can watch the room through him | `eyes` |

**When something rings**: a window over everything, as long as `ringing` is not empty, with a short vibration. Titles: "Time's
up!" (`timer`), "Alarm", "A reminder for you", "I noticed something" (`news`), or "2 things are ringing". Buttons: "Stop"
(`heard`), 5 or 10 more minutes (`snooze`). It closes by itself when somebody stops it elsewhere.

In `state`, but not on the page: `weather`, `reminders[].label`, `alerts[].kind`, `trains[].route`, `events.rows[].told`,
`spot.dish`, `spot.when`, and `id`, `for`, `day`, `told`, `seen` of `words`.

## 6. Messages when the app is closed

**Today** the page can do nothing when it is closed. Messages come through the free app [ntfy](https://ntfy.sh)
(`pocket.py`). It is off until somebody types `robot phone-alerts`. The brain sends the text to the server ntfy.sh, which
keeps it for 12 hours, so this is the one thing that leaves the house. The name of the channel is a password, like the key.

| When | What arrives | Priority (5 is the loudest) |
| --- | --- | --- |
| Somebody asks the robot: "Send the shopping list to my phone" | The text | 3 |
| "Ring my phone, I can't find it" | "Boop found your phone", 6 times in 20 seconds | 5 |
| Something rang at home and nobody reacted | "Boop, from home" | 4 |

**What an app can do better**

| Way | Works | Does not work | Price |
| --- | --- | --- | --- |
| A. The phone rings by itself. The app copies `reminders` into Android's alarm clock whenever it is connected | Phone locked, app closed, Mac off, not at home | Reminders that were made or cancelled by voice while the app had no connection | Almost no battery, nobody else involved |
| B. The app stays connected at home (foreground service) | At home, while the phone is awake or the app is free from battery saving | In Doze without this exception. Away from home | A notification that never goes away, more battery |
| C. The app looks from time to time (WorkManager) | At home, at least 15 minutes apart. Keeps A up to date | On time. In Doze it waits | Little |
| D. ntfy stays | Everywhere with internet | Without internet | The text leaves the house. A second app |
| E. Google's push service (FCM) | Everywhere with internet | Without Google services | Every message goes through Google, and somebody needs a Google project. This breaks rule 3 |

Do A first, then C. B only if the owner wants it. D stays for messages away from home. E only if the owner says so.

**Honest limits.** Away from home, no app can get a new message without a service outside the house. And A can ring for
something that was cancelled at home a minute ago. So the ringing screen says "Last heard from Boop at 3:10 PM".

Rules for A:

- `timer` and `alarm` ring, `reminder` is a notification. `chat` and `watch` stay with the robot.
- After every `state`: set what is new, remove what is gone. Two entries are the same when `id` and `at` are the same.
- `at` is only the next time. Work out the following ones on the phone from `repeat`, in the brain's time zone
  ([4.8](#48-time-and-old-data)), so that 7:30 stays 7:30 when the clocks change. For `every:<seconds>` add the seconds.
- Set them again at every start of the app, after a restart of the phone and after an update of the app.
- While the app is connected, ring only when `ringing` says so, and stop when it is empty. Otherwise somebody presses
  "Stop" on the Mac, and the phone goes on.
- `reminders` does not say who made them. So each phone has a switch "Ring on this phone, too", and it is off at first.

## 7. M5Stack's own app

"StackChan World", a Flutter app. Its source is in `~/homelab/tools/robot/stackchan` (commit `0ba4c6b`, read only). Paths
and line numbers here are from there. The owner keeps using it for the voice and the personality.

| It does | How | Can our app do it? |
| --- | --- | --- |
| Voice, language, character text, memory, model, speed of the AI | Calls `https://xiaozhi.me/` with a Bearer token (`app/lib/util/xiao_zhi_util.dart:33-50`). The token comes from M5Stack's server (`:143-168`). It finds the AI by the robot's MAC address (`:198-255`) and sends `POST api/agents/{id}/config` (`:363-377`, fields in `app/lib/model/XiaoZhi/agent_create.dart:57-73`) | **No.** The token belongs to M5Stack's developer account. There is no official way for us. `/personality` on the brain has the text to copy into their app |
| Tools for the AI (MCP address), chat history | The same way | No. Our log has the last 40 lines |
| Camera, moving the robot from afar | Their server, with keys that are not in the source (`firmware/main/hal/utils/secret_logic/secret_logic.cpp`) | No |
| Dance: head, face, lights | Bluetooth, only while DANCE is open on the robot | The brain does it already. Use `head`, `feel`, `light` |
| Wi-Fi setup | Bluetooth, only in the robot's setup | Possible, but leave it to their app |
| Name, firmware, "Unbind & Reset" | Their server | No. **Never unbind the robot.** Pairing it again needs M5Stack's original firmware, and Boop will run our own |

For the record, the robot's Bluetooth. The app does not use it (rule 8):

| Fact | Where |
| --- | --- |
| Services `e2e5e5e0` (dance) and `e2e5e5ff` (setup). Characteristics `e2e5e5e1` motion, `e2e5e5e2` avatar, `e2e5e5e3` config, `e2e5e5e4` lights. All end in `-1234-5678-1234-56789abcdef0` | `firmware/main/hal/utils/bleprph/bleprph.h:42-65` |
| JSON of up to 2048 bytes, in pieces. Each begins with `AA 55 C3 01`, then number, count and whole length, 2 bytes each | `bleprph.h:68`, `firmware/main/hal/hal_ble.cpp:18-24` |
| Anybody nearby can read and write, without pairing. `{"cmd":"setWifi","data":{"ssid":"...","password":"..."}}` needs no handshake, so the Wi-Fi password travels as plain text | `firmware/main/hal/utils/bleprph/gatt_svr.c:81-118`, `hal_ble.cpp:491-528` |

## 8. Android facts that will bite

Read in Google's documentation on 28 December 2026. Nothing here has been tried on a phone yet.

| Fact | What it means here | Source |
| --- | --- | --- |
| **Local network permission.** Apps that target Android 17 (API 37) cannot reach addresses in the home network until the person allows `ACCESS_LOCAL_NETWORK` (group "Nearby devices"). Without it a TCP connection usually ends in a **timeout**, not in a clear error | Declare it, and ask right after "Connect to Boop" with one sentence why. Check it before every connection, and say "Android does not let me look into your home network" instead of "no connection". With target 36 or lower: do not declare it, `INTERNET` is enough | [Permission](https://developer.android.com/privacy-and-security/local-network-permission) |
| It counts for 10/8, 172.16/12, 192.168/16, 169.254/16, 100.64/10 and `.local` names, for OkHttp and WebView alike | The emulator's `10.0.2.2` needs it, too | [Definition](https://developer.android.com/privacy-and-security/local-network-definition) |
| Android 17 has a **device picker** for services in the network. What the person picks can be reached without the permission: `DiscoveryRequest` with `FLAG_SHOW_PICKER`, `NsdManager.registerServiceInfoCallback` | Only when the brain announces itself, which it does not today ([4.9](#49-weak-spots-of-the-server-today)) | [Permission, path A](https://developer.android.com/privacy-and-security/local-network-permission), [NsdManager](https://developer.android.com/reference/android/net/nsd/NsdManager) |
| **Plain `http://` and `ws://` are forbidden** by default since API 28. `android:usesCleartextTraffic` will be ignored for target 38 and above | Use a network security configuration, see below | [Configuration](https://developer.android.com/privacy-and-security/security-config), [attribute](https://developer.android.com/guide/topics/manifest/application-element) |
| **`.local` names**: Android can look them up since November 2021, if the device supports it, but not over VPN or mobile data | Do not rely on it. Keep the numbers as well | [DNS resolver](https://source.android.com/docs/core/ota/modular-system/dns-resolver) |
| **Mobile data.** A Wi-Fi without internet may not be the phone's default network | Ask for the Wi-Fi with `ConnectivityManager.requestNetwork` and give its `socketFactory` to OkHttp | [Network](https://developer.android.com/reference/android/net/Network) |
| **Notifications** need the runtime permission `POST_NOTIFICATIONS` since Android 13. Off for new apps | Ask when somebody switches on "Ring on this phone, too", not at the first start | [Permission](https://developer.android.com/develop/ui/views/notifications/notification-permission) |
| **Exact alarms** need `USE_EXACT_ALARM` (given automatically, only for alarm and calendar apps in the Play Store) or `SCHEDULE_EXACT_ALARM` (the person allows it in the settings; check `canScheduleExactAlarms()`). Alarms are gone after a restart | `setAlarmClock()` for timers and alarms: Android never moves it, and it works in Doze. Set them again on `BOOT_COMPLETED` | [Alarms](https://developer.android.com/develop/background-work/services/alarms) |
| **Full screen when locked** needs `USE_FULL_SCREEN_INTENT`, meant for calls and alarms. Check `canUseFullScreenIntent()` | For timers and alarms. Without it a loud notification has to do | [Android 14](https://developer.android.com/about/versions/14/behavior-changes-14) |
| **Sound from the background** is limited on Android 17, and fails silently. Allowed with an exact alarm permission and `USAGE_ALARM` | Play the ringing with `USAGE_ALARM` | [Background audio](https://developer.android.com/about/versions/17/changes/bg-audio) |
| **Doze**: a phone that lies still has no network, also for a connection that was open. `setAlarmClock` still works | No line survives the night. Way A in [6](#6-messages-when-the-app-is-closed) is the only one that rings for sure | [Doze](https://developer.android.com/training/monitoring-device-state/doze-standby) |
| **Foreground service**: type `connectedDevice` fits a device in the network. It needs `FOREGROUND_SERVICE_CONNECTED_DEVICE` and for example `CHANGE_NETWORK_STATE`. `dataSync` ends after 6 hours a day | Only for way B | [Types](https://developer.android.com/develop/background-work/services/fgs/service-types), [timeout](https://developer.android.com/develop/background-work/services/fgs/timeout) |
| **WorkManager** repeats at least 15 minutes apart | Only for way C | [Work](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work) |
| **Backup** copies the app's files to the cloud and to a new phone, by default | Key and saved `state` go into `noBackupFilesDir`, which is never copied. Also set `android:dataExtractionRules`. `EncryptedSharedPreferences` is deprecated | [Backup](https://developer.android.com/identity/data/autobackup), [deprecated](https://developer.android.com/reference/androidx/security/crypto/EncryptedSharedPreferences) |
| **Screenshots** and the picture in the list of recent apps | `FLAG_SECURE` on the pairing screen | [Activities](https://developer.android.com/security/fraud-prevention/activities) |
| **Scanner**: Google's code scanner needs no camera permission and works on the phone, but needs Google Play services | `com.google.android.gms:play-services-code-scanner` | [ML Kit](https://developers.google.com/ml-kit/vision/barcode-scanning/code-scanner) |
| **Edge to edge** cannot be switched off with target 36 and above, and predictive back is on: `onBackPressed` is not called | Compose with insets, `BackHandler` | [Android 16](https://developer.android.com/about/versions/16/behavior-changes-16) |
| **Installing without the Play Store**: from 2027 on Android asks for verified developers worldwide. With ADB (cable) it stays free. There is a free account for up to 50 devices. An update needs the same signing key as the version before | Install by cable. Ask the owner before anybody makes an account. Keep the key outside Git, and know where it is: with another key the app must be removed first, and the pairing is gone | [Verification](https://developer.android.com/developer-verification), [small account](https://developer.android.com/developer-verification/guides/limited-distribution), [signing](https://developer.android.com/studio/publish/app-signing) |

The network configuration. The addresses are numbers and change, and the format has no ranges, so the simple way is to allow
plain traffic for the whole app and to check in our own code that the address is private (rule 1):

```xml
<!-- res/xml/network.xml, in the manifest: android:networkSecurityConfig="@xml/network" -->
<network-security-config>
    <base-config cleartextTrafficPermitted="true" />
</network-security-config>
```

A stricter way, not tried yet: allow plain traffic only for one made-up name (`<domain>boop.local</domain>`), always connect to
`ws://boop.local:<port>/live`, and let an OkHttp `Dns` object answer this name with the address from the code. The brain does
not look at the name. Then Android itself forbids every other plain connection.

The manifest needs `INTERNET`, `ACCESS_NETWORK_STATE`, `ACCESS_LOCAL_NETWORK` (target 37 and above) and, for ringing,
`POST_NOTIFICATIONS`, `USE_EXACT_ALARM` or `SCHEDULE_EXACT_ALARM`, `USE_FULL_SCREEN_INTENT`, `RECEIVE_BOOT_COMPLETED`, `VIBRATE`.
Nothing for Bluetooth, camera, location or contacts.

## 9. Plan

Suggested parts, small on purpose: Kotlin, Jetpack Compose, OkHttp for the web socket, kotlinx.serialization with
`ignoreUnknownKeys`. One class owns the line and gives out a `StateFlow` with the last `state`. The screens only read it and
send commands. No database, no server of our own, no other library without a reason. Target API 37 from the first day, so
that the permission for the local network is part of the design.

On this Mac today: the Android SDK in `~/Library/Android/sdk` with platforms 34 to 36 and emulator images for Android 16 (with
Google Play). Platform 37 and Android Studio are missing, and `adb` is not in the PATH. Ask before you download anything.

Each step ends with something the owner can use. Go on only when "done" is true.

| Step | Do | Done means |
| --- | --- | --- |
| 0 | Get answers to [11](#11-questions-only-the-owner-can-answer). Make the project in `robot/android/`, with a `.gitignore` for `build/`, `.gradle/`, `local.properties`, `*.jks`, `*.keystore` | An empty app starts in the emulator and on the owner's phone. `git status` shows no build files. `robot safe-to-commit` finds nothing |
| 1 | The line: connect, read `welcome`, `state`, `talk`, `note`, `cover`, connect again | The app shows name and status from the practice server. Stop the server: the app says so within seconds. Start it: it connects by itself. A unit test reads every JSON example of this document. Unknown fields and types do no harm |
| 2 | Pairing: scan, check, save, "Forget this robot" | It pairs with a practice code. An address that is not private is refused. A wrong key gives one clear sentence. The key is not in `adb logcat`, not in the recent apps, not in a backup |
| 3 | First screen, only reading: status, warnings, trains, coming up with countdowns, words for today | The same as the page next to it, with the practice server in all three forms. TalkBack reads it, and the largest font fits |
| 4 | "Quiet!", ringing (Stop, 5 more minutes), timers and reminders | A timer set on the phone rings on both, and "Stop" ends both |
| 5 | Talk: log, ask, say | A question shows `heard`, `tool` and `said`. On stage only "say" is offered |
| 6 | Sounds: what is on, volume, wishes, playlists, calm sounds, soundboard | The slider never jumps back. The time bar is right after a pause. Without Spotify there is one plain sentence |
| 7 | Memory: facts, messages, lists, town, restart | Forget and undo. A message can be taken back. Nothing private in a notification on the locked screen |
| 8 | Stage: head, faces, lights | Smooth with 12 messages a second. The robot stands straight when the screen closes |
| 9 | Going out and the restaurant | Links open in the browser, the call opens the phone app and does not dial by itself |
| 10 | Ring when the app is closed: way A of [6](#6-messages-when-the-app-is-closed), then C | With `adb shell dumpsys deviceidle force-idle` and flight mode an alarm still rings on time. Cancelled ones are gone after the next connection. It works after a restart of the phone |
| 11 | Extras, only if wanted: share to Boop (text to a list, Spotify link to `playlist`), a "Quiet!" tile, a widget, staying connected at home (way B) | Each one alone, each one can be switched off |

After every step: the practice server first, then the real brain together with the owner.

## 10. Test without the robot

```bash
~/homelab/robot/.venv/bin/python ~/homelab/robot/android/practice_server.py
```

This starts the real class `Remote` from `remote.py` with made-up data on `127.0.0.1`, port **8097**. The practice key is
`practice-only-not-secret`. It makes no sound, asks nobody on the internet, never opens the real data, the USB port, Bluetooth
or Spotify, and forgets everything when it ends (Ctrl+C). Never develop against port 8095: that is the real robot, and it
talks to real people in a real room.

| Start it with | What you get |
| --- | --- |
| nothing | An ordinary day with everything filled in. The robot sleeps in AI AGENT |
| `empty` | A brand-new robot: no town, no cable, no Spotify, nothing saved. Every list is empty |
| `stage` | The robot stands on its stage: `head`, `feel` and `light` work, `ask` does not |
| `--port 9000` | Another port, for a second one at the same time |

| From | Address for the app |
| --- | --- |
| Android emulator | `http://10.0.2.2:8097/#k=practice-only-not-secret` ([10.0.2.2](https://developer.android.com/studio/run/emulator-networking-address) is the Mac's own 127.0.0.1) |
| A phone on the USB cable | First `~/Library/Android/sdk/platform-tools/adb reverse tcp:8097 tcp:8097` ([adb reverse](https://developer.android.com/develop/ui/views/layout/webapps/access-local-server)), then `http://127.0.0.1:8097/#k=practice-only-not-secret` |
| A browser on the Mac | `http://127.0.0.1:8097/#k=practice-only-not-secret`: the page, to compare |

A code to scan: `~/homelab/robot/.venv/bin/python -c "import segno; segno.make('http://10.0.2.2:8097/#k=practice-only-not-secret').save('practice.png', scale=10)"`.
In the emulator: Extended controls, Camera, Virtual scene images, Add image
([how](https://developer.android.com/studio/run/emulator-use-camera)).

| Do | See |
| --- | --- |
| `{"do": "remind", "what": "tea", "when": "in 5 seconds", "kind": "timer"}` | It rings after 5 seconds, for 36 seconds |
| `{"do": "ask", "text": "What time is it?"}` | `woke`, `heard`, `tool`, `said` within 6 seconds, and `robot` goes through `listening`, `speaking`, `idle` |
| `{"do": "music", "what": "Espresso"}` or a style such as "jazz" | A song with a cover. Every other title: "I can't find that on Spotify." |
| `{"do": "restart"}` | `robot` is `unknown` for 6 seconds |
| `{"do": "home", "place": "Nowhere"}` | An error. Every other town exists |
| Stop the server, start it again | 1001, then your waiting times. All data is new |
| A wrong key | 4401 after one second |
| 13 lines at once | 4408 for the last one |
| A phone that lies still | `adb shell dumpsys deviceidle force-idle`, back with `adb shell dumpsys deviceidle unforce` |

What the practice server cannot show: voices (each sentence is two seconds of silence), how long the
real robot takes to hear a question, real covers, slow Wi-Fi, a changed address, and a restart twice in a row (it always works).

## 11. Questions only the owner can answer

1. Which phones, and which Android versions? One phone or two? What about an iPhone: does the page stay for it?
2. May everybody with the app read all messages and facts? Today every phone with the key can.
3. Shall reminders also ring on the phone, on whose phone, and also away from home?
4. Does ntfy stay for messages away from home? The app alone cannot do that without a service outside the house.
5. May the brain get the small changes from [4.9](#49-weak-spots-of-the-server-today)? The two that help most: it announces
   itself in the network, and it proves the key instead of receiving it.
6. Can the router always give the Mac the same address? Then nobody has to scan again.
7. How does the app get onto the phones: by cable from this Mac, or in another way?
8. Name, icon and application ID? With another ID Android sees a different app, so it should
   [never change](https://developer.android.com/build/configure-app-module). No person's name in it. And the look: dark like
   the page, or cream and night blue like Boop's new screen (`boop/README.md`)?
9. Which three things do you want within one second after opening it? They decide the first screen.
