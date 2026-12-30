"""Tests what is read from the robot's cable, with made-up log lines. No robot needed. Run: .venv/bin/python tests/test_nerve.py"""
import asyncio, json, logging, os, pty, sys, tempfile, tidy, time
from pathlib import Path
os.environ["ROBOT_SILENT"] = "1"; os.environ["ROBOT_DATA"] = tempfile.mkdtemp(prefix="robot-test-")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import nerve, room, store
bad = 0


def check(name, ok, note=""):
    global bad
    bad += not ok
    print(("ok    " if ok else "WRONG ") + name + ((" -> " + str(note)[:300]) if not ok else ""))


LOG = """\x1b[0;32mI (2326688) Application: Wake word detected: Hi,Stack Chan (state: 3)\x1b[0m
I (2326688) StateMachine: State: idle -> connecting
I (2326700) Application: Wake word detected: Hi,Stack Chan
I (2361788) Application: >> Hi, Stack Chan.
I (1) wifi:connected with SomeHomeName, aid = 2, channel 10, 40D, bssid = 00:11:22:33:44:55
I (2) wifi:security: WPA2-PSK, phy: bgn, rssi: -75, cipher
I (3) StateMachine: State: connecting -> listening
[1798398152360] [info] [Network] SNTP time synchronizedI (2361788) StateMachine: State: listening -> speaking
I (4) Application: << % calculate...
I (5) Application: << The answer is 42.
E (6) EspUdp: Send failed: ret=-1, errno=12
I (7) Websocket: token=verysecretthing
"""


async def cable():
    """A real (pretend) cable: plug in, read, unplug, plug in again."""
    ports = [pty.openpty(), pty.openpty()]
    names, now = [os.ttyname(s) for _, s in ports], [0]
    async def find():
        return names[now[0]] if now[0] < 2 else ""
    nerve.find_port = find
    m, stop = nerve.Nerve(), asyncio.Event()
    r = room.Room(store.Store(), m)
    r.now = {"since": 0}
    task = asyncio.ensure_future(m.run(stop))
    check("the cable is found", await m.until(lambda: m.attached, 3))
    os.write(ports[0][0], b"I (3) StateMachine: State: idle -> liste"); await asyncio.sleep(0.05); os.write(ports[0][0], b"ning\r\n")
    check("half lines are joined", await m.until(lambda: m.state == "listening", 2), m.state)
    check("the rain whispers while the robot listens", r.level_now() < 0.15 * r.level + 0.001, r.level_now())
    os.write(ports[0][0], b"I (3) StateMachine: State: listening -> idle\r\n"); await m.until(lambda: m.state == "idle", 2)
    check("one line can go the other way", m.write("boop home beep 8095 abc 10.0.0.2") and os.read(ports[0][0], 200) == b"boop home beep 8095 abc 10.0.0.2\n")
    check("and is loud again when it sleeps", r.level_now() == r.level)
    now[0] = 1; os.close(ports[0][0]); os.close(ports[0][1])
    check("unplugging is noticed", await m.until(lambda: not m.attached, 3))
    check("and it comes back", await m.until(lambda: m.attached, 7))
    stop.set(); await asyncio.wait_for(task, 3)


WATCHDOG = """E (132955) task_wdt: Task watchdog got triggered. The following tasks/users did not reset the watchdog in time:
E (132955) task_wdt:  - IDLE0 (CPU 0)
E (132955) task_wdt: Tasks currently running:
E (132955) task_wdt: CPU 0: audio_input
E (132955) task_wdt: CPU 1: taskLVGL
task_wdt: the first half of the chip looked 9800 ms ago. Percent of the half second before that: nobody 0, audio_input 99, main 0, wifi 1, tiT 0, esp_timer 0, line 0, sounds 0
I (132955) Websocket: token=verysecretthing
Rebooting..."""


async def main():
    n, seen = nerve.Nerve(), []
    n.listeners.append(lambda k, t: seen.append((k, t)))
    for line in WATCHDOG.splitlines():
        n.line(line)
    told = [t for k, t in seen if k == "trouble"]
    check("the watchdog's last words are kept, with the names: who waited in vain, and who had the chip", len(told) == 7 and any("IDLE0" in t for t in told) and any("CPU 0: audio_input" in t for t in told) and any("audio_input 99" in t for t in told), told)
    check("  and nothing else of that moment", not any("secret" in t for _, t in seen), seen)
    n, seen = nerve.Nerve(), []
    n.listeners.append(lambda k, t: seen.append((k, t)))
    for line in LOG.splitlines():
        n.line(line)
    check("states, words and tools are understood", seen == [("woke", ""), ("state", "connecting"), ("heard", "Hi, Stack Chan."), ("state", "listening"), ("state", "speaking"), ("tool", "calculate"), ("said", "The answer is 42.")], seen)
    check("Wi-Fi names and tokens are never passed on or kept", not any(w in repr((seen, list(n.talk), vars(n))) for w in ("SomeHomeName", "verysecret", "00:11")))
    check("weak Wi-Fi is noticed", n.lost == 1 and n.signal == -75)
    told, keep = [], logging.Handler(); keep.emit = lambda r: told.append(r.getMessage()); nerve.log.addHandler(keep); nerve.log.setLevel(logging.INFO)
    for signal, channel in ((-42, 10), (-78, 6)): n.line("I (3) WifiStation: Found AP: SomeHomeName, BSSID: 00:11:22:33:44:55, RSSI: %d, Channel: %d, Authmode: 3" % (signal, channel))
    n.line("I (4) WifiStation: Got IP: 10.0.0.77"); n.line("I (5) WifiStation: Got IP: 10.0.0.77"); nerve.log.removeHandler(keep)
    check("which routers of the home he hears: only the numbers, and once", told == ["Boop heard 2 routers of this home, the strongest first: -42 on channel 10, -78 on channel 6"], told)
    n.line("[17] [info] [AI.AGENT] on close"); n.line("[18] [info] [Launcher] on open"); n.line("[19] [info] [DANCE] on open")
    check("open app is known", n.app == "DANCE" and n.state == "unknown", (n.app, n.state))
    # the memory line comes in every app: on the home screen the robot is NOT ready to talk
    for before, memory, want in (("", 110723, ("LAUNCHER", "unknown")), ("", 60000, ("AI.AGENT", "idle")), ("LAUNCHER", 114615, ("LAUNCHER", "unknown")), ("DANCE", 60000, ("DANCE", "unknown"))):
        h = nerve.Nerve(); h.app = before; h.line("I (640775) SystemInfo: free sram: %d minimal sram: 45540" % memory)
        check("memory line, %s before, %d free" % (before or "nothing known", memory), (h.app, h.state) == want and h.free == memory, (h.app, h.state))
    h = nerve.Nerve(); h.line("[17] [info] [Launcher] on open"); h.line("I (9) SystemInfo: free sram: 110723 minimal sram: 45540"); h.line("[18] [info] [AI.AGENT] on open")
    check("tapping AI.AGENT makes it ready", (h.app, h.state) == ("AI.AGENT", "idle"))
    h = nerve.Nerve(); h.attached, h.app = True, "LAUNCHER"; home = room.Room(store.Store(), h)
    check("on the home screen it is not called for nothing", await asyncio.wait_for(home.call_robot("hello"), 1) is False and "home screen" in home.excuse(), home.excuse())
    h.app = "AI.AGENT"; check("asleep is another excuse", "asleep" in home.excuse())
    # Boop's own program: it asks where this Mac lives, and over the Wi-Fi it tells what the cable would tell
    n, seen = nerve.Nerve(), []; n.listeners.append(lambda k, t: seen.append((k, t)))
    before = n.way(); n.line("I (4711) boop: looking for a home"); check("it asks for the way home", seen == [("homeless", "")] and n.own, seen)
    check("and the way to DANCE is another one", "swipe up" in before and "battery" in n.way(), (before, n.way()))
    n.line("ESP-ROM:esp32s3-20210327"); check("it starts again: nobody knows yet with which program", not n.own and n.way() == before, n.way()); n.own = True
    n.line("I (4712) Application: >> boop: looking for a home"); check("nobody can ask that out loud", seen[1:] == [("heard", "boop: looking for a home")], seen)
    n.line("I (4713) SystemInfo: free sram: 130000 minimal sram: 90000"); check("it has more free memory, and is still ready to talk", (n.app, n.state) == ("AI.AGENT", "idle"), (n.app, n.state))
    check("without a cable nothing can be written", n.write("boop home x") is False)
    n, seen = nerve.Nerve(), []; n.listeners.append(lambda k, t: seen.append((k, t)))
    n.far("state", "listening"); check("nobody on the line, so nothing is believed", not seen and not n.attached)
    n.wifi = True; n._touch(); n.far("state", "listening"); n.far("heard", "what time is it"); n.far("woke")
    check("over the Wi-Fi it is felt in the same way", n.attached and n.awake and n.app == "AI.AGENT" and n.heard_like("What time is it?", 0) and n.woke > 0 and seen == [("cable", "on"), ("state", "listening"), ("heard", "what time is it"), ("woke", "")], seen)
    n.fd = 99; n.far("said", "twice"); check("with a cable nothing comes twice", seen[-1] == ("woke", "")); n.fd = None
    n.wifi = False; n._touch(); check("and when it hangs up, nobody knows", not n.attached and n.state == "unknown" and seen[-1] == ("cable", "off"), seen[-1])
    # the Mac talks to the robot: a pretend robot that wakes up, says hello and listens
    async def call(**how):
        n = nerve.Nerve(); n.attached, n.app, n.state = True, "AI.AGENT", how.get("state", "idle"); r = room.Room(store.Store(), n); said = []
        def later(seconds, *lines):
            def go():
                for l in lines: n.line(l)
            asyncio.get_running_loop().call_later(seconds, go)
        async def say(text, style="beep", volume=1.0):
            said.append(text); await asyncio.sleep(0.05)
            if "Stack Chan" in text:
                if not how.get("deaf"): later(0.05, "Wake word detected: x", "State: idle -> connecting"); later(0.2, "State: connecting -> speaking", "Application: << Yep?"); later(0.4, "State: speaking -> listening")
            elif how.get("hanging_up"):
                how["hanging_up"] = False; later(0.1, "State: listening -> speaking", "Application: << Bye for now"); later(0.4, "State: speaking -> idle")
            else: later(0.1, "Application: >> Tell us about a moon."); later(0.2, "State: listening -> speaking")
        r.say = say; n.since -= how.get("quiet", 100)
        if how.get("talking"): n.talk.append((time.time(), "said", "hello")); n.since = time.monotonic()
        begin = time.time(); result = await r.call_robot("Tell us about the moon"); return result, said, time.time() - begin
    # every one of them waits for real seconds, so they do it side by side
    asleep, leaving, deaf, talking, _ = await asyncio.gather(call(), call(state="listening", hanging_up=True), call(deaf=True), call(state="listening", talking=True), cable())
    result, said, took = asleep; check("an asleep robot is woken and asked", result is True and said == ["Hi, Stack Chan!", "Tell us about the moon"], (result, said))
    result, said, took = leaving; check("asked again when the cloud was hanging up", result is True and said == ["Tell us about the moon", "Hi, Stack Chan!", "Tell us about the moon"], (result, said))
    result, said, took = deaf; check("a deaf robot is given up on", result is False and said == ["Hi, Stack Chan!"] * 4 and took < 15, (result, said, took))
    result, said, took = talking; check("a running talk is not interrupted", result is True and took > 11, (result, said, took))
    # the cloud never ended its turn: the robot is stuck and gets called by its name
    n = nerve.Nerve(); n.attached, n.app = True, "AI.AGENT"; r = room.Room(store.Store(), n); said = []
    async def say(text, style="beep", volume=1.0):
        said.append(text)
        if len(said) == 2: n.line("Wake word detected: x"); n.line("State: speaking -> listening")
    r.say = say; n.line("State: listening -> speaking"); n.line("Application: << % music...")
    check("a talking robot is not stuck", not n.stuck()); n.moved -= 31; check("a robot without new words is stuck", n.stuck())
    halt = asyncio.Event(); job = asyncio.ensure_future(r.rescue(halt, 0.05)); await asyncio.sleep(0.2); once = len(said)
    n.moved -= 11; await asyncio.sleep(0.3); halt.set(); await job
    check("its name is called until it listens again", once == 1 and said == ["Hi, Stack Chan!"] * 2 and not n.stuck(), (once, said))
    n.line("Application: << One long story."); n.moved -= 31; n.app = "DANCE"; check("never on stage", not n.stuck())

    # the live feed
    f, stop = nerve.Feed(Path(os.environ["ROBOT_DATA"]) / "live.sock"), asyncio.Event()
    task = asyncio.ensure_future(f.run(stop)); await asyncio.sleep(0.1)
    reader, writer = await asyncio.open_unix_connection(str(f.path)); await asyncio.sleep(0.05)
    f.send("said", "hello"); line = await asyncio.wait_for(reader.readline(), 2)
    check("the live feed works and is private", b"hello" in line and oct(os.stat(f.path).st_mode)[-3:] == "600", line)
    n.deep = f.cable; n.line("I (900) AudioService: Codec output on"); f.send("said", "again"); line = await asyncio.wait_for(reader.readline(), 2)
    check("  nobody gets the lines of his program who has not asked for them", b"again" in line, line)
    writer.write(b"cable\n"); await asyncio.sleep(0.05); got = []
    for raw in ("\x1b[0;32mI (901) AudioService: Codec output on\x1b[0m", "I (902) wifi:connected with MyHomeNet, aid = 3", "I (903) WifiStation: Found AP: MyHomeNet, BSSID: 11:22:33:44:55:66, RSSI: -41, Channel: 10", "I (904) Application: >> my secret plan",
                "I (905) esp_netif_handlers: sta ip: 10.20.30.40", "I (906) WS: Connecting to wss://some.where/v1/ at 10.20.30.40 with key " + "aB3" * 9, "I (907) Application: << Robin is here", 'W (908) MCP: {"name":"weather","place":"My Town"}',
                "I (909) StateMachine: State: listening -> speaking", "I (910) SsidManager: MyHomeNet", "W (911) AFE: Ringbuffer of AFE(FEED) is full, Please use fetch() to read data"):
        n.line(raw)
    f.send("said", "end")
    while (m := json.loads(await asyncio.wait_for(reader.readline(), 2)))["text"] != "end": got += [m["text"]] if m["kind"] == "cable" else []
    check("  who asks gets them, without names, addresses, keys and words", got == ["I (901) AudioService: Codec output on", "I (904) Application: >> (14 letters)", "I (906) WS: Connecting to (address) at (address) with key (key)", "I (907) Application: << (13 letters)",
          "W (908) MCP: {(text):(text),(text):(text)}", "I (909) StateMachine: State: listening -> speaking", "W (911) AFE: Ringbuffer of AFE(FEED) is full, Please use fetch() to read data"], got)
    stop.set(); await asyncio.wait_for(task, 3)
    print("ALL GOOD" if not bad else "%d WRONG" % bad)
asyncio.run(main())
sys.exit(1 if bad else 0)
