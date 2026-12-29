# What we know about the robot and its cloud

For a coding agent. Measured on the real robot or read in M5Stack's published source (1.6.2, `~/homelab/tools/robot/stackchan`), so nobody has to find it out again. When it does not work, begin at the end of this page.
Which program is on the robot right now: `./robot boop look`.

## The robot

- M5Stack StackChan: an ESP32-S3 with two cores of 240 MHz, 8 MB of slow outer and 512 KB of fast inner memory (273 kB of it are free by the count of the build, 242 when our program first looks, and the voice and the Wi-Fi need nearly all of them), 16 MB of flash, a touch display of 320 x 240 points, a camera, a strip for petting on the head,
  twelve lights, a battery, and two motors for the head. Never turn the head by hand.
- **Buttons:** one click of RST restarts it. RST held for three seconds is the download mode: only when everything else failed. The side button held down switches it off.
- **Two programs lie in it:** place 0 has ours, since 28 December 2026, and it starts by itself. Place 1 has M5Stack's 1.6.2, the way back.
- **The apps of M5Stack's program:** AI.AGENT hears and talks. DANCE lets the Mac move the head over Bluetooth. Both together do not work, and each change of app is a restart of the program. Swipe up from the bottom edge, tap Home: the menu.
- After a power cut it stands on its home screen and hears nobody, until somebody taps AI.AGENT. "Start AI Agent on boot" (Setup, AI.Agent, General) changes that. Boop's own program always opens its face by itself.
- **Wake phrase:** "Hi, Stack Chan". After two minutes without a word the talk is over.
- **On battery he switches himself off** after ten minutes without use (M5Stack's setting, `idleShutdownTimeSeconds`), unless something rings within 45 minutes (`needed()` in `boop_robot.cc`). A Mac that is switched off usually gives his cable no power. So an alarm for the morning needs a charger of his own, or a Mac that stays on. Read in the code, not tried yet.
- **Wi-Fi:** only 2.4 GHz. At -75 dBm it lost sound and misheard; at its place since 28 December it has -40 to -60, and all is well. `./robot health` shows it.
- **Cable:** the robot writes its log to the USB port, `nerve.py` reads it. Only one program can hold the port: stop the brain before you use another one. Most tools (esptool, screen, pyserial) restart the robot when they open the port;
  `nerve.py` does not.
- Its own reminders (the AI can put some into the robot itself) are gone after a restart. The Mac's are not.
- Volume 0 silences alarms, too.

## Its cloud (XiaoZhi)

- The Mac calls out to the access point address and stays connected. That address is a password. **401 means that it is no longer valid:** the brain stops asking. The owner gets a new one in the app StackChan World and brings it over with
  `voice/receive_address.py`, never through the chat.
- An answer may have about 1,000 bytes. The cloud waits at least 20 seconds for it (12 and 20 were tried). Most of our tools stop after 9, the slowest after 20 (`seconds=` in `powers.py`).
- It reads the list of tools when the line is new. It chooses by the descriptions alone, invents arguments now and then (a name nobody said), and mishears names.
- When an answer lets the robot be silent, the turn never ends and the robot is deaf for minutes. `room.rescue()` calls its name after 30 seconds.
- It gets the name `stack-chan` and the version `1.6.2` from the robot. They have to stay as they are.
- The model, the voice, the language and the personality are settings in the app StackChan World. We cannot read or change them. Suggested to the owner: English, Qwen, pitch +2.
- What it hears goes to that cloud. Whoever talks to him should know that.

## The app StackChan World

The owner uses it for voice and personality. **Never unbind the robot in it:** that clears both, and pairing it again works only with M5Stack's program. Details, also what works with Boop's own program: [../android/README.md](../android/README.md), chapter 7, and
[../boop/firmware/README.md](../boop/firmware/README.md).

## When something does not work

1. `./robot status` (one second). Cloud, cable, which app is open on the robot, how many tools were used.
2. `./robot log 50`. What it heard, which tool was called with what, how long it took. No address and no key stand in it.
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
