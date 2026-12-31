# Boop's eyes

Boop has a small camera above his screen. Since 2026-12-30 it can do something: he looks at whoever is there, answers a hand and a smile, and draws you. **He looks at nobody until somebody says "Open your eyes" or presses the switch
on the phone page** (Memory, Boop, "His eyes"). "Close your eyes" ends it at once. The voice cloud alone can't open them, because it makes mistakes: `asked()` in `eyes.py` checks what somebody really said, and a yes counts only when he had asked about his eyes.

**A photo is something else.** "What do you see?" and "Take a photo" use M5Stack's own tool, which is older than all this. It works with closed eyes, too. The photo fills his whole screen for six seconds, and it goes to the voice cloud, which looks at it and answers.

## What he does with it

| Somebody | Boop |
| --- | --- |
| comes in, sits down | blinks three times, and his head and eyes go there. Hello comes once per return, after 8 minutes away, not again and again |
| moves | his eyes follow at once, his head a moment later. He looks for about three seconds, looks away, comes back. Who talks with him gets more of it |
| smiles | smiles back after one or two seconds, from 35 to about 85 cm. What counts are the corners of the mouth, and how much higher they are than usual for this face. Whoever only talks or nods gets none back: he would rather miss a small smile than make one up |
| waves, thumb up, V, heart with two hands, rock sign | waves back with his face: happy, a wink, hearts |
| holds up an open hand | stops what rings or plays, or what he is saying |
| covers his camera | shuts his eyes, and is glad when it is gone |
| asks "Do you see me?", "Which color is this?" | says what is really in the picture: how many people, how far, which color. Never who it is, how old, or how they look |
| says "Draw me!" | takes one good look and draws them on his screen, line by line, in about ten seconds. The drawing is gone when his face comes back |
| leaves | waits, then turns to where people usually sit. In a nap he opens one eye now and then |

**Why like this.** What other people learned with such robots decided it. Owners love to be noticed, and nothing else that a camera can do comes near that ([owners of another robot who missed it](https://forums.living.ai/t/no-eye-contact-super-disappointing/4138)).
A look of about [3.3 seconds](https://pmc.ncbi.nlm.nih.gov/articles/PMC4968459) feels right, longer feels like staring. An open hand [stops an alarm at Google, too](https://support.google.com/googlenest/answer/9137285?hl=en-GB).
And robots with a camera were unplugged when they [did things unasked](https://malulu.github.io/HRI-Design-2020/assets/pdf/Arias%20et%20al.pdf). So he does **not** have: a live picture on the phone, a list of who came and went, photos nobody asked for, or names for faces.

## What happens with a picture

```
camera ── made small while it arrives (sight.h) ── home Wi-Fi ──> remote.py ──> eyes.py ──> app/eyes: Apple's Vision ──> a few numbers
                                                                                   └──> {"t": "sees", ...}: look there, look again in so many ms
```

- **No picture is ever saved, and none leaves this home.** As soon as Vision has answered, the picture is gone: the helper wipes it out of its memory, and his chip wipes its own room before it gives it back. (Only while he learns how his pictures move, the last one waits for the next.)
  `data/eyes.json` has a few numbers: he may look, how far a picture moves when he turns by a degree, where people usually sit. It is written so seldom that its date does not tell when somebody was here.
- The green dot on his screen and his looks are switched by the same line of the program (`looking()` in `robot/eyes.h`): he never looks without it.
- His eyes take no picture without the Mac, without permission, in the dark, or while his own eyes are shut. A picture that comes anyway is thrown away unseen.
- **The way from Boop to the Mac is not encrypted by us.** It is the line that everything else takes, inside the home Wi-Fi, and only the password of that Wi-Fi protects it. Whoever is in the same Wi-Fi and knows how could read along. So his eyes stay closed in a Wi-Fi with strangers.
- The phone page can switch it and nothing more. Who is there, and a drawing of them, goes to the robot alone, not to a preview in a browser. When somebody asks him, the answer goes through the voice cloud like all that he says: how many people he sees and how far away they are, or which color.

## What it costs

The rule for all of it: his chip has no time and no memory to give away. So he only makes pictures small and passes them on. The seeing is done by the Mac.

| | |
| --- | --- |
| eyes closed | nothing new: no task of its own, no memory. (The sensor itself runs all day, as M5Stack built it: [robot-facts.md](robot-facts.md)) |
| one look | 19,200 of 153,600 bytes are kept, in three parts that go out only when the line has nothing else to say. Each part fills whole packets. Nearer than 70 cm a face is wider than any window, so then every other look is a large one, with 76,800 bytes. Never while somebody talks with him |
| how often | about once a second. Whoever has just come gets two a second for up to ten seconds, so that he knows their mouth before their first smile is over. Three when an open hand could stop something. If nothing has changed in the picture, it is not even sent. With a bad Wi-Fi his pictures never keep the line busy for more than a fifth of the time, and a question ("Which color is this?") does not wait for its turn |
| the Mac | 10 to 26 ms of one processor for a face, 5 to 11 to find no hand, 20 to 50 for one or two of them. With somebody at the desk that is 1 to 4 % of one processor. The helper for faces takes 70 to 110 MB for as long as he is awake with open eyes. The one for hands takes 500 to 700, only while a hand may say something (somebody has just come or talks with him, music plays, something rings), and never when this Mac is short of memory |
| his screens | the same as before: `boop/firmware/simulate.sh slow` says 4.6 ms for a picture of his face, and 3.8 while he draws |

The numbers from the real robot stand in [tried.md](tried.md).

## Try it without a camera

- `./robot test eyes portrait` plays with a person made of numbers (`practice.py`) and a pretend robot who turns his head. It also runs the two programs of his eyes on the chip, `sight.h` and `eyes.cc`, on this Mac (`tests/eyes_sight.cpp`, `tests/eyes_line.cpp`). `node boop/tools/check.mjs eyes drawing` does the same for his screen.
- `./robot test camera` plays the driver below all of that: Espressif's own, with our change from `stackchan.patch`, and a pretend chip on which the wire for "a picture begins" rings in the worst moment there is (`tests/camera.c`). The simulated robot has no camera, so his first program with
  eyes passed every other test and crashed one second after its start ([tried.md](tried.md), December 31).
- `./robot eyes practice 60` on the real robot: his camera paints its own test card, blocks and ramps, and the Mac puts a drawn person in its place. So he moves and works as he would for a real one, and nothing of the home is in any picture.
  **After a change in `eyes.cc`, `sight.h` or the driver, do that while the new program is still being watched** (`./robot trial`), by day and when he is awake. The minute in which his chip decides whether a program is good says nothing about his eyes: they are closed then.
  When a picture is not that card, the practice ends by itself. It tells how many looks there were, how long they were on their way, and what his chip says.
- `./robot eyes` says how it is, `./robot eyes open` and `close` are the switch. Never open his eyes for the owner.

## How he finds out where to look

A picture says "a face, 40 points to the left". How many degrees is that? Nobody knows his lens for sure, or whether it shows things as a mirror does. So with his first open eyes he looks around once, a little to each side and up, and sees how far the
picture moves (`moved()` in `eyes.py`). From then on he knows both, for ever. Before that he follows nobody. New camera, or he turns the wrong way? `./robot stop`, delete `data/eyes.json`, `./robot start`: his eyes are closed then, and he learns it anew.

## Change something

| What | Where |
| --- | --- |
| how often he looks, when somebody counts as gone, when he says hello again | `NEXT`, `GONE`, `LONG_AGO` at the top of `eyes.py` |
| a sign: which fingers, how long it has to stay | `sign()`, `heart()` and `Hands` in `eyes.py`. What his face does with it: `Life::sign` in `boop/src/life.cpp` |
| how long he looks at somebody, and away | `Life::glance` in `boop/src/life.cpp` |
| how his head follows | `boop/firmware/robot/neck.h` |
| the drawing | `portrait.py` makes the lines (its pens and how dark is dark at the top), `boop/src/drawing.cpp` draws them |
| what Apple's Vision is asked | `app/eyes.swift`. `./robot again` builds it when it has changed |
| the picture itself, and when it is not worth sending | `boop/firmware/robot/sight.h`, `TRIFLE` in `eyes.cc` |

One message for a picture has 24 bytes in front (`HEAD` in `eyes.py`, `Head` in `eyes.cc`: a test compares them) and at most 5,728 bytes behind them.

**Ideas that wait for the owner's word:** to know who it is (needs a downloaded model of faces), and to read a label or a code that somebody holds up.
