"""pulse.py - "robot pulse": what Boop's own program told about itself in the last minutes.

  pictures   a second, and how much of the time went into them. The voice and the wake word need the rest
  chip       who had his chip, in percent: the screen / whoever listens for "Hi, Stack Chan" (since December 30, 2026 on the other half) / nobody / his body (head, lights, sensors)
  worst      the longest work on one picture, in milliseconds, and on which screen. Above 100 somebody would see it
  of that    how much was his own work, and who else had the chip for the longest time meanwhile. Much of his own: the drawing is slow. Little: somebody gets in its way
  touch      so many milliseconds until a finger had its answer on the screen: on average, and at the most. Above 100 it feels slow
  inside     free fast memory in kB, the least it ever was, and the least of the part that Wi-Fi and display can use. Below 15, 15 and 8 it gets dangerous
  spare      memory that the tasks never needed so far, in bytes: drawing, the line to the Mac, the body
  saves      room for settings. Below 30 it gets dangerous: a program that can't save a setting stops
  Wi-Fi      how well he hears the router, closer to zero is better, and on which radio channel. Another channel than before: another router of this home

Below that his voice, one line for every minute in which he talked:
  holes      so often it broke off in the middle of a sentence, and the longest hole in milliseconds. This is what "choppy" means. The other numbers say why:
  lost       pieces of sound (0.06 seconds each) that never came. Over the way "udp" that happens, over "websocket" it can't
  late       the latest piece came so many milliseconds late. He learns from that how much he has to have in hand before he begins (first waited)
  bridged    so often he went on with the sound from before because a piece was not there, and pauses that he made longer to lay in a stock
  answer     seconds from your last word to his first one, and how many of them since the cloud had understood you. The rest: the cloud waits whether you go on
  line       so many milliseconds until his line to the cloud was open, after his name
  went on    so often somebody only took a breath, and went on although he believed already that they had finished (0.6 seconds without a word, or what "patience" says)

And the other half of the chip, where his ears and the Wi-Fi work, one line for every minute in which it got tight:
  free       so many percent of the tightest half second nobody needed. When it stays at 0 for ten seconds, the chip's watchdog starts him anew
  who        who had that half second, in percent. The microphone's part includes taking his own voice out of what it hears, the heaviest work of all
  rested     so often he left that work out for a minute, because nobody else had got a turn. For that long he does not notice his name while he speaks

And his eyes, while they are open, one line for every minute (how often he looked stands nowhere: it would tell when somebody was here):
  failed     looks without a picture, or without an answer from this Mac
  picture    the longest time from his wish until the picture was there, in milliseconds. 100 is normal
  torn       strips of a picture that he read too late: the camera was writing over them already. More than a few: give it more room (CAM_CTRL_DVP_DMA_BUFFER_SIZE in settings.defaults)
  strip      the longest time that he needed for one of them, in microseconds. After about 1000 the next one is there
"""
import json, sys, time

try:
    rows = json.load(open(sys.argv[1]))
except (OSError, ValueError):
    sys.exit("Boop has told nothing yet. Its own program does that once a minute.")
about, voice, other, sees = __doc__.partition("\n\n")[2].split("\n\n")
WHO = ("microphone", "main", "Wi-Fi", "net", "clock", "line to the Mac", "listener")                         # NAMES in boop/firmware/robot/breath.cc, without "nobody"
print(about)
print("  time  pictures  busy         chip   worst on        of that               touch (most)  lost  inside (least, wire)  outside  spare                saves  battery  Wi-Fi (channel)  light")
def share(p):                                                                   # programs from before December 29 don't tell
    if "own" not in p:
        return ""
    who = {"audio_afe": "listener", "stackchan": "body", "opus_codec": "voice", "audio_output": "speaker", "audio_input": "mic"}.get(p.get("thief"), p.get("thief"))
    return "own %.0f" % (p["own"] / 1000) + (", %s %.0f" % (who, p.get("took", 0) / 1000) if who else "")


for p in rows[-30:]:
    g, seconds = p.get, max(1, p.get("seconds", 60))
    page = str(g("page", "?"))                                                  # a number: from before the brain was started again
    print("%6s  %8.1f  %3d%%  %11s  %6.1f %-8s  %-20s  %5s %6s  %4d  %6d %6d %6s  %7d  %-19s  %5s  %6s%%%s %15s  %5d%s" % (
        time.strftime("%H:%M", time.localtime(p["at"])), g("pictures", 0) / seconds, g("pictures", 0) * g("work", 0) / seconds / 10000, "/".join("%.0f" % (v / 10) for v in g("load", [])[:3] + g("load", [])[5:6]) or "?", g("worst", 0) / 1000, page, share(p),
        "%.0f" % (g("answer", 0) / 1000) if g("touches") else "-", "%.0f" % (g("slowest", 0) / 1000) if g("touches") else "", g("lost", 0) + g("stuck", 0),
        g("inside", 0) // 1024, g("lowest", 0) // 1024, g("dma_low", -1) // 1024 if "dma_low" in p else "?", g("outside", 0) // 1024, " ".join(map(str, g("stacks", [])[:3])), g("saves", "?"), g("battery"), " " if g("plugged") else "!", "%d%s" % (g("wifi", 0), " (%d)" % g("channel") if g("channel") else ""), g("light", 0), " dark" if g("dark") else ""))
if some := [p for p in rows if p.get("talk")]:
    print("\n%s\n\n  time  way        answers  spoke  holes (longest)  lost  late  first waited  bridged  answer (cloud)  line  went on" % voice.strip())
    for p in some:
        t = p["talk"]
        print("%6s  %-9s  %7d  %3d s  %5d %9s  %4d  %4d  %12d  %7s  %6s %7s  %4s  %7d" % (time.strftime("%H:%M", time.localtime(p["at"])), t["way"], t["answers"], t["spoke"] // 1000, t["holes"], "(%d)" % t["longest"] if t["holes"] else "", t["missing"], t["late"], t["held"],
              "%d+%d" % (t["hidden"], t["stretched"]), "%.1f" % (t["felt"] / 1000) if t["felt"] > 0 else "-", "(%.1f)" % (t["thought"] / 1000) if t["thought"] > 0 else "", t["opening"] if t["opening"] > 0 else "-", t.get("paused", 0)))
if some := [p for p in rows if len(p.get("tight") or []) == len(WHO) + 1 and (p["tight"][0] < 20 or p.get("tired"))]:
    print("\n%s\n\n  time  free  rested  who" % other.strip())
    for p in some:
        print("%6s  %3d%%  %6d  %s" % (time.strftime("%H:%M", time.localtime(p["at"])), p["tight"][0], p.get("tired", 0), ", ".join("%s %d" % (name, v) for v, name in sorted(zip(p["tight"][1:], WHO), reverse=True) if v)))
last = rows[-1]
if some := next((p["steps"] for p in reversed(rows) if len(p.get("steps") or []) == 6), None):
    print("\nFree fast memory in kB while he started: %s" % ", ".join("%s %s" % (name, b // 1024 or "?") for name, b in zip(("at first", "display", "our screens", "Wi-Fi", "voice", "line to the Mac"), some)))
print("\nBuild %s, running for %d minutes. It started after: %s. Crashes since the power came on: %d" % (last.get("build"), last.get("up", 0) // 60, last.get("why"), last.get("crashes", 0)))
if some := [p for p in rows if "torn" in p]:
    print("\n%s\n\n  time  failed  picture  torn  strip" % sees.strip())
    for p in some:
        print("%6s  %6d  %7d  %4d  %5d" % (time.strftime("%H:%M", time.localtime(p["at"])), p["blind"], p["glance"], p["torn"], p["strip"]))
