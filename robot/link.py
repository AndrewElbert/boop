"""link.py - the line between the robot's cloud and this Mac.

This Mac calls out to the robot's access point (a wss:// address) and answers the tool calls that come back, in the MCP
format (JSON messages). Nothing can call in. The address works like a password: it is read from a file that only this user
can open, and hide() takes it out of every message before it is logged or shown.
"""
import asyncio
import json
import logging
import random
import re
import time
from pathlib import Path

from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed, InvalidStatus

log = logging.getLogger("link")
logging.getLogger("websockets").setLevel(logging.ERROR)          # its debug lines would show the address
VERSIONS = ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25")
REFUSED = (401, 403)
GOOD = 60                                                        # seconds: a line that lived so long was a good one, so we call again at once
LOOK = 5                                                         # so often we look if this Mac has slept
ANSWER = 3                                                       # so long the other end may take to say that it is there


class Refused(Exception):
    """The cloud does not accept the address any more. Trying again would be pointless."""


def read_address(path):
    text = Path(path).read_text("utf-8").strip()
    if not re.fullmatch(r"wss?://\S+", text):
        raise ValueError("the address file does not hold a wss:// address")
    return text


def make_hider(address):
    """A function that removes the address and its secret part from any text."""
    token = (re.search(r"[?&]token=([^&\s]+)", address) or [None, ""])[1]
    parts = [p for p in (address, address.split("://", 1)[-1], token, *token.split(".")) if len(p) > 7]

    def hide(text):
        text = str(text)
        for p in sorted(parts, key=len, reverse=True):
            text = text.replace(p, "<address hidden>")
        return re.sub(r"token=[^&\s'\")]+", "token=<hidden>", text)
    return hide


class Turn:
    """How long does somebody wait for Boop, and for whom? One line in the log for each answer: from the moment when the cloud has understood them until his first words. Only times and the names of tools."""
    def __init__(self):
        self.begin, self.last, self.parts = 0.0, 0.0, []

    def _add(self, who, until):
        self.parts.append("%s %.1f" % (who, until - self.last))
        self.last = until

    def felt(self, kind, text):
        now = time.monotonic()
        if kind == "heard":
            self.begin, self.last, self.parts = now, now, []
        elif kind == "said" and self.begin:                      # not when he is "speaking": the cloud says that at once, seconds before the first word
            self._add("cloud", now)
            log.info("he speaks %.1f s after the question: %s", now - self.begin, ", ".join(self.parts))
            self.begin = 0.0
        elif kind == "state" and text == "idle":
            self.begin = 0.0                                     # nobody got an answer

    def tool(self, name, came):
        """This tool was wanted at that moment, and has just answered. Two at the same time count one after the other."""
        if self.begin:
            self._add("cloud", max(came, self.last))
            self._add(name, time.monotonic())


class Link:
    def __init__(self, address_file, powers, name="home-robot-brain"):
        self.address_file, self.powers, self.name = address_file, powers, name
        self.state, self.since, self.connected, self.asked_tools = "off", time.time(), 0, 0
        self.hide, self.ws = str, None
        self.now, self.checked, self.checking = asyncio.Event(), -1e9, None                # now: no pause before the next call
        self.turn = Turn()

    def _set(self, state):
        if state != self.state:
            self.state, self.since = state, time.time()

    async def run(self, stop):
        """Stay connected until stop is set. Raises Refused when the cloud says the address is no longer valid."""
        wait = 1.0
        while not stop.is_set():
            address = read_address(self.address_file)
            self.hide, begin = make_hider(address), time.monotonic()
            self._set("connecting")
            ending = asyncio.ensure_future(stop.wait())
            try:
                async with connect(address, open_timeout=15, ping_interval=20, ping_timeout=25, close_timeout=3, max_size=2 ** 20) as ws:
                    self._set("on")
                    self.ws = ws
                    self.connected += 1
                    log.info("connected to the robot's cloud")
                    talking = asyncio.ensure_future(self._talk(ws))
                    while not talking.done() and not ending.done():
                        clocks = time.time() - time.monotonic()
                        await asyncio.wait({talking, ending}, timeout=LOOK, return_when=asyncio.FIRST_COMPLETED)
                        if time.time() - time.monotonic() - clocks > LOOK:      # one of the two clocks stands still while this Mac sleeps
                            await self.check()
                    if not talking.done():
                        talking.cancel()
                    else:
                        talking.result()
            except InvalidStatus as e:
                code = e.response.status_code
                if code in REFUSED:
                    self._set("refused")
                    log.error("the cloud refused the address (HTTP %d); not trying again", code)
                    raise Refused("HTTP %d" % code) from None
                log.warning("the cloud answered with HTTP %d", code)
            except (ConnectionClosed, OSError, asyncio.TimeoutError, TimeoutError) as e:
                log.warning("the line dropped: %s", self.hide(type(e).__name__ + " " + str(e))[:200])
            except Exception as e:
                log.warning("the line failed: %s", self.hide(type(e).__name__ + " " + str(e))[:200])
            finally:
                self.ws = None
                ending.cancel()
            if stop.is_set():
                break
            self._set("waiting")
            wait = 0.1 if time.monotonic() - begin > GOOD else min(60.0, max(1.0, wait * 2))
            jobs = [asyncio.ensure_future(stop.wait()), asyncio.ensure_future(self.now.wait())]
            await asyncio.wait(jobs, timeout=wait * random.uniform(0.8, 1.2), return_when=asyncio.FIRST_COMPLETED)
            for j in jobs:
                j.cancel()
            self.now.clear()
        self._set("off")

    def felt(self, kind, text=""):
        """What Boop does (nerve.py tells it). When he wakes up, the cloud will want our tools in a few seconds: is the line still good?"""
        self.turn.felt(kind, text)
        if (kind == "woke" or kind == "state" and text == "connecting") and time.monotonic() - self.checked > 10:
            try:
                self.checking = asyncio.get_running_loop().create_task(self.check())
                self.checked = time.monotonic()
            except RuntimeError:                                 # no loop, so there is no line either
                pass

    async def check(self):
        """A line can die without a word: this Mac has slept, or the router has forgotten it. The usual pings notice that after 20 to 45 seconds, and until then every tool is dead.
        So whoever needs the line now asks for a sign of life. Without one we hang up, and run() calls again at once."""
        if self.state == "waiting":
            self.now.set()
        elif ws := self.ws:
            pong = None
            try:
                async with asyncio.timeout(ANSWER):
                    pong = await ws.ping()
                    await pong
            except TimeoutError:
                if ws is self.ws and (pong is None or pong.cancelled()):        # not when this Mac itself was too busy to look: then the answer is there
                    log.warning("nobody at the other end says a word any more, so we call again")
                    self.now.set()
                    ws.transport.abort()
            except ConnectionClosed:                             # run() knows it already
                pass

    async def again(self):
        """Hang up and call again: the cloud only asks for the tool list at the beginning of a call."""
        if self.ws:
            await self.ws.close()

    async def _talk(self, ws):
        running = {}
        try:
            async for raw in ws:
                try:
                    message = json.loads(raw)
                except ValueError:
                    continue
                for m in message if isinstance(message, list) else [message]:
                    if not isinstance(m, dict) or "method" not in m:
                        continue
                    if "id" not in m or m["id"] is None:
                        if m["method"] == "notifications/cancelled":
                            task = running.get(str((m.get("params") or {}).get("requestId")))
                            if task:
                                log.info("the cloud stopped waiting for an answer")
                        continue
                    task = asyncio.ensure_future(self._answer(ws, m))
                    running[str(m["id"])] = task
                    task.add_done_callback(lambda _, k=str(m["id"]): running.pop(k, None))
        finally:
            for task in list(running.values()):
                task.cancel()

    async def _answer(self, ws, m):
        method, params = m["method"], m.get("params") or {}
        reply = {"jsonrpc": "2.0", "id": m["id"]}
        begin = time.monotonic()
        if method == "initialize":
            wanted = params.get("protocolVersion")
            reply["result"] = {"protocolVersion": wanted if wanted in VERSIONS else VERSIONS[0], "capabilities": {"tools": {"listChanged": False}},
                               "serverInfo": {"name": self.name, "version": "1.0"}}
        elif method == "ping":
            reply["result"] = {}
        elif method == "tools/list":
            self.asked_tools += 1
            reply["result"] = {"tools": self.powers.listing()}
            log.info("the cloud asked for the tool list (%d tools)", len(reply["result"]["tools"]))
        elif method == "tools/call":
            name = str(params.get("name", ""))
            text = await self.powers.call(name, params.get("arguments"))
            self.turn.tool(name if name in self.powers.tools else "?", begin)
            reply["result"] = {"content": [{"type": "text", "text": text}], "isError": False}
        else:
            reply["error"] = {"code": -32601, "message": "not supported"}
        try:
            await ws.send(json.dumps(reply, ensure_ascii=False))
        except ConnectionClosed:
            log.warning("an answer after %.1f s came too late, the line was closed", time.monotonic() - begin)
