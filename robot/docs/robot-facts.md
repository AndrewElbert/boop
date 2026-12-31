# What we know about the robot and its cloud

For a coding agent. Measured on the real robot or read in M5Stack's published source (1.6.2, `~/homelab/tools/robot/stackchan`), so nobody has to find it out again. When it does not work, begin at the end of this page.
Which program is on the robot right now: `./robot boop look`.

## The robot

- M5Stack StackChan: an ESP32-S3 with two cores of 240 MHz, 8 MB of slow outer and 512 KB of fast inner memory (300 kB of it are free by the count of the build, 273 until December 28, and the voice, the Wi-Fi and the display need nearly all of them), 16 MB of flash, a touch display of 320 x 240 points, a camera, a strip for petting on the head,
  twelve lights, a battery, and two motors for the head. Never turn the head by hand.
- **Buttons:** one click of RST restarts it. RST held for three seconds is the download mode: only when everything else failed. The side button held down switches it off.
- **Two programs lie in it:** place 0 has ours, since 28 December 2026, and it starts by itself. Place 1 has M5Stack's 1.6.2, the way back.
- **The apps of M5Stack's program:** AI.AGENT hears and talks. DANCE lets the Mac move the head over Bluetooth. Both together do not work, and each change of app is a restart of the program. Swipe up from the bottom edge, tap Home: the menu.
- After a power cut it stands on its home screen and hears nobody, until somebody taps AI.AGENT. "Start AI Agent on boot" (Setup, AI.Agent, General) changes that. Boop's own program always opens its face by itself.
- **Wake phrase:** "Hi, Stack Chan". After two minutes without a word the talk is over. Espressif's listener is sure of it from 0.1 seconds before its last sound to 0.3 after it (14 voices of the Mac on the simulated chip).
- **His loudspeaker is much louder in his own microphone than whoever talks to him,** about 27 dB at full volume. For his name a filter takes it out while he makes a sound. The cloud gets what the microphone hears, so a sound of his must never lie on somebody's words. M5Stack's "ding" after his name did: of questions in one
  breath with the name he understood 2 of 8 with the volume at 100 percent, 4 of 5 at 75, and 5 of 5 at 0 (tried aloud on December 29).
- **His volume,** measured on December 29 with one sentence. The amplifier (AW88298) wants its number in two halves: steps of 6 dB, and steps of 0.5 dB of which it knows 0 to 11 ([its data sheet](https://m5stack.oss-cn-shenzhen.aliyuncs.com/resource/docs/datasheet/core/K128%20CoreS3/AW88298.PDF), page 35).
  Espressif's driver writes one plain number, so at 79 to 82, 63 to 66, 47 to 50, 31 to 34, 15 to 18 and 0 to 2 percent it asks for a step that does not exist, and he got louder: 79 was 4 dB louder than 100. `volume.h` sets that right:

  | Percent | 100 to 95 | 90 | 80 | 70 | 60 | 50 | 40 | 30 | 20 | 10 |
  | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
  | dB below the loudest | 0 | 2 | 5.5 | 9.5 | 13 | 17 | 20.5 | 24.5 | 28 | 32 |

- **His loudspeaker can do no more than about 8 dB below the highest number,** with the amplifier at its top. Louder peaks come out with something added: the filter for his ear then takes out only 16 to 20 dB instead of 25 to 27. Low notes are not the reason: without everything below 200, 300 or 400 Hz nothing changed (`cone.h`).
- **The motors of his neck are loud in his ear,** because they sit beside the microphone, and the louder, the faster they turn. Measured on December 29 above the silence between 2000 and 8000 Hz: nothing at 15 degrees a second, 8 dB at 24, 10 dB at 46. When a motor gets the whole way as one order
  (`WritePos` with a time) it goes as fast as it can, whatever the time says: 18 dB. M5Stack's spring is fastest a fifth of a second after it begins, and the longer the way, the faster. How loud he hears a quiet room: about -83 dB at one place, -61 at another, and there nearly all of it was a hum below 250 Hz, which does not bother him.
- **His camera** is a GC0308, on the same two wires as touch, light sensor and amplifier (address 0x21). It makes 20 pictures a second of 320 x 240 points in color, all day, because M5Stack's program switches it on
  at the start and never off again. Its driver keeps one picture and then waits until somebody fetches it: 153,600 bytes of the big memory and about 12 kB of the fast one (19 until December 30), whether anybody looks or not.
  A photo by voice (`take_photo`) goes to the voice cloud; what his own eyes see goes to this Mac ([eyes.md](eyes.md)). After a start the first eight or nine pictures are too dark, half a second.
  It sees about 47 degrees from side to side and 36 up and down, reckoned from the same camera in another device of M5Stack's, not measured on him. And it can paint a test card of its own, two rows of blocks and three ramps from dark to bright
  (register 0x2E): with that `./robot eyes practice` measures everything without a look into the room.
- **On battery he switches himself off** after ten minutes without use (M5Stack's setting, `idleShutdownTimeSeconds`), unless something rings within 45 minutes (`needed()` in `boop_robot.cc`). A Mac that is switched off usually gives his cable no power. So an alarm for the morning needs a charger of his own, or a Mac that stays on.
  Seen once: the Mac's battery ran empty, and he was off, too, until it got power again.
- **Wi-Fi:** only 2.4 GHz. At -75 dBm it lost sound and misheard; at a better place it has -40 to -60, and all is well. `./robot health` shows it. Between two talks his radio may sleep. With M5Stack's setting it sleeps a second at a time, and a question from the Mac waited 588 ms on average, 1.9 seconds at the most. How much it may sleep: `radio()` in `boop_robot.cc`.
- **Cable:** the robot writes its log to the USB port, `nerve.py` reads it. Only one program can hold the port: stop the brain before you use another one. Most tools (esptool, screen, pyserial) restart the robot when they open the port;
  `nerve.py` does not.
- Its own reminders (the AI can put some into the robot itself) are gone after a restart. The Mac's are not.
- Volume 0 silences alarms, too.

- **His big memory is slow,** and the chip waits for it more than it calculates while it paints. A piece of 32 bytes that is not in the small store between them takes about 1.9 millionths of a second, one of the program 1.1 (reckoned with `simulate.sh slow`, not measured), and both halves of the chip share that store.

## Its cloud (XiaoZhi)

- The Mac calls out to the access point address and stays connected. That address is a password. **401 means that it is no longer valid:** the brain stops asking. The owner gets a new one in the app StackChan World and brings it over with
  `voice/receive_address.py`, never through the chat.
- An answer may have about 1,000 bytes. The cloud waits at least 20 seconds for it (12 and 20 were tried). Most of our tools stop after 9, the slowest after 20 (`seconds=` in `powers.py`).
- It reads the list of tools when the line is new. It chooses by the descriptions alone, invents arguments now and then (a name nobody said), and mishears names.
- **His voice comes in pieces of 60 ms** (Opus, 24 kHz), hardly faster than he speaks. Two ways are there: MQTT with UDP, which M5Stack's program takes when both are offered, and a WebSocket. M5Stack counted on the same kind of robot, with the same cloud:
  UDP 626 pieces came, 678 never did, 369 times he waited 60 ms or more, the longest 768 ("words cut out"). WebSocket 1,229 came, none was lost, one wait of 67 ms ("sounded natural"). Ours takes the WebSocket when the cloud offers one:
  [../boop/firmware/README.md](../boop/firmware/README.md), "His voice". `way` in the pulse says which one it was.
- **What it gets from him** comes in pieces of 60 ms, too: Opus, 16 kHz, about 17 thousand bits a second. With 32 thousand (tried on December 30) it heard nothing at all, 8 questions of 8, and hung up after a minute.
- **The way there is long:** from the Mac 225 ms there and back, always the same (spread 2 ms), nothing lost (December 28). At another place the same: 220 ms. The keys for a new line take 680 ms, 230 when the last ones are still good (for 300 seconds after the last new ones). It speaks TLS 1.2, not 1.3, and always takes the curve X25519 when it is offered.
- When an answer lets the robot be silent, the turn never ends and the robot is deaf for minutes. `room.rescue()` calls its name after 30 seconds. One reason was found on December 28, with the real program on this Mac: such an answer begins and
  ends in the same moment, and M5Stack's program then never told the cloud that it listens again. Ours does ("An answer without a sound" in `stackchan.patch`). If that was all, only the real cloud can show, so the rescue stays.
- It gets the name `stack-chan` and the version `1.6.2` from the robot. They have to stay as they are.
- The model, the voice, the language and the personality are settings in the app StackChan World. We cannot read or change them. Suggested to the owner: English, Qwen, pitch +2.
- **"ASR Speed" is one of them, too** (Slow, Normal, Fast. Normal, unless somebody changed it). The app sends it to the cloud ("asr_speed"), and nobody writes what it does: M5Stack only says "user speech recognition speed". In Tencent's voice cloud a setting with that name is the time
  that it waits after the last word. So it is probably most of the 1.3 to 1.6 seconds that pass before the cloud begins to think at all, and "Fast" would be the biggest step to a quicker answer that is left. A guess, but one that can be measured: the same questions before and after (`tests/talk.py`),
  and `felt` in `./robot pulse`. The price would be that he cuts in when somebody only thinks for a moment. Only the owner can change it, and M5Stack says that the robot has to start anew afterwards. Found on December 29, not tried yet.
- **Sometimes it does not wait.** Of 118 questions and wishes in the middle of a talk, asked aloud on December 29 and 30, it took 89 after 1.0 to 1.7 seconds of silence (1.4 in the middle, once 4.2), written with a full stop, also when they were questions. The other 29 it took after 0.0 to 0.9 seconds (0.6 in the middle),
  all with a question mark. Not one lies between the two. It happens to every third question (29 of 86; asked in one breath with his name 27 of 55), to the same one today and not tomorrow, and it never happened to a wish ("Tell me a joke", "Set a timer": 0 of 53). As if a second, quicker listener decided there. A voice that goes up at the end does
  not bring it about: tried with nine questions. **It also cuts in after a comma:** "Which one is bigger, a mouse or an elephant?" ended for it behind "bigger" 4 times of 4, and of "When is the next train?" the last sound was missing at times ("trade?", "trait?"; the old program had one of them, too,
  so it is not ours). So the tool for trains knows these words, and when a new question of ours is often misheard, look first whether it came back with a question mark (`tests/talk.py` shows it).
- What it hears goes to that cloud. Whoever talks to him should know that.

## The app StackChan World

The owner uses it for voice and personality. **Never unbind the robot in it:** that clears both, and pairing it again works only with M5Stack's program. Details, also what works with Boop's own program: [../android/README.md](../android/README.md), chapter 7, and
[../boop/firmware/README.md](../boop/firmware/README.md).

## When something does not work

1. `./robot status` (one second). Cloud, cable, which app is open on the robot, how many tools were used.
2. `./robot log 50`. What it heard, which tool was called with what, how long it took. No address and no key stand in it. `./robot log cable 60` shows what the program on his chip writes, live, for 60 seconds (needs the cable; no names, no words).
3. The table "If it fails" in [../README.md](../README.md): what people see, and what helps.

| What you see | The usual reason |
| --- | --- |
| he does not answer to "Hi, Stack Chan" | His own chip hears his name, the cloud hears the rest, so a new start of the brain does not help. `./robot status`: is he ready, or stuck in "speaking"? The brain calls him then by itself after 30 seconds. `./robot health`: is his Wi-Fi weaker than -75 dBm? Then the owner pulls down and taps "Talk". He listens: only the ear for his name failed. He does not: a line under his face says what is missing. The last thing is one short click on RST |
| the status says "on its home screen" | nobody tapped AI.AGENT after a restart |
| a tool works in the test, but Boop does not use it | the brain was not restarted, or the description does not say when to call it |
| Boop says something else than the tool's answer | the cloud's model talks freely. Say in the answer what to tell, and what to leave out |
| the page says "Looking for the laptop" | an error in the page's JavaScript: `./robot test pages` runs it. Or the brain is off |
| the brain says it is already running, but the status says it is not | an old one still holds `data/service.lock`: `./robot stop`, look with `ps` |
| the Mac crawls, `coreaudiod` at 100 % | too many sounds at once. Audio MIDI Setup: change the speaker's format and back |
