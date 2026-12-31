# Boop: start here

For coding agents. This page is enough to begin: find your task in the table, read what stands there, and leave the rest closed. The page for people is [README.md](README.md).

Boop is a StackChan, a small desk robot made by M5Stack. It talks through a free cloud, XiaoZhi. This folder is its brain on the Mac: a Python program that gives that cloud 31 tools,
serves a phone page, and feeds Boop's own screens. The screens are C++. The same files run in the browser (the preview) and on the robot's chip.

```
person ── voice ──> robot ── Wi-Fi ──> XiaoZhi cloud ── calls a tool ──> link.py ──> powers.py ──> a short text as the answer
                      ^                                                                │
                      ├── cable, or Wi-Fi port 8095 ── nerve.py, remote.py <───────────┤ panel.py picks what the screens get to know
                      └── Bluetooth, only in the app DANCE ── stage.py, director.py <──┘ room.py, audio.py: the sound from the Mac
```

## Your task

Run every command in this folder. The seconds are for this Mac when it is not busy.

| You want to | Read | The code | Check |
| --- | --- | --- | --- |
| teach Boop something by voice, or change how it answers | [docs/brain.md](docs/brain.md), "An old tool should know more", then "A new tool" | `powers.py` and the module behind it | `./robot test powers` and the module's test, 40 s |
| reminders, alarms, times ("every other Friday") | the first 20 lines of `times.py`, `clock.py`, `watch.py` | the same | `./robot test times watch day panel`, 40 s |
| change the phone page or the big screen | [android/README.md](android/README.md), chapters 4 and 5 (every message and button) | `app/remote.html`, `app/screen.html`, `remote.py` | `./robot test pages remote phone_doc`, 15 s |
| change Boop's face or a screen | [boop/README.md](boop/README.md) | `boop/src/`, `panel.py` | `boop/build.sh && node boop/tools/check.mjs`, 25 s. Then look at pictures |
| make the screens faster | [boop/README.md](boop/README.md), "How a picture gets to the glass", then [docs/tried.md](docs/tried.md): what the real chip says | `boop/src/scene.cpp`, `ui.cpp` | `boop/firmware/simulate.sh slow` before and after, 100 s each |
| what he sees and does with his camera | [docs/eyes.md](docs/eyes.md) | `eyes.py`, `portrait.py`, `boop/firmware/robot/eyes.cc` | `./robot test eyes portrait`, 25 s, and `node boop/tools/check.mjs eyes drawing` |
| change the program on the chip | [boop/firmware/README.md](boop/firmware/README.md) | `boop/firmware/` | `boop/firmware/simulate.sh`, then the tests named there |
| put a new version on the robot | [docs/health.md](docs/health.md), "Before a program goes on" | `trials.py` | `boop/firmware/test.sh`, 8 minutes, in the background |
| make him healthier: speed, memory, crashes, tools that fail; or you come by on a schedule | [docs/health.md](docs/health.md), then [docs/tried.md](docs/tried.md) | `health.py`, `trials.py`, `dashboard.py` | `./robot test health trials`, 15 s |
| change the widget about him on the Mac | [docs/health.md](docs/health.md), "The widget on this Mac" | `monitor.py`, `app/monitor.html`, `app/monitor.swift` | `./robot test monitor pages remote`, 20 s, then `node tests/pictures.mjs DIR --states`, 15 s, and look |
| know how he behaves on the real robot | [boop/firmware/FIRST-START.md](boop/firmware/FIRST-START.md) | | `./robot pulse`, `./robot health` |
| build the Android app | [android/README.md](android/README.md) | `android/` | `./robot test phone_doc`, and its practice server |
| texts: jokes, restaurants, quotes, first aid, the personality | [docs/brain.md](docs/brain.md), "Texts" | `content/`, `app/character.txt` | `./robot test texts spots morning places`, 15 s |
| find out why it does not work | [docs/robot-facts.md](docs/robot-facts.md) | | `./robot status`, `./robot log 50` |

**Never read a whole program.** `powers.py` costs 20,000 tokens, `app/remote.html` 27,000. `./robot map powers.py weather` lists the parts with that word and the line where each begins; then `sed -n '640,668p' powers.py`.
`./robot map` alone says what every file is for (4,000 tokens). Which test covers which file: the table in [docs/brain.md](docs/brain.md). Every module begins with how to call it: `head -25 clock.py`.

## Commands

| Command | Seconds | |
| --- | --- | --- |
| `./robot map FILE WORD` | 0 | the parts of a program and their lines. Without WORD: all of them |
| `./robot test quiet` | 180 | every test, one line each. Silent. His voice alone takes nearly all of that time, so while you work run only the tests you need. Without `quiet` one more opens the loudspeaker to play silence |
| `./robot test times day` | 3 to 40 | only these. The names are the files `tests/test_NAME.py`. All output of one: `.venv/bin/python tests/test_times.py` |
| `./robot safe-to-commit` | 1 | looks for private things in the files that Git would take. Before every commit |
| `./robot again` | 5 | **the running brain keeps the old code until you do this.** Is it off? `./robot start --no-stage`. Without `--no-stage` macOS asks the owner about Bluetooth |
| `./robot status` | 1 | is everything connected? Which app is open on the robot? |
| `./robot health` | 1 | how he is, part by part, and what is worth a repair. `./robot health crash`: which line of the program crashed. `./robot pulse`: his last half hour |
| `./robot monitor` | 3 | opens the widget about him that stays on this Mac's screen, and starts it anew after a change. `./robot monitor off` ends it for good |
| `./robot trial` | 1 | which change is being watched, what was tried, how many tries failed |
| `boop/build.sh` | 5 to 10 | screens for the browser. `boop/web/boop.wasm` is in Git: build it and commit it together with the sources |
| `node boop/tools/check.mjs` | 15 | plays with all screens. Prints only what is wrong. `node boop/tools/check.mjs hands` runs one part |
| `node boop/tools/shoot.mjs DIR` | 5 | 68 pictures of all screens (`DIR night`: the dark colors). Then `~/homelab/tools/drawing/venv/bin/python -I boop/tools/sheet.py DIR all.png`, and look at it |
| `boop/firmware/simulate.sh` | 60 | the same screens on a simulated chip (needs Docker). `count`: how much work, `slow`: how long a picture takes with his slow memory, 100 s each. `alive`: everything at once, 140 s. `talk`: he speaks, 60 s |
| `boop/firmware/build.sh` | 90 | the program for the real chip. Four minutes when a setting or a header of LVGL changed. It installs nothing |

**In a Git worktree** `./robot test`, `map` and `safe-to-commit` work on the files of that copy, `status`, `log`, `health` and `trial` ask the real brain, and everything that would touch the brain or the robot refuses.
`simulate.sh`, `test.sh` and `firmware/build.sh` need `BOOP_BUILD=/some/folder` there. Not in a worktree: the restart. It comes after the merge.

## Never

1. **A program goes on the robot with `./robot trial program`, and in no other way** (`--for new` when it brings something new). It checks the tests, says NO while somebody needs him (then try again later), compares his numbers and takes back what is worse. The owner allowed that at any time.
   **Don't wait for a better hour:** what you build with the owner goes on as soon as it is tested, also while the one before is still being watched ([docs/health.md](docs/health.md), "Together with the owner"). Only a visit on a schedule has a budget.
   `./robot original` (M5Stack's program back) only when they ask. Never `idf.py flash`, `otatool.py`, or erasing its whole memory: its Wi-Fi, its number and its place in the cloud would be gone.
2. **Never unbind the robot** in the app StackChan World. Never turn its head by hand.
3. **Never show a key:** `secrets/`, `data/*.key`, the link and the code of the phone page, the access point address, `backups/`. Not in a log, a test, a commit or an answer.
4. **Never make noise unasked.** Tests are silent (`ROBOT_SILENT=1`). `tests/talk.py` speaks to the robot out loud: only when the owner says so. Never record the room, and never open his eyes (the camera) for the owner: `./robot eyes practice` works without them.
5. **Never invent facts for Boop.** Quotes, restaurants and first-aid steps have a source next to them, and tests check it. Serious things get plain answers: no joke about health, danger or sadness.
6. Nobody's real name, home or train stops go into code, tests or commits. They stand only in `data/`, which Git does not take. People in examples are Sam and Robin.
7. No games, no shows, no built-in music, no shopping screen, only one look for the face: they were taken out on purpose.
   He knows exactly three dances, the Renegade, Corvette Corvette and Crank That, because the owner asked for these three. No fourth one without their word.
8. **Never loosen the brakes** (`BRAKES` in `trials.py`) to get something done, and never type `./robot trial go on` for the owner.
9. Never run the old bridge in `voice/xiaozhi-bridge` while the brain runs. Both use the same address.

## Traps

- **A tool's answer:** at most about 1,000 bytes, or the cloud drops it. And it must ask the robot to say something: after a silent turn the robot is deaf for minutes.
- **The cloud reads the list of tools once per connection.** A new tool or a new description counts only after a restart of the brain.
- **A name lives in more than one place.** A message to the screens: `panel.py` and `boop/src/read.cpp`. A command from a page: `remote.py` (`do_...`), the page, `android/README.md`. A test fails when they differ.
- **At most three tests at a time.** `./robot test` takes care of that. Many at once also stop the Mac's sound system (`coreaudiod` at 100 %).
- **The simulated chip has no camera and no motors.** So its tests say nothing about their drivers, and a program that had passed all of them crashed after one second. Something new of that kind gets a test like `tests/camera.c` first: the real driver, and a pretend part around it that does everything in the worst moment.
- **A pretend finger, not a function call:** test a screen by moving the finger (`touch`), or you miss what people really do.
- **Numbers and texts between two programs:** `7` from Python came back as `"7"` from the screen, and nothing complained. Convert where they meet.
- **Python's `split()` also cuts at a no-break space**, the one that holds "4 min" together.
- **Time:** the brain's local time is `store.now()`, never `datetime.now()`, or the tests cannot move the clock. The robot's cable log and the cloud use their own.
- **Edits by script:** check that the old text stands in the file exactly once. Lines are up to 250 letters long: `cut -c1-200` keeps your reading cheap.
- Don't open `boop/fonts/*.c`, `boop/web/boop.wasm` or `content/mornings.json` (140 KB). They are made by programs, or you want only one entry.
- A helper of the type Explore or Plan does not get this page by itself: put the rules it needs into its task.

## Done means

1. Tests are good: `./robot test quiet`, and `node boop/tools/check.mjs` when a screen changed. Something new has a test of its own.
2. You looked at it: pictures of the screen, the page in a browser, or the real answer of the tool.
3. `./robot safe-to-commit` is quiet. Commit on `main`. The message says what people get, not which files changed.
4. The brain runs the new code: `./robot again`, then `./robot status`. The robot itself must not restart from that. New screens reach him only with a new program: `./robot trial program --for new --why "..."`.
5. The papers are true again. Only these:
   - something new to say: the table in [README.md](README.md), and `app/character.txt` if Boop has to know it (then the owner must paste it into the app once more)
   - how it works now: the page you read for this task. `./robot test docs` finds paths, commands and names in these pages that no longer exist
