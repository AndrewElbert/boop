"""Tests the whole service against a pretend cloud on this Mac: talking MCP, slow tools, dropped lines, a refused address,
one copy only, a clean stop, and that the address never shows up in a log. Run: .venv/bin/python tests/test_link.py"""
import asyncio, json, os, signal, sys, tempfile, time
from pathlib import Path
from websockets.asyncio.server import serve
HERE = Path(__file__).resolve().parent.parent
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


async def start(port, folder, *more):
    address = Path(folder) / "address.txt"
    address.write_text("ws://127.0.0.1:%d/mcp/?token=%s\n" % (port, SECRET))
    env = dict(os.environ, ROBOT_SILENT="1", ROBOT_DATA=str(Path(folder) / "data"))
    return await asyncio.create_subprocess_exec(sys.executable, str(HERE / "service.py"), "--address", str(address), "--log", str(Path(folder) / "robot.log"), "--no-stage", "--no-remote", "--no-cable", *more,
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
        p = await start(port, folder, "--test-tools")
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


async def main():
    await asyncio.gather(talks(8961), refused(8962))
    print("ALL GOOD" if not bad else "%d WRONG" % bad)

asyncio.run(main())
sys.exit(1 if bad else 0)
