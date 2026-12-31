# Looking after Boop

For a coding agent that comes by on a schedule, or that repairs something in between. The brain on this Mac watches Boop by itself, all day long, without a model (`health.py`). You come only to think:
which number is the weakest, why, and which **one** small change would help? Whether it stays is not your decision and not mine: `trials.py` compares the numbers from before and after, and takes back what did not help.

Contents: [A visit](#a-visit) · [What is not yours](#what-is-not-yours) · [A repair](#a-repair) · [Before a program goes on](#before-a-program-goes-on) · [Together with the owner](#together-with-the-owner) · [After a crash](#after-a-crash) · [The owner's side](#the-owners-side) · [The widget on this Mac](#the-widget-on-this-mac)

## A visit

Run the commands in `~/homelab/robot`. "The owner" is the person whose robot this is.

1. `./robot trial begin`. When it says NO, give the owner its reason in one sentence, and you are done. Change nothing.
2. `./robot health`. The last lines say what is not good, the worst first, and whether a trial is open.
3. **All good? A trial is open? Everything that is not good has failed twice this week?** Then `./robot trial end "all is well"` (or what you saw), and you are done. Most visits end here, and that is a good visit. An open trial needs nobody: the
   verdict comes by itself, so never wait for it, and never look again and again.
4. Otherwise one repair, for the worst number that may be tried now. Only one, however small the next one looks.
5. `./robot trial end "what you did and for which number, in one sentence"`. The owner reads it on the page about Boop's health.
6. Your last message: at most five sentences in plain words. How Boop is, what you changed and why, or why not.

Give up after an hour of work: throw your change away, write what you learned into [tried.md](tried.md) if it helps the next one, and end the visit. A repair that nobody understands is worse than none.

## What is not yours

- **Nothing new.** You repair one number of the list. No new feature, no nicer words, no tidying on the way. Ideas go into your last message.
- **The brakes:** `trials.py`, `health.py`, their tests, this page, the script `robot`, everything that installs a program or saves Boop when it fails. The list is `BRAKES` in `trials.py`. During a visit a change there is refused, and a change around the trials stops everything.
- **`./robot trial go on`** belongs to a person at a keyboard. Never type it, never go around it, never write into `data/health.db`.
- **Boop himself:** never `./robot boop put`, `install.py`, `idf.py flash` or esptool. A program goes on with `./robot trial program`, or not at all. Never erase or unbind anything.
- **A NO that only asks you to wait** (the budget, a pause, the night, a week of rest) is meant for you, because nobody is there when you come. Whoever works with the owner never hears it: [Together with the owner](#together-with-the-owner).
- **People:** no sound, no talking to him (`tests/talk.py`), no messages, no question that waits for an answer. When somebody is with him, the trial says so: then end the visit.
- **Other people's work:** when `git -C ~/homelab status --short` shows changed files in `robot/`, somebody is at work. Don't touch them, don't commit them. Never push.
- **Private things:** `secrets/`, `data/*.key`, `backups/`. Numbers and names of parts are all you need.

## A repair

**First find out, then change.** Each number in the list says where to look. `./robot pulse` shows the last half hour minute by minute with the page that was open, `./robot health 24 --json` everything for a program, `./robot log 100` what the brain did.
His voice has a table of its own in `./robot pulse`: `way` says how the words came, `missing` pieces were lost (only over `udp`), `late` is how late the latest one was, and `holes` is what a person hears. Many holes with a small `late` are not the net's fault.
Read [tried.md](tried.md) before you have an idea: somebody may have had it already. If you can't say why the number is bad, don't change anything: a better way to measure it is a repair, too.

| Kind | Good for | It costs Boop | The verdict comes after | How |
| --- | --- | --- | --- | --- |
| setting | speed, touch, dark and light. Always try this first | nothing, he does not even restart | 20 minutes to 6 hours | `./robot trial setting share=55,45,85 --for asleep --why "..."` |
| brain | tools that fail or are slow, lines that drop, errors in the log | nothing. The Mac is away for five seconds | 1 hour to 3 days | commit, then `./robot trial brain --for faults --why "..."` |
| program | memory, crashes, work for a picture | two minutes and a restart | 45 minutes to a day | the next chapter, then `./robot trial program --for least --why "..."` |

The settings and their limits: `SETTINGS` in `trials.py`, and what they do: `boop/firmware/components/boop/tune.h`. A setting that stays is sent to him after every start. If it proves itself for some weeks, it belongs into `tune.h`.
`patience` only together with the owner: with it he may cut somebody off who only thinks for a moment, and that is something a person has to judge.

**Work in the loop's own copy of the project**, never in `~/homelab/robot` itself. There the running brain lives.

```bash
cd ~/homelab/tools/robot/loop/robot && git status --short && git checkout -q -B loop main
```

Something is listed there? A visit before you did not finish. It is the loop's own copy, so `git checkout -q -f -B loop main` throws it away.

1. Change as little as possible. A new check in the right test comes with it, one that fails without your change.
2. `./robot test quiet`. A screen changed? Then also `boop/build.sh`, `node boop/tools/check.mjs`, and look at the pictures (`node boop/tools/shoot.mjs DIR`).
3. `./robot safe-to-commit`, then **one** commit. Its message says what people get. A line in [tried.md](tried.md) belongs to it.
4. For a program: the next chapter, still in the loop's copy.
5. `git -C ~/homelab merge --ff-only loop`. It refuses? Then somebody was quicker: `git rebase main`, test again.
6. The trial, from `~/homelab/robot`. When it says NO, it also says why. Never try to get around that: `git revert` your commit, or leave it for the next visit, and say so.

## Before a program goes on

A program counts as tested when all five tests were good for exactly these sources: four on the simulated chip, and one with the driver of his camera, which that chip does not have.

```bash
cd ~/homelab/tools/robot/loop/robot && BOOP_BUILD=~/homelab/tools/robot/build-loop boop/firmware/test.sh
```

That is about seven minutes, so run it in the background. Commit first, or it does not count. After the merge build once more in the real place, so the program carries the right number, and then start the trial. Give both ten minutes:

```bash
~/homelab/robot/boop/firmware/build.sh && ~/homelab/robot/robot trial program --for least --why "say it in plain words"
```

It checks all of this again, waits for nobody, writes the program, and listens until Boop's own trial of about a minute is over. What it said stands in `data/install.log`. If he crashes in that minute, the chip itself goes back to M5Stack's program, and the
brain then puts our last good one on again.

## Together with the owner

"No need to wait for a schedule. Change that rule entirely, we should be instant when building things." The owner, on December 29, 2026. So whoever works with them does not type `./robot trial begin`, and nobody waits:

- **Built and tested? Then it goes on, at any hour:** `./robot trial program --for new --why "..."`. No budget, no pause, no closing time, and a number that failed twice may be tried again at once.
- **The next one may come while the last one is still being watched.** That one makes room. The new one is compared with the last program that proved itself, and that is also where the way back leads. So ten quick steps, each a little worse, end where it was good.
- **What still says NO, and why:** a test is missing. Somebody talks to him or touches him at this moment. Something rings within a quarter of an hour. The one before has just crashed or got worse: `./robot trial undo --why "..."` first, and that counts as a failed try.
  A setting or a change of the brain is on trial: the same command ends it.
- **Three failed tries in 24 hours, and everything stands still,** also for the two of you. Look at the reason together. Then the owner types `./robot trial go on`, and it goes on at once.
- **They want it on without any trial?** It is their robot: `./robot boop put --yes`. Say what they lose (nobody compares before and after), and let them type it.

## After a crash

A program that crashes during its trial is taken back without you. Your part is the reason.

1. `./robot health crash` shows the last crashes with the lines of the program, the innermost place first. Boop tells them only through the USB cable. Without the cable you know the minute, and `./robot pulse` says what he did then.
2. The usual suspects, in this order:
   - the fast memory was used up: `least` or `wire` close to zero shortly before
   - a task had too little stack: `stack` or `voice` below 300
   - an address at or near `0x00000000`: something was used before it was there, mostly right after a start or when the Wi-Fi came late
   - `why` is `stuck`: a task did not come back for ten seconds. The screen's task may never wait for the network
3. Make it happen on the simulated chip first (`boop/firmware/simulator/main/alive.cpp`), then repair it. Without that you would only hope.
4. After three crashes in a row he starts without the line to the Mac, after five M5Stack's program comes back by itself: [boop/firmware/README.md](../boop/firmware/README.md), "The way back".

## The owner's side

`./robot health page` opens the page about his health, and the phone page has a button for it. `./robot trial` shows what was tried. `./robot trial undo --why "..."` takes the open one back now. When everything stands still, a person looks at the reason and types `./robot trial go on`.
The schedule of the visits is in the Claude app under the scheduled tasks: "Look after Boop". Its words stand in `~/.claude/scheduled-tasks/look-after-boop/SKILL.md`. Pausing it there stops the visits; the watching goes on, because it is part of the brain.
A visit needs the app open and the Mac awake. In which mode it runs (whether it waits for a click before each command) the owner sets in the app, never an agent.

You come at **10:20 AM** and **6:20 PM**. The widget tells the owner so ("Claude checks on him at 6:20 PM."), so the schedule in the app and `COMES` in `monitor.py` have to say the same.

## The widget on this Mac

`./robot monitor` opens a widget that stays in front, on every desktop, and comes back at every login. Small, it is 220 x 56 points: his face, two words, six marks. A click on it, or on the eyes in the menu bar, opens it: six colored tiles, his day as a strip, and a click on a tile shows its curve. His eyes are also in the menu bar. `./robot monitor off` ends that for good. Everything in it serves two questions:
how is he, and do I have to do something?

**The rule: a number never makes the headline.** The two words, the color of his face, the word in the menu bar and a notification say only what somebody would find who walks over to him, or that it is their turn. However bad a number is, he "Works fine", and the small print begins with "But". A designer and a business
person argued about every word. **The colors are the owner's wish** (December 30, 2026: "color coded and like tldr so i can see it at a glance"): green is fine, yellow is not quite but nothing to do, red is the owner's turn or a part that is bad, gray is unknown.
Each color has its own sign (tick, triangle, square with a cross, ring), so nobody has to tell red from green. The six marks and tiles have the color of their own number, so a red mark under a green face is right. There is no score.

The first "no" from the top gives the two words, so one cause makes one alarm:

| Question | Two words | Red, and a notification |
| --- | --- | --- |
| Has this Mac Wi-Fi? Does the brain run? | Unknown · Brain off | Brain off: red after 1 minute with a button "Start", a call after 5 |
| Is his line there? | Offline (after 20 seconds), Switched off (when the owner said so) | after 5 minutes. A restart that we announced is "One moment" |
| Did he report in the last 5 minutes? | Unknown: "Say something to him." | no |
| Fewer than three crashes in an hour? Enough battery? | Crashing (until 20 minutes after the last one) · Low battery | at once |
| Is his cloud there? Is there nothing that one can feel? | Can't talk · Struggling | no: one can only wait |
| Were all six parts good for an hour? | Works fine, or All good, and he smiles | no |
| Did three tries fail? | the two words stay, "Your call, no rush." | yellow, and a call |

- **Words, limits, times:** `monitor.py`. The page adds only what the brain can't say when it is off (`head()` in `app/monitor.html`). The test has the sentences word by word: change it together with them, and only for a reason.
- **Good, could be better, bad** come from `NUMBERS` in `health.py`. The widget adds no limits of its own, except for a line that breaks several times in one hour.
- **Look at every situation** after a change: `node tests/pictures.mjs DIR --states`, once more with `--click "#small"` for the open one, with `--night`, and with a second `--click "[data-part=memory]"`. One run at a time: they share a port. To play with them: `tests/monitor_states.py`.
- **The Mac app** is one Swift file, `app/monitor.swift`. It loads the page from this folder, so a changed page needs only a new start: `./robot monitor`. How to try it without disturbing anybody stands at its top.
- **The page says how large it is,** the app only keeps it in the corner where a hand has dragged it, and remembers the corner and whether it was open.
- **Nobody closes it by accident:** the owner did, and asked for that on December 28. It has no button for that, only for small and large, and a widget that vanished, got stretched or lost its screen comes back by itself. On purpose:
  right click on the eyes, "Close ...", and type bye. After a change `BOOP_TRY=FILE.png` plays every accident out of sight, and says which one got through.
- **Was the test wrong and not the version?** Repair the test, never during a visit, then `./robot trial wrong 1a2b3c4 --why "..."`. The window says so from then on. The number of failed tries stays: whoever drives does not let go of the brakes.
