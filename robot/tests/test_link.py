"""Tests the whole service against a pretend cloud on this Mac: talking MCP, slow tools, dropped lines, a refused address,
one copy only, a clean stop, and that the address never shows up in a log. Run: .venv/bin/python tests/test_link.py"""
import asyncio, json, logging, os, re, signal, sys, tempfile, tidy, time
from pathlib import Path
from websockets.asyncio.client import connect
from websockets.asyncio.server import serve
HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import link
import service
import synth
SECRET = "eyJhbGciOiJFUzI1NiJ9.madeUpPayloadForTheTest1234567890.madeUpSignature0987654321"
bad = 0


def check(name, ok, note=""):
    global bad
    bad += not ok
    print(("ok    " if ok else "WRONG ") + name + ((" -> " + str(note)[:300]) if not ok else ""), flush=True)


class Cloud:
    """Speaks like the robot's cloud."""
    def __init__(self, code=None):
        self.code, self.tries, self.ws, self.ready, self.n, self.waiting = code, 0, None, asyncio.Event(), 0, {}

    def gate(self, connection, request):
        self.tries += 1
        self.path = request.path
        return connection.respond(self.code, "no\n") if self.code else None

    async def handler(self, ws):
        self.ws = ws
        reader = asyncio.ensure_future(self.read(ws))
        self.hello = await self.ask("initialize", {"protocolVersion": "2024-11-05", "capabilities": {"sampling": {}, "roots": {"listChanged": False}}, "clientInfo": {"name": "pretend", "version": "0"}})
        await ws.send(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}))
        self.tools = (await self.ask("tools/list", {}))["result"]["tools"]
        self.ready.set()
        await reader

    async def read(self, ws):
        try:
            async for raw in ws:
                m = json.loads(raw)
                f = self.waiting.pop(m.get("id"), None)
                if f and not f.done():
                    f.set_result(m)
        except Exception:
            pass

    async def ask(self, method, params, seconds=25):
        self.n += 1
        self.waiting[self.n] = f = asyncio.get_running_loop().create_future()
        await self.ws.send(json.dumps({"jsonrpc": "2.0", "id": self.n, "method": method, "params": params}))
        return await asyncio.wait_for(f, seconds)

    async def tool(self, name, **args):
        return (await self.ask("tools/call", {"name": name, "arguments": args}))["result"]["content"][0]["text"]


async def start(port, folder, *more, page=False):
    address = Path(folder) / "address.txt"
    address.write_text("ws://127.0.0.1:%d/mcp/?token=%s\n" % (port, SECRET))
    env = dict(os.environ, ROBOT_SILENT="1", ROBOT_DATA=str(Path(folder) / "data"))
    return await asyncio.create_subprocess_exec(sys.executable, str(HERE / "service.py"), "--address", str(address), "--log", str(Path(folder) / "robot.log"), "--no-stage", "--no-cable", *([] if page else ["--no-remote"]), *more,
                                                env=env, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)


async def finish(p, how=signal.SIGTERM):
    begin = time.monotonic()
    if how and p.returncode is None:
        p.send_signal(how)
    out, _ = await asyncio.wait_for(p.communicate(), 12)
    return out.decode(), time.monotonic() - begin


async def talks(port):
    folder, cloud = tempfile.mkdtemp(prefix="robot-link-"), Cloud()
    async with serve(cloud.handler, "127.0.0.1", port, process_request=cloud.gate):
        kept = Path(folder) / "data/audio"                           # all sounds are there but three
        kept.mkdir(parents=True)
        for kind, names in (("ambient", synth.AMBIENT), ("effect", synth.EFFECTS), ("beat", ["110"])):
            for name in set(names) - {"brown noise", "ding", "110"}:
                (kept / ("%s%d-%s.wav" % (kind, synth.VERSION, name.replace(" ", "_")))).write_bytes(b"old")
        p = await start(port, folder, "--test-tools", "--sounds-after", "0")
        await asyncio.wait_for(cloud.ready.wait(), 15)
        check("connects and introduces itself", cloud.hello["result"]["protocolVersion"] == "2024-11-05" and "tools" in cloud.hello["result"]["capabilities"], cloud.hello)
        names = [t["name"] for t in cloud.tools]
        check("offers its %d tools with valid shapes" % len(names), {"hello", "remember", "remind", "weather", "trains", "events", "music"} <= set(names) and all(t["inputSchema"]["type"] == "object" for t in cloud.tools), names)
        check("answers a sum", "7,006,652" in await cloud.tool("calculate", question="1234 * 5678"))
        slow = asyncio.ensure_future(cloud.tool("patience_test", seconds_to_wait=4))
        await asyncio.sleep(0.1)
        begin = time.monotonic()
        pong, coin = await asyncio.gather(cloud.ask("ping", {}), cloud.tool("calculate", question="flip a coin"))
        check("a slow tool does not block ping or other tools", time.monotonic() - begin < 1 and pong["result"] == {} and "coin" in coin and not slow.done())
        check("the slow tool answers in the end", "banana 4" in await slow)
        check("unknown method gets an error", "error" in await cloud.ask("resources/list", {}))
        check("unknown tool does not break it", "no tool" in await cloud.tool("format_disk"))
        await cloud.tool("remember", fact="The test robot likes blue", about="robot")
        second = await start(port, folder)
        out, _ = await finish(second, None)
        check("a second copy refuses to start", second.returncode == 3 and "already running" in out, out)
        cloud.ready.clear()
        begin = time.monotonic()
        await cloud.ws.close()
        await asyncio.wait_for(cloud.ready.wait(), 15)
        check("comes back by itself after a dropped line (%.1f s)" % (time.monotonic() - begin), time.monotonic() - begin < 6)
        check("still remembers", "blue" in await cloud.tool("recall", about="robot"))
        for _ in range(300):                                         # it gives way to everything else, so beside other tests it needs its time
            made = {f.name: f.stat().st_size for f in kept.iterdir() if f.stat().st_size != 3}
            if len(made) >= 3 and min(made.values()) > 1000: break
            await asyncio.sleep(0.2)
        check("sounds that are missing are made before anybody wants them, and only those", len(made) == 3 and all(any(n in f for f in made) for n in ("brown_noise", "ding", "beat")) and min(made.values()) > 1000, made)
        await cloud.tool("stubborn_test", seconds_to_wait=40)
        out, took = await finish(p)
        check("stops cleanly when asked, even while a thread waits for a website (%.1f s)" % took, p.returncode == 0 and took < 6, (p.returncode, out[-300:]))
        text = out + (Path(folder) / "robot.log").read_text()
        check("the address is in no log or output", SECRET not in text and all(piece not in text for piece in SECRET.split(".")), "LEAK")
        check("no crash in the log", "Traceback" not in text, text[-600:])


async def refused(port):
    folder, cloud = tempfile.mkdtemp(prefix="robot-link-"), Cloud(401)
    async with serve(cloud.handler, "127.0.0.1", port, process_request=cloud.gate):
        p = await start(port, folder)
        out, took = await finish(p, None)
        text = out + (Path(folder) / "robot.log").read_text()
        check("stops at once on HTTP 401 (%.1f s, %d try)" % (took, cloud.tries), p.returncode == 2 and cloud.tries == 1 and "no longer valid" in text, out)
        check("401: the address is in no log", SECRET not in text and "madeUp" not in text, "LEAK")


class Doors:
    """Stand between the brain and the cloud. Behind a closed one nobody hears anything any more, and nobody hangs up: so it is after this Mac has slept."""
    def __init__(self, port):
        self.port, self.all = port, []

    async def open(self, r, w):
        r2, w2 = await asyncio.open_connection("127.0.0.1", self.port)
        door = {"open": True, "ends": (w, w2)}
        self.all.append(door)

        async def pump(a, b):
            try:
                while data := await a.read(65536):
                    if door["open"]:
                        b.write(data)
            except OSError:
                pass
            if door["open"]:
                b.close()
        await asyncio.gather(pump(r, w2), pump(r2, w))

    def shut(self):
        self.all[-1]["open"] = False

    def gone(self):
        for door in self.all:
            for w in door["ends"]:
                w.transport.abort()


async def wakes_up(port):
    """The whole program, with the real times: the line has died without a word, and Boop wakes up."""
    folder, cloud, doors = tempfile.mkdtemp(prefix="robot-link-"), Cloud(), Doors(port)
    async with serve(cloud.handler, "127.0.0.1", port, process_request=cloud.gate, ping_interval=None), await asyncio.start_server(doors.open, "127.0.0.1", port + 1):
        os.environ["ROBOT_PORT"] = str(port + 2)
        p = await start(port + 1, folder, page=True)
        await asyncio.wait_for(cloud.ready.wait(), 15)
        async with connect("ws://127.0.0.1:%d/live" % (port + 2)) as boop:
            await boop.send(json.dumps({"key": (Path(folder) / "data/robot.key").read_text().strip(), "role": "robot"}))
            await boop.recv()
            doors.shut()
            cloud.ready.clear()
            begin = time.monotonic()
            await boop.send(json.dumps({"do": "felt", "kind": "woke", "text": ""}))
            await asyncio.wait_for(cloud.ready.wait(), 60)
            took = time.monotonic() - begin
        check("the line is dead, and Boop wakes up: the cloud has our tools again after %.1f s" % took, 2.5 < took < 6)
        await finish(p)
        doors.gone()


async def way_back(port):
    """How soon is the line back? Here the times are shorter than in life: a good line lives for 1 second, and an answer may take 0.4."""
    folder, cloud, doors, stop = tempfile.mkdtemp(prefix="robot-link-"), Cloud(), Doors(port), asyncio.Event()
    link.GOOD, link.ANSWER, link.LOOK, clocks = 1, 0.4, 0.3, link.time
    (Path(folder) / "address.txt").write_text("ws://127.0.0.1:%d/mcp/?token=%s\n" % (port + 1, SECRET))

    class Tools:
        tools, calls = {"weather": 1}, 0
        def listing(self): return []
        async def call(self, name, given):
            await asyncio.sleep(0.3)
            return "It is sunny."
    line = link.Link(Path(folder) / "address.txt", Tools())

    async def back(what, seconds=9):
        """Do it. How long until the cloud has our tool list again?"""
        cloud.ready.clear()
        begin = time.monotonic()
        what()
        try:
            await asyncio.wait_for(cloud.ready.wait(), seconds)
        except asyncio.TimeoutError:
            return 99
        return time.monotonic() - begin
    tear = lambda: cloud.ws.transport.abort()
    async with serve(cloud.handler, "127.0.0.1", port, process_request=cloud.gate, ping_interval=None), await asyncio.start_server(doors.open, "127.0.0.1", port + 1):
        job = asyncio.ensure_future(line.run(stop))
        await asyncio.wait_for(cloud.ready.wait(), 15)
        await asyncio.sleep(1.2)
        took = await back(tear)
        check("a good line that falls is back at once", took < 0.7, took)
        cloud.code, tries, begin = 503, cloud.tries, time.monotonic()        # the cloud is ill: call again, but don't hammer
        tear()
        while (cloud.tries < tries + 2 or line.state != "waiting") and time.monotonic() < begin + 9:
            await asyncio.sleep(0.02)
        took = time.monotonic() - begin                              # the next pause is one of 3 seconds or more
        check("a cloud that is ill is not hammered: a second, then two, then four", 2.3 < took < 9 and cloud.tries == tries + 2, (took, cloud.tries - tries))
        cloud.code = None
        took = await back(lambda: line.felt("woke"))
        check("when Boop wakes up, we don't wait for the next try", took < 0.7, took)

        line.checked, asked, ping = -1e9, [], line.ws.ping
        line.ws.ping = lambda: asked.append(1) or ping()
        for _ in range(5):
            line.felt("woke"), line.felt("state", "connecting"), line.felt("state", "listening")
        first, own = line.checking, line.ws
        await first
        line.checked = -1e9
        line.felt("state", "speaking"), line.felt("heard", "connecting")
        check("a line that is fine stays, and we ask only when Boop wakes up, once in ten seconds", line.ws is own and line.state == "on" and line.checking is first and own.latency > 0 and asked == [1], (line.state, asked))
        took = await back(lambda: (doors.shut(), line.felt("state", "connecting")))
        check("a line that has died without a word: when Boop wakes up we notice, and call again", 0.3 < took < 1.5, took)

        ahead = [0]
        link.time = type("Clocks", (), {"time": staticmethod(lambda: time.time() + ahead[0]), "monotonic": staticmethod(time.monotonic)})
        await asyncio.sleep(0.4)
        took = await back(lambda: (doors.shut(), ahead.__setitem__(0, 3600)))
        check("this Mac has slept for an hour: the line is looked at, and is back soon", took < 2, took)
        link.time = clocks

        class Busy:
            """The answer comes after 0.1 seconds, but this Mac looks only after 0.6."""
            transport = type("T", (), {"abort": lambda self: gone.append(1)})()
            async def ping(self):
                f = asyncio.get_running_loop().create_future()
                asyncio.get_running_loop().call_later(0.1, f.set_result, 0.1)
                asyncio.get_running_loop().call_soon(time.sleep, 0.6)
                return f
        gone, own = [], line.ws
        line.ws = Busy()
        await line.check()
        line.ws = own
        check("a busy Mac does not take its own delay for a dead line", not gone and line.state == "on")
        told, note = [], logging.Handler()
        note.emit = lambda r: told.append(r.getMessage())
        link.log.addHandler(note), link.log.setLevel(logging.INFO)
        await cloud.tool("weather")                                  # nobody has asked for it
        line.felt("heard", "a secret question"), line.felt("state", "speaking")
        await asyncio.sleep(0.2)
        await asyncio.gather(cloud.tool("weather"), cloud.tool("a secret tool"))
        await asyncio.sleep(0.2)
        line.felt("said", "a secret answer"), line.felt("said", "and more of it"), line.felt("state", "listening")
        line.felt("heard", "good night"), line.felt("state", "speaking"), line.felt("state", "idle"), line.felt("said", "hello again")
        link.log.removeHandler(note)
        check("the log says how long somebody has waited, and for whom, but never what they said", len(told) == 1 and re.fullmatch(r"he speaks (0\.[6-9]|1\.\d) s after the question: cloud 0\.[2-4], weather 0\.[3-6], cloud 0\.0, \? 0\.0, cloud 0\.[2-4]", told[0]), told)

        stop.set()
        await asyncio.wait_for(job, 5)
        check("and it stops at once", line.state == "off")
        doors.gone()


def patterns():
    """Python forgets search patterns when there are too many, and builds them again. A varied day of the brain needs 742."""
    for n in range(900):
        re.search("a pattern %d" % n, "")
    built, real = [], re._compiler.compile
    re._compiler.compile = lambda *a: built.append(a) or real(*a)
    re.search("a pattern 0", "")
    re._compiler.compile = real
    check("no search pattern is built twice", service and not built, built)


async def maker():
    """The program that makes the missing sounds ends with the brain."""
    folder, stop, home = Path(tempfile.mkdtemp(prefix="robot-link-")), asyncio.Event(), service.HERE
    (folder / "synth.py").write_text("import os, pathlib, time\npathlib.Path(__file__).with_name('pid').write_text(str(os.getpid()))\ntime.sleep(30)")
    service.HERE = folder
    job = asyncio.ensure_future(service.sounds(stop, 0))
    while not (folder / "pid").exists() or not (folder / "pid").read_text():
        await asyncio.sleep(0.02)
    service.HERE = home
    stop.set()
    begin = time.monotonic()
    await job
    try:
        os.kill(int((folder / "pid").read_text()), 0)
        alive = True
    except ProcessLookupError:
        alive = False
    check("the program that makes the sounds ends with the brain", not alive and time.monotonic() - begin < 3, alive)


async def main():
    patterns()
    await maker()
    await asyncio.gather(talks(8961), refused(8962), wakes_up(8965))
    await way_back(8963)
    print("ALL GOOD" if not bad else "%d WRONG" % bad)

asyncio.run(main())
sys.exit(1 if bad else 0)
