# Boop's own face and screens

For a coding agent: first [../AGENTS.md](../AGENTS.md), then here "The parts", "Add something", "Build and test" and "Rules for new screens". The sections before them say how it should feel, and why.

The program for the 2 inch screen in Boop's head: a face that reacts to touch, voice and mood, and nine screens
(face, words for today, trains, weather, today, timers, weekend, food, music). It is plain C++ on top of LVGL 9.5, the drawing
library that Boop's own software uses too.

It runs in two places: in the browser as a **preview**, and on the robot's own chip. How it gets there, and how it gets off again, is in
[`firmware/`](firmware/README.md). `robot boop look` says which program is on the robot right now.

## Try it

    robot preview

The mouse is a finger. Strip on the head: petting. Swipe left and right: screens. Pull down from the top: brightness,
volume, all screens, talk. The page is a "live twin" while the brain runs: real trains, weather, timers, and the face
follows the conversations with the real Boop.

## Asleep

Lights off, and after a few seconds Boop is in bed: a blanket with a big clock and the next alarm on it, a snore bubble
that grows with every breath, and a dream in a cloud. When the bubble bursts, the dream is over, and one eye looks who
that was. Five dreams, at first every few seconds, deep in the night one every four minutes. The screen tells the brain
which dream it had (`{"do": "dreamed"}`), so "What did you dream?" gets the right answer. A new dream is a function in
`src/sleep.cpp` that draws the moment `t`, a name in `NAMES`, in `web/boop.js` and a sentence in `soul.py` (`PICTURES`).

## A nap by day

The owner asked whether a face that is on all day wears the screen out. This kind of screen (IPS LCD) keeps no shadow of an old picture, as some televisions do, but the light behind it ages by the hour, and faster the brighter
it is. So when it has been bright and quiet for ten minutes, Boop yawns, shuts his eyes and breathes slowly, and the light goes down to a third. The colors, the time, the weather and the next date stay. Now and then one eye looks
whether everything is all right. His name, a touch, a warning, or any sound in the room opens his eyes at once, with the full light. One sound alone may come from the neighbors: then he naps again after two minutes. Somebody who is really there is heard more than once. No nap while a timer runs, while music plays, or while another page is open.
It is `naps()` in `src/life.h`, and what counts as a sound stands in `firmware/robot/room.h`.

## Less is more

After an hour with the screens on the real robot there was too much on them. So one screen
answers one question, nothing in a list moves by itself, and what the face already shows (time, weather) gets no screen of its own. The order of the
screens is the order of the swipes, and the words for the day come first, because they matter most to the owner. Before you add something: what can go?

## Ideas for the weekend, and the restaurant

Weekend is a plain list that scrolls: a small picture, what, when and where. A tap opens the details: where, when, how to get there, the price, and a
code that a phone can scan for the page about it. "I'm in" makes a reminder (`{"do": "going"}`), and the row gets a check. Shake Boop, and he opens one
idea by chance. While Boop talks about an idea, its row is marked (`Know::mentioned`: more than half of the words of a title are in the sentence).

The restaurant of the week has a screen of its own, Food: one scene that moves, the name, what to order. A tap: the details and the map. "Another one"
asks for the next (`{"do": "spot"}`). The restaurants are real ones: `../content/spots.json`, picked by hand, each with its hours, what to order and a
short tip. `check.mjs` opens every one of them on the screen, so an order that is too long shows up there.

A scene is a function of time in `src/posters.cpp`, like a dream, and both play on the same small theater (`src/stage`: Boop with arms and legs, sheep, a
few helpers for good timing). The small pictures in the list are the same scenes, cut out and stopped (`draw_stamp`; the table `CUTS` says which piece at
which moment), so they cost nothing after the first time. The brain picks one by its name (`panel.show_of`). The restaurant plays at 15 pictures a second,
so every second picture is nearly free. A QR code has room for about 106 letters before its dots get too small for a phone, so the brain shortens links or
sends the map instead.

The details are a full card that belongs to the page: `open_details()` asks the page to fill it (`Page::details`). The X and a flick down close it.

## When nothing waits

Timers without a timer is a calm place: Boop sits there and breathes, four seconds in and six out, and under him stands a line like "Be here now." The
brain picks it from `../content/calm.json` (`panel.calm`), a new one every hour. The button at the top right brings the six timers, and they go again after
15 seconds. Today shows the same line where there is room. As soon as a timer runs, the ring is back.

## Words for today

The first time somebody is there in the morning, the sun rises over the sea, and it is Boop: the ordinary face with a
golden copy of the look (`src/dawn`). It moves into the corner, the quote appears line by line in the new light, and the
goal of the day looks in from the lower edge as a card. "I did it" makes it dark, and the goal becomes a star among all
the others that were lived before (`{"do": "words", "act": "did"}`). The moon is tonight's real one. In the preview the
button "A new morning" shows it as often as you like; the real Boop does it once a day.

The sky is 24 flat stripes, and only a third of them get a new color in each picture, because a whole new sky every time
would be too much for the cable. Lines are broken so that they have about the same length (`Verse::wrap`).

## He moves

His eyes go first, and his head follows, as with people. The lights on his body (`Life::glow()`) go along.

| When | His head | His lights |
| --- | --- | --- |
| Nobody is talking | A small turn every eight seconds or so. In a quiet minute about once a long look, far to one side, up or down. A sound brings him back | off |
| You talk | It stands still, and in your pauses it comes home to you | blue, as bright as you are loud |
| He thinks | Up and to the side, as soon as the cloud has your words | violet |
| He speaks | Home to you, with small nods when his voice comes back after a pause | teal, with his voice |
| He feels something | Up when he is glad, down when he is sad, to one side when he is confused or in love (`lean()`), a gesture for each of them | orange, dark blue, pink, red, yellow |

What he wants to do stands in `src/life.cpp`. Whether a motor may turn is another question, because the two in his neck sit right beside his microphone: `firmware/robot/neck.h` says no while somebody may be talking to him ([firmware/README.md](firmware/README.md), 14).

## He dances

Three dances that everybody copied from the one who made them up: the Renegade and Corvette Corvette from TikTok, and Crank That from 2007, when there was no TikTok yet. Here he has arms and legs. The stage takes the whole screen, who made up the steps stands on the lower edge, and his real head and his lights dance along.

- `src/steps.h` has the steps as a table, one line for one pose: the count of the song at which he has to be in it, his hands, his hips, and where his head looks. One can read it like a dance lesson, and change a pose without understanding the rest. They were read off videos of the dances, picture by picture. Where dancers do it in two ways, it is the way of most of them.
- `src/dance.cpp` does them. On the way to a pose he does what dancers do: he waits, and then he goes quickly and a bit too far (`HIT`), or he flows (`GLIDE`). His elbows find their place by themselves. It also has what he plays with: a cap, a steering wheel, two dice, stars that he blows off his palm, glasses with his own name on them (the singer of Crank That wore such ones), and a cape for the moment in which he flies.
- What makes a dance is also when nothing happens: in Corvette Corvette he bounces, drives and shakes his behind, then stands almost still with a cool face and two tiny dice, and then goes big again. So each part has a number for how much the beat moves him (`Part`): his knees, and the lights on his body, which get bright when the bass of the song hits. Under the last four hip pops of the Renegade there is no bass at all, so there it is 0. When it hits stands in
  `dance.cpp` (`Bass`), for eight rounds of eight counts: in Crank That the bass goes away in the second half, and what one hears then is a finger snap on 1 and 5. In the five seconds before he begins he leans on that snap, and his lights climb with a call in the song.
- Crank That goes to the right first, and then all of it once more to the left. So only one half stands in the table, and the compiler makes the other one out of it (`both_sides`): one place to change a step, and nothing to work out while he dances.
- Everything is a function of the time, as in the dreams. So any moment can be drawn at once, and `tools/checks/dance.mjs` looks at thirty moments of every second: the head between its limits, the lights never more than three flashes a second.
- The clock is the song's: see [../docs/brain.md](../docs/brain.md), "His dances". The preview page has a button for each of them, without music.
- The real head goes there as fast as M5Stack's own programs move it. In a talk it never would, because the motors sit next to his ears, but now the music plays, and he has hung up before. It gets one order for each pose and no more: every order makes a motor begin again from speed zero, so many small ones only make him lazy.

## He looks at you

With open eyes (his camera, [../docs/eyes.md](../docs/eyes.md)) the Mac tells his face where somebody is, and his face decides what to do with it:

- **Eyes first, then the head.** `{"t": "sees", "yaw": 12, "pitch": 8}` is a direction in the room. His eyes jump there at once. The robot says where his head really is (`{"t": "body"}`), and while it comes after them, his eyes go back to the middle.
- **He doesn't stare.** Three seconds at somebody, two or three somewhere else, and only his eyes do that (`Life::glance`). While somebody talks with him he looks away less.
- **A sign gets an answer** (`Life::sign`): a wave, a smile, a heart. In a talk his face belongs to what he says, and signs wait.
- **The green dot** lies above all screens and pop-ups while his camera is on.
- **"Draw me"** (`src/drawing`): the Mac sends some hundred points as one short text, three signs for a point, and he draws them with a pencil, one line after the other, five to nine seconds. A long line is made of short pieces: what moves is
  only the piece at the pencil, so a picture of it costs less than one of his face. Meanwhile his head goes to whoever he draws and down to his paper, in turn. The lines are only in his memory while the drawing is on the screen.

`tools/checks/eyes.mjs` and `tools/checks/drawing.mjs` look after all of that.

## Another light in the middle of something

When the light goes on or off, the open screen is thrown away and made again in the other colors. That is simple and
safe, but it would forget where it was. So a screen can hand up to eight numbers to the next one: `Page::keep` packs
them, `Page::take` unpacks them. A sun that is half way up goes on rising.

## How a picture gets to the glass

1. `Boop::tick()` moves everything a little and writes down what should be there now: a list of shapes (`Scene`) for each part that
   we paint ourselves, and LVGL's own objects for texts and cards. Nothing is painted yet.
2. `Sketch::keep()` compares the list with the last one. Only places that look different are due. When a quarter of the glass is due already, what
   moved by a pixel at the most waits for one of the next pictures, half a second at the longest. Until then it stays in the list as it was, so nothing is
   ever half old and half new. Without that his breath had his whole face painted at once.
3. LVGL fetches the due places in strips of 320 x 20 points. Only then `Sketch::paint()` paints the shapes in that strip, right into it, and with the
   two halves of a color in the order that the display wants. Nobody copies or turns anything afterwards. What lies under a pop-up is never painted at all.
4. While one strip is on its way to the display (2.6 ms), the next one is painted. That needs two strips in the small, fast memory, 12.8 kB each.
5. A new page is made in one picture and painted from the next one on, a quarter of the glass at a time. Both at once would be the slowest picture of all.
6. The code that paints most runs from the small, fast memory (`firmware/components/boop/hot.lf`): the chip waits longer for the big one than it calculates.
7. LVGL asks every object six times for every strip. So make things with the functions of `ui.h`, which only answer what they can, and hide a whole
   layer in which nothing is with `layer()`. (LVGL's own way to hide a thing crashes for an object without a parent.)

`firmware/simulate.sh slow` says how long a picture takes and which function needs the time: that simulated chip knows how slow the big memory is. Compare its
table before and after a change to how something is painted. `firmware/simulate.sh count` counts only the instructions, but on every single screen: the same program always gives the same numbers. Do it before and
after a change to how something is drawn or moves (`scene`, `face`, `posters`, a new screen), not for another word or color. Above 40 ms people see a stutter while something moves, above 100 ms always. The slowest are always the first pictures of a screen.

## When the Mac sleeps

The brain rings timers, alarms and reminders. But the pizza burns just as well when the Mac is off, so whatever is still
on a list 8 seconds after its time rings on the screen itself (`Boop::ring_here`), again and again, and it can be snoozed.

Boop rings its own bell every 15 seconds, for 5 minutes at an alarm and for one minute at everything else, whoever sent it. When somebody
closes the window, `host->sound("hush")` means: not one more stroke. The answers carry the number of what rang
(`{"do": "heard", "id": 7}`), because the AI can put a reminder into the robot itself, and that one has the number `"robot"`: the Mac must not close it.
On battery, with an alarm in the next ten hours, a small sign asks to be plugged in.

Without the brain every screen has a small sign in its header (on Food it hangs under the small face), and data that
got old says so instead of looking new: "No weather since 3:10 PM. Is the Mac on?" Evenings that began more than three hours
ago go away by themselves, and "I'm in" promises nothing that nobody could keep.

## Hands

- The first touch of a sleeping Boop only wakes it, wherever it lands.
- A button shows the finger in the very next picture. A finger that slides away takes the tap back, and a swipe never
  presses what it began on.
- The first look at a landing finger can be a millimeter off. Only the second one counts (`land`).
- Two quick taps are one wish. What is only just appearing cannot be pressed for a quarter of a second (`settle()`, `early`), or the
  second tap would send a heart or start a timer that nobody saw. Swiping works at once.
- Buttons and pages look at the finger once for every picture. What it does in between waits in a line (`later_`), so no tap is too short.
- News never build a page anew while a finger is on it: they wait until it goes, but not longer than a second.
- A swipe may be slanted by up to 40 degrees: a thumb moves in an arc.
- The eyes look at a finger at once. That is the quickest answer there is.
- While he listens, every screen says how to end it: "Tap to stop" with the moving bars under the face, "Stop" at the top right of the others. The owner had to
  ask how, on the first day. (On the face, any place beside the eyes, the mouth and the cheeks starts and ends a talk, too.)
- In the dark a touch gives half of the light, and the big clock stays.
- A new page and a pop-up do not slide in, they are uncovered from one side (`uncover()`). When everything moves the chip has to paint the
  whole screen for every picture; this way it is a fifth. Only a pop-up over the big face slides, because the face makes room for it.

## One look, two lights

Big sparkling eyes on warm cream, everything drawn with the same night-blue ink. When Boop falls asleep in a dark room,
the same face puts on night colors, so that it does not light up the bedroom, and it keeps them until there is light
again: a look at the clock at 3 AM stays dark. Both are one row each in `src/look.cpp`. There is no switch on purpose.

## The parts

| File | What it does |
|---|---|
| `src/scene` | draws round shapes with soft edges, and finds out which part of the screen changed |
| `src/look` | the colors for day and night, the proportions of the face, and `tone()`: any color, dark enough to read letters in it |
| `src/face` | the face as a list of numbers on springs, and the 29 feelings |
| `src/life` | behaviour: blinking, looking around, listening, talking, being tickled, napping, falling asleep |
| `src/sleep` | the blanket, the snore bubble and five dreams, each one a function of time |
| `src/stage`, `src/posters` | a small theater for cartoons, the thirteen scenes that play on it, their small still pictures, and Boop sitting and breathing |
| `src/weekend.cpp` | the list of ideas, the restaurant, and the details of both |
| `src/dawn`, `src/words.cpp` | the sunrise and the starry sky; the quote, the goal and the star |
| `src/know` | what Boop knows right now, in memory of a fixed size |
| `src/read.cpp` | reads the small JSON messages of the brain |
| `src/dance`, `src/steps.h` | the three dances, see "He dances" |
| `src/drawing` | he draws whoever sits there, see "He looks at you" |
| `src/ui`, `src/pages.cpp` | building blocks and the other screens. A `Sketch` keeps the list of shapes of a drawing and paints them when LVGL comes to fetch the pixels, so what nobody gets to see costs nothing |
| `src/boop` | puts it together: gestures, pop-ups, panel, words under the face |
| `web/` | the preview: `host.cpp` is the "robot" around the program, `preview.html` the page (it is the room: bright, or dark after "Lights off"), `eyes.cpp` looks at the texts for the tests |
| `tools/` | tests (`check.mjs` and its parts in `tools/checks/`), pictures and fonts, see below |
| `../panel.py` | the other end: what the brain sends |

Only `web/host.cpp` knows about the browser, and only `firmware/robot/` knows about the robot: the real screen, the touch glass, the
lights, the head. Everything in `src/` is the same file for both, so what looks right in the preview looks right on Boop.

## Add something

How news get from the brain to a screen: [../docs/brain.md](../docs/brain.md), "Something new on Boop's screens". This is the other half. Where a list is named twice, the new name goes to the same place in both.

| New | Where |
| --- | --- |
| a screen | `PageId` in `src/boop.h`; its name, icon and color in `ABOUT` and a line in `make_page` (`src/pages.cpp`); `PAGES` in `web/boop.js`. A class with `build()` (makes everything once), `fresh()` (numbers: once a second, and when news come) and `tick()` (only what moves, for every picture). `panel.PAGE_OF` says which tool opens it. The panel has two rows of four buttons, and both are full: think about `Boop::build_panel` first |
| a pop-up | `Pop` in `src/boop.h`; in `src/boop.cpp` a function like `build_note()`, a line in `open()`, and one beside the others that closes it after a while |
| a feeling | `Feeling` in `src/face.h`; `FEELING_NAMES` and `Face::pose` in `src/face.cpp`; `FEELINGS` in `web/boop.js`. The first 21 are the ones the AI sends, so a new one goes to the end |
| a dream | see "Asleep" above, and `DREAMS` in `web/boop.js` |
| a scene for a kind of idea | `Show` in `src/posters.h`; `SHOW_NAMES`, `BACKS` (its color), a function of the moment `t` and its piece in `CUTS` in `src/posters.cpp`; `SHOWS` in `../panel.py` (which words in a title mean it) |
| an icon, a letter, a size | `tools/make_fonts.py` makes the files in `fonts/`. Only what is listed there exists: anything else is left out on the screen |
| a command to the brain | `app.send(...)`, `do_...` in `../remote.py`, the word in `Remote.MAY`, and a row in `../android/README.md` |

**A small change of a screen, from start to end:** the file in `src/`, a check that fails without it, `./build.sh`, `node tools/check.mjs`, a look at the pictures by day and by night, one sentence on this page. `web/boop.wasm` goes into the same commit.

**A screen does not stay open:** it goes back to the face after 45 seconds without a touch, and after 14 (Words: 40) when Boop opened it as an answer. `w.open()` in a check counts as such an answer.

A check, in one of the files in `tools/checks/`. It plays with the real program and a finger, and it knows nothing of the inside:

```js
import { boop, check } from "./tool.mjs";
const w = await boop();                                       // with the news from tools/sample.mjs; boop(false) knows nothing yet
w.message({ t: "timers", rows: [] }), w.open("Timers"), w.run(.5);       // seconds
w.tap(290, 26), w.run(.3), w.drag(160, 200, 160, 90);          // x, y on 320 x 240
check("what people get", w.page() === "Timers" && !w.log.sent.length, w.log.sent);
```

`w.buttons()` opens the six timers, `w.row(1)` the details of the second idea, `w.shut()` closes them. `w.log` has what the screen sent, played and asked for. `w.pixels()` is the picture (320 x 240 x 4: nobody can ask for a text or its color, so count the pixels that have it), `w.wasm.crowd(0)` counts texts that touch, `w.later(60)` moves the clock.

## Build and test

    ./build.sh                  # a few seconds; the very first time also LVGL, about a minute
    node tools/check.mjs        # plays with the program: fingers, broken messages, 400 screen changes, the real restaurants
    node tools/check.mjs sleep  # only one of its thirteen parts: nap, sleep, limits, everyday, weekend, hands, words, music, robot, head, dance, eyes, drawing
    node tools/shoot.mjs DIR    # 68 pictures of all screens (add the word night for the night colors), and the "tape" for the simulated chip
    python tools/sheet.py DIR all.png                  # puts them on one sheet
    node tools/poster.mjs DIR; python tools/poster.py DIR     # five pictures for the documents: faces, dreams, screens, weekend, morning
    python tools/lesson.py DIR                                # two more: how an eye is made, and the colors before and after

`check.mjs` runs three parts at a time, takes about 15 seconds and prints only what is wrong (`--all`: everything). It also has an automatic eye (`web/eyes.cpp`). On every screen, by day and by night, no text may touch another
one, be cut off, or be too pale for its background. Look at the pictures anyway: it cannot tell whether something is pretty.

`../robot test wild` is the rough one: news in any order, fingers everywhere, photos, jumps of the clock, 60,000 pictures in all. It runs on this Mac with a watchdog that finds the first byte beside its
place, and the first point on the glass that is old. Touched the way he paints? Then let it play 500 days: `../.venv/bin/python ../tests/test_wild.py 500`, two minutes.
`../robot test boxes` is the exact one: thousands of boxes, turned, tiny, round, half solid, and every point of them has to have the color that the plain rule gives it.
`../robot test steps` is for the dances: at every moment where a pose begins or ends, no hand, no foot and no part of his real head may jump. Changed a step? It says which one, and at which count.

The python for the pictures is `~/homelab/tools/drawing/venv/bin/python -I`. `build.sh` needs `~/homelab/tools/drawing` (LVGL 9.5.0, wasi-sdk 35, cJSON 1.7.19). The preview does not: `web/boop.wasm`
is in Git. The fonts are made by `tools/make_fonts.py` from Nunito, Fraunces and Material Symbols.

## Rules for new screens

- Text at least 16 pixels high: the screen is 4 cm wide and stands an arm away.
- One big answer per screen, details small.
- Colors for letters go through `look().tone(...)`: small letters need a contrast of 4.5 to 1, big ones and icons 3 to 1.
- A text that comes from outside can be long: `fit()` makes the letters smaller, `roll()` lets it run through, dots only as a last resort.
- Nothing may move all the time. Every pixel goes through a slow cable (30 ms for the whole screen), so only paint what changed.
- Make things with the blocks in `ui.h` and not with LVGL itself: they keep it quiet meanwhile, and a page is built twice as fast.
- One sees a picture that takes the chip more than 40 ms. Two dear things that can wait for each other belong in two pictures (the QR code of an evening comes one picture after its card).
- No memory that grows: fixed sizes in `know.h`, and `check.mjs` counts the kilobytes.
- No number that only grows, either: a `float` that counts seconds stands still after ten days. Use `app.phase()` for everything that swings.
- The way to the maker's own menu is on the card "how I am": pull down, tap the battery, "M5Stack menu".

## Licenses

LVGL: MIT. cJSON: MIT. Nunito and Fraunces: SIL Open Font License. Material Symbols: Apache 2.0. Boop's original software (M5Stack StackChan): MIT.
