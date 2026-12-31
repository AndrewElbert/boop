# Boop's own program for the robot

M5Stack's software for the StackChan, with our face, our screens and a line to the Mac in it. The voice, the wake word, the
cloud, the camera and the motors stay M5Stack's. They publish their source (MIT license), so we change it at about 30 places and add our own files.

**Nothing in this folder touches the robot by itself.** Only `install.py put --yes` writes to it, and only after its checks.

## Every day

| Command | What it does |
| --- | --- |
| `./test.sh` | **before a program goes on the robot:** plays the driver of his camera (`tests/test_camera.py`), builds the program and plays all tests below, about eight minutes. It notes that they were good, and `robot trial program` asks for that note |
| `./build.sh` | builds the program. The first time about 15 minutes, later one or two |
| `./simulate.sh` | the screens on a simulated chip: every picture must be the same as in the browser |
| `./simulate.sh alive` | everybody talks at once, with a pretend Mac at the other end of a real line |
| `./simulate.sh slow` | a day of Boop's on a chip that knows how slow its memory is: how long a picture takes awake, asleep and in a talk, and which function needs the time. Before and after every change to how things are painted |
| `./simulate.sh ear` | his real ear, with Espressif's real library, in rooms made of numbers: does he hear his name, also while he talks, and does he notice when somebody stops talking? A good minute, and nothing sounds. The first time ten minutes more, for the simulator |
| `./simulate.sh count` | how many instructions every single screen is for the chip, and which pictures take longer than 40 ms |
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
| `robot/boop_robot.cc` | the glue: which event of the robot becomes which message for the screens, and what the screens may ask for. Also lights, pulse |
| `robot/boop_display.cc` | takes the place of M5Stack's display class |
| `robot/light_sensor.cc` | is it dark in the room? Below 50 it is, above 150 it is not. Without a lamp the first real room said 10 to 25, with one 350 to 600 |
| `robot/voice.h`, `robot/bridge.h` | how many pieces of his voice wait before he begins, and the sound that goes over a missing one: see "His voice" |
| `robot/called.h` | the last two seconds of what he hears: does somebody who called him go on speaking? See "His voice", 13 |
| `robot/room.h`, `robot/neck.h` | is something to be heard in the room, and when and how fast may his head turn? See "His voice", 14 |
| `robot/eyes.h`, `robot/sight.h` | his camera, when he may look: small pictures for the Mac, made while they arrive. See [../../docs/eyes.md](../../docs/eyes.md) |
| `robot/clean.h` | takes the hum of the room out of what the cloud gets. See "His voice", 16 |
| `robot/hum.h` | he notices when somebody stops talking, also where something hums. See "His voice", 15 |
| `robot/quick_line.cc` | opens the lines of M5Stack's program quicker |
| `robot/quick_keys.cc` | makes the keys for a line in a fifth of the time, and does not work the same thing out twice when the cloud shows who it is |
| `robot/own_voice.h`, `robot/breath.h` | he hears his name while he speaks himself: see "His voice", 7. And a guard for the day when that takes too long: see "Who runs when" |
| `robot/cone.h`, `robot/volume.h`, `robot/volume.cc` | what the small loudspeaker and its amplifier need: no peak that is too much for it, and a volume without jumps |
| `robot/router.cc` | in a home with several routers he goes to the strongest |
| `robot/guard.cc` | when is this program fine? |
| `components/boop/device.cpp` | the box: every task drops its notes there, only the drawing task empties it |
| `components/boop/line.cpp` | the line to the Mac over Wi-Fi (WebSocket, port 8095) |
| `components/boop/tune.cpp` | numbers that the Mac may change while Boop runs, and how far |
| `components/boop/memory.cpp`, `memory.lf` | what must not take room in the small, fast memory inside the chip: see below |
| `components/boop/hot.lf`, `tools/hot.py` | and what has to be in there: the functions that a picture waits for, and the tool that finds them |
| `components/boop/quick_math.h` | sine, floor and ceil the short way, for the pictures. `robot test waves` compares them with the usual ones |
| `components/safe_start/` | the way back, plain C, no other parts of Boop in it |
| `../src/` | the screens themselves. The browser preview uses the same files |
| `simulator/` | the test programs for the simulated chip |

## Change it

| You want to change | Where | Then |
| --- | --- | --- |
| how the screens look | `../src/`, see [../README.md](../README.md) | `../build.sh`, its checks, then `./simulate.sh`. When `./build.sh` says that functions of `hot.lf` are gone, make that list anew: `tools/hot.py` says how |
| what the robot tells the screens, head, lights, the light sensor, the way back | `robot/`, `components/safe_start/` | `./build.sh`, and `simulator/boot_test.py` for the way back |
| how notes, pictures and the line to the Mac work | `components/boop/` | `./simulate.sh alive`, `./build.sh` |
| how he speaks and listens | `robot/voice.h`, `robot/bridge.h`, `robot/breath.h`, `robot/called.h`, and in the copy `audio_service.cc`, `afe_audio_engine.cc`, `application.cc` | `robot test voice` (a minute), `./build.sh`, `tools/hooks.sh`, then `./simulate.sh talk`: he speaks on the simulated chip |
| his ear: when is it his name, when does somebody speak, how is his own voice taken out | `robot/own_voice.h`, `robot/clean.h`, `robot/hum.h`, `robot/room.h` | `./simulate.sh ear` before and after, then as in the line above. At the end somebody has to call the real one: the simulator has no neck and no real loudspeaker |
| M5Stack's own files | the copy in `~/homelab/tools/robot/build/boop-src`. Never the source beside it | `./build.sh` until it works, then `tools/hooks.sh`: it writes `stackchan.patch`. Without that your change is lost with the next patch |
| a setting of the chip or of LVGL | `settings.defaults` | the next build makes all 2,400 files again: four to five minutes |

Traps:

- Don't save a source file while a build is running: it may end up half old, half new.
- This chip counts time in steps of 10 ms. `vTaskDelay(pdMS_TO_TICKS(1))` is a pause of 0: a loop with that inside keeps its core busy until it is done. M5Stack waited like that for the motors, a hundred times a second, also with the head at rest. Wait for the
  thing itself (`uart_read_bytes` with a time limit, a semaphore, a notification).
- `ESP_LOGI`, `FD_SET` and `vTaskDelayUntil` are not functions but pieces of code: after an `if` they need braces.
- The compiler refuses `snprintf(small, sizeof small, "%s", text)` when the text could be longer. Use `put()`.
- The simulated chip has no real clock. Compare only what `count` says, 4 ns for each instruction, always the same, or `slow`, which also knows what the memory costs.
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
| microphone, and the filter for his own voice | 0 | 8 | M5Stack's task with a filter of our choice. That works only while he makes a sound, and then it takes 24 to 27 % of the core. Until December 28 this task took 61 %, all day long |
| loudspeaker | 1 | 4 | M5Stack. There the lottery decided on which core, now it is always the one where that filter is not |
| his ear: the wake word, "is that a voice?", and the filter for the cloud | 0 | 3 | M5Stack, with two filters of ours. Until December 30 it was on core 1 |
| `stackchan` | 1 | 3 | our `update()`, 50 times a second: head, lights, lamp, light sensor, cable. |
| voice packing | 1 | 2 | M5Stack |
| `taskLVGL` | 1 | 1 | our pictures. It takes at most 62 % of its core, 45 % in a talk, and 85 % for the moment in which a page moves |
| `line` | 0 | 2 | the line to the Mac |
| timers | 0 | 22 | M5Stack's timer asks the touch glass every 20 ms. While a finger is on it we ask every 10 ms, or a list follows the finger in uneven steps |

**The first core has the least room, and only while he speaks.** The filter gets 32 ms for every 32 ms of sound. When a step of it takes longer, the next sound is always there already, its task never has to wait, and with its priority of 8 nobody below it gets a turn again,
until the watchdog starts him anew after ten seconds. That happened on 2026-12-29 at 08:02:57, in the middle of a sentence. Five things stand against it now:

1. It is a lighter one, and the pieces of its memory for which it would wait the longest lie in the fast one (`robot/own_voice.cc`, 41 kB all day). A step takes 8 to 9 ms while the screen moves. M5Stack's took 25: it waited for the slow memory, and both cores share one road to that.
2. The task looks twice a second whether its core was free for a moment. If not, it leaves the filter out for a minute, and nobody hears that (`robot/breath.h`, `breathless()`). For that minute he does not hear his name while he speaks himself. It does so only when its own task has taken the time: the keys for a line that opens need this core for a second, too, and at first the guard took that for its own fault.
3. The pulse says who had the tightest half second (`tight`, and `tired` when the guard had to help), and `./robot pulse` shows it. The watchdog's last words say it, too, and the brain keeps them.
4. The guard counts his ear, too. M5Stack has that task on core 1, because the microphone's task fills core 0, which is true with their echo canceller. There it took the chip away from the drawing, up to 20 ms at a time. One program that changed the half every minute painted 28 pictures a second in a talk with the ear on core 0, and 20 with it on core 1; the slowest one of a minute took 42 and 144 ms (two filters at once, only to measure). So it works
   here now. When the microphone and the ear together take everything for two seconds, the guard helps as well. (For one second they may: after a line has opened the ear catches up.)
5. `./simulate.sh talk` lets him speak on a simulated chip, with M5Stack's real sound service, and then sends the guard away: there the watchdog has to bite. It does not run Espressif's part, only its working time is in there: 12 ms, more than it needs now, and then 38 on purpose. The simulated chip knows no slow memory.

How a picture gets to the glass is in [../README.md](../README.md). Nobody waits for the screen, and the screen waits for nobody. Text messages from outside never reach the parser before `flat()` has counted
their brackets: 3,000 of them in a row once ate the memory of a whole task.

## The small memory

There are 8 MB of memory beside the chip, and a small, fast one inside. 300,000 bytes of the small one are free by the count of every build (273,000 until December 28, and of those 242,000 were left
when our program first looked: `./robot pulse`). The voice and the Wi-Fi need most of them. When nothing is left, first the Wi-Fi loses words, then something crashes. So everything stays out that does not
have to be in there:

- LVGL's things, messages, the screens and the stack of `line` lie in the big memory (`memory.cpp`, `heap_caps_malloc(…, MALLOC_CAP_SPIRAM)`).
- 28 kB of code for JPEG pictures run from the flash (`memory.lf`). It is needed for a photo, not all day.
- 18 kB of code for Bluetooth run from the flash, too (`settings.defaults`). Only the app DANCE and M5Stack's set-up use it.
- Variables that begin as 0 lie in the big memory: 15 kB of the network's, 9 kB of M5Stack's program and our part in it. Two tables of the listener, 9 kB, stay in the flash (`memory.lf`).
- Packets that wait for their turn lie in the big memory, so there may be many of them (`settings.defaults`).
- M5Stack's two tables for random numbers, 5 kB, come only when its menu needs them (`stackchan.patch`).
- What only a flash chip with eight wires needs, 3 kB, is out (`settings.defaults`). Boop's has four.
- The camera's driver keeps two strips of a picture in there all day, whether anybody looks or not: 7.5 kB since the last night of December, 15 before, 30 as M5Stack had it (`settings.defaults`). The count of the build does not see them.

Two things went the other way, because they make every picture quicker:

- The two strips that go to the display hold 20 rows instead of 10: 25.6 kB (`buffer_size` in `stackchan_display.cc`).
- 30.0 kB of code, the 120 functions that paint most, run from the fast memory (`hot.lf`). Does he have too little of it one day? `tools/hot.py make <build> 16` gives back 14 kB and costs him about 8 % of the time for a picture. Has somebody changed how things are painted? Make the list anew, or the new functions wait for the big memory and nobody says so.

**But what lies idle helps nobody.** On December 29, with everything running, 114 kB were free (c99bfbd). The filter for his own voice has 41 of them now, see above. Before you give something else a place in there, look at `lowest` after a day with talks in it: 25 kB have to be left.

What takes room before the program even starts: `~/homelab/tools/robot/build/boop/stack-chan.map`, sections `.iram0` and `.dram0`. What takes it later:
`steps` in the pulse. **Never** put into the big memory:

- what an interrupt needs, what goes over a wire by itself (DMA), and the stack of a task that writes to the flash. While the flash is written, the big memory is not there. A static variable of yours for one of these
  has to say so (Espressif's words for it are DRAM_ATTR and, for a wire, DMA_ATTR). Without them, one that begins as 0 lies outside.
- variables of a library that comes ready-made, such as the C++ library. The chip's instruction for "look and write in one step" does not work out there, and only what we compile ourselves knows a way around. `build.sh`
  stops when that happens. An exception that carries more than 32 bytes would lie out there, too: throw only small things.

## His voice

What he hears goes to the cloud, and his answer comes back in pieces of sound, 60 ms each, hardly faster than he speaks them. M5Stack's program gets them over UDP, where a lost piece stays lost, and hands each one to the loudspeaker the moment it is
here. On a robot like ours M5Stack counted 626 pieces that came and 678 that never did (the page "ai-audio-device-observations" among the tests of their source). So this is different in ours:

1. **The way.** A WebSocket, when the cloud offers one (`CONFIG_STACKCHAN_AI_AUDIO_TRIAL`): nothing gets lost there, it only comes late. When it does not open he takes the old way for ten minutes (`OpenLine()` in `application.cc`).
2. **A reserve.** He begins when 120 to 240 ms of sound are here, as much as he has learned to need. In his own pauses a silent piece simply sounds twice, until 360 ms are in stock, or more when the net needs it. Nobody notices that, and his first
   word does not wait for it.
3. **A piece is missing or late?** Then `robot/bridge.h` goes on with the last little waves of his voice, slowly quieter, for 120 ms at the most, and lays the right piece softly over it when it comes. Espressif's decoder promises the same, but on the
   simulated chip it gave silence and then a bang.
4. **Everything at its time.** The cloud sends seconds ahead. The words under his face, the open mouth and the next listening wait until the sound before them has been heard (`WhenHeard()` in `audio_service.cc`, `AfterWords()` in `application.cc`).
5. **He listens at once.** The new line needs longer to open than the old one (about 0.3 seconds): a trip to the cloud and back for the first hello, two for new keys, and two more until it listens. After five quiet minutes the keys have to be new, and it took 2.3 seconds from his name on, with
   three waits in it that nobody needs. A stopwatch in his program found them on December 30. One: Espressif's library makes the keys in a way that fits every curve, in a third of a second. In the same library lies a second one only for the curve
   that the cloud wants (X25519, "Everest", proven by a computer line by line), and Espressif builds it empty: we switch it on and send two calls there (`robot/quick_keys.cc`), the same keys in 0.06 seconds. Two: the cloud shows who it is with four
   signatures. He checks them all, every time, and for each he needs a number that belongs to the key of whoever signed. It took 0.15 seconds to work the four of them out, and the signatures themselves 0.01. The keys are always the same ones, so he keeps those
   numbers (same file). Three: the end of the handshake is three small pieces, and the second waited until the first had been confirmed from far away. They go out together now (`robot/quick_line.cc`). So it is 1.7 seconds, and 1.1 with the old keys. What somebody says in that time waits in a queue, up to 4.8 seconds of it, so nobody has to wait for a sign. The cloud gets it all at once when the line
   is open, so only the answer to a very short question comes later than over the old line. `call` in `health.py` counts how long it takes.
6. **A tap silences him at once**, not when the cloud has heard of it. The next part of the same answer may be on its way already, so for half a second he does not begin a new one: so quickly nobody can have asked anything (`BeginAnswer()` in `audio_service.cc`).
7. **He hears his name while he speaks himself** (`robot/own_voice.h`). His loudspeaker sits a few centimeters from his microphone, so in his own ear he is about 27 dB louder than whoever calls him, some 500 times as strong. M5Stack's program has a filter for telephone calls: that holds
   down whatever is left, whoever calls him as well. Espressif's filter for listeners takes only his own voice out. But it can only take out what it knows, and three things added something, each one hidden behind the one before:
   - The microphone was turned up as far as it goes, for voices from across the room, and his own voice was cut off at the top. Now it stands at 9 instead of 37.5 dB, and behind the filter everything becomes as loud as it always was, in numbers.
   - The volume had jumps: 79 percent was 4 dB louder than 100. Espressif's driver does not know how this amplifier wants its number (`robot/volume.h`).
   - At the loudest moments the small loudspeaker makes up sounds of its own. So no peak of his voice comes out higher than it can go (`robot/cone.h`). All in all that makes him less than 2 dB softer at full volume, and nothing changes below 75. Alarms and dings stay as they are.

   The filter works only while he makes a sound, and 0.6 seconds longer (`Loudspeaker()` in `afe_audio_engine.cc`). His ding no longer lies on the first words of a question either. And when he says "Hi, Stack Chan" himself, nobody has called him: he knows
   that from the text that comes with every sentence (`SaysHisName()`). After everything that he says, the log on the cable tells how loud he was in his own ear, on the wire to the loudspeaker, and behind the filter: at full volume 25 dB have to be gone there. While he is silent he needs no filter: with Espressif's real
   listener on the simulated chip he hears 29 of 35 calls by 14 voices of the Mac, near and far.
8. **The radio sleeps less** between two talks, so the first word comes back quicker: not at all with the cable in, a little on battery, a second at a time when he sleeps on battery (`radio()` in `boop_robot.cc`).
9. **What went wrong once is over with the next call.** He hangs up what is left of the last line before he opens a new one (`OpenLine()`), or its end would end the new talk, too. After every answer, also after one without a sound, the cloud hears that
   he listens again. After an error he hangs up as well, so that his radio can rest, says what is here already, and only then that something is wrong:
   the sound for that would wait for his words, and the main task with it, so for seconds nobody could call him. An error from before a talk does not end the new one. And when the line needs more than four seconds, his face no longer looks as if he listened.
10. **He shows that he has noticed.** After 0.6 seconds without a word, and only when there were words before (0.4 seconds of them, with no gap of more than two seconds, so a small noise now and then is no question), he already looks as if he thinks (`finished()` in `boop_robot.cc`), and not only when the cloud says that it has understood. Somebody goes on?
   Then he listens again at once. Only his face does that: the cloud still decides when he answers. And he counts how often somebody goes on (`went on` in `./robot pulse`).
11. **He can tell the cloud, too** (`patience` in `components/boop/tune.h`, switched off at first). It answers when it has heard enough silence, and the microphone brings that only as fast as time goes by. So after the same 0.6 seconds he can send it some
   pieces of silence at once (`SendSilence()` in `audio_service.cc`). Or he tells it so, in the word that the protocol has for a button that somebody lets go: `listen stop` (`WhatToTell()` there). Somebody goes on, or the cloud says nothing to that
   for five seconds? Then he tells it that he listens again. Both ways, everybody whom `went on` counts would have been interrupted.
12. **What the cloud still says about the last talk is not for the new one.** On the old way all talks share one line for the words, and somebody can hang up and call him again within a moment. Each talk has a number, and he looks at it (`IsLate()` in
   `mqtt_protocol.cc`).
13. **"Hi, Stack Chan, what time is it?" in one breath.** He is sure of his name only up to 0.3 seconds after its last sound, and M5Stack's program throws away what he heard until then. And its "ding" came right on top of the question: in his own microphone it is much
   louder than whoever talks to him. So the last two seconds lie in a store of its own (`robot/called.h`), and after his name he listens for about half a second how it goes on. Somebody goes on: no ding, and the cloud gets the question from before its first sound. Nobody
   says anything: the ding, half as loud as M5Stack's and without the tenth of a second of silence at its beginning. Only a cough or a chair? Then the ding comes a bit later. His face shows at once that he listens: what waits in the store is packed for the cloud one piece at a time, or the packer would have the drawing's half of the chip for itself right then. The same counts when somebody calls him while he speaks, or just when he has said his last word. What it can't do: with music in
   the room there may be no ding although somebody waits for it (he listens all the same), and a single short word right behind his name ("Hi, Stack Chan, stop!") may still get lost.
14. **He hears his name out of the silence, too.** For a long time nobody had counted that: all our tests called him right after a talk, and there he heard it nearly always. Out of a longer silence he missed every third call. A program that only counted, for one evening, found two reasons:
   - Espressif's listener wants to be 58.7 percent sure, and in a real room it is mostly just about that sure. With 54 (`KEEN` in `robot/own_voice.h`) he heard 42 calls of 42, loud ones and soft ones, instead of 21 of 39, and 0.15 to 0.2 seconds sooner. The price are false alarms: in 64 minutes of ordinary English, read by the voices of
     the Mac to Espressif's real library, there were none at 54 and three at 50 percent.
   - The motors in his neck sit beside his microphone, and he looked around all the time. While they worked he heard 23 calls of 123 at the old limit and 99 of 213 at 52 percent. So he turns his head slowly now, holds still as soon as somebody says something, and goes on when it has been quiet for two seconds
     (`robot/neck.h`). What tells him so is `robot/room.h`: how loud it is between 300 and 1000 Hz. There a voice is loud, and the motors and the hum of a fridge are not. The same news keeps him from napping by day.
   - In a talk his head stood still from his name to his last word, and that looked stiff. Since 2026-12-30 it goes with his face there, too, and `neck.h` says when. He thinks: it turns up and to the side, but only when the cloud has the words, not when somebody pauses, because after every fourth or fifth
     pause they went on. He speaks: it comes back, and every feeling has its own small gesture (`lean()` in `../src/life.cpp`), and his own voice does not stop it. When his voice comes back after a pause he often nods a little, three to five degrees (`Life::step()`): the loudspeaker tells the face to the picture how loud he is, so the nod goes with the
     sentence. Only the head nods, because eyes that go along were half as much again to paint. He listens: it comes home as soon as nobody says anything, or stands still, and the first word stops it. What each feeling does: `node ../tools/checks/head.mjs show`.
   - When he dances, none of these rules count: music plays, nobody talks to him, and he has hung up before. His head goes where the pose is, up to 25 degrees to a side, with the same spring as in M5Stack's own programs (`SNAP` in `robot/boop_robot.cc`).
     Its orders come a quarter of a second before the count (`dance_stance()` in `../src/dance.cpp`): calculated with that spring, the real head and the one on the glass then go together. The Wi-Fi does not sleep during a dance, or the news about where the song is would come late.
   - When it has been quiet for half a minute he also takes a long look around, about once a minute: 11 to 14 degrees to a side, or up, or down (`Life::look_far()`). That is no louder, because it is as slow as every turn, but it takes twice as long. So he rests for 8 seconds between two small turns now, not 5,
     and his motors run no more than before (simulated: 13.9 % of a quiet hour, before 14.1 %). A sound ends the look at once.

   On the real one, calls after 9 to 14 seconds of silence: 24 of 26 heard, and of the 15 during which his head was turning 14. Nine dB softer 14 of 14. All these numbers are from a room that hums (15). How often he missed his name in a quiet one, out of a
   silence, nobody has counted.
15. **He notices when somebody stops talking, also where something hums.** Espressif's detector of voices says when somebody speaks, and 0.6 seconds after the last word he looks as if he thinks (10). In one room something hums all day, 17 dB louder than the silence in a
   quiet one. The detector took that for a voice: in 36 of the 60 minutes in which he answered he noticed no end at all, and often the wrong one in the others. In the simulator it does the same, with Espressif's real library and a hum made of numbers, as loud as his at every
   pitch: it heard somebody in every single pause. So it hears what the cloud gets (16), and so soft that the silence of the room, which he learns all the time, is never louder than what it can stand (`robot/hum.h`). It is easily satisfied now: 0.19 seconds of a voice are enough,
   and 0.16 without one, because the filter has taken away what used to fool it.
   `./simulate.sh ear` plays it, in ten rooms and without a sound: it notices 91 to 100 percent of every question, also of a soft one, and every end, 0.2 to 0.3 seconds after it in the middle. On the real one his own clock said 3.02 and 1.77 seconds until his first word, in two minutes with twelve questions, and a stopwatch 3.0 and 1.75.
16. **The cloud gets the words without the hum.** Whoever spoke softly in a room that hums was often not understood. So everything for the cloud goes through two filters first (`robot/clean.h`): nothing below 200 Hz, where a fan or a fridge is the loudest, and then Espressif's filter against noise (it lies in the library that also hears his name; the middle one of its three strengths), which
   learns how loud the room is at every pitch and takes that away. In the simulator the silence of that room gets 17 dB softer with it, a soft voice only 5. The listener for his name gets the sound as it always was: he was taught with rooms as they are. A piece of 60 ms costs 10 ms, a sixth of one half of the chip, but only while he listens, and 41 kB of the big memory.
   Tried aloud in that room, four sounds in turn within the same talks, a third as loud as usual: 16 of 22 questions got lost as he hears them, 8 of 15 without the deep notes, and none of 6 with the medium filter. At the usual loudness hardly any got lost either way, and 7 of 9 came word for word instead of 5 of 11.

How well that goes he tells once a minute (`voice` in the pulse), `./robot pulse` shows it, and the Mac counts the holes, how long people wait for an answer, and how long the line needs (`holes`, `reply` and `call` in `health.py`). A program that
makes one of them worse is taken back like any other.

`robot test voice` plays it on the Mac, without a robot: `voice.h` against bad nets, `bridge.h` with voices made of numbers, `called.h` with the loudness of 12 voices in four rooms (`name`), `room.h`, `neck.h`, `clean.h` and `hum.h` with sounds made of numbers (`room`), M5Stack's real `audio_service.cc` and `afe_audio_engine.cc` with a pretend clock, where the dice decide which task is next, their part for the Wi-Fi in a pretend home with three routers, and whole talks: their `application.cc` and
both lines to the cloud, with a pretend cloud, a Wi-Fi that goes away, and somebody who taps and calls at the worst moments (`talk`). Is he ever deaf, mute or stuck? A round that goes wrong has a number, and with it the same accident happens again:
`.venv/bin/python tests/test_voice.py talk bad 7` shows its whole diary. Meanwhile a watchdog looks at every byte of memory that is touched, and after a hundred talks in a row he may not need more of it than before: a little that stays behind in
every talk would bring him down after some weeks, and nobody would know why. Touch nothing in `application.cc` or in the lines without it. While the
line to the cloud is a WebSocket, the cloud can't call him between two talks; nothing of ours needs that.

## The line to the Mac

1. The Mac's brain listens on port 8095. The robot has its own key (`data/robot.key` on the Mac), which can do less than a phone's key.
2. While the robot does not know the Mac, it says `looking for a home` through the USB cable. The brain answers with the Mac's name, its address and the key.
   So a new robot, or a new Wi-Fi, needs the cable once, and nobody has to type anything.
3. From then on it finds the Mac by its name, or by its last address, and tries again by itself.
4. The messages are the ones of the preview (`../src/read.cpp`, `../../panel.py`). In addition the robot tells how the talk goes (`felt`) and once a
   minute how it feels (`pulse`).
   With open eyes he also sends pictures, in parts of 5.7 kB as binary messages, whenever the line has nothing else to say (`Slice` in `components/boop/line.h`). With its heads a part fills four packets, and that is all that finds room on its way out. `eyes`, `sees` and `sign` come back ([../../docs/eyes.md](../../docs/eyes.md)).
5. Two messages are for the robot itself, not for its screens. Both live only in the memory: after a restart everything is as built.
   - `{"t":"tune","light":[50,150],"share":[62,45,85],"step":[30,20,66],"patience":[600,0,0]}`: the limits for dark and light; how many percent of the time
     the screen may take (usually, in a talk, while a page moves); how many milliseconds are at least between two pictures (usually, under a finger,
     asleep); and when he believes that somebody has finished speaking (see "His voice"). A field that is missing or not within its limits
     (`components/boop/tune.cpp`) goes back to these numbers, so `{"t":"tune"}` brings everything back.
   - `{"t":"closer","every":10,"minutes":10}`: a pulse every 10 seconds for 10 minutes. At the most one every 5 seconds, for 15 minutes at the longest.

What some fields of the pulse mean (all of them: `pulse()` in `robot/boop_robot.cc`):

| Field | What it says |
| --- | --- |
| `inside`, `lowest` | bytes that are free in the memory inside the chip: now, and in the worst moment since the start. Programs up to c99bfbd (December 29) left a reserve of 64 kB out of `lowest` and `dma_low`, so theirs are up to that much too small (`count_memory()` in `components/boop/memory.cpp`) |
| `dma`, `dma_low`, `block` | the same without 8 kB that are too slow for the Wi-Fi and the display, and the largest free piece. **These are the numbers that count** |
| `steps` | how much was free inside after each step of the start: the first moment, M5Stack's display, our screens, Wi-Fi, voice, line to the Mac. Only in the first pulse |
| `stacks` | bytes of its stack that a task never needed: `taskLVGL` (of 10,240), `line` (6,144), `stackchan` (5,120), `main` (8,192), `opus_codec` (24,576), `audio_input` (6,144), `audio_output` (4,096). All but `line` lie in the small memory |
| `mode` | what Boop did for most of that time: `awake`, `asleep`, `talk` |
| `voice`, `way` | how his answers went since the last pulse: 19 numbers in the order of `TALK` in `health.py`, only when he spoke or his line opened. And which way his words came: `websocket` or `udp` |
| `work`, `worst` | microseconds for a picture without waiting for the display, on average and at the most. Whoever interrupts the drawing task is in there, too |
| `own`, `thief`, `took` | of the picture in `worst`: how much was the drawing's own work, which other task had the chip for the longest time meanwhile, and for how long. (That can also have been on the other half.) What is missing it spent waiting, for a lock or a line inside |
| `wifi`, `channel` | how well he hears the router, and on which radio channel. At every start he looks on all channels and goes to the strongest (`robot/router.cc`). M5Stack's software looks only where it met the router last time, and then goes to whichever answers first: with three of them at home he was heard with anything from -40 to -77. `robot log` says which ones he heard |
| `tuned` | true while the Mac has changed a number |
| `load` | who had the chip since the last pulse, in thousandths of the time: the screen, the listener (with the microphone since December 30, before that with the screen), nobody (the half of the screen), the microphone, nobody (the other half), the body (the half of the screen) |
| `tight`, `tired` | the half second since the last pulse in which the first core had the least time left, in percent: nobody, microphone, main, Wi-Fi, net, timers, `line`, the listener (small sounds until December 30). And how often the guard had to help (`robot/breath.h`) |
| `eyes` | his camera since the last pulse: how often he looked, how many pictures he sent, how many did not come, the longest time from the wish to the picture in ms, how many strips of a picture he read too late, and the longest time for one of them in µs. Only when he looked |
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
