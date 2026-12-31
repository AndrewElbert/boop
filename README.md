# Boop

A small desk robot with a face of his own. Boop is an M5Stack [StackChan](https://github.com/m5stack/StackChan) that got a new brain, nine new screens, a head that goes with his face, and somebody who looks after his health.

![Boop's faces and screens](pictures/screens.png)

## What he does

- **Talks and helps:** reminders, weather, Boston's trains, your day, lists, first aid steps, what is on this weekend, a place to eat, a quote and a goal for the morning. 31 tools, all called by voice.
- **Knows when to be quiet:** "stop", "that's enough", "bye", or one of a hundred other ways to say it, and he says nothing more. While he speaks, call him first.
- **Shows it:** a face that reacts to touch, voice and mood, and falls asleep when the lights go out. Trains, weather, timers and more on a 2 inch screen, written in C++ with LVGL.
- **Moves with it:** his eyes go first, and his head follows. He looks up while he thinks, nods a little while he speaks, holds still while you talk, and looks around the room when it is quiet. The lights on his body go along: blue while he listens, violet while he thinks. [How he moves](robot/boop/README.md#he-moves)
- **Dances:** the Renegade, Corvette Corvette and Crank That, to the song from your Spotify.
- **Sees, if you let him:** he looks at whoever is there, smiles and waves back, and draws you. What his eyes see is never saved and never leaves your home.
- **Looks after himself:** his numbers (memory, speed, crashes, Wi-Fi) are kept, every change is a trial, and a change that makes him worse is taken back by itself.

## He dances

![Boop dances the Renegade, Corvette Corvette and Crank That](pictures/dances.gif)

Say "Dance the Renegade", "Do Corvette Corvette" or "Crank that Soulja Boy". For the last one, "Hit em with it!" is enough. On his screen he gets arms and legs, and his real head and his lights go with the beat. A finger on the screen or his name ends it.

The steps are not ours. Jalaiah Harmon made up the Renegade, Dorien Scott (@yvnggprince) Corvette Corvette, and Soulja Boy with his friends Crank That, back in 2007. Here they are a table with one line for each pose, and it reads like a dance lesson: [`steps.h`](robot/boop/src/steps.h). You need the Spotify app on your Mac for the song. How his clock stays with the music: [`brain.md`](robot/docs/brain.md#his-dances).

## He sees, if you let him

![He looks at you, answers a heart, and draws you](pictures/eyes.png)

Say "Open your eyes". Then he looks at whoever is there, says hello when you come back, smiles and waves back, and an open hand stops an alarm, the music, or himself. "Which color is this?" and "Draw me!" work, too. The green dot shows that he looks. "Close your eyes" ends it.

His small chip only makes the pictures smaller. Your Mac looks at them with Apple's own Vision and forgets them at once: **no picture is saved, and none leaves your home.** They go from him to your Mac over your own Wi-Fi, without encryption of their own, so keep his eyes closed in a Wi-Fi with strangers. He never says who somebody is or how they look. A photo is something else: "What do you see?" and "Take a photo" use M5Stack's own tool. It works with closed eyes, too, shows the photo on his whole screen, and sends it to the voice cloud, which describes it. This is new, and so far tried with drawn people only. How it works, and what it costs him: [`eyes.md`](robot/docs/eyes.md).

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

Then open http://localhost:8000. The mouse is a finger, and his head and his lights move there, too. He also dances, without the music.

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

[MIT](LICENSE). What other people made: [THIRD-PARTY.md](THIRD-PARTY.md).
