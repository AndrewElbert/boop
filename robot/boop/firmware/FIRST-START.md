# Boop's own program on the real robot

For a coding agent. What was seen and measured there, and what nobody has looked at yet. How the program works: [README.md](README.md). How a new version goes on: [../../docs/health.md](../../docs/health.md), "Before a program goes on".

Contents: [The first day](#the-first-day) · [Numbers](#numbers) · [What nobody has seen yet](#what-nobody-has-seen-yet) · [What may still come](#what-may-still-come)

## The first day

28 December 2026, build `8c772e9`, together with the owner. Writing it took half a minute. Nine seconds after the start the face was there, with Wi-Fi, cloud and the line to the Mac; after a minute its own trial was over and it stayed. Nothing crashed that day.
The light went on in the room, and he woke up by himself.

- Make a backup of the whole memory first (`./robot boop copy`). It holds the Wi-Fi password: keep it out of Git and out of any cloud.
- M5Stack's program is still in place 1. `./robot original` starts it again within seconds, `./robot boop put --yes` brings ours back.
- The first reading was wrong: "the sensor sees too little, he thinks it is night". It **was** dark there. Judge a number from the room only when somebody has said how the room is.

## Numbers

Real ones, from `./robot pulse`. The simulated chip counts 4 ns for each instruction and knows nothing of the slow outer memory, so it is two to three times too quick.

| What | `8c772e9` | M5Stack's own program |
| --- | --- | --- |
| free fast memory, and the least it ever was | 16 kB, 9.2 kB. 8 kB of that are useless for Wi-Fi and display | 111 kB on its home screen, 45 kB |
| a picture while he sleeps | 58 to 60 ms, 10 a second. His dreams are large and move all the time | |
| a picture while he is awake | 21 to 23 ms, 18 to 20 a second | |
| the slowest picture in a minute | 100 to 250 ms, the longest on Weekend and Weather | |
| from the finger to the answer | 143 ms, at the most 339 (Weekend) | |
| light sensor | 0 to 25 in a dark room, 350 to 610 with the lamp on. The limits 50 and 150 fit | |

What came after that stands in `./robot trial` and in [../../docs/tried.md](../../docs/tried.md).

## What nobody has seen yet

The owner does it, one thing at a time, and you read `./robot log 30` and `./robot status` next to it.

| Do | Right | If not |
| --- | --- | --- |
| look at the face | warm cream, dark blue ink, it blinks | blue instead of cream: the two bytes of a color are swapped, `robot/boop_display.cc` |
| tap the face, swipe left and right, pull down from the top | each finger gets its answer at once, at the right place | mirrored or turned: the touch part in `stackchan_display.cc` (in the patch) |
| watch its head for a minute | head and eyes look to the **same** side, slow moves, mostly small ones and about once a minute a long look, level 15 degrees up | head goes against the eyes: the sign in `turn(motion.yawServo(), -yaw)`, `robot/boop_robot.cc`. It buzzes or pushes against its end: `./robot original` at once |
| "Hi, Stack Chan", then a question | it hears, its words appear under the face, the mouth moves with the voice | the voice stutters: a smaller second number in `./robot trial setting share=62,35,85 --for ...` |
| "What's the weather?" | the page Weather opens by itself | the line to the Mac: `./robot log`, port 8095 |
| "Set a timer for one minute" | the timer runs on the screen and rings | |
| "Take a photo" | the photo stands there for six seconds | |
| say something while the list on the page Weekend moves | the wake word is still heard | a smaller third number in `share` |
| pull out the cable, plug it into a charger | `./robot status` still knows it, over the Wi-Fi | the Mac's name is not found: the robot also remembers the last address |
| pull down, tap the battery, "M5Stack menu", then DANCE | M5Stack's menu, and the way back by itself after five minutes | |
| StackChan World: change the voice | it speaks with the new voice after a restart | then our reading of their source was wrong: tell the owner, `./robot original` still has it all |

## What may still come

- **The Wi-Fi may stop looking for the network** after hours without one. A suspicion about M5Stack's part, never seen. `./robot status` would then say that its screens are not on the line.
- **Crashes:** `./robot health crash`. After three in a row he starts without the line to the Mac, after five the original comes back.
- **The clock** without the Mac, when nobody ever chose a time zone in SETUP.
- **Does it get warm?** Nobody has measured it.

If something is wrong: `./robot original`, and nothing is lost. Never `idf.py flash`, never erase the whole memory, never unbind the robot.
