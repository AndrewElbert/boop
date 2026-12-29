"""pulse.py - "robot pulse": what Boop's own program told about itself in the last minutes.

  pictures   a second, and how much of the time went into them. The voice and the wake word need the rest
  chip       who had the half of the chip on which he draws, in percent: the screen / whoever listens for "Hi, Stack Chan" / nobody
  worst      the longest work on one picture, in milliseconds, and on which screen. Above 100 somebody would see it
  touch      so many milliseconds until a finger had its answer on the screen: on average, and at the most. Above 100 it feels slow
  inside     free fast memory in kB, the least it ever was, and the least of the part that Wi-Fi and display can use. Below 15, 15 and 8 it gets dangerous
  spare      memory that the tasks never needed so far, in bytes: drawing, the line to the Mac, the body
  saves      room for settings. Below 30 it gets dangerous: a program that can't save a setting stops
  Wi-Fi      how well he hears the router, closer to zero is better, and on which radio channel. Another channel than before: another router of this home
"""
import json, sys, time

try:
    rows = json.load(open(sys.argv[1]))
except (OSError, ValueError):
    sys.exit("Boop has told nothing yet. Its own program does that once a minute.")
print(__doc__.partition("\n\n")[2])
print("  time  pictures  busy      chip   worst on        touch (most)  lost  inside (least, wire)  outside  spare                saves  battery  Wi-Fi (channel)  light")
for p in rows[-30:]:
    g, seconds = p.get, max(1, p.get("seconds", 60))
    page = str(g("page", "?"))                                                  # a number: from before the brain was started again
    print("%6s  %8.1f  %3d%%  %8s  %6.1f %-8s  %5s %6s  %4d  %6d %6d %6s  %7d  %-19s  %5s  %6s%%%s %15s  %5d%s" % (
        time.strftime("%H:%M", time.localtime(p["at"])), g("pictures", 0) / seconds, g("pictures", 0) * g("work", 0) / seconds / 10000, "/".join("%.0f" % (v / 10) for v in g("load", [])[:3]) or "?", g("worst", 0) / 1000, page,
        "%.0f" % (g("answer", 0) / 1000) if g("touches") else "-", "%.0f" % (g("slowest", 0) / 1000) if g("touches") else "", g("lost", 0) + g("stuck", 0),
        g("inside", 0) // 1024, g("lowest", 0) // 1024, g("dma_low", -1) // 1024 if "dma_low" in p else "?", g("outside", 0) // 1024, " ".join(map(str, g("stacks", [])[:3])), g("saves", "?"), g("battery"), " " if g("plugged") else "!", "%d%s" % (g("wifi", 0), " (%d)" % g("channel") if g("channel") else ""), g("light", 0), " dark" if g("dark") else ""))
last = rows[-1]
if some := next((p["steps"] for p in reversed(rows) if len(p.get("steps") or []) == 6), None):
    print("\nFree fast memory in kB while he started: %s" % ", ".join("%s %s" % (name, b // 1024 or "?") for name, b in zip(("at first", "display", "our screens", "Wi-Fi", "voice", "line to the Mac"), some)))
print("\nBuild %s, running for %d minutes. It started after: %s. Crashes since the power came on: %d" % (last.get("build"), last.get("up", 0) // 60, last.get("why"), last.get("crashes", 0)))
