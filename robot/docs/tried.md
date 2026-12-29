# What was tried to make Boop better

One line for each idea, the newest on top. Read it before you have one. The numbers of the trials themselves are in `robot trial` and on the page about his health; here stands what is worth knowing next time.

| When | For | Idea | What came of it |
| --- | --- | --- | --- |
| 2026-12-28 | least | 28 kB of Espressif's JPEG code run from the flash (`memory.lf`), M5Stack's tables for random numbers come only when needed | On the simulated chip 33 kB more are free at the start, on the robot 32.7 instead of 9.2 kB at the least. **Taken back for a wrong reason:** "the slow pictures 187 -> 228 ms", because he slept before and was awake after. Like with like they were the same (asleep 160 and 165 ms) or better (awake 244 and 175). The judge is repaired, so this one may be tried again |
| 2026-12-28 | wifi | Look for the router on all channels at every start, not only on the last one (`forget_channel` in `boop_robot.cc`) | After he was switched off and on he heard -78 instead of -42 dBm, and his line broke every few minutes. Is it that? `channel` in the pulse and `robot log` tell since then |
| 2026-12-28 | asleep | The nightcap sways with the breath (`face.cpp`). In a rhythm of its own its tip alone had the whole cap painted in nine of ten pictures | In deep sleep, in the rhythm of the real robot, a picture is 16 instead of 23 % of the glass, in 6.6 instead of 9.1 strips. What the real chip says to it: `robot trial` |
| 2026-12-28 | asleep | LVGL built with `-O2` instead of small | 2 to 5 % quicker, 85 kB bigger: not worth it |

About the judge itself: with Boop's own minutes of December 28, dealt out into 250 whole trials, the first one called an unchanged program worse in 44 % of them. Now it compares minutes only with minutes in which he did the
same, and asks if luck could have done it (`alike` in `health.py`): 0 %, and a program that is 15 % slower is still found every time, after 15 minutes. If a verdict looks wrong to you, measure it like that before you believe yourself.

**On the real chip the strips count, not the points.** On December 28 a picture took 22.8 ms awake and 57.5 ms asleep, and the same program sends 3.6 and 9.1 strips for it (`work(3)` in `boop/web/host.cpp`, pictures every 57 and 100 ms as on the robot): 6.3 ms for each strip, both times. Its wire needs 1.3 ms for one, the simulated chip counts less than 1. Two reasons are likely, and `load` in the pulse can tell them apart since then (`robot pulse`, column chip):

- The listener for "Hi, Stack Chan" (`audio_afe`) lives on the same half of the chip with the same priority, so the two take turns every 10 ms. `work` contains its turns, too. Then the share for the screen should count its own time, not the time on the clock.
- Every strip reads the list of shapes and LVGL's objects from the slow outer memory again. Then fewer and bigger strips help, or a short list with only the places of the shapes.

The first minutes with `load` (awake): the screen 29 to 30 %, the listener 18 to 22 %, nobody 40 to 44 %, while `busy` said 38 to 39 %. So about three quarters of `work` are the screen's own, 4.8 ms for a strip, and the rest are the listener's turns or waiting for the wire. The second reason weighs more. Look at the minutes in which he sleeps, too, before you build on it.

Not tried yet, with what we know about it:

- **Bigger strips for the display** (20 rows instead of 10: `buffer_size` in `stackchan_display.cc`, `ROWS` in the simulator): 8 to 31 % less work for a picture on the simulated chip, probably more on the real one. Costs 12.8 kB of the fast memory, so only when `least` and `wire` have room.
- **A slower rhythm while he sleeps** (`step=30,20,66`): saves about a tenth of the work.
- **At most 12 ms for messages in one picture** (`Device::round`): against single slow pictures when much news comes at once.
- The simulated chip counts 4 ns for each instruction and knows nothing about the slow outer memory. The real one needs seven to ten times as long for a strip. So compare simulated with simulated, and real with real.
- The display's wire carries a whole picture in 31 ms. Nothing makes a full-screen move quicker than that; only painting less does.
