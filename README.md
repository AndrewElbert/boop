# Boop

A small desk robot with a face of his own. Boop is an M5Stack [StackChan](https://github.com/m5stack/StackChan) that got a new brain, nine new screens, and somebody who looks after his health.

![Boop's faces and screens](pictures/screens.png)

## What he does

- **Talks and helps:** reminders, weather, Boston's trains, your day, lists, first aid steps, what is on this weekend, a place to eat, a quote and a goal for the morning. 30 tools, all called by voice.
- **Shows it:** a face that reacts to touch, voice and mood, and falls asleep when the lights go out. Trains, weather, timers and more on a 2 inch screen, written in C++ with LVGL.
- **Looks after himself:** his numbers (memory, speed, crashes, Wi-Fi) are kept, every change is a trial, and a change that makes him worse is taken back by itself.

## How it fits together

```
person ── voice ──> robot ── Wi-Fi ──> XiaoZhi cloud ── calls a tool ──> the brain on a Mac (Python)
                      ^                                                       │
                      └── its own screens (C++, LVGL) <── what they show ─────┘
```

What he hears goes to the XiaoZhi cloud, which turns speech into text and talks back. Everything he remembers stays on your Mac.

| Folder | |
| --- | --- |
| [`robot/`](robot/README.md) | the brain, and everything you can say |
| [`robot/boop/`](robot/boop/README.md) | the face and the screens. The same C++ runs in the browser and on the chip |
| [`robot/boop/firmware/`](robot/boop/firmware/README.md) | the program for the ESP32-S3, a simulated chip to test it, and the way back to M5Stack's original |
| [`robot/android/`](robot/android/README.md) | the plan for a phone app: every message, with a practice server |
| [`robot/docs/`](robot/docs/brain.md) | how the brain works, how he stays healthy, what was tried |

## Look at him without a robot

The screens run in any browser. In this folder:

```bash
python3 preview.py
```

Then open http://localhost:8000. The mouse is a finger.

## With a robot

This grew in one home, for one robot and one Mac: expect to change things. You need a StackChan, a Mac, Python 3.12, and the access point address from the app StackChan World.

```bash
git clone https://github.com/AndrewElbert/boop.git ~/homelab
~/homelab/robot/robot setup
~/homelab/robot/robot test quiet
```

The scripts expect the folder `~/homelab`. The address is a password: it belongs into `~/homelab/secrets/mcp-endpoint.txt` (`voice/receive_address.py` brings it over from a phone) and never into Git.
A new program on the robot is at your own risk. Make a backup of its memory first: [`robot/boop/firmware/README.md`](robot/boop/firmware/README.md).

"Beep" in the texts is Boop's big brother: a local model with that name in [Ollama](https://ollama.com). He is not part of this repository, and Boop works without him.

## License

[MIT](LICENSE). What other people made: [THIRD-PARTY.md](THIRD-PARTY.md). Built together with Claude, an AI.
