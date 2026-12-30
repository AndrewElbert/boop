"""talk.py - the Mac talks to the real robot out loud, and shows what the robot heard, which tools it used and what it said.
The robot must be in AI AGENT, plugged into this Mac by USB, and service.py must be running. This makes sound!
  .venv/bin/python tests/talk.py "What's the weather in Boston?" "Flip a coin"        (wakes it first; --no-wake if it is already listening)"""
import argparse, asyncio, json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import audio
p = argparse.ArgumentParser()
p.add_argument("--no-wake", action="store_true"); p.add_argument("--style", default="call"); p.add_argument("--wait", type=float, default=25, help="longest wait for an answer")
p.add_argument("--volume", type=float, default=1.0); p.add_argument("--watch", type=float, default=0, help="keep looking for this many seconds at the end"); p.add_argument("--bye", action="store_true", help="say goodbye at the end"); p.add_argument("phrases", nargs="*")
a = p.parse_args()
t0, state, changed = time.time(), {"now": None, "wake": False, "said": 0}, asyncio.Event()


def show(kind, text):
    print("%6.1f %-6s %s" % (time.time() - t0, kind, text[:260]), flush=True)


def event(kind, text):
    if kind == "state":
        state["now"] = text
        if text == "idle": show("robot", "(asleep)")
    elif kind == "woke": state["wake"] = True; show("robot", "(woke up)")
    elif kind == "heard": show("heard", text)
    elif kind == "said": state["said"] = time.time(); show("SAYS", text)
    elif kind == "power": show("POWER", text)
    changed.set()


async def follow():
    """The running service passes on everything it feels through the cable, and every tool call."""
    reader, _ = await asyncio.open_unix_connection(str(Path(__file__).resolve().parent.parent / "data" / "live.sock"))
    async for raw in reader:
        m = json.loads(raw); event(m["kind"], m["text"])


async def until(test, seconds):
    end = time.time() + seconds
    while time.time() < end:
        if test(): return True
        changed.clear()
        try: await asyncio.wait_for(changed.wait(), min(0.2, max(0.01, end - time.time())))
        except asyncio.TimeoutError: pass
    return False


async def main():
    lost = json.loads((Path(__file__).resolve().parent.parent / "data" / "status.json").read_text()).get("lost", 0)
    side = asyncio.ensure_future(follow()); await asyncio.sleep(0.3)
    if side.done(): side.result()
    if not a.no_wake:
        for n in range(3):
            show("mac", "Hi, Stack Chan!"); await audio.speak("Hi, Stack Chan!", "call", a.volume)
            if await until(lambda: state["wake"] or state["now"] in ("listening", "speaking", "connecting"), 2.5): break
        await until(lambda: state["now"] == "speaking", 6); await until(lambda: state["now"] == "listening", 14)
    waits, words = [], []                                           # until the cloud has the question, and what people feel: until his first words
    for text in a.phrases + (["Goodbye!"] if a.bye else []):
        await asyncio.sleep(0.4); show("mac", text); await audio.speak(text, a.style, a.volume); quiet = time.time()
        spoke = await until(lambda: state["now"] == "speaking", a.wait)
        if spoke:
            waits.append(time.time() - quiet)
            if await until(lambda: state["said"] > quiet, a.wait): words.append(state["said"] - quiet)
            show("wait", "%.1f s until the cloud had it, %s until his first words" % (waits[-1], "%.1f s" % words[-1] if state["said"] > quiet else "nothing came"))
            await until(lambda: state["now"] in ("listening", "idle"), a.wait)
        else: show("mac", "(no answer in %d seconds; state: %s)" % (a.wait, state["now"]))
        if state["now"] == "idle": break
    if a.watch: show("mac", "(only watching now)"); await asyncio.sleep(a.watch)
    side.cancel()
    await audio.Speaker.close()
    for what, row in (("the cloud had it", waits), ("his first words", words)):
        if row: show("note", "from the end of a question until %s: %.1f s in the middle, %.1f to %.1f, %d answers" % (what, sorted(row)[len(row) // 2], min(row), max(row), len(row)))
    show("note", "./robot pulse shows his own numbers a minute later")
    info = json.loads((Path(__file__).resolve().parent.parent / "data" / "status.json").read_text())
    if info.get("lost", 0) > lost: show("note", "%d sound packets were lost: weak Wi-Fi at the robot (signal %s)" % (info["lost"] - lost, info.get("signal")))
asyncio.run(main())
