# Boop's own program for the robot

M5Stack's software for the StackChan, with our face, our screens and a line to the Mac in it. The voice, the wake word, the
cloud, the camera and the motors stay M5Stack's. They publish their source (MIT license), so we change it at about 30 places and add our own files.

**Nothing in this folder touches the robot by itself.** Only `install.py put --yes` writes to it, and only after its checks.

## Every day

| Command | What it does |
| --- | --- |
| `./test.sh` | **before a program goes on the robot:** builds it and plays all four tests below, about seven minutes. It notes that they were good, and `robot trial program` asks for that note |
| `./build.sh` | builds the program. The first time about 15 minutes, later one or two |
| `./simulate.sh` | the screens on a simulated chip: every picture must be the same as in the browser |
| `./simulate.sh alive` | everybody talks at once, with a pretend Mac at the other end of a real line |
| `./simulate.sh count` | how much work every screen is for the chip, and which pictures take longer than 40 ms. Before and after every change to how things are painted |
| `python3 simulator/boot_test.py` | power cuts, crashes, endless loops: does M5Stack's original come back? |
| `~/homelab/tools/esptool/.venv/bin/python -I simulator/install_test.py` | plays the installer on a simulated chip, with the cable pulled out in the middle |
| `robot boop look` | which programs are on the robot, and which one starts. Changes nothing |
| `robot boop copy /Volumes/STICK` | a second copy of the backup, on a USB stick. `robot boop copy here`: on this Mac, in `~/Boop backup`, locked |
| `robot boop put` | all checks before installing. With `--yes` behind it: it installs |
| `robot original` | M5Stack's program again. A few seconds, nothing is lost |
| `robot pulse` | how the program on the robot feels: speed, memory, crashes |

`look`, `put` and `original` talk to the start program of the chip, so the robot restarts once, even when nothing is changed. Afterwards M5Stack's program
stands on its home screen: tap AI.AGENT there. Ours opens the face by itself.

A new Mac: `tools/get.sh` fetches the building kit (about 7 GB in `~/homelab/tools/robot`; undo: delete that folder).

The day on which it goes onto the robot, step by step, with everything to look at and to measure: [FIRST-START.md](FIRST-START.md).

## The rules

1. **Our program goes on only with `robot trial program`.** The owner allowed that at any time on December 28. Everything else that writes to the robot needs their yes, every time. There is a second copy of the backup in `~/Boop backup`.
2. Never `idf.py flash`, never `otatool.py`, never erase the whole memory. They would write over the start program and over the
   settings: Wi-Fi, the robot's own number, its place in the cloud. `install.py` writes only our place and our boot entry.
3. **Never unbind the robot** in the app StackChan World. Pairing it again works only with M5Stack's program, and the
   personality text would be gone.
4. The project name `stack-chan` and the version `1.6.2` stay as they are: the cloud gets them. Our own mark is `BOOP 1 <commit>`, at byte 288 of the file.
5. Don't edit M5Stack's source in `~/homelab/tools/robot/stackchan`. Change the copy, then `tools/hooks.sh` writes the patch.

## The way back

The robot has room for two programs. M5Stack's 1.6.2 stays in place 1, ours is in place 0 since December 28, 2026.

- The first minute is a trial. If our program crashes, hangs or loses its power then, the start program takes M5Stack's by itself.
- Later, five crashes in a row, or eight restarts without a good minute, bring it back, too.
- A task that is stuck counts as a crash: the watchdog bites after ten seconds. A screen that stands still for half a minute, or a talking part that is
  deaf for five minutes, too.
- After three crashes in a row it starts without the line to the Mac, because what comes in from outside is the most likely reason. After ten good
  minutes it lets the Mac in again. If that makes it crash, the fifth crash brings the original back.
- A restart that somebody wanted (M5Stack's menu, leaving an app) does not count.
- By hand: `robot original`.

All of this was played on a simulated chip with the robot's real start program. What a simulator cannot prove: a power cut in the very moment of
writing, the start program's own watchdog, and everything about the real display, motors and radio.

## What does not work with our program

| What | Why | What instead |
| --- | --- | --- |
| AVATAR, CAMERA and MOTION in the app StackChan World | They run through M5Stack's server, and the secret for it is only in M5Stack's own build. AVATAR is hidden in the menu | The stage of our phone page moves the head |
| Pairing the robot, the page Account and the factory reset in SETUP | The same secret | `robot original`, pair it there, then `robot boop put` |
| The app center, and updates from the cloud | They would write over M5Stack's original, and that is the way back. Both are switched off | A new version of M5Stack's software: get its source, build again |

Voice, personality, language and memory in StackChan World should go on working: for them that app talks straight to the cloud and never to the robot. We read that
in its published source; nobody has tried it yet.

When the cloud no longer knows the robot, the face says so, and two taps bring M5Stack's program, which can pair it again.

As in the original: volume 0 silences alarms, too, and a reminder that the AI puts into the robot itself is gone after a restart. The Mac's reminders are not.

## What is where

| Place | What it is |
| --- | --- |
| `stackchan.patch` | every change to M5Stack's files |
| `robot/boop_robot.cc` | the glue: which event of the robot becomes which message for the screens, and what the screens may ask for. Also head, lights, pulse |
| `robot/boop_display.cc` | takes the place of M5Stack's display class |
| `robot/light_sensor.cc` | is it dark in the room? Below 50 it is, above 150 it is not. Without a lamp the first real room said 10 to 25, with one 350 to 600 |
| `robot/guard.cc` | when is this program fine? |
| `components/boop/device.cpp` | the box: every task drops its notes there, only the drawing task empties it |
| `components/boop/line.cpp` | the line to the Mac over Wi-Fi (WebSocket, port 8095) |
| `components/boop/tune.cpp` | numbers that the Mac may change while Boop runs, and how far |
| `components/boop/memory.cpp`, `memory.lf` | what must not take room in the small, fast memory inside the chip: see below |
| `components/safe_start/` | the way back, plain C, no other parts of Boop in it |
| `../src/` | the screens themselves. The browser preview uses the same files |
| `simulator/` | the test programs for the simulated chip |

## Change it

| You want to change | Where | Then |
| --- | --- | --- |
| how the screens look | `../src/`, see [../README.md](../README.md) | `../build.sh`, its checks, then `./simulate.sh` |
| what the robot tells the screens, head, lights, the light sensor, the way back | `robot/`, `components/safe_start/` | `./build.sh`, and `simulator/boot_test.py` for the way back |
| how notes, pictures and the line to the Mac work | `components/boop/` | `./simulate.sh alive`, `./build.sh` |
| M5Stack's own files | the copy in `~/homelab/tools/robot/build/boop-src`. Never the source beside it | `./build.sh` until it works, then `tools/hooks.sh`: it writes `stackchan.patch`. Without that your change is lost with the next patch |
| a setting of the chip or of LVGL | `settings.defaults` | the next build makes all 2,400 files again: four to five minutes |

Traps:

- Don't save a source file while a build is running: it may end up half old, half new.
- `ESP_LOGI`, `FD_SET` and `vTaskDelayUntil` are not functions but pieces of code: after an `if` they need braces.
- The compiler refuses `snprintf(small, sizeof small, "%s", text)` when the text could be longer. Use `put()`.
- The simulated chip has no real clock. Only `count` gives numbers that one can compare: 4 ns for each instruction, always the same.
- Nothing from the network, the voice or a timer may touch LVGL. It drops a note in the box (`Device`), and the drawing task empties it.
- The log of a build is `~/homelab/tools/robot/build/boop.log`, the log of the simulated chip `tape/chip.log` and `tape/count/chip.log` beside it.

The memory of the chip, 16 MB. `install.py` writes only what is bold:

| From | Size | What |
| --- | --- | --- |
| 0x0 | | start program and this table |
| 0x9000 | 16 KB | settings: Wi-Fi, the robot's number. **Never erase, never print** |
| 0xd000 | 8 KB | two entries that say which program starts. **Ours is the first**, M5Stack's the second |
| 0x20000 | 5,056 KB | place 0: **our program** |
| 0x510000 | 5,056 KB | place 1: M5Stack's 1.6.2 |
| 0xa00000 | 4 MB | M5Stack's pictures and sounds |
| 0xe00000 | | notes about the last crash |

## Who runs when

| Task | Core | Priority | What for |
| --- | --- | --- | --- |
| microphone | 0 | 8 | M5Stack |
| loudspeaker | 0 | 4 | M5Stack |
| wake word, echo | 1 | 3 | M5Stack |
| `stackchan` | 1 | 3 | our `update()`, 50 times a second: head, lights, lamp, light sensor, cable |
| voice packing | 1 | 2 | M5Stack |
| `taskLVGL` | 1 | 1 | our pictures. It takes at most 62 % of its core, 45 % in a talk, and 85 % for the moment in which a page moves |
| `line` | 0 | 2 | the line to the Mac |
| timers | 0 | 22 | M5Stack's timer asks the touch glass every 20 ms. While a finger is on it we ask every 10 ms, or a list follows the finger in uneven steps |

How a picture gets to the glass is in [../README.md](../README.md). Nobody waits for the screen, and the screen waits for nobody. Text messages from outside never reach the parser before `flat()` has counted
their brackets: 3,000 of them in a row once ate the memory of a whole task.

## The small memory

There are 8 MB of memory beside the chip, and a small, fast one inside. 273,000 bytes of the small one are free by the count of every build
(242,000 when our program first looks: `./robot pulse`), and the voice and the Wi-Fi need nearly all of them. When nothing is left, first the Wi-Fi loses words, then something crashes. So everything
stays out that does not have to be in there:

- LVGL's things, messages, the screens and the stack of `line` lie in the big memory (`memory.cpp`, `heap_caps_malloc(…, MALLOC_CAP_SPIRAM)`).
- 28 kB of code for JPEG pictures run from the flash (`memory.lf`). It is needed for a photo, not all day.
- M5Stack's two tables for random numbers, 5 kB, come only when its menu needs them (`stackchan.patch`).

What takes room before the program even starts: `~/homelab/tools/robot/build/boop/stack-chan.map`, sections `.iram0` and `.dram0`. What takes it later:
`steps` in the pulse. **Never** put into the big memory: what an interrupt needs, what goes over a wire by itself (DMA), and the stack of a task that
writes to the flash. While the flash is written, the big memory is not there.

## The line to the Mac

1. The Mac's brain listens on port 8095. The robot has its own key (`data/robot.key` on the Mac), which can do less than a phone's key.
2. While the robot does not know the Mac, it says `looking for a home` through the USB cable. The brain answers with the Mac's name, its address and the key.
   So a new robot, or a new Wi-Fi, needs the cable once, and nobody has to type anything.
3. From then on it finds the Mac by its name, or by its last address, and tries again by itself.
4. The messages are the ones of the preview (`../src/read.cpp`, `../../panel.py`). In addition the robot tells how the talk goes (`felt`) and once a
   minute how it feels (`pulse`).
5. Two messages are for the robot itself, not for its screens. Both live only in the memory: after a restart everything is as built.
   - `{"t":"tune","light":[50,150],"share":[62,45,85],"step":[30,20,40]}`: the limits for dark and light; how many percent of the time the screen may
     take (usually, in a talk, while a page moves); how many milliseconds are at least between two pictures (usually, under a finger, asleep). A field
     that is missing or not within its limits (`components/boop/tune.cpp`) goes back to these numbers, so `{"t":"tune"}` brings everything back.
   - `{"t":"closer","every":10,"minutes":10}`: a pulse every 10 seconds for 10 minutes. At the most one every 5 seconds, for 15 minutes at the longest.

What some fields of the pulse mean (all of them: `pulse()` in `robot/boop_robot.cc`):

| Field | What it says |
| --- | --- |
| `inside`, `lowest` | bytes that are free in the memory inside the chip: now, and in the worst moment since the start |
| `dma`, `dma_low`, `block` | the same without 8 kB that are too slow for the Wi-Fi and the display, and the largest free piece. **These are the numbers that count** |
| `steps` | how much was free inside after each step of the start: the first moment, M5Stack's display, our screens, Wi-Fi, voice, line to the Mac. Only in the first pulse |
| `stacks` | bytes of its stack that a task never needed: `taskLVGL` (of 10,240), `line` (6,144), `stackchan` (5,120), `main` (8,192), `opus_codec` (24,576), `audio_input` (6,144), `audio_output` (4,096). All but `line` lie in the small memory |
| `mode` | what Boop did for most of that time: `awake`, `asleep`, `talk` |
| `work`, `worst` | microseconds for a picture without waiting for the display, on average and at the most. Whoever interrupts the drawing task is in there, too |
| `wifi`, `channel` | how well he hears the router, and on which radio channel. At every start he looks on all of them and takes the strongest (`forget_channel()`): M5Stack's software looks only where it met the router last time, and in a home with two of them that can be the far one, for ever. `robot log` says which ones he heard |
| `tuned` | true while the Mac has changed a number |
| `cost` | microseconds that making the last pulse took |

Without the Mac everything stays usable: the face, talking, timers that were already set, and the old news with their time.

## If something is wrong

| What you see | What to do |
| --- | --- |
| The screen stays black after installing | Wait two minutes: the way back works by itself. Then `robot boop look` |
| M5Stack's old face is back | Our program crashed or lost its power in the trial. `robot log` shows why |
| "The Mac is asleep" signs everywhere | `robot status`. Is the robot in the same Wi-Fi? Plug in the cable once |
| It restarts again and again | `robot original`, then `robot log` |
| Nothing helps | Hold the reset button for three seconds until the green light is on, then write the whole backup: the command is in the READ ME beside the second copy |
